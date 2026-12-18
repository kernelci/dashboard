import json
from datetime import UTC, datetime
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from kcidb_io.schema import V5_3

from kernelCI_app.management.commands.helpers.kcidbng_ingester import (
    MAP_TABLENAMES_TO_COUNTER,
    assign_lab_ids,
    consume_buffer,
    prepare_file_data,
)
from kernelCI_app.management.commands.helpers.process_submissions import (
    build_instances_from_submission,
)
from kernelCI_app.models import Builds, Checkouts, Incidents, Issues, Labs, Tests

TABLES = (Issues, Checkouts, Builds, Tests, Incidents)


def _ingest(path):
    data, metadata = prepare_file_data(
        {"path": str(path), "name": path.name, "size": path.stat().st_size}, {}
    )
    assert data is not None, metadata
    rows = build_instances_from_submission(data, MAP_TABLENAMES_TO_COUNTER)
    assign_lab_ids(rows["builds"], rows["tests"])
    for model in TABLES:
        table = model._meta.db_table
        consume_buffer(rows[table], table)


def _snapshot():
    return {
        model._meta.db_table: list(
            model.objects.order_by("id").values(
                *(
                    field.attname
                    for field in model._meta.concrete_fields
                    if field.name not in ("field_timestamp", "lab")
                ),
                *(("lab__name",) if model in (Builds, Tests) else ()),
            )
        )
        for model in TABLES
    }


@pytest.mark.django_db(transaction=True)
def test_rebuild_reingests_the_same_rows(tmp_path):
    sample = tmp_path / "sample.json"
    sample.write_text(
        json.dumps(
            {
                "version": {"major": 5, "minor": 3},
                "checkouts": [{"id": "ci:checkout", "origin": "ci"}],
                "builds": [
                    {
                        "id": "ci:build",
                        "origin": "ci",
                        "checkout_id": "ci:checkout",
                        "misc": {"lab": "shell"},
                        "status": "PASS",
                    }
                ],
                "tests": [
                    {
                        "id": "other:test",
                        "origin": "other",
                        "build_id": "ci:build",
                        "start_time": "2026-01-01T00:00:00.123456+00:00",
                        "environment": {
                            "compatible": ["board"],
                            "misc": {"platform": "board"},
                        },
                        "number": {"value": 0, "prefix": "metric", "unit": "s"},
                    },
                    {
                        "id": "ci:real-lab-test",
                        "origin": "ci",
                        "build_id": "ci:build",
                        "misc": {"runtime": "ci"},
                    },
                ],
                "issues": [
                    {
                        "id": "tracker:issue",
                        "origin": "tracker",
                        "version": 2,
                        "culprit": {"code": False},
                        "categories": ["build"],
                    }
                ],
                "incidents": [
                    {
                        "id": "tracker:build",
                        "origin": "tracker",
                        "issue_id": "tracker:issue",
                        "issue_version": 2,
                        "build_id": "ci:build",
                    },
                    {
                        "id": "tracker:test",
                        "origin": "tracker",
                        "issue_id": "tracker:issue",
                        "issue_version": 2,
                        "test_id": "other:test",
                        "present": False,
                    },
                ],
            }
        )
    )
    output = tmp_path / "output"

    _ingest(sample)
    before = _snapshot()
    assert [len(before[model._meta.db_table]) for model in TABLES] == [
        1,
        1,
        1,
        2,
        2,
    ]
    call_command("rebuild_submissions", "--output-dir", str(output), "--origins", "ci")
    (rebuilt,) = output.iterdir()
    V5_3.validate_exactly(json.loads(rebuilt.read_text()))
    original_bytes = rebuilt.read_bytes()
    call_command("rebuild_submissions", "--output-dir", str(output), "--origins", "ci")
    assert list(output.iterdir()) == [rebuilt]
    assert rebuilt.read_bytes() == original_bytes

    for model in (*reversed(TABLES), Labs):
        model.objects.all().delete()

    assert all(not records for records in _snapshot().values())
    _ingest(rebuilt)
    assert _snapshot() == before


@pytest.mark.django_db(transaction=True)
def test_rebuild_filters_checkouts_and_logs_tests_without_build(
    tmp_path, caplog, monkeypatch
):
    from kernelCI_app.management.commands import rebuild_submissions

    now = datetime(2026, 2, 1, tzinfo=UTC)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(rebuild_submissions.timezone, "now", lambda: now)
    Checkouts.objects.bulk_create(
        [
            Checkouts(id="ci:selected", origin="ci", field_timestamp=start),
            Checkouts(id="ci:at-end", origin="ci", field_timestamp=now),
            Checkouts(id="other:checkout", origin="other", field_timestamp=start),
            Checkouts(
                id="ci:before",
                origin="ci",
                field_timestamp=datetime(2025, 12, 31, tzinfo=UTC),
            ),
        ]
    )
    Tests.objects.create(
        id="ci:orphan", origin="ci", build_id="ci:missing", field_timestamp=start
    )
    call_command(
        "rebuild_submissions",
        "--output-dir",
        str(tmp_path),
        "--origins",
        "ci",
        "--start-interval",
        "31 days",
        "--end-interval",
        "0 hours",
    )
    files = [json.loads(path.read_text()) for path in tmp_path.iterdir()]
    assert {item["checkouts"][0]["id"] for item in files} == {
        "ci:selected",
        "ci:at-end",
    }
    assert all(item["tests"] == [] for item in files)
    assert "Skipping test ci:orphan: build ci:missing does not exist" in caplog.text


@pytest.mark.django_db(transaction=True)
def test_rebuild_does_not_write_invalid_submission(tmp_path):
    Checkouts.objects.create(id="missing-origin-prefix", origin="ci")
    with pytest.raises(
        CommandError, match="Invalid submission for missing-origin-prefix"
    ):
        call_command("rebuild_submissions", "--output-dir", str(tmp_path))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db(transaction=True)
def test_rebuild_exports_exact_checkout_id(tmp_path):
    progress = StringIO()
    selected = Checkouts.objects.create(id="ci:selected", origin="ci")
    other = Checkouts.objects.create(id="ci:selected-extra", origin="ci")
    Builds.objects.create(id="ci:included", origin="ci", checkout=selected)
    Builds.objects.create(id="ci:excluded", origin="ci", checkout=other)

    call_command(
        "rebuild_submissions",
        "--output-dir",
        str(tmp_path),
        "--checkout-id",
        selected.id,
        "--origins",
        "ci",
        stderr=progress,
    )

    assert progress.getvalue().splitlines() == [
        f"Exporting submissions to {tmp_path}...",
        "[1] Reading checkout ci:selected...",
        "[1] Validating checkout ci:selected...",
        "[1] Writing checkout ci:selected...",
        "Export complete. Wrote 1 submission file(s).",
    ]
    (rebuilt,) = tmp_path.iterdir()
    data = json.loads(rebuilt.read_text())
    assert [checkout["id"] for checkout in data["checkouts"]] == [selected.id]
    assert [build["id"] for build in data["builds"]] == ["ci:included"]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("checkout_id", "origin"), [("ci:missing", "ci"), ("ci:selected", "other")]
)
def test_rebuild_reports_checkout_id_that_does_not_match_filters(
    tmp_path, checkout_id, origin
):
    Checkouts.objects.create(id="ci:selected", origin="ci")

    with pytest.raises(
        CommandError, match=f"Checkout {checkout_id} does not match the export filters"
    ):
        call_command(
            "rebuild_submissions",
            "--output-dir",
            str(tmp_path),
            "--checkout-id",
            checkout_id,
            "--origins",
            origin,
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db(transaction=True)
def test_rebuild_uses_one_snapshot_per_checkout(tmp_path, monkeypatch):
    from kernelCI_app.management.commands import rebuild_submissions

    checkout = Checkouts.objects.create(id="ci:checkout", origin="ci")
    Builds.objects.create(id="ci:build", origin="ci", checkout=checkout)
    serialize = rebuild_submissions._serialize
    writer = connection.copy()
    inserted = False

    def serialize_during_ingestion(instance, kind):
        nonlocal inserted
        if kind == "build" and not inserted:
            with writer.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO tests (id, origin, build_id) VALUES (%s, %s, %s)",
                    ("ci:late", "ci", "ci:build"),
                )
            inserted = True
        return serialize(instance, kind)

    monkeypatch.setattr(rebuild_submissions, "_serialize", serialize_during_ingestion)
    try:
        call_command("rebuild_submissions", "--output-dir", str(tmp_path))
        (rebuilt,) = tmp_path.iterdir()
        assert inserted
        assert json.loads(rebuilt.read_text())["tests"] == []

        call_command("rebuild_submissions", "--output-dir", str(tmp_path))
        assert [test["id"] for test in json.loads(rebuilt.read_text())["tests"]] == [
            "ci:late"
        ]
    finally:
        writer.close()


@pytest.mark.django_db(transaction=True)
def test_rebuild_accepts_snapshot_filters(tmp_path, monkeypatch):
    from kernelCI_app.management.commands import rebuild_submissions

    now = datetime(2026, 1, 8, tzinfo=UTC)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(rebuild_submissions.timezone, "now", lambda: now)
    Checkouts.objects.bulk_create(
        [
            Checkouts(id="ci:selected", origin="ci", field_timestamp=start),
            Checkouts(id="other:selected", origin="other", field_timestamp=start),
            Checkouts(id="ci:end", origin="ci", field_timestamp=now),
            Checkouts(id="outside:checkout", origin="outside", field_timestamp=start),
        ]
    )
    progress = StringIO()
    call_command(
        "rebuild_submissions",
        "--output-dir",
        str(tmp_path),
        "--origins",
        "ci, other",
        "--start-interval",
        "7 days",
        "--end-interval",
        "0 hours",
        "--count-checkouts",
        stderr=progress,
    )
    assert progress.getvalue().splitlines()[0] == "Checkouts selected for export: 3"
    assert {
        json.loads(path.read_text())["checkouts"][0]["id"]
        for path in tmp_path.iterdir()
    } == {"ci:selected", "other:selected", "ci:end"}


@pytest.mark.django_db(transaction=True)
def test_rebuild_skips_validation_only_when_requested(tmp_path):
    invalid = Checkouts.objects.create(id="missing-origin-prefix", origin="ci")
    call_command(
        "rebuild_submissions", "--output-dir", str(tmp_path), "--skip-validation"
    )
    (rebuilt,) = tmp_path.iterdir()
    assert json.loads(rebuilt.read_text())["checkouts"][0]["id"] == invalid.id
