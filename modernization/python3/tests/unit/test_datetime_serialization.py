"""Tests for the API datetime and numeric timestamp conventions."""

import json
import sqlite3
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from core import Tools
from core.JobQueueStore import JobQueueStore
from services.log_streamer import LogEntry, LogLevel
from services.rest_api import app, create_response
from services.websocket_events import Event, EventType


def test_iso_datetime_formatting_uses_utc_and_z():
    assert Tools.formatIsoDatetime(0) == "1970-01-01T00:00:00Z"
    assert Tools.formatIsoDatetime(123.45) == "1970-01-01T00:02:03.450000Z"
    assert Tools.formatIsoDatetime(
        datetime(2023, 1, 1, tzinfo=timezone.utc)
    ) == "2023-01-01T00:00:00Z"
    assert Tools.formatIsoDatetime("2023-01-01T02:00:00+02:00") == (
        "2023-01-01T00:00:00Z"
    )
    assert Tools.formatIsoDatetime(None) is None


def test_parse_iso_datetime_returns_numeric_timestamp():
    assert Tools.parseIsoDatetime("1970-01-01T00:02:03.450000Z") == 123.45
    assert Tools.parseIsoDatetime(123.45) == 123.45


def test_rest_at_fields_are_iso_and_timestamp_fields_stay_numeric():
    response = create_response(
        status=200,
        data={
            "created_at": 0,
            "updated_at": "1970-01-01T00:02:03.450000Z",
            "timestamp": 123.45,
            "created_timestamp": 123.45,
            "created": True,
            "nested": [{"completed_at": 0}],
        },
    )

    assert response.data == {
        "created_at": "1970-01-01T00:00:00Z",
        "updated_at": "1970-01-01T00:02:03.450000Z",
        "timestamp": 123.45,
        "created_timestamp": 123.45,
        "created": True,
        "nested": [{"completed_at": "1970-01-01T00:00:00Z"}],
    }


def test_job_api_returns_created_at_as_iso_datetime(tmp_path):
    from core.TestermanServer import TestermanJobManager
    from services.job_scheduler import JobScheduler
    import threading

    manager = object.__new__(TestermanJobManager)
    manager.lock = threading.RLock()
    manager.queue_store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    manager.jobs = {
        "job-1": {
            "name": "job",
            "status": "queued",
            "created_timestamp": 0.0,
        }
    }
    manager.scheduler = JobScheduler(queue_store=manager.queue_store)
    app.state.job_manager = manager

    response = TestClient(app).get("/api/v1/jobs/job-1")

    assert response.status_code == 200
    assert response.json()["data"]["created_at"] == "1970-01-01T00:00:00Z"


def test_status_timestamp_remains_numeric():
    response = TestClient(app).get("/api/v1/status")

    assert response.status_code == 200
    assert isinstance(response.json()["data"]["timestamp"], float)


def test_file_info_uses_at_fields_and_upload_created_stays_boolean():
    client = TestClient(app)

    info = client.get("/api/v1/files/info", params={"path": "/test.ats"})
    upload = client.post(
        "/api/v1/files/content",
        params={"path": "/test.ats", "content": "content"},
    )

    assert info.status_code == 200
    assert info.json()["data"]["created_at"].endswith("Z")
    assert info.json()["data"]["modified_at"].endswith("Z")
    assert upload.status_code == 200
    assert upload.json()["status"] == 201
    assert upload.json()["data"]["created"] is True


def test_reschedule_accepts_iso_datetime_and_returns_iso_datetime():
    response = TestClient(app).post(
        "/api/v1/jobs/1/reschedule",
        params={"start_at": "1970-01-01T00:02:03.450000Z"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["new_start_at"] == (
        "1970-01-01T00:02:03.450000Z"
    )


def test_websocket_and_log_timestamps_remain_numeric():
    event = Event(type=EventType.JOB_QUEUED, timestamp=123.45)
    log = LogEntry(
        job_id="job-1",
        timestamp=123.45,
        level=LogLevel.INFO,
        message="message",
    )

    assert event.to_dict()["timestamp"] == 123.45
    assert json.loads(event.to_json())["timestamp"] == 123.45
    assert log.to_dict()["timestamp"] == 123.45


def test_queue_uses_numeric_created_and_updated_timestamp_columns(tmp_path):
    database_path = tmp_path / "queue.sqlite"
    store = JobQueueStore(str(database_path))

    store.save("job-1", {"status": "queued"}, now=123.45)
    record = store.get("job-1")

    assert record["created_timestamp"] == 123.45
    assert record["updated_timestamp"] == 123.45
    assert "created_at" not in record
    assert "updated_at" not in record

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(jobs)")
        }
    assert "created_timestamp" in columns
    assert "updated_timestamp" in columns
    assert "created_at" not in columns
    assert "updated_at" not in columns
