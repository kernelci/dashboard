from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from kernelCI_app.models import Builds, Checkouts, FactBuilds, Incidents, Issues, Tests
from kernelCI_app.queries.issues import (
    get_issue_next_checkout_data,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(params=["build", "test"])
def incident(request):
    checkout = Checkouts.objects.create(
        id="base", origin="kernelci", tree_name="mainline", start_time=timezone.now()
    )
    build = Builds.objects.create(id="build", origin="maestro", checkout=checkout)
    issue = Issues.objects.create(id="issue", origin="maestro", version=2)
    target = {"build": build}
    if request.param == "test":
        target = {
            "test": Tests.objects.create(id="test", origin="maestro", build=build)
        }
    return Incidents.objects.create(
        id="incident", origin="maestro", issue=issue, issue_version=2, **target
    )


def test_next_checkout_cache_and_missing_build(
    settings, incident, django_assert_num_queries, issue_query_cache
):
    start = Checkouts.objects.get(pk="base").start_time
    for name, tree, days in [
        ("wrong-tree", "stable", 1),
        ("next-b", "mainline", 2),
        ("next-a", "mainline", 2),
    ]:
        Checkouts.objects.create(
            id=name,
            origin="kernelci",
            tree_name=tree,
            start_time=start + timedelta(days=days),
        )

    settings.USE_FACT_ISSUE_NEXT_CHECKOUT = False
    expected = get_issue_next_checkout_data(issue_id_list=["issue"])
    assert [row["checkout_id"] for row in expected] == ["next-a"]

    settings.USE_FACT_ISSUE_NEXT_CHECKOUT = True
    FactBuilds.objects.create(kci_id="build")
    with django_assert_num_queries(1):
        assert get_issue_next_checkout_data(issue_id_list=["issue"]) == []

    call_command("sync_fact_builds")
    Builds.objects.filter(pk="build").delete()
    ids = ["issue", "missing"]
    with django_assert_num_queries(1):
        assert get_issue_next_checkout_data(issue_id_list=ids) == expected
    with django_assert_num_queries(0):
        assert get_issue_next_checkout_data(issue_id_list=ids) == expected
