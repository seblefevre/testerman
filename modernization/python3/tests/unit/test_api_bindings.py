"""Tests for the logical API transport bindings."""

from fastapi.testclient import TestClient

from services.testerman_events import Event, EventSubscription, EventType, router
from services.testerman_run_api import app


def test_testerman_run_uses_its_context_root():
    client = TestClient(app)

    assert client.get("/testerman/run/v1/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 404


def test_version_endpoint_reports_current_logical_interfaces():
    response = TestClient(app).get("/testerman/run/v1/version")

    assert response.status_code == 200
    assert response.json() == {
        "server_version": "3.0.0",
        "testerman_run_api_version": "1.0",
        "testerman_events_api_version": "1.0",
        "te_log_api_version": "1.0",
    }


def test_testerman_events_websocket_uses_its_context_root():
    client = TestClient(app)

    assert [route.path for route in router.routes] == ["/testerman/events/v1"]
    with client.websocket_connect(
        "/testerman/events/v1?client_id=binding-test&history=0"
    ) as websocket:
        websocket.send_text('{"action":"subscribe","filters":{}}')
        assert websocket.receive_json()["type"] == "subscribed"


def test_events_filter_by_string_job_id():
    event = Event(type=EventType.JOB_QUEUED, timestamp=1.0, job_id="job-123")

    assert EventSubscription(job_ids=["job-123"]).matches(event)
    assert not EventSubscription(job_ids=["job-other"]).matches(event)
