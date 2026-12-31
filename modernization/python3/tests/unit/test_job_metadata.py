"""Tests for canonical job metadata and legacy record compatibility."""

import json
import sqlite3
from types import SimpleNamespace

from fastapi.testclient import TestClient

from core.JobMetadata import normalize_job_record
from core.JobQueueStore import JobQueueStore
from services.job_scheduler import JobInfo, JobScheduler, JobStatus
from services.testerman_run_api import app


def test_normalize_job_record_accepts_legacy_names():
    record = normalize_job_record({
        "job_id": "job-old",
        "status": "running",
        "te_file": "/jobs/job-old/te/__main__.py",
        "te_egg": "/jobs/job-old/test.egg",
        "te-command-line": "python /jobs/job-old/test.egg",
        "ats_profile": "python3",
    })

    assert record["state"] == "running"
    assert record["te_file"] == "/jobs/job-old/test.egg"
    assert record["te_command_line"] == "python /jobs/job-old/test.egg"
    assert record["te_profile"] == "python3"
    assert record["ats_profile"] == "python3"
    assert not {"status", "te_egg", "te-command-line"} & record.keys()


def test_queue_reads_legacy_sqlite_record_and_writes_canonical_metadata(tmp_path):
    database_path = tmp_path / "queue.sqlite"
    store = JobQueueStore(str(database_path))
    legacy = {
        "name": "legacy",
        "status": "queued",
        "te_file": "/jobs/job-old/te/__main__.py",
        "te_egg": "/jobs/job-old/test.egg",
        "te-command-line": "python /jobs/job-old/test.egg",
        "ats_profile": "python3",
    }
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO jobs "
            "(job_id, status, created_timestamp, updated_timestamp, metadata) "
            "VALUES (?, ?, ?, ?, ?)",
            ("job-old", "queued", 1.0, 1.0, json.dumps(legacy)),
        )

    record = store.get("job-old")
    assert record["state"] == "queued"
    assert record["te_file"] == "/jobs/job-old/test.egg"
    assert record["te_command_line"] == "python /jobs/job-old/test.egg"
    assert record["te_profile"] == "python3"
    assert not {"status", "te_egg", "te-command-line"} & record.keys()

    store.save("job-old", record, now=2.0)
    with sqlite3.connect(database_path) as connection:
        stored = json.loads(
            connection.execute(
                "SELECT metadata FROM jobs WHERE job_id = 'job-old'"
            ).fetchone()[0]
        )
    assert stored["state"] == "queued"
    assert stored["te_file"] == "/jobs/job-old/test.egg"
    assert stored["te_command_line"] == "python /jobs/job-old/test.egg"
    assert stored["te_profile"] == "python3"
    assert not {"status", "te_egg", "te-command-line"} & stored.keys()


def test_scheduler_restores_legacy_record_with_executable_te_file(tmp_path):
    store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    store.save("job-old", {
        "source": "source",
        "status": "running",
        "te_file": "/jobs/job-old/te/__main__.py",
        "te_egg": "/jobs/job-old/test.egg",
        "te-command-line": "python /jobs/job-old/test.egg",
        "ats_profile": "python3",
    })

    scheduler = JobScheduler(queue_store=store)
    job = scheduler.jobs["job-old"]

    assert job.state == JobStatus.RUNNING
    assert job.te_file == "/jobs/job-old/test.egg"
    assert job.te_command_line == "python /jobs/job-old/test.egg"
    assert job.te_profile == "python3"
    assert job.ats_profile == "python3"
    assert not hasattr(job, "status")
    assert not hasattr(job, "te_egg")


def test_job_api_uses_canonical_metadata_and_keeps_http_status(tmp_path):
    manager = SimpleNamespace(
        jobs={
            "job-1": {
                "name": "example",
                "status": "running",
                "created_timestamp": 0.0,
                "te_file": "/jobs/job-1/te/__main__.py",
                "te_egg": "/jobs/job-1/test.egg",
                "te-command-line": "python /jobs/job-1/test.egg",
                "ats_profile": "python3",
            },
        },
        resolve_job_id=lambda job_id: job_id,
    )
    app.state.job_manager = manager
    client = TestClient(app)

    response = client.get("/testerman/run/v1/jobs/job-1")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == 200
    data = payload["data"]
    assert data["state"] == "running"
    assert data["te_file"] == "/jobs/job-1/test.egg"
    assert data["te_command_line"] == "python /jobs/job-1/test.egg"
    assert data["te_profile"] == "python3"
    assert data["ats_profile"] == "python3"
    assert not {"status", "te_egg", "te-command-line"} & data.keys()

    listing = client.get("/testerman/run/v1/jobs", params={"state": "running"})
    assert listing.status_code == 200
    assert listing.json()["data"]["jobs"][0]["state"] == "running"
    assert listing.json()["data"]["jobs"][0]["te_file"] == "/jobs/job-1/test.egg"
    assert listing.json()["data"]["jobs"][0]["te_profile"] == "python3"

    legacy_filter = client.get(
        "/testerman/run/v1/jobs", params={"status": "running"}
    )
    assert legacy_filter.status_code == 200
    assert len(legacy_filter.json()["data"]["jobs"]) == 1


def test_job_info_round_trip_uses_canonical_fields():
    job = JobInfo(
        job_id="job-1",
        source="source",
        username="api",
        state=JobStatus.COMPLETED,
        te_file="/jobs/job-1/test.egg",
        te_command_line="python /jobs/job-1/test.egg",
        te_profile="python3",
        ats_profile="python3",
    )

    restored = JobInfo.from_record(job.to_record())

    assert restored.state == JobStatus.COMPLETED
    assert restored.te_file == "/jobs/job-1/test.egg"
    assert restored.te_command_line == "python /jobs/job-1/test.egg"
    assert restored.te_profile == "python3"
    assert restored.ats_profile == "python3"


def test_scheduler_sync_preserves_manager_te_metadata(tmp_path):
    store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    scheduler = JobScheduler(queue_store=store)
    job = scheduler.register_job(
        "job-1",
        "source",
        te_file="/jobs/job-1/test.egg",
        te_profile="python3",
        ats_profile="python3",
        enqueue=False,
    )

    scheduler.sync_job("job-1", {"state": "running", "te_file": None})

    assert job.te_file == "/jobs/job-1/test.egg"
    assert job.te_profile == "python3"
    assert job.ats_profile == "python3"
    assert store.get("job-1")["te_file"] == "/jobs/job-1/test.egg"
