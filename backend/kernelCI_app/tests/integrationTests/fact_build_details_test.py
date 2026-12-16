from http import HTTPStatus

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from kernelCI_app.models import BuildDetails, Builds, Checkouts, FactBuilds

pytestmark = pytest.mark.django_db


@pytest.fixture
def details(client, settings):
    # Both readers share the same URL. A cache hit would hide differences.
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}
    }

    def fetch(build_id, *, use_facts):
        settings.USE_FACT_BUILD_DETAILS = use_facts
        response = client.get(reverse("buildDetails", kwargs={"build_id": build_id}))
        assert response.status_code == HTTPStatus.OK
        return response.json()

    return fetch


def test_synced_build_matches_current_response(details, django_assert_num_queries):
    checkout = Checkouts.objects.create(
        id="checkout:1",
        origin="kernelci",
        tree_name="mainline",
        git_repository_branch="master",
        git_repository_url="https://example.org/linux",
        git_commit_hash="a" * 40,
        git_commit_name="v6.1",
        git_commit_tags=["v6.1"],
    )
    build = Builds.objects.create(
        id="maestro:full",
        origin="maestro",
        checkout=checkout,
        field_timestamp=timezone.now(),
        start_time=timezone.now(),
        duration=0,
        status="PASS",
        architecture="arm64",
        compiler="gcc",
        config_name="defconfig",
        config_url="https://example.org/config",
        command="make Image",
        comment="note",
        log_url="https://example.org/log",
        log_excerpt="excerpt",
        misc={"key": "value"},
        input_files=[{"name": "config"}],
        output_files=[{"name": "image"}],
    )
    call_command("sync_fact_checkouts")
    call_command("sync_fact_builds")
    expected = details(build.pk, use_facts=False)
    assert expected["id"] == build.pk
    with django_assert_num_queries(1) as queries:
        assert details(build.pk, use_facts=True) == expected
    assert "fact_builds" in queries[0]["sql"]
    assert "build_details" in queries[0]["sql"]

    BuildDetails.objects.filter(build__kci_id=build.pk).delete()
    assert details(build.pk, use_facts=True) == {
        **expected,
        "config_url": None,
        "log_url": None,
        "input_files": None,
        "output_files": None,
    }


def test_missing_then_late_checkout(details):
    build = Builds.objects.create(
        id="maestro:dummy_1",
        checkout_id="late",
        origin="maestro",
        field_timestamp=timezone.now(),
    )
    call_command("sync_fact_builds")
    expected = details(build.pk, use_facts=False)
    assert expected["origin"] is None
    assert details(build.pk, use_facts=True) == expected

    Checkouts.objects.create(id=build.checkout_id, origin="kernelci", tree_name="")
    updated = details(build.pk, use_facts=True)
    assert updated == details(build.pk, use_facts=False)
    assert updated["tree_name"] == ""


def test_missing_and_stub_build_do_not_fall_back(details, django_assert_num_queries):
    build = Builds.objects.create(
        id="maestro:recent", checkout_id="checkout", origin="maestro"
    )
    expected = details(build.pk, use_facts=False)
    assert expected["id"] == build.pk
    with django_assert_num_queries(1):
        assert "error" in details(build.pk, use_facts=True)
    FactBuilds.objects.create(kci_id=build.pk)
    with django_assert_num_queries(1):
        assert "error" in details(build.pk, use_facts=True)

    call_command("sync_fact_builds")
    assert details(build.pk, use_facts=True) == expected

    Builds.objects.filter(pk=build.pk).update(
        status="FAIL", field_timestamp=timezone.now()
    )
    assert details(build.pk, use_facts=True) == expected
    call_command("sync_fact_builds")
    assert details(build.pk, use_facts=True)["status"] == "FAIL"


def test_fact_build_without_source_row(details):
    build = Builds.objects.create(
        id="no-timestamp", checkout_id="late", origin="maestro"
    )
    expected = details(build.pk, use_facts=False)
    call_command("sync_fact_builds")
    Builds.objects.filter(pk=build.pk).delete()
    assert details(build.pk, use_facts=True) == expected
