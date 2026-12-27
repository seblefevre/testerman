#!/usr/bin/env python3
"""Tests for ATS profile versions, detection, and generation errors."""

from pathlib import Path
import threading

import pytest
from fastapi.testclient import TestClient

from core.TestermanServer import TestermanJobManager
from te_profiles.errors import ProfileNotImplementedError
from te_profiles.legacy.generator import TEGenerator as LegacyTEGenerator
from te_profiles.profile import get_profile_manager
from te_profiles.python3 import __version__ as python3_profile_version


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"


def make_manager():
    manager = object.__new__(TestermanJobManager)
    manager.te_profiles_root = str(PROFILES_ROOT)
    manager.lock = threading.RLock()
    manager.jobs = {}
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
