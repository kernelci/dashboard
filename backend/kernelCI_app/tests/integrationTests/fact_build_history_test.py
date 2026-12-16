from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from kernelCI_app.models import Builds, Checkouts, FactBuilds, Tests
from kernelCI_app.queries.notifications import kcidb_tests_results

pytestmark = pytest.mark.django_db


@pytest.fixture
def history(settings):
    now = timezone.now()
    for days, commit in enumerate(["head", "parent", "older"]):
        Checkouts.objects.create(
            id=commit,
            origin="maestro",
            git_commit_hash=commit,
            git_repository_url="repo",
            git_repository_branch="main",
            start_time=now - timedelta(days=days),
        )

    def add(name, commit="head", *, path="boot", platform="board", **dimensions):
        checkout = Checkouts.objects.get(pk=commit)
        build = Builds.objects.create(
            id=name,
            origin="maestro",
            checkout=checkout,
            start_time=checkout.start_time,
            field_timestamp=now,
            **dimensions,
        )
        Tests.objects.create(
            id=name,
            build=build,
            origin="maestro",
            path=path,
            start_time=build.start_time,
            environment_misc={"platform": platform},
            status="FAIL" if commit == "head" else "PASS",
        )

    def read(use_facts, paths=None):
        settings.USE_FACT_BUILD_HISTORY = use_facts
        return kcidb_tests_results(
            origin="maestro",
            giturl="repo",
            branch="main",
            hash="head",
            paths=paths or [],
            interval="7 days",
            group_size=2,
        )

    return add, read


def test_integer_groups_preserve_labels_order_and_limit(
    history, django_assert_num_queries
):
    add, read = history
    dims = dict(config_name="defconfig", architecture="arm64", compiler="gcc")
    add("latest", **dims)
    add("previous", "parent", **dims)
    add("outside-limit", "older", **dims)
    add("config", **(dims | {"config_name": "allmodconfig"}))
    add("arch", **(dims | {"architecture": "x86"}))
    add("compiler", **(dims | {"compiler": "clang"}))
    add("nulls")
    add("tied")
    add("old-only", "parent", path="boot.old")
    add("excluded", platform="kubernetes")
    add("orphan")
    Tests.objects.filter(pk="orphan").update(build_id="missing")
    add("other", path="ltp")
    call_command("sync_fact_builds")
    expected = read(False, ["boot%", "unused"])
    assert [(row["id"], row["rn"]) for row in expected] == [
        ("config", 1),
        ("compiler", 1),
        ("latest", 1),
        ("previous", 2),
        ("arch", 1),
        ("nulls", 1),
        ("tied", 2),
    ]
    with django_assert_num_queries(1) as queries:
        assert read(True, ["boot%", "unused"]) == expected
    assert "fact_builds" in queries[0]["sql"]
    assert read(True, ["ltp"]) == read(False, ["ltp"])
    assert read(True) == read(False)


def test_history_reads_facts_without_source_rows(history, django_assert_num_queries):
    add, read = history
    add("head")
    add("parent", "parent")
    expected = read(False)
    assert [row["id"] for row in expected] == ["head", "parent"]
    call_command("sync_fact_builds")
    Builds.objects.filter(pk__in=["head", "parent"]).delete()
    with django_assert_num_queries(1):
        assert read(True) == expected


def test_history_excludes_unsynced_builds_until_sync(
    history, django_assert_num_queries
):
    add, read = history
    add("parent", "parent")
    call_command("sync_fact_builds")
    add("head")
    FactBuilds.objects.create(kci_id="head")
    expected = read(False)
    assert [row["id"] for row in expected] == ["head", "parent"]
    with django_assert_num_queries(1):
        assert read(True) == []

    call_command("sync_fact_builds")
    assert read(True) == expected
