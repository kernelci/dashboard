from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from kernelCI_app.models import Builds, Checkouts, FactBuilds, Incidents, Issues, Tests
from kernelCI_app.queries import issues

pytestmark = pytest.mark.django_db


@pytest.fixture
def timeline():
    now = timezone.now()
    issue = Issues.objects.create(id="issue", origin="kernelci", version=2)
    for version, name in enumerate(("first", "last"), start=1):
        checkout = Checkouts.objects.create(
            id=name,
            origin="kernelci",
            tree_name="tree",
            git_repository_branch="main",
            start_time=now + timedelta(hours=version),
        )
        build = Builds.objects.create(id=name, origin="maestro", checkout=checkout)
        target = (
            {"build": build}
            if name == "first"
            else {"test": Tests.objects.create(id="test", origin="lab", build=build)}
        )
        # Tied incidents must yield the same ID regardless of the join plan.
        for suffix in ("z", "a"):
            Incidents.objects.create(
                id=f"{name}-{suffix}",
                issue=issue,
                issue_version=version,
                origin="kernelci",
                field_timestamp=now,
                **target,
            )
    return now


@pytest.mark.parametrize("group_by", ["issue", "tree"])
@pytest.mark.parametrize("mode", ["first", "last"])
def test_seen_without_legacy_builds(
    settings, timeline, group_by, mode, django_assert_num_queries, issue_query_cache
):
    Incidents.objects.create(
        id="orphan",
        issue_id="orphan",
        issue_version=1,
        origin="lab",
        build_id="missing",
    )
    FactBuilds.objects.create(kci_id="missing")
    params = dict(issue_id_list=["issue", "orphan"], group_by=group_by, mode=mode)
    settings.USE_FACT_ISSUE_SEEN = False
    expected = issues.get_issue_seen_data(**params)
    assert expected[0]["id"] == f"{mode}-a"
    assert expected[0]["checkout_id"] == mode
    if group_by == "issue":
        assert expected[1]["id"] == "orphan"
        assert expected[1]["checkout_id"] is None
    else:
        assert len(expected) == 1

    call_command("sync_fact_builds")
    Builds.objects.filter(pk__in=["first", "last"]).delete()
    settings.USE_FACT_ISSUE_SEEN = True
    with django_assert_num_queries(1):
        assert issues.get_issue_seen_data(**params) == expected
    with django_assert_num_queries(0):
        assert issues.get_issue_seen_data(**params) == expected


def test_first_good_skips_build_and_test_incidents(settings, timeline):
    for name in ("good-z", "good-a"):
        Checkouts.objects.create(
            id=name,
            origin="kernelci",
            tree_name="tree",
            git_repository_branch="main",
            start_time=timeline + timedelta(hours=3),
        )
    params = [
        dict(
            issue_id="issue",
            tree_name="tree",
            git_repository_url=None,
            git_repository_branch="main",
            last_seen=timeline,
        )
    ]
    settings.USE_FACT_ISSUE_FIRST_GOOD_CHECKOUTS = False
    expected = issues.get_issue_first_good_checkouts(last_seen_trees=params)
    assert [row["checkout_id"] for row in expected] == ["good-a"]

    settings.USE_FACT_ISSUE_FIRST_GOOD_CHECKOUTS = True
    FactBuilds.objects.create(kci_id="first")
    unsynced = issues.get_issue_first_good_checkouts(last_seen_trees=params)
    assert unsynced[0]["checkout_id"] == "first"
    call_command("sync_fact_builds")
    Builds.objects.filter(pk__in=["first", "last"]).delete()
    assert issues.get_issue_first_good_checkouts(last_seen_trees=params) == expected
