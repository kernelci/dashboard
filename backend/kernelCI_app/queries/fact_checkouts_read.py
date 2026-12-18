"""Read view that rebuilds a checkout row from fact_checkouts.

`id` is `kci_id`, because builds.checkout_id is still that text id.
`tree_id` is the checkout_trees key the filters use.
Only the tree and commit joins are here: every extra relation counts toward
join_collapse_limit, and past it the planner scans the whole view.
"""

FACT_CHECKOUTS_READ_SQL = """
CREATE OR REPLACE VIEW fact_checkouts_read AS
SELECT
    f.kci_id AS id,
    t.origin,
    t.tree_name,
    t.git_repository_url,
    commits.git_commit_hash,
    f.git_commit_name,
    t.git_repository_branch,
    f.patchset_hash,
    f.message_id,
    f.comment,
    f.start_time,
    f.valid,
    f.git_repository_branch_tip,
    f.git_commit_tags,
    f.origin_builds_finish_time,
    f.origin_tests_finish_time,
    f._timestamp,
    f.tree_id
FROM fact_checkouts f
LEFT JOIN checkout_trees t ON t.id = f.tree_id
LEFT JOIN commits ON commits.id = f.commit_id
"""

DROP_FACT_CHECKOUTS_READ_SQL = "DROP VIEW IF EXISTS fact_checkouts_read"

FACT_CHECKOUTS_READ = "fact_checkouts_read"

# UNION ALL, not OR. OR through the view seq-scans fact_checkouts.
RELEVANT_COMMIT_HASH_SQL = """
SELECT git_commit_hash FROM (
    SELECT commits.git_commit_hash, f._timestamp AS ts
    FROM fact_checkouts f
    JOIN commits ON commits.id = f.commit_id
    WHERE commits.git_commit_hash = %(commit_hash)s
    UNION ALL
    SELECT commits.git_commit_hash, f._timestamp
    FROM fact_checkouts f
    JOIN commits ON commits.id = f.commit_id
    WHERE f.git_commit_tags @> ARRAY[%(commit_hash)s]::text[]
) found
ORDER BY ts DESC
LIMIT 1
"""


def matched_kci_ids_sql(tree_predicate: str) -> str:
    """Checkout ids for a hash or a tag, restricted to one tree."""
    return f"""c.id IN (
        SELECT f.kci_id
        FROM fact_checkouts f
        JOIN commits ON commits.id = f.commit_id
        WHERE commits.git_commit_hash = %(commit_hash)s
          AND {tree_predicate}
        UNION
        SELECT f.kci_id
        FROM fact_checkouts f
        WHERE f.git_commit_tags @> ARRAY[%(commit_hash)s]::text[]
          AND {tree_predicate}
    )"""


def fact_tree_predicate(
    *,
    alias: str,
    tree_name: str | None,
    git_branch: str | None,
    origin_param: str = "origin_param",
    include_branch: bool = True,
) -> str:
    """Origin, tree, url, and branch filters as one checkout_trees id lookup.

    A tree name plus a branch identifies the checkout, so the url is left out,
    matching create_checkouts_where_clauses. Blank text is stored as NULL.
    """
    parts = [f"origin IS NOT DISTINCT FROM %({origin_param})s"]
    if tree_name:
        parts.append("tree_name IS NOT DISTINCT FROM %(tree_name)s")
    if not (tree_name and git_branch):
        parts.append(
            "git_repository_url IS NOT DISTINCT FROM NULLIF(%(git_url_param)s, '')"
        )
    if include_branch:
        parts.append(
            "git_repository_branch IS NOT DISTINCT FROM NULLIF(%(git_branch_param)s, '')"
        )
    return (
        f"{alias}.tree_id IN (SELECT id FROM checkout_trees WHERE "
        + " AND ".join(parts)
        + ")"
    )
