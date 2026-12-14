from datetime import timedelta
from hashlib import sha256

import pytest
from django.core.management import call_command
from django.utils import timezone

from kernelCI_app.models import (
    Builds,
    Checkouts,
    FactBuilds,
    FactCheckouts,
    Labs,
    OutputFilesLookup,
    StatusChoices,
)


@pytest.mark.django_db
def test_sync_rebuilds_build_and_fills_checkout_later():
    now = timezone.now()
    files = [{"name": "config", "url": "https://example.org/config"}]
    # A full-length, poorly compressible excerpt exceeds the btree entry limit.
    excerpt = "".join(sha256(str(i).encode()).hexdigest() for i in range(256))
    values = {
        "origin": "maestro",
        "config_name": "defconfig",
        "architecture": "arm64",
        "compiler": "gcc",
        "status": "PASS",
        "log_url": "https://example.org/" + excerpt[:8192],
        "log_excerpt": excerpt,
        "input_files": files,
        "output_files": [{"name": "image"}],
        "config_url": "https://example.org/config",
        "command": "make Image",
        "comment": "note",
        "misc": {"foo": "bar"},
    }
    build = Builds.objects.create(
        id="maestro:full",
        checkout_id="maestro:checkout",
        start_time=now,
        field_timestamp=now,
        lab=Labs.objects.create(name="test-lab"),
        duration=1.5,
        **values,
    )
    stub = FactBuilds.objects.create(kci_id=build.id)
    Builds.objects.create(
        id="maestro:dummy_1",
        checkout_id=build.checkout_id,
        origin=build.origin,
        output_files=files,
    )
    call_command("sync_fact_builds")

    fact = FactBuilds.objects.select_related("checkout", *values).get(pk=stub.id)
    assert fact.kci_id == build.id
    assert fact.start_time == build.start_time
    assert fact.field_timestamp == build.field_timestamp
    assert fact.duration == build.duration
    assert fact.lab_id == build.lab_id
    assert fact.is_dummy is False
    assert {key: getattr(fact, key).value for key in values} == values
    assert fact.checkout.kci_id == build.checkout_id
    assert fact.checkout.tree_id is None
    dummy = FactBuilds.objects.get(kci_id="maestro:dummy_1")
    assert dummy.is_dummy is True
    assert dummy.status_id is None
    assert dummy.checkout_id == fact.checkout_id
    assert dummy.output_files_id == fact.input_files_id

    Checkouts.objects.create(
        id=build.checkout_id,
        origin=build.origin,
        misc=build.misc,
        log_url=build.log_url,
        log_excerpt=excerpt,
    )
    call_command("sync_fact_checkouts")
    fact.checkout.refresh_from_db()
    assert fact.checkout.tree.origin == build.origin
    assert fact.checkout.misc_id == fact.misc_id
    assert fact.checkout.log_url_id == fact.log_url_id
    assert fact.checkout.log_excerpt_id == fact.log_excerpt_id

    later = now + timedelta(minutes=5)
    Builds.objects.filter(pk=build.id).update(
        field_timestamp=later, duration=None, status="FAIL", misc=None
    )
    Builds.objects.filter(pk=dummy.kci_id).update(duration=0, field_timestamp=later)
    call_command("sync_fact_builds", batch_size=1)
    fact.refresh_from_db()
    dummy.refresh_from_db()
    assert fact.field_timestamp == later
    assert fact.duration == build.duration
    assert fact.status.value == build.status
    assert fact.misc.value == build.misc
    assert dummy.duration == 0
    assert FactCheckouts.objects.count() == 1
    assert OutputFilesLookup.objects.count() == 2


@pytest.mark.django_db
def test_sync_filters_by_timestamp_and_pages_through_ties_and_nulls():
    now = timezone.now()
    old = now - timedelta(days=1)
    FactCheckouts.objects.create(kci_id="checkout")
    for i, status in enumerate(StatusChoices.values):
        Builds.objects.create(
            id=f"build:{i}",
            checkout_id="checkout",
            origin="maestro",
            start_time=old if i < 3 else None,
            field_timestamp=now if i else old,
            status=status,
        )
    call_command("sync_fact_builds", since="2 hours", batch_size=1)
    assert FactBuilds.objects.count() == len(StatusChoices.values) - 1
    assert not FactBuilds.objects.filter(kci_id="build:0").exists()
    call_command("sync_fact_builds", since=old.isoformat(), batch_size=2)
    assert dict(FactBuilds.objects.values_list("kci_id", "status__value")) == {
        f"build:{i}": status for i, status in enumerate(StatusChoices.values)
    }
