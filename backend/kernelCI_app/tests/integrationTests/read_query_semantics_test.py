"""The rewritten joins return the same rows as the statements they replaced."""

from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from kernelCI_app.management.commands.sync_fact_checkouts import seed_fact_checkouts
from kernelCI_app.models import Builds, Checkouts, Incidents, Issues
from kernelCI_app.models import Tests as Results
from kernelCI_app.queries.hardware import get_hardware_details_summary
from kernelCI_app.queries.tree import incident_lookup_join

pytestmark = pytest.mark.django_db


def test_incident_lookup_matches_the_or_join():
    now = timezone.now()
    checkout = Checkouts(id="checkout", origin="maestro", field_timestamp=now)
    build = Builds.objects.create(id="build", origin="maestro", checkout=checkout)
    other = Builds.objects.create(id="other", origin="maestro", checkout=checkout)
    bare = Builds.objects.create(id="bare", origin="maestro", checkout=checkout)
    test = Results.objects.create(id="test", origin="maestro", build=build)
    issue = Issues.objects.create(id="issue", version=1, origin="maestro")

    def incident(incident_id, **links):
        Incidents.objects.create(
            id=incident_id,
            origin="maestro",
            issue=issue,
            issue_version=1,
            **links,
        )

    incident("test-only", test=test)
    incident("build-only", build=build)
    incident("both", build=build, test=test)
    incident("both-other-build", build=other, test=test)
    incident("bare-build", build=bare)

    ids = [build.id, other.id, bare.id]
    lateral = incident_lookup_join(test_id="t.id", build_id="b.id", alias="ic")
    new_sql = f"""
        SELECT b.id, t.id, ic.id
        FROM builds b
        LEFT JOIN tests t ON t.build_id = b.id
        {lateral}
        WHERE b.id = ANY(%s)
        ORDER BY 1, 2 NULLS FIRST, 3 NULLS FIRST
    """
    old_sql = """
        SELECT b.id, t.id, ic.id
        FROM builds b
        LEFT JOIN tests t ON t.build_id = b.id
        LEFT JOIN incidents ic ON t.id = ic.test_id OR b.id = ic.build_id
        WHERE b.id = ANY(%s)
        ORDER BY 1, 2 NULLS FIRST, 3 NULLS FIRST
    """
    with connection.cursor() as cursor:
        cursor.execute(new_sql, [ids])
        got = cursor.fetchall()
        cursor.execute(old_sql, [ids])
        expected = cursor.fetchall()

    assert got == expected
    assert got.count(("build", "test", "both")) == 1
    assert ("bare", None, "bare-build") in got
    assert ("build", "test", "test-only") in got
    assert ("build", "test", "build-only") in got
    assert ("other", None, "both-other-build") in got
    assert ("build", "test", "both-other-build") in got


def test_platform_match_is_counted_once():
    now = timezone.now()
    url = "https://example.invalid/linux.git"
    seed_fact_checkouts(
        [
            Checkouts(
                id="checkout",
                origin="maestro",
                tree_name="mainline",
                git_repository_url=url,
                git_repository_branch="master",
                git_commit_hash="abc",
                start_time=now,
                field_timestamp=now,
            )
        ]
    )
    build = Builds.objects.create(
        id="build",
        origin="maestro",
        checkout_id="checkout",
        status="PASS",
        config_name="defconfig",
        start_time=now,
    )
    for test_id, platform, compatible in (
        ("name-only", "board", ["other"]),
        ("compat-only", "not-board", ["board"]),
        ("both", "board", ["board"]),
    ):
        Results.objects.create(
            id=test_id,
            origin="maestro",
            build=build,
            status="PASS",
            path="suite",
            start_time=now,
            environment_misc={"platform": platform},
            environment_compatible=compatible,
        )

    rows = get_hardware_details_summary(
        hardware_id="board",
        checkouts=[("mainline", url, "master", "abc", "maestro")],
        start_datetime=now - timedelta(hours=1),
        end_datetime=now + timedelta(hours=1),
    )

    assert sum(row["count"] for row in rows if row["is_test"]) == 3
