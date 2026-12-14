"""Copy checkouts into fact_checkouts, commits, and the lookup tables.

Merge matches the ingester: the first non-null value stays, and _timestamp keeps
the newer one. A later null does not wipe a value already copied, which is also
how a stub row (only kci_id) gets filled in.
"""

from kernelCI_app.management.sync_facts import SyncFactsCommand

_HASHED_LOOKUPS = (
    ("lookup_log_url", "log_url"),
    ("lookup_log_excerpt", "log_excerpt"),
    ("lookup_misc", "misc"),
    ("lookup_patchset_files", "patchset_files"),
)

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

_TREE_MATCH = " AND ".join(
    f"tree_row.{column} IS NOT DISTINCT FROM merged.{column}"
    for column in _TREE_COLUMNS
)

_TREES = f"""
    INSERT INTO checkout_trees (
        origin, tree_name, git_repository_url, git_repository_branch
    )
    SELECT DISTINCT
        {_MERGED_TREE}
    FROM _fact_batch b
    LEFT JOIN fact_checkouts current ON current.kci_id = b.id
    LEFT JOIN checkout_trees existing ON existing.id = current.tree_id
    ON CONFLICT ON CONSTRAINT checkout_trees_identity DO NOTHING
"""

_COMMITS = """
    INSERT INTO commits (git_commit_hash)
    SELECT DISTINCT git_commit_hash
    FROM _fact_batch
    WHERE git_commit_hash IS NOT NULL
    ON CONFLICT (git_commit_hash) DO NOTHING
"""

_MESSAGES = """
    INSERT INTO commit_message (commit_id, subject, message)
    SELECT DISTINCT ON (commits.id)
        commits.id,
        split_part(b.git_commit_message, chr(10), 1),
        convert_to(b.git_commit_message, 'UTF8')
    FROM _fact_batch b
    JOIN commits ON commits.git_commit_hash = b.git_commit_hash
    WHERE b.git_commit_message IS NOT NULL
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
    FROM _fact_batch b
    LEFT JOIN commits ON commits.git_commit_hash = b.git_commit_hash
    LEFT JOIN fact_checkouts current ON current.kci_id = b.id
    LEFT JOIN checkout_trees existing ON existing.id = current.tree_id
    LEFT JOIN LATERAL (
        SELECT
            {_MERGED_TREE}
    ) merged ON true
    LEFT JOIN checkout_trees tree_row ON {_TREE_MATCH}
    LEFT JOIN lookup_log_url log_url ON md5(log_url.value) = md5(b.log_url)
    LEFT JOIN lookup_log_excerpt log_excerpt ON md5(log_excerpt.value) = md5(b.log_excerpt)
    LEFT JOIN lookup_misc misc ON md5(misc.value::text) = md5(b.misc::text)
    LEFT JOIN lookup_patchset_files patchset_files
        ON md5(patchset_files.value::text) = md5(b.patchset_files::text)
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


class Command(SyncFactsCommand):
    help = "Copy checkouts into fact_checkouts, newest start_time first"
    source = "checkouts"
    hashed_lookups = _HASHED_LOOKUPS
    statements = (_TREES, _COMMITS, _MESSAGES, _FACT)
