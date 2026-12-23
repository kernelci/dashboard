import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from kernelCI_app import procrastinate_tasks as tasks


@pytest.mark.unit
@patch("kernelCI_app.procrastinate_tasks.call_command")
def test_delete_unused_hardware_status_runs_the_command(call_command):
    tasks.delete_unused_hardware_status(timestamp=0)
    call_command.assert_called_once_with(
        "delete_unused_hardware_status",
        "--monitoring-id=delete_unused_hardware_status",
    )


@pytest.mark.unit
def test_retry_stalled_jobs_retries_every_stalled_job():
    job = MagicMock(id=1, task_name="x")
    manager = MagicMock(
        get_stalled_jobs=AsyncMock(return_value=[job]), retry_job=AsyncMock()
    )
    with patch.object(tasks.app, "job_manager", manager, create=True):
        asyncio.run(tasks.retry_stalled_jobs(timestamp=0))
    manager.retry_job.assert_awaited_once_with(job)


@pytest.mark.unit
@patch.object(tasks.backfill_lab_daily, "defer")
@patch("kernelCI_app.procrastinate_tasks.call_command")
def test_backfill_defers_the_next_day_until_the_end(call_command, defer):
    tasks.backfill_lab_daily("2026-01-01", "2026-01-02")
    call_command.assert_called_once_with("recompute_lab_daily", "--day=2026-01-01")
    defer.assert_called_once_with(day="2026-01-02", until="2026-01-02")

    defer.reset_mock()
    tasks.backfill_lab_daily("2026-01-02", "2026-01-02")
    defer.assert_not_called()


@pytest.mark.unit
@patch.object(tasks.backfill_lab_daily, "defer")
@patch("kernelCI_app.procrastinate_tasks.ProcrastinateJob")
def test_start_backfill_refuses_a_second_start(job_model, defer):
    job_model.objects.filter.return_value.exists.return_value = True
    with pytest.raises(RuntimeError):
        tasks.start_backfill_lab_daily("2026-01-01", "2026-01-02")
    defer.assert_not_called()

    job_model.objects.filter.return_value.exists.return_value = False
    tasks.start_backfill_lab_daily("2026-01-01", "2026-01-02")
    defer.assert_called_once_with(day="2026-01-01", until="2026-01-02")
