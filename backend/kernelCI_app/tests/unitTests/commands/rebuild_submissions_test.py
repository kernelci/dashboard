from datetime import UTC, datetime

import pytest
from django.core.management.base import CommandError

from kernelCI_app.management.commands.rebuild_submissions import (
    _parse_bound,
    _serialize,
)
from kernelCI_app.models import Builds, Issues, Labs, Tests


def test_export_restores_nested_fields_and_preserves_false_and_zero():
    test = Tests(
        id="ci:test",
        origin="ci",
        build_id="ci:build",
        environment_compatible=["board"],
        environment_misc={"platform": "board"},
        number_value=0,
        start_time=datetime(2026, 1, 1, microsecond=123456, tzinfo=UTC),
    )
    assert _serialize(test, "test") == {
        "id": "ci:test",
        "origin": "ci",
        "build_id": "ci:build",
        "environment": {"compatible": ["board"], "misc": {"platform": "board"}},
        "number": {"value": 0},
        "start_time": "2026-01-01T00:00:00.123456+00:00",
    }
    issue = Issues(id="ci:issue", origin="ci", version=2, culprit_code=False)
    assert _serialize(issue, "issue")["culprit"] == {"code": False}


@pytest.mark.parametrize(
    ("misc", "lab_name", "expected"),
    [
        ({"lab": "ci"}, None, {}),
        (
            {"lab": "ci", "automatic_lab": "shell"},
            None,
            {"lab": "shell", "automatic_lab": "shell"},
        ),
        ({"lab": "ci"}, "ci", {"lab": "ci"}),
        ({"lab": "ci"}, "lab-other", {"lab": "lab-other"}),
        (None, "lab-other", {"lab": "lab-other"}),
        ({"lab": "lab-other"}, None, {"lab": "lab-other"}),
    ],
)
def test_export_restores_lab_input(misc, lab_name, expected):
    build = Builds(
        id="ci:build",
        origin="ci",
        checkout_id="ci:checkout",
        misc=misc,
        lab=Labs(id=123, name=lab_name) if lab_name else None,
    )
    assert _serialize(build, "build")["misc"] == expected
    assert build.misc == misc


def test_parse_bound():
    assert _parse_bound("2026-01-01") == datetime(2026, 1, 1, tzinfo=UTC)
    assert _parse_bound("2026-01-01T01:00:00+01:00") == datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(CommandError, match="Invalid date or timestamp"):
        _parse_bound("2026-02-31")
