"""The copy rebuilds a checkout, fills a stub, and does not wipe first values."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import connection, transaction
from django.utils import timezone

from kernelCI_app.management.commands.sync_fact_checkouts import (
    write_checkout_dimensions,
    write_ingested_checkouts,
)
from kernelCI_app.models import (
    Checkouts,
    CheckoutTree,
    CommitMessage,
    Commits,
    FactCheckouts,
)


def _checkout(checkout_id, **fields):
    now = timezone.now()
    defaults = {
        "origin": "maestro",
        "start_time": now,
        "field_timestamp": now,
    }
    defaults.update(fields)
    return Checkouts.objects.create(id=checkout_id, **defaults)


def _fact(kci_id):
    return FactCheckouts.objects.select_related(
        "commit",
        "tree",
        "log_url",
        "log_excerpt",
        "patchset_files",
        "misc",
    ).get(kci_id=kci_id)


@pytest.mark.django_db
def test_sync_rebuilds_checkout_and_keeps_first_values():
    now = timezone.now()
    message = "subject line\nbody line"
    full = _checkout(
        "maestro:full",
        tree_name="mainline",
        git_repository_url="https://git.kernel.org/torvalds/linux.git",
        git_commit_hash="abc123",
        git_commit_name="v6.1",
        git_repository_branch="master",
        patchset_files=[{"name": "a.patch"}],
        patchset_hash="deadbeef",
        message_id="<a@b>",
        comment="note",
        log_url="https://logs.example/a",
        log_excerpt="excerpt",
        valid=True,
        misc={"k": "v"},
        git_commit_message=message,
        git_repository_branch_tip=True,
        git_commit_tags=["v6.1"],
        origin_builds_finish_time=now,
        origin_tests_finish_time=now,
        start_time=now,
        field_timestamp=now,
    )
    older = _checkout(
        "maestro:older",
        git_commit_hash="abc123",
        git_commit_message=message,
        start_time=now - timedelta(days=1),
        field_timestamp=now - timedelta(days=1),
    )
    null_time = _checkout(
        "maestro:null-time",
        origin="redhat",
        tree_name="rhel",
        start_time=None,
        field_timestamp=now - timedelta(days=2),
    )
    sparse = _checkout(
        "maestro:sparse",
        start_time=now - timedelta(hours=1),
        field_timestamp=now - timedelta(hours=1),
    )
    stub = FactCheckouts.objects.create(kci_id=full.id)

    call_command("sync_fact_checkouts", batch_size=1)

    fact = _fact(full.id)
    assert fact.id == stub.id
    assert fact.start_time == full.start_time
    assert fact.field_timestamp == full.field_timestamp
    assert fact.origin_builds_finish_time == full.origin_builds_finish_time
    assert fact.origin_tests_finish_time == full.origin_tests_finish_time
    assert fact.tree.origin == "maestro"
    assert fact.tree.tree_name == "mainline"
    assert fact.tree.git_repository_url == full.git_repository_url
    assert fact.tree.git_repository_branch == "master"
    assert fact.log_url.value == full.log_url
    assert fact.log_excerpt.value == "excerpt"
    assert fact.patchset_files.value == [{"name": "a.patch"}]
    assert fact.misc.value == {"k": "v"}
    assert fact.commit.git_commit_hash == "abc123"
    assert fact.commit.author_identity_id is None
    assert fact.valid is True
    assert fact.git_repository_branch_tip is True
    assert fact.git_commit_name == "v6.1"
    assert fact.patchset_hash == "deadbeef"
    assert fact.message_id == "<a@b>"
    assert fact.comment == "note"
    assert fact.git_commit_tags == ["v6.1"]

    stored = CommitMessage.objects.get(commit_id=fact.commit_id)
    assert stored.subject == "subject line"
    assert bytes(stored.message) == message.encode()
    assert Commits.objects.filter(git_commit_hash="abc123").count() == 1
    assert _fact(older.id).commit_id == fact.commit_id
    assert _fact(null_time.id).tree.tree_name == "rhel"
    assert _fact(null_time.id).start_time is None
    sparse_fact = _fact(sparse.id)
    assert sparse_fact.tree.tree_name is None
    assert sparse_fact.tree.origin == "maestro"
    assert sparse_fact.tree_id == _fact(older.id).tree_id

    blank = _checkout(
        "maestro:blank-tree",
        tree_name="",
        git_repository_url="",
        git_repository_branch="",
        start_time=now - timedelta(hours=2),
        field_timestamp=now - timedelta(hours=2),
    )
    call_command("sync_fact_checkouts", batch_size=1)
    assert _fact(blank.id).tree_id == sparse_fact.tree_id
    assert _fact(blank.id).tree.tree_name is None

    sparse.tree_name = "filled"
    sparse.save(update_fields=["tree_name"])
    call_command("sync_fact_checkouts", batch_size=1)
    filled = _fact(sparse.id)
    assert filled.tree.tree_name == "filled"
    assert filled.tree.origin == "maestro"
    assert filled.tree_id != sparse_fact.tree_id
    assert _fact(older.id).tree.tree_name is None

    later = now + timedelta(minutes=5)
    Checkouts.objects.filter(id=full.id).update(
        tree_name=None,
        git_commit_hash=None,
        git_commit_message=None,
        git_commit_tags=None,
        misc=None,
        origin="rewritten",
        field_timestamp=later,
    )
    call_command("sync_fact_checkouts", batch_size=1)
    kept = _fact(full.id)
    assert kept.id == stub.id
    assert kept.tree.tree_name == "mainline"
    assert kept.commit.git_commit_hash == "abc123"
    assert kept.tree.origin == "maestro"
    assert kept.misc.value == {"k": "v"}
    assert kept.git_commit_tags == ["v6.1"]
    assert kept.field_timestamp == later
    assert CommitMessage.objects.filter(commit_id=fact.commit_id).count() == 1

    ids = list(FactCheckouts.objects.order_by("id").values_list("id", "kci_id"))
    call_command("sync_fact_checkouts", batch_size=1)
    assert list(FactCheckouts.objects.order_by("id").values_list("id", "kci_id")) == ids

    _checkout(
        "maestro:ancient",
        field_timestamp=now - timedelta(days=30),
        start_time=now - timedelta(days=30),
    )
    call_command(
        "sync_fact_checkouts",
        since=(now + timedelta(days=1)).isoformat(),
        batch_size=1,
    )
    assert not FactCheckouts.objects.filter(kci_id="maestro:ancient").exists()
    call_command("sync_fact_checkouts", batch_size=1)
    assert FactCheckouts.objects.filter(kci_id="maestro:ancient").exists()

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT indexname FROM pg_indexes
            WHERE tablename = 'fact_checkouts' AND indexname LIKE %s
            """,
            ["%like%"],
        )
        assert cursor.fetchall() == []
        cursor.execute(
            """
            SELECT attname FROM pg_attribute
            WHERE attrelid = 'fact_checkouts'::regclass
              AND attnum > 0
              AND NOT attisdropped
            ORDER BY attnum
            """
        )
        assert [row[0] for row in cursor.fetchall()] == [
            "start_time",
            "_timestamp",
            "origin_builds_finish_time",
            "origin_tests_finish_time",
            "misc_id",
            "id",
            "commit_id",
            "tree_id",
            "log_url_id",
            "log_excerpt_id",
            "patchset_files_id",
            "valid",
            "git_repository_branch_tip",
            "kci_id",
            "git_commit_name",
            "patchset_hash",
            "message_id",
            "comment",
            "git_commit_tags",
        ]


@pytest.mark.django_db
def test_ingester_writes_fact_rows_without_checkouts():
    now = timezone.now()
    checkout = Checkouts(
        id="maestro:ingested",
        origin="maestro",
        tree_name="mainline",
        git_repository_url="https://example.invalid/linux.git",
        git_repository_branch="master",
        git_commit_hash="ingest123",
        git_commit_message="subject\nbody",
        git_commit_tags=["v6.1"],
        misc={"k": "v"},
        start_time=now,
        field_timestamp=now,
    )
    write_checkout_dimensions([checkout])
    write_ingested_checkouts([checkout])

    assert not Checkouts.objects.filter(id=checkout.id).exists()
    fact = _fact(checkout.id)
    assert fact.tree.tree_name == "mainline"
    assert fact.commit.git_commit_hash == "ingest123"
    assert fact.git_commit_tags == ["v6.1"]
    assert fact.misc.value == {"k": "v"}
    assert CommitMessage.objects.get(commit_id=fact.commit_id).subject == "subject"

    checkout.comment = "kept"
    checkout.git_commit_hash = None
    write_checkout_dimensions([checkout])
    write_ingested_checkouts([checkout])
    fact = _fact(checkout.id)
    assert fact.comment == "kept"
    assert fact.commit.git_commit_hash == "ingest123"


@pytest.mark.django_db(transaction=True)
def test_failed_fact_write_keeps_dimensions(monkeypatch):
    now = timezone.now()
    checkout = Checkouts(
        id="maestro:rolled-back",
        origin="maestro",
        tree_name="mainline",
        git_repository_url="https://example.invalid/linux.git",
        git_repository_branch="master",
        git_commit_hash="rollback123",
        git_commit_message="subject\nbody",
        start_time=now,
        field_timestamp=now,
    )
    write_checkout_dimensions([checkout])

    def fail(cursor):
        raise RuntimeError("fact failed")

    monkeypatch.setattr(
        "kernelCI_app.management.commands.sync_fact_checkouts.apply_fact_rows",
        fail,
    )
    with pytest.raises(RuntimeError, match="fact failed"):
        with transaction.atomic():
            write_ingested_checkouts([checkout])

    assert not Checkouts.objects.filter(id=checkout.id).exists()
    assert not FactCheckouts.objects.filter(kci_id=checkout.id).exists()
    assert Commits.objects.filter(git_commit_hash="rollback123").exists()
    assert CheckoutTree.objects.filter(
        origin="maestro",
        tree_name="mainline",
        git_repository_url="https://example.invalid/linux.git",
        git_repository_branch="master",
    ).exists()


@pytest.mark.django_db
def test_duplicate_checkout_in_one_batch_keeps_first_values():
    now = timezone.now()
    first = Checkouts(
        id="maestro:dup",
        origin="maestro",
        tree_name="mainline",
        comment="kept",
        start_time=now,
        field_timestamp=now,
    )
    later = Checkouts(
        id="maestro:dup",
        origin="maestro",
        tree_name="other",
        git_repository_url="https://example.invalid/linux.git",
        git_repository_branch="master",
        git_commit_hash="dup123",
        comment="ignored",
        start_time=now,
        field_timestamp=now + timedelta(seconds=5),
    )
    write_checkout_dimensions([first, later])
    write_ingested_checkouts([first, later])

    assert FactCheckouts.objects.filter(kci_id="maestro:dup").count() == 1
    fact = _fact("maestro:dup")
    assert fact.comment == "kept"
    assert fact.tree.tree_name == "mainline"
    assert fact.tree.git_repository_url == later.git_repository_url
    assert fact.commit.git_commit_hash == "dup123"
    assert fact.field_timestamp == later.field_timestamp
    assert CheckoutTree.objects.filter(
        origin="maestro",
        tree_name="mainline",
        git_repository_url="https://example.invalid/linux.git",
        git_repository_branch="master",
    ).exists()
