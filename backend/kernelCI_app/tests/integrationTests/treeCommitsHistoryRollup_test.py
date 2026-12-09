"""Commit history reads boot and test counts from tree_tests_rollup."""

from datetime import datetime, timezone

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from kernelCI_app.tests.factories import CheckoutFactory, TreeTestsRollupFactory

pytestmark = pytest.mark.django_db

HASH = "a" * 40
ORIGIN = "maestro"
TREE = "mainline"
BRANCH = "master"
URL = "https://example.org/linux.git"


@pytest.fixture(autouse=True)
def clear_query_cache():
    cache.clear()
    yield
    cache.clear()


def test_commits_history_reads_seeded_rollup():
    CheckoutFactory(
        id="rollup-history-checkout",
        origin=ORIGIN,
        tree_name=TREE,
        git_repository_branch=BRANCH,
        git_repository_url=URL,
        git_commit_hash=HASH,
        git_commit_name="v1",
        git_commit_tags=["v1"],
    )
    shared = dict(
        origin=ORIGIN,
        tree_name=TREE,
        git_repository_branch=BRANCH,
        git_repository_url=URL,
        git_commit_hash=HASH,
        build_config_name="defconfig",
        build_architecture="x86_64",
        build_compiler="gcc",
        hardware_key="board",
    )
    TreeTestsRollupFactory(
        **shared, path_group="boot", is_boot=True, pass_tests=4, fail_tests=1
    )
    TreeTestsRollupFactory(
        **shared,
        path_group="baseline",
        is_boot=False,
        pass_tests=10,
        fail_tests=2,
        skip_tests=3,
    )

    response = APIClient().get(
        "/api/tree/commits-history",
        {
            "origin": ORIGIN,
            "tree_name": TREE,
            "git_branch": BRANCH,
            "commit_hashes": HASH,
        },
    )

    assert response.status_code == 200
    row = response.json()[0]
    assert row["git_commit_hash"] == HASH
    assert row["boots"] == {
        "pass": 4,
        "fail": 1,
        "skip": 0,
        "error": 0,
        "miss": 0,
        "done": 0,
        "null": 0,
    }
    assert row["tests"] == {
        "pass": 10,
        "fail": 2,
        "skip": 3,
        "error": 0,
        "miss": 0,
        "done": 0,
        "null": 0,
    }
    assert row["builds"]["PASS"] == 0


def test_commits_history_keeps_earliest_time_and_every_tag():
    earlier = datetime(2026, 1, 1, tzinfo=timezone.utc)
    later = datetime(2026, 1, 2, tzinfo=timezone.utc)
    shared_checkout = dict(
        origin=ORIGIN,
        tree_name=TREE,
        git_repository_branch=BRANCH,
        git_repository_url=URL,
        git_commit_hash=HASH,
    )
    CheckoutFactory(
        id="rollup-history-earlier",
        git_commit_name="earlier-name",
        git_commit_tags=["v1"],
        start_time=earlier,
        **shared_checkout,
    )
    CheckoutFactory(
        id="rollup-history-later",
        git_commit_name="later-name",
        git_commit_tags=["v2"],
        start_time=later,
        **shared_checkout,
    )
    TreeTestsRollupFactory(
        **shared_checkout,
        path_group="boot",
        is_boot=True,
        pass_tests=4,
        build_config_name="defconfig",
        build_architecture="x86_64",
        build_compiler="gcc",
        hardware_key="board",
    )

    response = APIClient().get(
        "/api/tree/commits-history",
        {
            "origin": ORIGIN,
            "tree_name": TREE,
            "git_branch": BRANCH,
            "commit_hashes": HASH,
        },
    )

    assert response.status_code == 200
    row = response.json()[0]
    assert row["earliest_start_time"].startswith("2026-01-01T00:00:00")
    assert row["git_commit_name"] == "later-name"
    assert set(row["git_commit_tags"]) == {"v1", "v2"}
    assert row["boots"]["pass"] == 4
