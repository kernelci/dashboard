from http import HTTPStatus
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.urls import reverse

from kernelCI_app.models import Builds, FactBuilds, Incidents, Issues, Tests

pytestmark = pytest.mark.django_db


@pytest.fixture
def build():
    build = Builds.objects.create(
        id="maestro:build", origin="maestro", checkout_id="checkout"
    )
    test = Tests.objects.create(
        id="test",
        origin="maestro",
        build=build,
        path="boot",
        status="PASS",
        misc={"runtime": "lab"},
        environment_misc={"platform": "board"},
    )
    issue = Issues.objects.create(id="issue", origin="maestro", version=2)
    for name, version in (("first", 2), ("second", 2), ("unmatched", 1)):
        Incidents.objects.create(
            id=name, origin="maestro", issue=issue, issue_version=version, build=build
        )
    Incidents.objects.create(
        id="test-only", origin="maestro", issue=issue, issue_version=2, test=test
    )
    return build


@pytest.fixture
def fetch(client, settings, build):
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}
    }

    def get(endpoint, *, use_facts):
        if endpoint == "buildTests":
            settings.USE_FACT_BUILD_TESTS = use_facts
        else:
            settings.USE_FACT_BUILD_ISSUES = use_facts
        response = client.get(reverse(endpoint, kwargs={"build_id": build.pk}))
        assert response.status_code == HTTPStatus.OK
        return response.json()

    return get


@pytest.mark.parametrize("status", ["FAIL", None])
def test_build_tests_without_legacy_row(
    build, fetch, status, django_assert_num_queries
):
    Builds.objects.filter(pk=build.pk).update(status=status)
    call_command("sync_fact_builds")
    with patch("kernelCI_app.views.buildTestsView.send_discord_notification") as notify:
        expected = fetch("buildTests", use_facts=False)
        assert expected[0]["lab"] == "lab"
        assert expected[0]["environment_misc"] == {"platform": "board"}
        notify.reset_mock()
        Builds.objects.filter(pk=build.pk).delete()
        with django_assert_num_queries(1):
            assert fetch("buildTests", use_facts=True) == expected
        assert notify.call_count == int(status == "FAIL")


@pytest.mark.parametrize("status", ["FAIL", None])
def test_build_issues_without_legacy_row(
    build, fetch, status, django_assert_num_queries
):
    Builds.objects.filter(pk=build.pk).update(status=status)
    call_command("sync_fact_builds")
    expected = fetch("buildIssues", use_facts=False)
    assert len(expected) == 1
    assert expected[0]["version"] == 2
    assert expected[0]["incidents_info"][status or "NULL"] == 2
    Builds.objects.filter(pk=build.pk).delete()
    with django_assert_num_queries(1):
        assert fetch("buildIssues", use_facts=True) == expected


@pytest.mark.parametrize("endpoint", ["buildTests", "buildIssues"])
def test_missing_build_and_stub_do_not_fall_back(
    build, fetch, endpoint, django_assert_num_queries
):
    with django_assert_num_queries(1):
        assert "error" in fetch(endpoint, use_facts=True)
    FactBuilds.objects.create(kci_id=build.pk)
    with django_assert_num_queries(1):
        assert "error" in fetch(endpoint, use_facts=True)
