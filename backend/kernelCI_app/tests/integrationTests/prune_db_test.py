"""Integration tests for the prune_db management command."""

from contextlib import closing
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError, connection, transaction
from django.utils import timezone

from kernelCI_app.management.commands.sync_fact_checkouts import seed_fact_checkouts
from kernelCI_app.models import (
    Builds,
    Checkouts,
    HardwareDailyBuilds,
    HardwareDailyTests,
    Tests,
)
from kernelCI_app.tests.factories import (
    BuildFactory,
    CheckoutFactory,
    IncidentFactory,
    TestFactory,
)


def _days_ago(days: int):
    return timezone.now() - timezone.timedelta(days=days)


def _prune(**kwargs) -> str:
    out = StringIO()
    err = StringIO()
    call_command("prune_db", older_than="10 days", stdout=out, stderr=err, **kwargs)
    return out.getvalue() + err.getvalue()


@pytest.mark.django_db
def test_old_checkout_cascades():
    """An old checkout drags its builds and tests even when they are newer."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(1))
    test = TestFactory(build=build, field_timestamp=_days_ago(1))

    _prune(yes=True)

    assert not Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=build.id).exists()
    assert not Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_hardware_daily_pruned_by_checkout_day():
    """The aggregate is pruned on its own checkout_day even when the raw checkout
    survives: retention follows the summary's date grain, not the surviving facts."""
    checkout_time = _days_ago(30)
    checkout = CheckoutFactory(start_time=checkout_time, field_timestamp=_days_ago(1))
    build = BuildFactory(checkout=checkout, status="PASS", field_timestamp=_days_ago(1))
    TestFactory(
        build=build,
        environment_misc={"platform": "pA"},
        path="boot",
        status="PASS",
        field_timestamp=_days_ago(1),
    )
    seed_fact_checkouts([checkout])
    call_command("recompute_hardware_daily", day=checkout_time.date())

    assert HardwareDailyBuilds.objects.filter(checkout_id=checkout.id).exists()
    assert HardwareDailyTests.objects.filter(checkout_id=checkout.id).exists()

    _prune(yes=True)

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert not HardwareDailyBuilds.objects.filter(checkout_id=checkout.id).exists()
    assert not HardwareDailyTests.objects.filter(checkout_id=checkout.id).exists()


@pytest.mark.django_db
def test_tables_target_only_hardware_daily():
    """--tables can prune an aggregate on its own, leaving raw and the other grain."""
    checkout_time = _days_ago(30)
    checkout = CheckoutFactory(start_time=checkout_time, field_timestamp=_days_ago(30))
    build = BuildFactory(
        checkout=checkout, status="PASS", field_timestamp=_days_ago(30)
    )
    test = TestFactory(
        build=build,
        environment_misc={"platform": "pA"},
        path="boot",
        status="PASS",
        field_timestamp=_days_ago(30),
    )
    seed_fact_checkouts([checkout])
    call_command("recompute_hardware_daily", day=checkout_time.date())

    _prune(yes=True, tables=["hardware_daily_builds"])

    assert not HardwareDailyBuilds.objects.filter(checkout_id=checkout.id).exists()
    assert HardwareDailyTests.objects.filter(checkout_id=checkout.id).exists()
    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=build.id).exists()
    assert Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_old_build_cascades():
    """An old build drags its newer tests; its recent checkout survives."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(1))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    test = TestFactory(build=build, field_timestamp=_days_ago(1))

    _prune(yes=True)

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=build.id).exists()
    assert not Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_remove_old_only():
    """Recent rows survive; an old test is removed while its recent build/checkout stay."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(1))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(1))
    recent_test = TestFactory(build=build, field_timestamp=_days_ago(1))
    old_test = TestFactory(build=build, field_timestamp=_days_ago(30))

    _prune(yes=True)

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=build.id).exists()
    assert Tests.objects.filter(id=recent_test.id).exists()
    assert not Tests.objects.filter(id=old_test.id).exists()


@pytest.mark.django_db(transaction=True)
def test_dry_run_no_deletion():
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    test = TestFactory(build=build, field_timestamp=_days_ago(30))

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        output = _prune(dry_run=True)

    assert "DRY RUN" in output
    for label in ("checkouts", "builds", "tests", "total"):
        assert label in output
    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=build.id).exists()
    assert Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_origins_limit_age_prune():
    """--origins limits age-based pruning; rows from other origins are kept."""
    kept_checkout = CheckoutFactory(field_timestamp=_days_ago(30), origin="keep-me")
    kept_build = BuildFactory(
        checkout=kept_checkout, field_timestamp=_days_ago(30), origin="keep-me"
    )
    pruned_checkout = CheckoutFactory(field_timestamp=_days_ago(30), origin="prune-me")
    pruned_build = BuildFactory(
        checkout=pruned_checkout, field_timestamp=_days_ago(30), origin="prune-me"
    )

    _prune(yes=True, origins=["prune-me"])

    assert Checkouts.objects.filter(id=kept_checkout.id).exists()
    assert Builds.objects.filter(id=kept_build.id).exists()
    assert not Checkouts.objects.filter(id=pruned_checkout.id).exists()
    assert not Builds.objects.filter(id=pruned_build.id).exists()


@pytest.mark.django_db
def test_origins_limit_hardware_daily_prune():
    """--origins limits hardware daily pruning by checkout_origin."""
    checkout_time = _days_ago(30)

    kept_checkout = CheckoutFactory(
        start_time=checkout_time,
        field_timestamp=_days_ago(1),
        origin="keep-me",
    )
    kept_build = BuildFactory(
        checkout=kept_checkout, status="PASS", field_timestamp=_days_ago(1)
    )
    TestFactory(
        build=kept_build,
        environment_misc={"platform": "pA"},
        path="boot",
        status="PASS",
        field_timestamp=_days_ago(1),
    )

    pruned_checkout = CheckoutFactory(
        start_time=checkout_time,
        field_timestamp=_days_ago(1),
        origin="prune-me",
    )
    pruned_build = BuildFactory(
        checkout=pruned_checkout, status="PASS", field_timestamp=_days_ago(1)
    )
    TestFactory(
        build=pruned_build,
        environment_misc={"platform": "pB"},
        path="boot",
        status="PASS",
        field_timestamp=_days_ago(1),
    )
    seed_fact_checkouts([kept_checkout, pruned_checkout])
    call_command("recompute_hardware_daily", day=checkout_time.date())

    _prune(yes=True, origins=["prune-me"])

    assert HardwareDailyBuilds.objects.filter(checkout_id=kept_checkout.id).exists()
    assert HardwareDailyTests.objects.filter(checkout_id=kept_checkout.id).exists()
    assert not HardwareDailyBuilds.objects.filter(
        checkout_id=pruned_checkout.id
    ).exists()
    assert not HardwareDailyTests.objects.filter(
        checkout_id=pruned_checkout.id
    ).exists()


@pytest.mark.django_db
def test_origins_cascade_ignores_child_origin():
    """Children of a pruned parent are removed even when their origin differs."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30), origin="parent-origin")
    build = BuildFactory(
        checkout=checkout,
        field_timestamp=_days_ago(1),
        origin="child-origin",
    )
    test = TestFactory(
        build=build,
        field_timestamp=_days_ago(1),
        origin="child-origin",
    )

    _prune(yes=True, origins=["parent-origin"])

    assert not Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=build.id).exists()
    assert not Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_tables_tests_only():
    """--tables tests deletes only old tests; parents and a recent test under an old
    build/checkout are kept because those parents are not being pruned."""
    checkout_time = _days_ago(30)
    checkout = CheckoutFactory(start_time=checkout_time, field_timestamp=_days_ago(30))
    build = BuildFactory(
        checkout=checkout, status="PASS", field_timestamp=_days_ago(30)
    )
    old_test = TestFactory(
        build=build,
        environment_misc={"platform": "pA"},
        path="boot",
        status="PASS",
        field_timestamp=_days_ago(30),
    )
    recent_test = TestFactory(build=build, field_timestamp=_days_ago(1))
    seed_fact_checkouts([checkout])
    call_command("recompute_hardware_daily", day=checkout_time.date())

    _prune(yes=True, tables=["tests"])

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=build.id).exists()
    assert not Tests.objects.filter(id=old_test.id).exists()
    assert Tests.objects.filter(id=recent_test.id).exists()
    assert HardwareDailyBuilds.objects.filter(checkout_id=checkout.id).exists()
    assert HardwareDailyTests.objects.filter(checkout_id=checkout.id).exists()


@pytest.mark.django_db
def test_tables_builds_only():
    """--tables builds deletes only old builds; a recent build survives, the checkout is
    untouched, and an unlisted child test is left in place (orphaned)."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    old_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    orphaned_test = TestFactory(build=old_build, field_timestamp=_days_ago(30))
    recent_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(1))

    _prune(yes=True, tables=["builds"])

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=old_build.id).exists()
    assert Builds.objects.filter(id=recent_build.id).exists()
    assert Tests.objects.filter(id=orphaned_test.id).exists()


@pytest.mark.django_db
def test_tables_builds_tests_cascade_within_selection():
    """With builds and tests selected, an old build still drags its recent tests, but
    an old checkout does not drag its recent builds (checkouts not selected)."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    old_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    old_build_recent_test = TestFactory(build=old_build, field_timestamp=_days_ago(1))
    recent_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(1))
    recent_build_recent_test = TestFactory(
        build=recent_build, field_timestamp=_days_ago(1)
    )

    _prune(yes=True, tables=["builds", "tests"])

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=old_build.id).exists()
    assert not Tests.objects.filter(id=old_build_recent_test.id).exists()
    assert Builds.objects.filter(id=recent_build.id).exists()
    assert Tests.objects.filter(id=recent_build_recent_test.id).exists()


@pytest.mark.django_db
def test_invalid_table():
    with pytest.raises(CommandError, match="Unknown table"):
        _prune(yes=True, tables=["incidents"])


@pytest.mark.django_db
def test_incident_linked_rows_kept_by_default():
    """Builds and tests with incidents are kept unless --skip-issue-protection is set."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    kept_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    kept_test = TestFactory(build=kept_build, field_timestamp=_days_ago(30))
    IncidentFactory(build=kept_build, test=kept_test)

    pruned_build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    pruned_test = TestFactory(build=pruned_build, field_timestamp=_days_ago(30))

    _prune(yes=True)

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=kept_build.id).exists()
    assert Tests.objects.filter(id=kept_test.id).exists()
    assert not Builds.objects.filter(id=pruned_build.id).exists()
    assert not Tests.objects.filter(id=pruned_test.id).exists()


@pytest.mark.django_db
def test_incident_on_test_protects_parent_build():
    """A test tied to an incident keeps its parent build to avoid orphaning it."""
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    test = TestFactory(build=build, field_timestamp=_days_ago(30))
    IncidentFactory(build=None, test=test)

    _prune(yes=True)

    assert Checkouts.objects.filter(id=checkout.id).exists()
    assert Builds.objects.filter(id=build.id).exists()
    assert Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db
def test_skip_issue_protection_deletes_linked_rows():
    checkout = CheckoutFactory(field_timestamp=_days_ago(30))
    build = BuildFactory(checkout=checkout, field_timestamp=_days_ago(30))
    test = TestFactory(build=build, field_timestamp=_days_ago(30))
    IncidentFactory(build=build, test=test)

    _prune(yes=True, skip_issue_protection=True)

    assert not Checkouts.objects.filter(id=checkout.id).exists()
    assert not Builds.objects.filter(id=build.id).exists()
    assert not Tests.objects.filter(id=test.id).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_delete_does_not_end_prune():
    build = BuildFactory()
    TestFactory.create_batch(3, build=build, field_timestamp=_days_ago(30))
    removed = []

    # Another session deletes the entire first batch after candidate selection.
    def delete_first_batch(execute, sql, params, many, context):
        if not removed and sql.startswith('DELETE FROM "tests"'):
            with closing(connection.copy()) as other, other.cursor() as cursor:
                cursor.execute(sql, params)
                removed.append(cursor.rowcount)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(delete_first_batch):
        output = _prune(tables=["tests"], batch_size=1, yes=True)

    assert removed == [1]
    assert "Successfully pruned 2 rows" in output
    assert not Tests.objects.filter(build=build).exists()


@pytest.mark.django_db(transaction=True)
def test_locked_batch_aborts_and_can_be_retried():
    test = TestFactory(field_timestamp=_days_ago(30))

    with closing(connection.copy()) as locker:
        locker.set_autocommit(False)
        with locker.cursor() as cursor:
            # Release the test lock even if the command regresses to an unlimited wait.
            cursor.execute("SET LOCAL idle_in_transaction_session_timeout = '10s'")
            cursor.execute("SELECT id FROM tests WHERE id = %s FOR UPDATE", [test.id])

        with connection.cursor() as cursor:
            cursor.execute("SHOW lock_timeout")
            previous_timeout = cursor.fetchone()[0]
            with pytest.raises(OperationalError) as error:
                _prune(tables=["tests"], yes=True)
            assert error.value.__cause__.sqlstate == "55P03"
            cursor.execute("SHOW lock_timeout")
            assert cursor.fetchone()[0] == previous_timeout

    assert Tests.objects.filter(id=test.id).exists()
    _prune(tables=["tests"], yes=True)
    assert not Tests.objects.filter(id=test.id).exists()
