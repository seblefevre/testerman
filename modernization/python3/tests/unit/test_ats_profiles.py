#!/usr/bin/env python3
"""Tests for ATS profile versions, detection, and generation errors."""

from pathlib import Path
import threading

import pytest
from fastapi.testclient import TestClient

from core.JobQueueStore import JobQueueStore
from core.TestermanServer import TestermanJobManager
from services.job_scheduler import JobScheduler, JobStatus
from te_profiles.errors import ProfileNotImplementedError
from te_profiles.legacy.generator import TEGenerator as LegacyTEGenerator
from te_profiles.profile import get_profile_manager
from te_profiles.python3 import __version__ as python3_profile_version
from te_profiles.ttcn3.generator import TEGenerator as Ttcn3TEGenerator


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"


def make_manager(tmp_path=None):
    manager = object.__new__(TestermanJobManager)
    manager.te_profiles_root = str(PROFILES_ROOT)
    manager.lock = threading.RLock()
    manager.jobs = {}
    manager.scheduler = JobScheduler()
    if tmp_path is not None:
        manager.var_root = str(tmp_path)
        manager.queue_store = JobQueueStore(str(tmp_path / "queue.sqlite"))
        manager.jobs = manager.queue_store.load_all()
        manager.scheduler.configure_queue_store(
            manager.queue_store, manager._on_scheduler_job_change
        )
    return manager


def ats_with_profile(profile):
    return f"""# __METADATA__BEGIN__
# {{"ats_profile": "{profile}"}}
# __METADATA__END__
class TC_Example(TestCase):
    pass
"""


def test_server_and_profile_versions():
    from core import Versions

    assert Versions.getServerVersion() == "3.0.0"
    assert python3_profile_version == "1.0.0"
    assert LegacyTEGenerator.__module__ == "te_profiles.legacy.generator"


def test_profile_metadata_versions():
    manager = get_profile_manager(str(PROFILES_ROOT))

    assert manager.get_profile("python3")["version"] == "1.0.0"
    assert manager.get_profile("legacy")["version"] == "1.0.0"
    assert manager.get_profile("legacy")["implemented"] is False
    assert manager.get_profile("ttcn3")["version"] == "1.0.0"
    assert manager.get_profile("ttcn3")["implemented"] is False


def test_ttcn3_profile_is_registered_but_not_implemented():
    manager = make_manager()
    source = "module Example { testcase TC_Example {} }"

    validation = manager._validate_ats(source, "ttcn3")
    assert not validation["valid"]
    assert "No metadata found" in validation["errors"][0]

    with pytest.raises(ProfileNotImplementedError) as error:
        Ttcn3TEGenerator(str(PROFILES_ROOT)).create_te("job", source, "source.ats")
    assert str(error.value) == "This profile is not implemented yet"


def test_legacy_detection_matches_original_ats_samples():
    xml_metadata = """# __METADATA__BEGIN__
# <?xml version="1.0" encoding="utf-8" ?>
# <metadata version="1.0">
# </metadata>
# __METADATA__END__
class TC_Example(TestCase):
    pass
"""
    python2_syntax = "print 'legacy'\n"

    assert LegacyTEGenerator.matches(xml_metadata)
    assert LegacyTEGenerator.matches(python2_syntax)
    assert not LegacyTEGenerator.matches(ats_with_profile("python3"))


def test_validation_detects_legacy_without_metadata_profile():
    source = """# __METADATA__BEGIN__
# <?xml version="1.0" encoding="utf-8" ?>
# <metadata version="1.0">
# </metadata>
# __METADATA__END__
"""

    validation = make_manager()._validate_ats(source)

    assert validation["valid"]
    assert validation["ats_profile"] == "legacy"


def test_legacy_xml_metadata_is_returned_for_ats_info():
    source = (PROFILES_ROOT.parent / "samples/legacy/core_features.ats").read_text()

    validation = make_manager()._validate_ats(source)

    assert validation["valid"]
    assert validation["ats_profile"] == "legacy"
    metadata = validation["metadata"]
    assert set(metadata) == {
        "description", "groups", "prerequisites", "ats_profile", "parameters"
    }
    assert metadata["description"] == "Testerman auto test to pass before any release."
    assert metadata["ats_profile"] == "legacy"
    assert metadata["groups"] == []
    assert metadata["prerequisites"] == []
    assert metadata["parameters"] == [
        {
            "name": "PX_BOOLEAN",
            "type": "boolean",
            "description": "Boolean parameter test. Leave it to true.",
            "default": True,
        },
        {
            "name": "PX_FLOAT",
            "type": "float",
            "description": "Float parameter. Leave it to 19.9 for the test to work.",
            "default": 19.99,
        },
        {
            "name": "PX_INTEGER",
            "type": "integer",
            "description": "Integer parameter. Leave it to 10.",
            "default": 10,
        },
        {
            "name": "PX_UNICODE_STRING",
            "type": "string",
            "description": "Unicode session variable test. Do not change its value.",
            "default": "ça marche",
        },
    ]


def test_legacy_generator_fails_with_distinct_error():
    generator = LegacyTEGenerator(str(PROFILES_ROOT))

    with pytest.raises(ProfileNotImplementedError, match="not implemented yet") as error:
        generator.create_te("job", "print 'legacy'", "source.ats")

    assert error.value.profile == "legacy"
    assert str(error.value) == "This profile is not implemented yet"


def test_unknown_profile_remains_unsupported():
    with pytest.raises(ValueError, match="Unsupported ATS profile"):
        make_manager()._get_profile_generator("unknown")


def test_server_dispatch_includes_legacy_generator():
    module = make_manager()._get_profile_generator("legacy")

    assert module.TEGenerator is LegacyTEGenerator


def test_rest_legacy_profile_returns_not_implemented(tmp_path):
    from services.rest_api import app

    manager = make_manager()
    manager.document_root = str(tmp_path)
    app.state.job_manager = manager
    client = TestClient(app)
    source = ats_with_profile("legacy")

    for endpoint in ("/api/v1/jobs/build-te", "/api/v1/jobs/schedule-ats"):
        response = client.post(
            endpoint,
            json={"source": source, "job_id": "legacy-check", "ats_profile": "legacy"},
        )
        assert response.status_code == 501
        assert response.json()["detail"] == "This profile is not implemented yet"

    response = client.post(
        "/api/v1/jobs/build-te",
        json={"source": source, "job_id": "unknown-check", "ats_profile": "unknown"},
    )
    assert response.status_code == 400


def test_rest_version_is_3_0_0():
    from services.rest_api import app

    response = TestClient(app).get("/api/v1/version")

    assert response.status_code == 200
    assert response.json()["server_version"] == "3.0.0"


def test_job_queue_persists_create_update_reload_and_delete(tmp_path):
    manager = make_manager(tmp_path)
    job = {
        "name": "persisted",
        "status": "queued",
        "created_timestamp": 1.0,
        "ats_profile": "python3",
        "username": "test",
    }
    manager.queue_store.save("job-persisted", job)
    manager.jobs["job-persisted"] = manager.queue_store.get("job-persisted")

    assert manager.update_job_status("job-persisted", "running")
    reloaded = make_manager(tmp_path)
    assert reloaded.jobs["job-persisted"]["status"] == "running"

    assert reloaded.cancel_job("job-persisted")
    assert make_manager(tmp_path).jobs["job-persisted"]["status"] == "stopped"
    assert reloaded.delete_job("job-persisted")
    assert make_manager(tmp_path).jobs == {}


def test_latest_job_id_uses_submission_order_and_skips_deleted_jobs(tmp_path):
    from services.rest_api import app

    manager = make_manager(tmp_path)
    manager.jobs = {
        "job-old": {"name": "old", "status": "queued", "created_timestamp": 1.0},
        "job-new": {"name": "new", "status": "queued", "created_timestamp": 2.0},
    }
    app.state.job_manager = manager
    client = TestClient(app)

    response = client.get("/api/v1/jobs/latest")
    assert response.status_code == 200
    assert response.json()["data"]["job_id"] == "job-new"

    response = client.post("/api/v1/jobs/latest/cancel")
    assert response.status_code == 200
    assert response.json()["data"]["job_id"] == "job-new"

    response = client.delete("/api/v1/jobs/latest")
    assert response.status_code == 200
    assert response.json()["data"]["job_id"] == "job-new"

    response = client.get("/api/v1/jobs/latest")
    assert response.status_code == 200
    assert response.json()["data"]["job_id"] == "job-old"

    response = client.delete("/api/v1/jobs/latest")
    assert response.status_code == 200
    response = client.get("/api/v1/jobs/latest")
    assert response.status_code == 404


def test_rest_cancels_queued_job(tmp_path):
    from services.rest_api import app

    manager = make_manager(tmp_path)
    manager.jobs["job-queued"] = {"name": "queued", "status": "queued"}
    manager.queue_store.save("job-queued", manager.jobs["job-queued"], 1.0)
    app.state.job_manager = manager
    client = TestClient(app)

    response = client.post("/api/v1/jobs/job-queued/cancel")

    assert response.status_code == 200
    assert response.json()["data"] == {"job_id": "job-queued", "status": "stopped"}
    assert manager.jobs["job-queued"]["status"] == "stopped"

    response = client.get("/api/v1/jobs/job-queued")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "stopped"

    response = client.post("/api/v1/jobs/job-queued/cancel")
    assert response.status_code == 409

    response = client.post("/api/v1/jobs/job-missing/cancel")
    assert response.status_code == 404

    reloaded = make_manager(tmp_path)
    assert reloaded.jobs["job-queued"]["status"] == "stopped"

    response = client.delete("/api/v1/jobs/job-queued")
    assert response.status_code == 200
    assert "job-queued" not in manager.jobs
    assert make_manager(tmp_path).jobs == {}


def test_scheduler_persists_state_changes_and_reloads_queue(tmp_path):
    store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    scheduler = JobScheduler(queue_store=store)

    job_id = scheduler.register_job("job-scheduler", "source", enqueue=False)
    scheduler.enqueue_job(job_id.job_id)
    assert store.get(job_id.job_id)["status"] == "queued"

    job_id.status = JobStatus.RUNNING
    scheduler._persist_job(job_id)
    assert store.get(job_id.job_id)["status"] == "running"

    job_id.status = JobStatus.PAUSED
    scheduler._persist_job(job_id)
    reloaded = JobScheduler(queue_store=JobQueueStore(str(tmp_path / "queue.sqlite")))
    assert reloaded.jobs[job_id.job_id].status == JobStatus.PAUSED
    assert reloaded.job_queue.empty()

    assert reloaded.delete_job(job_id.job_id)
    assert JobQueueStore(str(tmp_path / "queue.sqlite")).get(job_id.job_id) is None


@pytest.mark.asyncio
async def test_scheduler_pause_resume_and_stop_are_persisted(tmp_path):
    store = JobQueueStore(str(tmp_path / "queue.sqlite"))
    scheduler = JobScheduler(queue_store=store)
    job = scheduler.register_job("job-async", "source", enqueue=False)
    job.status = JobStatus.RUNNING
    scheduler._persist_job(job)

    assert await scheduler.pause_job(job.job_id)
    assert store.get(job.job_id)["status"] == "paused"
    assert await scheduler.resume_job(job.job_id)
    assert store.get(job.job_id)["status"] == "running"
    assert await scheduler.stop_job(job.job_id)
    assert store.get(job.job_id)["status"] == "stopped"


def test_manager_uses_var_root_for_queue_database(tmp_path):
    class Config:
        def get(self, key):
            return {
                "testerman.document_root": str(tmp_path / "documents"),
                "testerman.var_root": str(tmp_path / "var"),
            }[key]

    manager = TestermanJobManager(Config())

    assert manager.queue_store.database_path == str(tmp_path / "var" / "queue.sqlite")
    assert (tmp_path / "var" / "queue.sqlite").exists()
    assert not (tmp_path / "documents" / "queue.sqlite").exists()


@pytest.mark.parametrize("sample", ["legacy/core_features.ats", "core_features.ats"])
def test_ats_info_sorts_metadata_keys_recursively(sample):
    from services.rest_api import app

    manager = make_manager()
    manager.document_root = "/tmp/testerman-profile-info"
    app.state.job_manager = manager
    source = (PROFILES_ROOT.parent / "samples" / sample).read_text()

    response = TestClient(app).post("/api/v1/jobs/info", json={"source": source})

    assert response.status_code == 200
    metadata = response.json()["data"]["metadata"]
    assert set(metadata) == {
        "description", "groups", "prerequisites", "ats_profile", "parameters"
    }
    assert isinstance(metadata["groups"], list)
    assert isinstance(metadata["prerequisites"], list)
    assert isinstance(metadata["parameters"], list)
    assert list(metadata) == sorted(metadata)
    for parameter in metadata["parameters"]:
        assert set(parameter) == {"name", "type", "description", "default"}
        assert list(parameter) == sorted(parameter)
        assert parameter["type"] in {"boolean", "integer", "string", "float"}
        if parameter["type"] == "boolean":
            assert isinstance(parameter["default"], bool)
        elif parameter["type"] == "integer":
            assert isinstance(parameter["default"], int)
        elif parameter["type"] == "float":
            assert isinstance(parameter["default"], float)
        else:
            assert isinstance(parameter["default"], str)
