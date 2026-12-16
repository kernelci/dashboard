from datetime import timedelta
from http import HTTPStatus

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from kernelCI_app.models import Builds, Checkouts, FactBuilds, Tests
from kernelCI_app.queries.test import get_test_status_history

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def disable_cache(settings):
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}
    }


@pytest.fixture
def build():
    checkout = Checkouts.objects.create(
        id="checkout",
        origin="kernelci",
        git_repository_branch="main",
        git_repository_url="repo",
        git_commit_hash="a" * 40,
    )
    return Builds.objects.create(
        id="build",
        origin="maestro",
        checkout=checkout,
        config_name="defconfig",
        compiler="gcc",
        architecture="arm64",
    )


def test_details_keep_missing_build_and_read_synced_build(client, settings, build):
    test = Tests.objects.create(
        id="test",
        origin="maestro",
        build=build,
        path="boot",
        status="PASS",
    )
    url = reverse("testDetails", kwargs={"test_id": test.id})
    settings.USE_FACT_TEST_DETAILS = False
    expected = client.get(url).json()
    assert expected["origin"] == "kernelci"
    assert expected["test_origin"] == "maestro"

    settings.USE_FACT_TEST_DETAILS = True
    missing = client.get(url).json()
    assert missing["build_id"] == build.id
    assert missing["origin"] is None
    assert missing["config_name"] is None
    FactBuilds.objects.create(kci_id=build.id)
    assert client.get(url).json() == missing

    call_command("sync_fact_builds")
    Builds.objects.filter(pk=build.pk).delete()
    assert client.get(url).json() == expected
    settings.USE_FACT_TEST_DETAILS = False
    assert client.get(url).json() == missing


def test_details_missing_checkout(client, settings):
    build = Builds.objects.create(id="build", origin="maestro", checkout_id="late")
    Tests.objects.create(id="test", build=build, origin="maestro")
    url = reverse("testDetails", kwargs={"test_id": "test"})
    call_command("sync_fact_builds")
    settings.USE_FACT_TEST_DETAILS = False
    expected = client.get(url).json()
    assert expected["git_commit_hash"] is None
    assert expected["compiler"] is None
    settings.USE_FACT_TEST_DETAILS = True
    assert client.get(url).json() == expected


@pytest.mark.parametrize(
    "time_field", ["current_test_start_time", "field_timestamp", None]
)
def test_status_history_without_legacy_build(client, settings, build, time_field):
    now = timezone.now()
    platform = "board" if time_field else None
    for name, status in [("c", None), ("b", "PASS"), ("a", "FAIL")]:
        Tests.objects.create(
            id=name,
            build=build,
            origin="maestro",
            path="boot",
            status=status,
            start_time=now if time_field == "current_test_start_time" else None,
            field_timestamp=now if time_field == "field_timestamp" else None,
            environment_misc={"platform": platform},
        )
    Tests.objects.create(
        id="0",
        build_id="missing",
        origin="maestro",
        path="boot",
        environment_misc={"platform": platform},
        start_time=now,
        field_timestamp=now,
    )
    call_command("sync_fact_builds")
    params = dict(
        path="boot",
        origin="kernelci",
        git_repository_url="repo",
        git_repository_branch="main",
        config_name="defconfig",
        group_size=2,
    )
    if time_field:
        params[time_field] = (now + timedelta(minutes=1)).isoformat()
        params["platform"] = platform
    url = reverse("testStatusHistory")
    settings.USE_FACT_TEST_STATUS_HISTORY = False
    expected = client.get(url, params)
    assert expected.status_code == HTTPStatus.OK
    assert [row["id"] for row in expected.json()["status_history"]] == ["a", "b"]
    assert expected.json()["regression_type"] == "regression"

    Builds.objects.filter(pk=build.pk).delete()
    settings.USE_FACT_TEST_STATUS_HISTORY = True
    assert client.get(url, params).json() == expected.json()
    params["group_size"] = 3
    assert client.get(url, params).json()["status_history"][-1]["status"] == "NULL"


def test_history_cache_does_not_mask_missing_facts(settings, build):
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "fact-test-history",
        }
    }
    Tests.objects.create(id="test", origin="maestro", build=build, path="boot")
    params = dict(
        path="boot",
        origin="kernelci",
        git_repository_url="repo",
        git_repository_branch="main",
        config_name="defconfig",
        group_size=10,
        test_start_time=None,
        field_timestamp=None,
        platform=None,
    )
    settings.USE_FACT_TEST_STATUS_HISTORY = False
    assert get_test_status_history(**params)[0]["id"] == "test"
    settings.USE_FACT_TEST_STATUS_HISTORY = True
    FactBuilds.objects.create(kci_id=build.id)
    assert get_test_status_history(**params) == []
    call_command("sync_fact_builds")
    assert get_test_status_history(**params)[0]["id"] == "test"
