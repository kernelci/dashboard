"""Commit history reads boot and test counts from tree_tests_rollup."""

from datetime import datetime, timezone

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from kernelCI_app.tests.factories import (
    BuildFactory,
    CheckoutFactory,
    TestFactory,
    TreeTestsRollupFactory,
)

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


def _checkout(checkout_id, commit_hash, **kwargs):
    return CheckoutFactory(
        id=checkout_id,
        origin=ORIGIN,
        tree_name=TREE,
        git_repository_branch=BRANCH,
        git_repository_url=URL,
        git_commit_hash=commit_hash,
        **kwargs,
    )


def _pass_tests(checkout, count, path="kunit.case"):
    build = BuildFactory(
        checkout=checkout,
        origin=ORIGIN,
        config_name="defconfig",
        status="PASS",
        compiler="gcc",
        architecture="x86_64",
    )
    for index in range(count):
        TestFactory(
            id=f"{checkout.id}-t{index}",
            build=build,
            origin=ORIGIN,
            path=path,
            status="PASS",
            lab=None,
            environment_misc={"platform": "board"},
        )


def _history(commit_hash, **params):
    cache.clear()
    response = APIClient().get(
        "/api/tree/commits-history",
        {
            "origin": ORIGIN,
            "tree_name": TREE,
            "git_branch": BRANCH,
            "commit_hashes": commit_hash,
            **params,
        },
    )
    assert response.status_code == 200, response.content
    return response.json()[0]


def _test_rollup(commit_hash, **counts):
    TreeTestsRollupFactory(
        origin=ORIGIN,
        tree_name=TREE,
        git_repository_branch=BRANCH,
        git_repository_url=URL,
        git_commit_hash=commit_hash,
        path_group="kunit",
        is_boot=False,
        build_config_name="defconfig",
        build_architecture="x86_64",
        build_compiler="gcc",
        hardware_key="board",
        **counts,
    )


def test_default_request_counts_null_path_without_rollup():
    commit = "c" * 40
    checkout = _checkout("null-path-checkout", commit, git_commit_tags=["v1"])
    build = BuildFactory(
        checkout=checkout,
        origin=ORIGIN,
        config_name="defconfig",
        status="PASS",
    )
    TestFactory(
        id="null-path-test",
        build=build,
        origin=ORIGIN,
        path=None,
        status="PASS",
        lab=None,
    )

    row = _history(commit)

    assert row["tests"]["pass"] == 1
    assert row["boots"]["pass"] == 0


def test_tests_only_request_counts_null_path_without_rollup():
    commit = "d" * 40
    checkout = _checkout("null-path-tests-only", commit)
    build = BuildFactory(
        checkout=checkout,
        origin=ORIGIN,
        config_name="defconfig",
        status="PASS",
    )
    TestFactory(
        id="null-path-tests-only-row",
        build=build,
        origin=ORIGIN,
        path=None,
        status="PASS",
        lab=None,
    )

    row = _history(commit, types="tests")

    assert row["tests"]["pass"] == 1


def test_repeated_types_counts_a_raw_test_once():
    commit = "e" * 40
    checkout = _checkout("repeated-types-checkout", commit)
    _pass_tests(checkout, 1)

    row = _history(commit, types="tests,tests")

    assert row["tests"]["pass"] == 1


def test_partial_rollup_keeps_the_other_checkouts_tests():
    commit = "f" * 40
    early = datetime(2026, 6, 1, 10, tzinfo=timezone.utc)
    late = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
    first = _checkout("partial-first", commit, start_time=early, git_commit_tags=["a"])
    second = _checkout("partial-second", commit, start_time=late, git_commit_tags=["b"])
    _pass_tests(first, 5)
    _pass_tests(second, 2)
    _test_rollup(commit, pass_tests=2)

    row = _history(commit, types="tests")

    assert row["tests"]["pass"] == 7
    assert row["earliest_start_time"].startswith("2026-06-01T10:00:00")
    assert set(row["git_commit_tags"]) == {"a", "b"}


def test_empty_checkout_does_not_move_the_graph_time():
    commit = "1" * 40
    early = datetime(2026, 6, 1, 10, tzinfo=timezone.utc)
    late = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
    _checkout(
        "empty-early",
        commit,
        start_time=early,
        git_commit_name="empty",
        git_commit_tags=["lonely"],
    )
    ran = _checkout(
        "ran-late",
        commit,
        start_time=late,
        git_commit_name="ran",
        git_commit_tags=["ran"],
    )
    _pass_tests(ran, 2)
    _test_rollup(commit, pass_tests=2)

    row = _history(commit, types="tests")

    assert set(row["git_commit_tags"]) == {"ran"}, row["git_commit_tags"]
    assert row["earliest_start_time"].startswith("2026-06-01T12:00:00"), row[
        "earliest_start_time"
    ]
