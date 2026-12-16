import pytest
from django.core.management import call_command
from django.urls import reverse

from kernelCI_app.models import Builds, Checkouts, FactBuilds, Tests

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
