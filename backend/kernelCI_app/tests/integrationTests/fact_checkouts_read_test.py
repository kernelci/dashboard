"""Tree details reads fact checkout examples, filtered by checkout_trees.id."""

import pytest
from django.db import connection
from django.utils import timezone

from kernelCI_app.helpers.treeDetails import get_current_row_data
from kernelCI_app.management.commands.sync_fact_checkouts import seed_fact_checkouts
from kernelCI_app.models import Checkouts
from kernelCI_app.queries.tree import get_tree_details_data

_URL = "https://git.kernel.org/torvalds/linux.git"
_HASH = "factreadhash"


def _checkout(checkout_id, **fields):
    now = timezone.now()
    defaults = {
        "origin": "maestro",
        "git_repository_url": _URL,
        "git_repository_branch": "master",
        "git_commit_hash": _HASH,
        "start_time": now,
        "field_timestamp": now,
    }
    defaults.update(fields)
    checkout = Checkouts(id=checkout_id, **defaults)
    seed_fact_checkouts([checkout])
    return checkout


def _checkout_ids(**params):
    rows = get_tree_details_data(
        origin_param="maestro",
        git_url_param=params.get("git_url"),
        git_branch_param=params.get("git_branch", "master"),
        commit_hash=_HASH,
        tree_name=params.get("tree_name"),
    )
    return {get_current_row_data(row)["checkout_id"] for row in rows}


@pytest.mark.django_db
def test_tree_details_reads_fact_checkouts():
    message = "subject line\nbody line"
    wanted = _checkout(
        "maestro:fact-read",
        tree_name="mainline",
        git_commit_message=message,
        git_commit_tags=["v9"],
    )
    other = _checkout("maestro:fact-other", tree_name="other")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                git_commit_hash,
                origin,
                tree_name,
                git_repository_url,
                git_repository_branch,
                convert_from(m.message, 'UTF8'),
                git_commit_tags
            FROM fact_checkouts_read c
            JOIN commits USING (git_commit_hash)
            JOIN commit_message m ON m.commit_id = commits.id
            WHERE c.id = %s
            """,
            [wanted.id],
        )
        assert cursor.fetchone() == (
            _HASH,
            "maestro",
            "mainline",
            _URL,
            "master",
            message,
            ["v9"],
        )

    assert _checkout_ids(tree_name="mainline") == {wanted.id}
    assert _checkout_ids(tree_name="other") == {other.id}
    assert _checkout_ids(git_url=_URL) == {wanted.id, other.id}
    assert _checkout_ids(git_url="https://example.invalid/nope") == set()
