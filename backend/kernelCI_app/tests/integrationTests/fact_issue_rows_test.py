import pytest
from django.core.management import call_command
from django.utils import timezone

from kernelCI_app.constants.general import UNKNOWN_STRING
from kernelCI_app.models import (
    BuildDetails,
    Builds,
    Checkouts,
    FactBuilds,
    Incidents,
    Issues,
    Labs,
    Tests,
)
from kernelCI_app.queries import issues

pytestmark = pytest.mark.django_db


@pytest.fixture
def issue():
    return Issues.objects.create(
        id="issue", version=2, origin="kernelci", field_timestamp=timezone.now()
    )


@pytest.fixture
def build(issue):
    checkout = Checkouts.objects.create(
        id="checkout", origin="kernelci", tree_name="mainline"
    )
    build = Builds.objects.create(
        id="build",
        checkout=checkout,
        origin="maestro",
        lab=Labs.objects.create(name="builder"),
        duration=0,
        architecture="arm64",
        compiler="gcc",
        config_name="defconfig",
        log_url="https://example.org/log",
        misc={"foo": "bar"},
    )
    Incidents.objects.create(
        id="build-incident", issue=issue, issue_version=2, build=build, origin="maestro"
    )
    return build


def test_issue_builds(settings, issue, build):
    params = dict(issue_id=issue.id, version=None, labs={"builder"})
    settings.USE_FACT_ISSUE_BUILDS = False
    expected = issues.get_issue_builds(**params)
    assert expected[0]["build_status"] is None
    assert expected[0]["log_url"] == build.log_url

    settings.USE_FACT_ISSUE_BUILDS = True
    assert issues.get_issue_builds(**params) == []
    FactBuilds.objects.create(kci_id=build.id)
    assert issues.get_issue_builds(issue_id=issue.id, version=2) == []

    call_command("sync_fact_builds")
    Builds.objects.filter(pk=build.pk).delete()
    assert issues.get_issue_builds(**params) == expected
    assert issues.get_issue_builds(issue_id=issue.id, version=1) == []
    assert (
        issues.get_issue_builds(issue_id=issue.id, version=2, labs={UNKNOWN_STRING})
        == []
    )
    BuildDetails.objects.filter(build__kci_id=build.id).delete()
    assert issues.get_issue_builds(**params) == [{**expected[0], "log_url": None}]


@pytest.fixture
def test_incident(issue, build):
    test = Tests.objects.create(
        id="test", origin="maestro", build=build, lab=Labs.objects.create(name="runner")
    )
    for name in ("first", "second"):
        Incidents.objects.create(
            id=name, issue=issue, issue_version=2, test=test, origin="maestro"
        )
    return test


def test_issue_tests(settings, issue, build, test_incident):
    params = dict(issue_id=issue.id, version=2, labs={"runner"})
    settings.USE_FACT_ISSUE_TESTS = False
    expected = issues.get_issue_tests(**params)
    assert [row["id"] for row in expected] == [test_incident.id]
    assert expected[0]["tree_name"] == "mainline"

    settings.USE_FACT_ISSUE_TESTS = True
    orphan = [{**expected[0], "tree_name": None}]
    assert issues.get_issue_tests(**params) == orphan
    FactBuilds.objects.create(kci_id=build.id)
    assert issues.get_issue_tests(**params) == orphan
    call_command("sync_fact_builds")
    Builds.objects.filter(pk=build.pk).delete()
    assert issues.get_issue_tests(**params) == expected
    assert (
        issues.get_issue_tests(issue_id=issue.id, version=None, labs={"builder"}) == []
    )


def test_issue_listing(settings, issue, build, test_incident, issue_query_cache):
    def listing(labs):
        return issues.get_issue_listing_data(
            start_date=issue.field_timestamp,
            end_date=issue.field_timestamp,
            labs=labs,
        )

    settings.USE_FACT_ISSUE_LISTING = False
    expected = listing({"builder"})
    assert [row["id"] for row in expected] == [issue.id]

    settings.USE_FACT_ISSUE_LISTING = True
    FactBuilds.objects.create(kci_id=build.id)
    assert listing({"builder"}) == []
    assert listing({UNKNOWN_STRING}) == []
    assert listing({"runner"}) == expected
    call_command("sync_fact_builds")
    Builds.objects.filter(pk=build.pk).delete()
    assert listing({"builder", UNKNOWN_STRING}) == expected
    assert listing(None) == expected


def test_issue_listing_matches_lab_and_version(
    settings, issue, build, issue_query_cache
):
    # The same incident can match via its test even if the build has a different lab.
    runner = Labs.objects.create(name="runner")
    test = Tests.objects.create(id="test", origin="maestro", build=build, lab=runner)
    Incidents.objects.filter(build=build).update(test=test)
    other = Issues.objects.create(
        id="other", version=2, origin="kernelci", field_timestamp=issue.field_timestamp
    )
    Incidents.objects.create(
        id="old", issue=other, issue_version=1, build=build, test=test, origin="maestro"
    )
    call_command("sync_fact_builds")
    for labs in (
        {"runner"},
        {"builder"},
        {"runner", UNKNOWN_STRING},
        {"runner", "builder"},
    ):
        params = dict(
            start_date=issue.field_timestamp, end_date=issue.field_timestamp, labs=labs
        )
        settings.USE_FACT_ISSUE_LISTING = False
        expected = issues.get_issue_listing_data(**params)
        assert [row["id"] for row in expected] == [issue.id]
        settings.USE_FACT_ISSUE_LISTING = True
        assert issues.get_issue_listing_data(**params) == expected
