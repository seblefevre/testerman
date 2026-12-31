"""Tests for direct TE process execution and scheduler concurrency."""

import asyncio
import sys

import pytest
from fastapi.testclient import TestClient

from services.job_scheduler import JobScheduler, JobStatus
from services.testerman_run_api import app


def make_te(tmp_path, name, returncode, delay=0):
    path = tmp_path / f"{name}.egg"
    path.write_text(
        "import sys, time\n"
        f"time.sleep({delay})\n"
        f"sys.exit({returncode})\n"
    )
    return str(path)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "returncode, expected_status",
    [(0, JobStatus.COMPLETED), (4, JobStatus.COMPLETED), (1, JobStatus.STOPPED), (13, JobStatus.FAILED)],
)
async def test_te_retcode_determines_job_status(tmp_path, returncode, expected_status):
    scheduler = JobScheduler(max_concurrent_jobs=1)
    te_file = make_te(tmp_path, "result", returncode)
    job = scheduler.register_job(
        "job-result", "source", te_file=te_file, enqueue=False
    )

    await scheduler._execute_job(job.job_id)

    assert job.state == expected_status
    assert job.retcode == returncode
    assert job.started_at is not None
    assert job.stopped_at is not None
    assert job.run_duration == job.stopped_at - job.started_at
    assert isinstance(job.run_duration, float)
    assert not hasattr(job, "test_cases")
    assert not hasattr(job, "verdicts")


@pytest.mark.asyncio
async def test_queued_job_has_no_te_timing_until_process_starts(tmp_path):
    scheduler = JobScheduler(max_concurrent_jobs=1)
    job = scheduler.register_job(
        "job-queued", "source", te_file=make_te(tmp_path, "queued", 0), enqueue=False
    )

    assert job.started_at is None
    assert job.stopped_at is None
    assert job.run_duration is None


@pytest.mark.asyncio
async def test_queued_jobs_run_concurrently_up_to_limit(tmp_path):
    scheduler = JobScheduler(max_concurrent_jobs=2)
    first = make_te(tmp_path, "first", 0, delay=0.2)
    second = make_te(tmp_path, "second", 0, delay=0.2)
    scheduler.register_job("first", "source", te_file=first, enqueue=False)
    scheduler.register_job("second", "source", te_file=second, enqueue=False)
    scheduler.enqueue_job("first")
    scheduler.enqueue_job("second")

    await scheduler.start_execution_loop()
    try:
        for _ in range(100):
            if all(job.state == JobStatus.COMPLETED for job in scheduler.jobs.values()):
                break
            await asyncio.sleep(0.02)
        assert all(job.state == JobStatus.COMPLETED for job in scheduler.jobs.values())
        assert all(job.retcode == 0 for job in scheduler.jobs.values())
    finally:
        await scheduler.stop_execution_loop()


def test_server_lifespan_starts_and_stops_scheduler():
    class Scheduler:
        def __init__(self):
            self.started = 0
            self.stopped = 0

        async def start_execution_loop(self):
            self.started += 1

        async def stop_execution_loop(self):
            self.stopped += 1

    class JobManager:
        def __init__(self):
            self.scheduler = Scheduler()

    manager = JobManager()
    app.state.job_manager = manager

    with TestClient(app):
        assert manager.scheduler.started == 1
        assert manager.scheduler.stopped == 0

    assert manager.scheduler.stopped == 1
