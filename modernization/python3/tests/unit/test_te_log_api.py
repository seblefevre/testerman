"""Tests for TE-LOG WebSocket ingestion and job command metadata."""

import importlib.util
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from core.JobQueueStore import JobQueueStore
from services.job_scheduler import JobScheduler
from services.testerman_events import EventManager, EventSubscription
from services.testerman_run_api import app


TCI_PATH = Path(__file__).parents[2] / "te_profiles" / "python3" / "TestermanTCI.py"


def load_tci():
    spec = importlib.util.spec_from_file_location("testerman_tci_te_log_test", TCI_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_job_manager(tmp_path, job_id="job-te-log"):
    job_dir = tmp_path / job_id
    job_dir.mkdir()
    manager = SimpleNamespace(
        jobs={job_id: {"directory": str(job_dir)}},
        document_root=str(tmp_path),
    )
    app.state.job_manager = manager
    return job_dir


def test_te_log_websocket_persists_jsonl_and_forwards_event(tmp_path):
    job_dir = install_job_manager(tmp_path)
    event_manager = EventManager.instance()
    event_manager.connections.clear()
    event_manager.subscriptions.clear()
    event_manager.event_history.clear()
    sent = []

    class Subscriber:
        async def send_text(self, message):
            sent.append(json.loads(message))

    event_manager.connections["te-log-test"] = Subscriber()
    event_manager.subscriptions["te-log-test"] = EventSubscription(job_ids=["job-te-log"])
    event = {"event": "user", "attributes": {"class": "user"}, "value": "hello"}

    try:
        with TestClient(app).websocket_connect("/te/log/v1?job_id=job-te-log") as websocket:
            websocket.send_text(json.dumps(event))
        records = [json.loads(line) for line in (job_dir / "execution.jsonl").read_text().splitlines()]
        assert records == [event]
        assert sent[0]["type"] == "log.message"
        assert sent[0]["job_id"] == "job-te-log"
        assert sent[0]["data"] == event
    finally:
        event_manager.connections.clear()
        event_manager.subscriptions.clear()


def test_te_log_rejects_unknown_job_and_invalid_messages(tmp_path):
    install_job_manager(tmp_path)
    client = TestClient(app)

    with pytest.raises(WebSocketDisconnect) as disconnect:
        with client.websocket_connect("/te/log/v1?job_id=missing"):
            pass
    assert disconnect.value.code == 1008
    assert disconnect.value.reason == "Unknown job or invalid log path"

    with client.websocket_connect("/te/log/v1?job_id=job-te-log") as websocket:
        websocket.send_text("not json")
        assert websocket.receive_json()["type"] == "error"
        websocket.send_text("[]")
        assert websocket.receive_json()["type"] == "error"
        websocket.send_text('{"event":"user"}')

    records = (tmp_path / "job-te-log" / "execution.jsonl").read_text().splitlines()
    assert [json.loads(line) for line in records] == [{"event": "user"}]


def test_te_log_client_builds_websocket_url_from_base_url():
    tci = load_tci()

    client = tci.TeLogClient("job-abc", "http://localhost:8080")

    assert client.url == "ws://localhost:8080/te/log/v1?job_id=job-abc"
    assert tci.TeLogClient("job-abc", "https://example.test/base/").url == (
        "wss://example.test/base/te/log/v1?job_id=job-abc"
    )


def test_te_command_is_recorded_and_log_path_is_assigned_at_execution(tmp_path):
    te_egg = tmp_path / "test.egg"
    te_egg.write_text("")
    scheduler = JobScheduler(max_concurrent_jobs=1)
    job = scheduler.register_job(
        "job-command",
        "source",
        te_egg=str(te_egg),
        te_log_url="http://localhost:8080",
        enqueue=False,
    )

    assert job.log_filename is None
    assert job.te_command_line is None

    scheduler._te_command(job)
    assert "--server-controlled" in job.te_command_line
    assert "--job-id job-command" in job.te_command_line
    assert "--te-log-url http://localhost:8080" in job.te_command_line
    assert "--remote-log-filename" not in job.te_command_line
    assert "--il-ip" not in job.te_command_line
    assert job.log_filename == str(tmp_path / "execution.jsonl")


def test_scheduler_change_preserves_manager_directory():
    from core.TestermanServer import TestermanJobManager

    manager = object.__new__(TestermanJobManager)
    manager.lock = threading.RLock()
    manager.jobs = {"job-directory": {"directory": "/data/job-directory"}}

    manager._on_scheduler_job_change("job-directory", {"status": "running"})

    assert manager.jobs["job-directory"]["directory"] == "/data/job-directory"


def test_job_details_omit_null_command_and_return_set_command(tmp_path):
    store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    manager = SimpleNamespace(
        jobs={
            "job-none": {"name": "none", "status": "queued", "created_timestamp": 0},
            "job-set": {
                "name": "set",
                "status": "queued",
                "created_timestamp": 0,
                "te-command-line": "python test.egg",
            },
        },
        resolve_job_id=lambda job_id: job_id,
    )
    app.state.job_manager = manager
    client = TestClient(app)

    assert "te-command-line" not in client.get("/testerman/run/v1/jobs/job-none").json()["data"]
    assert client.get("/testerman/run/v1/jobs/job-set").json()["data"]["te-command-line"] == (
        "python test.egg"
    )

    job = JobScheduler(queue_store=store).register_job(
        "job-persisted", "source", enqueue=False
    )
    job.te_command_line = "python test.egg"
    scheduler = JobScheduler(queue_store=store)
    scheduler.jobs[job.job_id] = job
    scheduler._persist_job(job)
    restored = JobScheduler(queue_store=JobQueueStore(str(tmp_path / "queue.sqlite")))
    assert restored.jobs[job.job_id].te_command_line == "python test.egg"

    restored.sync_job(job.job_id, {"status": "running", "te-command-line": None})
    assert restored.jobs[job.job_id].te_command_line == "python test.egg"

    store.save(job.job_id, {"directory": str(tmp_path / "job-data")})
    restored._persist_job(restored.jobs[job.job_id])
    assert store.get(job.job_id)["directory"] == str(tmp_path / "job-data")

    restored.jobs[job.job_id].job_directory = str(tmp_path / "job-data")
    restored.sync_job(job.job_id, {"status": "running", "directory": None})
    assert restored.jobs[job.job_id].job_directory == str(tmp_path / "job-data")
    assert store.get(job.job_id)["directory"] == str(tmp_path / "job-data")
