"""Batch KCIDB rows by start time and copy each batch in its own transaction."""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.utils import DataError, ProgrammingError
from django.utils.dateparse import parse_datetime

_BATCH = """
    CREATE TEMP TABLE _fact_batch ON COMMIT DROP AS
    SELECT *
    FROM {source}
    WHERE (
        %(since_ts)s::timestamptz IS NULL
        OR _timestamp >= %(since_ts)s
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
    FROM _fact_batch
    ORDER BY start_time ASC NULLS FIRST, id ASC
    LIMIT 1
"""


def _text_insert(table: str, column: str) -> str:
    return f"""
        INSERT INTO {table} (value)
        SELECT DISTINCT {column}
        FROM _fact_batch
        WHERE {column} IS NOT NULL
        ORDER BY 1
        ON CONFLICT (value) DO NOTHING
    """


def _hashed_insert(table: str, column: str) -> str:
    return f"""
        INSERT INTO {table} (value)
        SELECT DISTINCT ON (md5({column}::text)::uuid) {column}
        FROM _fact_batch
        WHERE {column} IS NOT NULL
        ORDER BY md5({column}::text)::uuid
        ON CONFLICT ((md5((value)::text)::uuid)) DO NOTHING
    """


def merge_updates(table: str, fields: tuple[str, ...], **overrides: str) -> str:
    """Update only when the merged row differs, including null transitions."""
    values = {field: f"COALESCE({table}.{field}, EXCLUDED.{field})" for field in fields}
    values.update(overrides)
    columns = ", ".join(values)
    current = ", ".join(f"{table}.{field}" for field in values)
    merged = ", ".join(values.values())
    return f"""
        SET ({columns}) = ROW({merged})
        WHERE ROW({current}) IS DISTINCT FROM ROW({merged})
    """


def _since_timestamp(since):
    """Resolve a relative cutoff once so it stays fixed across transactions."""
    if not since:
        return None
    try:
        parsed = parse_datetime(since)
        if parsed is not None:
            return parsed
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SELECT NOW() - %s::interval", [since])
            return cursor.fetchone()[0]
    except (ValueError, DataError, ProgrammingError) as exc:
        raise CommandError(f"Invalid --since value: {since}") from exc


class SyncFactsCommand(BaseCommand):
    source: str
    text_lookups = ()
    hashed_lookups = ()
    statements = ()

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
        since = _since_timestamp(options["since"])

        total = 0
        cursor_ts = None
        cursor_id = None
        while True:
            count, cursor_ts, cursor_id = self._sync_batch(
                since, batch_size, cursor_ts, cursor_id
            )
            total += count
            if count < batch_size:
                break
        self.stdout.write(f"Synced {total} {self.source}")

    def _sync_batch(self, since, batch_size: int, cursor_ts, cursor_id):
        params = {
            "since_ts": since,
            "batch_size": batch_size,
            "cursor_ts": cursor_ts,
            "cursor_id": cursor_id,
        }
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS pg_temp._fact_batch")
            cursor.execute(_BATCH.format(source=self.source), params)
            cursor.execute("SELECT count(*) FROM _fact_batch")
            count = cursor.fetchone()[0]
            if count == 0:
                return 0, None, None
            cursor.execute(_BOUNDARY)
            next_ts, next_id = cursor.fetchone()
            if next_id == cursor_id:
                raise CommandError("batch did not advance")
            for table, column in self.text_lookups:
                cursor.execute(_text_insert(table, column))
            for table, column in self.hashed_lookups:
                cursor.execute(_hashed_insert(table, column))
            for statement in self.statements:
                cursor.execute(statement)
            self.stdout.write(f"batch {count}")
            return count, next_ts, next_id
