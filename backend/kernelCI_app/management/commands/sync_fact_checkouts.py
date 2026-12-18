"""Copy checkout rows into fact_checkouts, commits, and the lookup tables.

Merge matches the ingester: the first non-null value stays, and _timestamp keeps
the newer one. A later null does not wipe a value already copied, which is also
how a stub row (only kci_id) gets filled in.
"""

import json

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.utils import ProgrammingError
from django.utils.dateparse import parse_datetime

from kernelCI_app.management.commands.generated.insert_queries import INSERT_QUERIES
from kernelCI_app.models import Checkouts
from kernelCI_app.queries.fact_checkouts_read import FACT_CHECKOUTS_READ_SQL

_TEXT_LOOKUPS = (
    ("lookup_log_url", "log_url"),
    ("lookup_log_excerpt", "log_excerpt"),
)

_JSON_LOOKUPS = (
    ("lookup_misc", "misc"),
    ("lookup_patchset_files", "patchset_files"),
)

_BATCH = """
    CREATE TEMP TABLE _fact_checkout_batch ON COMMIT DROP AS
    SELECT *
    FROM checkouts
    WHERE (
        %(since_ts)s::timestamptz IS NULL
        OR _timestamp >= %(since_ts)s
    )
    AND (
        %(since_interval)s::interval IS NULL
        OR _timestamp >= NOW() - %(since_interval)s::interval
    )
    AND (
        %(cursor_id)s::text IS NULL
        OR (
            %(cursor_ts)s::timestamptz IS NOT NULL
            AND (
                start_time < %(cursor_ts)s
                OR (start_time = %(cursor_ts)s AND id < %(cursor_id)s)
                OR start_time IS NULL
            )
        )
        OR (
            %(cursor_ts)s::timestamptz IS NULL
            AND start_time IS NULL
            AND id < %(cursor_id)s
        )
    )
    ORDER BY start_time DESC NULLS LAST, id DESC
    LIMIT %(batch_size)s
"""

_BOUNDARY = """
    SELECT start_time, id
    FROM _fact_checkout_batch
    ORDER BY start_time ASC NULLS FIRST, id ASC
    LIMIT 1
"""

# First non-null per column, then one tree row for that combination. A later
# fill inserts a new row instead of rewriting a tree other checkouts still use.
_TREE_COLUMNS = (
    "origin",
    "tree_name",
    "git_repository_url",
    "git_repository_branch",
)

_MERGED_TREE = ",\n        ".join(
    f"COALESCE(existing.{column}, NULLIF(b.{column}, '')) AS {column}"
    for column in _TREE_COLUMNS
)

# chr(1) stands in for null so the tree columns can be hash-joined. The
# IS NOT DISTINCT FROM check keeps a real chr(1) value distinct from null.
_TREE_EQ = " AND ".join(
    f"COALESCE(tree_row.{column}, chr(1)) = COALESCE(merged.{column}, chr(1))"
    for column in _TREE_COLUMNS
)
_TREE_SAME = " AND ".join(
    f"tree_row.{column} IS NOT DISTINCT FROM merged.{column}"
    for column in _TREE_COLUMNS
)
_TREE_MATCH = f"{_TREE_EQ} AND {_TREE_SAME}"

# WHERE NOT EXISTS so an existing key does not take a sequence id. ORDER BY so
# two writers lock new keys in the same order. ON CONFLICT covers the race
# where both passed the existence check.
_TREES = f"""
    INSERT INTO checkout_trees (
        origin, tree_name, git_repository_url, git_repository_branch
    )
    SELECT merged.origin, merged.tree_name,
        merged.git_repository_url, merged.git_repository_branch
    FROM (
        SELECT DISTINCT
            {_MERGED_TREE}
        FROM _fact_checkout_batch b
        LEFT JOIN fact_checkouts current ON current.kci_id = b.id
        LEFT JOIN checkout_trees existing ON existing.id = current.tree_id
    ) merged
    LEFT JOIN checkout_trees tree_row ON {_TREE_MATCH}
    WHERE tree_row.id IS NULL
    ORDER BY merged.origin, merged.tree_name,
        merged.git_repository_url, merged.git_repository_branch
    ON CONFLICT ON CONSTRAINT checkout_trees_identity DO NOTHING
"""

_COMMITS = """
    INSERT INTO commits (git_commit_hash)
    SELECT b.git_commit_hash
    FROM (
        SELECT DISTINCT git_commit_hash
        FROM _fact_checkout_batch
        WHERE git_commit_hash IS NOT NULL
    ) b
    LEFT JOIN LATERAL (
        SELECT 1 AS hit
        FROM commits existing
        WHERE existing.git_commit_hash = b.git_commit_hash
        LIMIT 1
    ) found ON true
    WHERE found.hit IS NULL
    ORDER BY b.git_commit_hash
    ON CONFLICT (git_commit_hash) DO NOTHING
"""

_MESSAGES = """
    INSERT INTO commit_message (commit_id, subject, message)
    SELECT DISTINCT ON (commits.id)
        commits.id,
        split_part(b.git_commit_message, chr(10), 1),
        convert_to(b.git_commit_message, 'UTF8')
    FROM _fact_checkout_batch b
    JOIN LATERAL (
        SELECT id
        FROM commits
        WHERE git_commit_hash = b.git_commit_hash
        LIMIT 1
    ) commits ON true
    WHERE b.git_commit_message IS NOT NULL
      AND NOT EXISTS (
          SELECT 1 FROM commit_message existing
          WHERE existing.commit_id = commits.id
      )
    ORDER BY commits.id, b.id
    ON CONFLICT (commit_id) DO NOTHING
"""

_FACT = f"""
    INSERT INTO fact_checkouts (
        start_time,
        _timestamp,
        origin_builds_finish_time,
        origin_tests_finish_time,
        misc_id,
        commit_id,
        tree_id,
        log_url_id,
        log_excerpt_id,
        patchset_files_id,
        valid,
        git_repository_branch_tip,
        kci_id,
        git_commit_name,
        patchset_hash,
        message_id,
        comment,
        git_commit_tags
    )
    SELECT
        b.start_time,
        b._timestamp,
        b.origin_builds_finish_time,
        b.origin_tests_finish_time,
        misc.id,
        commits.id,
        tree_row.id,
        log_url.id,
        log_excerpt.id,
        patchset_files.id,
        b.valid,
        b.git_repository_branch_tip,
        b.id,
        b.git_commit_name,
        b.patchset_hash,
        b.message_id,
        b.comment,
        b.git_commit_tags
    FROM _fact_checkout_batch b
    LEFT JOIN LATERAL (
        SELECT id
        FROM commits
        WHERE git_commit_hash = b.git_commit_hash
        LIMIT 1
    ) commits ON true
    LEFT JOIN fact_checkouts current ON current.kci_id = b.id
    LEFT JOIN checkout_trees existing ON existing.id = current.tree_id
    LEFT JOIN LATERAL (
        SELECT
            {_MERGED_TREE}
    ) merged ON true
    LEFT JOIN checkout_trees tree_row ON {_TREE_MATCH}
    LEFT JOIN lookup_log_url log_url ON log_url.value = b.log_url
    LEFT JOIN lookup_log_excerpt log_excerpt ON log_excerpt.value = b.log_excerpt
    LEFT JOIN LATERAL (
        SELECT id
        FROM lookup_misc
        WHERE b.misc IS NOT NULL
          AND md5((value)::text) = md5((b.misc)::text)
        LIMIT 1
    ) misc ON true
    LEFT JOIN LATERAL (
        SELECT id
        FROM lookup_patchset_files
        WHERE b.patchset_files IS NOT NULL
          AND md5((value)::text) = md5((b.patchset_files)::text)
        LIMIT 1
    ) patchset_files ON true
    ON CONFLICT (kci_id) DO UPDATE SET
        start_time = COALESCE(fact_checkouts.start_time, EXCLUDED.start_time),
        _timestamp = GREATEST(fact_checkouts._timestamp, EXCLUDED._timestamp),
        origin_builds_finish_time = COALESCE(
            fact_checkouts.origin_builds_finish_time,
            EXCLUDED.origin_builds_finish_time
        ),
        origin_tests_finish_time = COALESCE(
            fact_checkouts.origin_tests_finish_time,
            EXCLUDED.origin_tests_finish_time
        ),
        misc_id = COALESCE(fact_checkouts.misc_id, EXCLUDED.misc_id),
        commit_id = COALESCE(fact_checkouts.commit_id, EXCLUDED.commit_id),
        tree_id = EXCLUDED.tree_id,
        log_url_id = COALESCE(fact_checkouts.log_url_id, EXCLUDED.log_url_id),
        log_excerpt_id = COALESCE(
            fact_checkouts.log_excerpt_id, EXCLUDED.log_excerpt_id
        ),
        patchset_files_id = COALESCE(
            fact_checkouts.patchset_files_id, EXCLUDED.patchset_files_id
        ),
        valid = COALESCE(fact_checkouts.valid, EXCLUDED.valid),
        git_repository_branch_tip = COALESCE(
            fact_checkouts.git_repository_branch_tip,
            EXCLUDED.git_repository_branch_tip
        ),
        git_commit_name = COALESCE(
            fact_checkouts.git_commit_name, EXCLUDED.git_commit_name
        ),
        patchset_hash = COALESCE(fact_checkouts.patchset_hash, EXCLUDED.patchset_hash),
        message_id = COALESCE(fact_checkouts.message_id, EXCLUDED.message_id),
        comment = COALESCE(fact_checkouts.comment, EXCLUDED.comment),
        git_commit_tags = COALESCE(
            fact_checkouts.git_commit_tags, EXCLUDED.git_commit_tags
        )
"""


def _text_insert(table: str, column: str) -> str:
    return f"""
        INSERT INTO {table} (value)
        SELECT DISTINCT {column}
        FROM _fact_checkout_batch
        WHERE {column} IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM {table} existing
              WHERE existing.value = _fact_checkout_batch.{column}
          )
        ORDER BY {column}
        ON CONFLICT (value) DO NOTHING
    """


def _json_insert(table: str, column: str) -> str:
    return f"""
        INSERT INTO {table} (value)
        SELECT b.{column}
        FROM (
            SELECT DISTINCT ON (md5(({column})::text)) {column}
            FROM _fact_checkout_batch
            WHERE {column} IS NOT NULL
            ORDER BY md5(({column})::text)
        ) b
        LEFT JOIN LATERAL (
            SELECT 1 AS hit
            FROM {table} existing
            WHERE md5((existing.value)::text) = md5((b.{column})::text)
            LIMIT 1
        ) found ON true
        WHERE found.hit IS NULL
        ON CONFLICT ((md5((value)::text))) DO NOTHING
    """


_FIRST_VALUE_COLUMNS = (
    "origin",
    "tree_name",
    "git_repository_url",
    "git_commit_hash",
    "git_commit_name",
    "git_repository_branch",
    "patchset_files",
    "patchset_hash",
    "message_id",
    "comment",
    "start_time",
    "log_url",
    "log_excerpt",
    "valid",
    "misc",
    "git_commit_message",
    "git_repository_branch_tip",
    "git_commit_tags",
    "origin_builds_finish_time",
    "origin_tests_finish_time",
)

# One fact statement cannot update the same kci_id twice. A batch can carry
# the same checkout more than once; the first non-null value stays, and
# _timestamp keeps the newer one, matching the row-by-row checkout insert.
_COLLAPSE_BATCH = """
    CREATE TEMP TABLE _fact_checkout_collapsed AS
    SELECT
        id,
        max(_timestamp) AS _timestamp,
        {values}
    FROM _fact_checkout_batch
    GROUP BY id
"""


def _first_value(column: str) -> str:
    # array_agg concatenates an array column, so the tag list is wrapped as text.
    value = f"{column}::text" if column == "git_commit_tags" else column
    cast = "::text[]" if column == "git_commit_tags" else ""
    return (
        f"(array_agg({value} ORDER BY ctid) "
        f"FILTER (WHERE {column} IS NOT NULL))[1]{cast} AS {column}"
    )


def _collapse_checkout_batch(cursor) -> None:
    values = ",\n        ".join(_first_value(column) for column in _FIRST_VALUE_COLUMNS)
    cursor.execute(_COLLAPSE_BATCH.format(values=values))
    cursor.execute("DROP TABLE _fact_checkout_batch")
    cursor.execute(
        "ALTER TABLE _fact_checkout_collapsed RENAME TO _fact_checkout_batch"
    )


def apply_checkout_dimensions(cursor) -> None:
    """Insert missing trees, commits, and lookups. The caller owns the batch table."""
    _collapse_checkout_batch(cursor)
    for table, column in _TEXT_LOOKUPS:
        cursor.execute(_text_insert(table, column))
    for table, column in _JSON_LOOKUPS:
        cursor.execute(_json_insert(table, column))
    cursor.execute(_TREES)
    cursor.execute(_COMMITS)
    cursor.execute(_MESSAGES)


def apply_fact_rows(cursor) -> None:
    cursor.execute(_FACT)


def apply_fact_batch(cursor) -> None:
    """Load _fact_checkout_batch into the fact tables. The caller owns the table."""
    apply_checkout_dimensions(cursor)
    apply_fact_rows(cursor)


def _stage_checkout_batch(cursor, checkouts: list[Checkouts]) -> None:
    fields = INSERT_QUERIES["checkouts"]["updateable_model_fields"]
    columns = [
        "_timestamp" if field == "field_timestamp" else field for field in fields
    ]
    rows = []
    for checkout in checkouts:
        values = []
        for field in fields:
            value = getattr(checkout, field)
            model_field = checkout._meta.get_field(field)
            if model_field.get_internal_type() == "JSONField" and value is not None:
                value = json.dumps(value)
            values.append(value)
        rows.append(tuple(values))
    cursor.execute("DROP TABLE IF EXISTS _fact_checkout_batch")
    cursor.execute("CREATE TEMP TABLE _fact_checkout_batch (LIKE checkouts)")
    copy_sql = f"COPY _fact_checkout_batch ({', '.join(columns)}) FROM STDIN"
    with cursor.cursor.copy(copy_sql) as copy:
        for row in rows:
            copy.write_row(row)


def write_checkout_dimensions(checkouts: list[Checkouts]) -> None:
    """Commit trees, commits, and lookups before the fact transaction.

    A failed fact flush keeps these rows. The fact write rechecks trees only:
    another writer can change the merged tree between the two steps.
    """
    if not checkouts:
        return
    with transaction.atomic():
        with connection.cursor() as cursor:
            _stage_checkout_batch(cursor, checkouts)
            apply_checkout_dimensions(cursor)


def seed_fact_checkouts(checkouts: list[Checkouts]) -> None:
    """Store checkout examples in the fact tables. Does not insert checkouts.

    Test settings skip migrations, so the read view is created here too.
    """
    with connection.cursor() as cursor:
        cursor.execute(FACT_CHECKOUTS_READ_SQL)
    if not checkouts:
        return
    write_checkout_dimensions(checkouts)
    write_ingested_checkouts(checkouts)


def write_ingested_checkouts(checkouts: list[Checkouts]) -> None:
    """Upsert the staged batch into fact_checkouts. Does not write checkouts.

    write_checkout_dimensions must have staged this batch. Trees are inserted
    again so a merge that appeared after that commit still resolves.
    """
    if not checkouts:
        return
    with connection.cursor() as cursor:
        cursor.execute(_TREES)
        apply_fact_rows(cursor)
        cursor.execute("DROP TABLE IF EXISTS _fact_checkout_batch")


def _since_params(since: str | None) -> dict:
    if not since:
        return {"since_ts": None, "since_interval": None}
    parsed = parse_datetime(since)
    if parsed is not None:
        return {"since_ts": parsed, "since_interval": None}
    return {"since_ts": None, "since_interval": since}


class Command(BaseCommand):
    help = "Copy checkouts into fact_checkouts, newest start_time first"

    def add_arguments(self, parser):
        parser.add_argument(
            "--since",
            help=(
                "Only rows with _timestamp at or after this ISO timestamp, "
                "or an interval such as '2 hours' (now minus that interval)"
            ),
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=10000,
            help="Rows per batch (default 10000)",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if batch_size < 1:
            raise CommandError("--batch-size must be >= 1")
        params = _since_params(options["since"])
        if params["since_interval"] is not None:
            self._check_interval(params["since_interval"])

        total = 0
        cursor_ts = None
        cursor_id = None
        while True:
            count, cursor_ts, cursor_id = self._sync_batch(
                params, batch_size, cursor_ts, cursor_id
            )
            total += count
            if count < batch_size:
                break
        self.stdout.write(f"Synced {total} checkouts")

    def _check_interval(self, interval: str) -> None:
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("SELECT %s::interval", [interval])
        except ProgrammingError as exc:
            raise CommandError(f"Invalid --since value: {interval}") from exc

    def _sync_batch(self, since: dict, batch_size: int, cursor_ts, cursor_id):
        params = {
            **since,
            "batch_size": batch_size,
            "cursor_ts": cursor_ts,
            "cursor_id": cursor_id,
        }
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS _fact_checkout_batch")
            cursor.execute(_BATCH, params)
            cursor.execute("SELECT count(*) FROM _fact_checkout_batch")
            count = cursor.fetchone()[0]
            if count == 0:
                return 0, None, None
            cursor.execute(_BOUNDARY)
            next_ts, next_id = cursor.fetchone()
            if next_id == cursor_id:
                raise CommandError("batch did not advance")
            apply_fact_batch(cursor)
            self.stdout.write(f"batch {count}")
            return count, next_ts, next_id
