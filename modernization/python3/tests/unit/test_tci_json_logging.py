"""Tests for JSON TCI events and Python 3 TE packaging."""

import base64
import importlib.util
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from te_profiles.profile import get_te_generator
from te_profiles.python3.generator import TEGenerator


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"
TCI_PATH = PROFILES_ROOT / "python3" / "TestermanTCI.py"


def load_tci():
    spec = importlib.util.spec_from_file_location("testerman_tci_json_test", TCI_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_te(tmp_path):
    source = tmp_path / "sample.ats"
    source.write_text(
        '# __METADATA__BEGIN__\n'
        '# {"ats_profile": "python3"}\n'
        '# __METADATA__END__\n',
        encoding="utf-8",
    )
    return TEGenerator(str(PROFILES_ROOT)).create_te(
        "job-json", source.read_text(encoding="utf-8"), str(source)
    )


def test_to_json_flattens_attributes_and_uses_ts():
    tci = load_tci()

    event = json.loads(
        tci.toJson(
            "user",
            {"class": "user", "timestamp": 123.45, "tc": "TC_1"},
            'message with <xml> & "quotes"',
        )
    )

    assert event == {
        "event": "user",
        "class": "user",
        "ts": 123.45,
        "tc": "TC_1",
        "value": 'message with <xml> & "quotes"',
    }
    assert "attributes" not in event
    assert "timestamp" not in event


def test_to_json_omits_none_but_preserves_falsy_values():
    tci = load_tci()

    without_value = json.loads(
        tci.toJson("ats-started", {"class": "event", "ts": 123.45}, None)
    )
    with_empty_value = json.loads(
        tci.toJson("user", {"class": "user", "ts": 123.45}, "")
    )
    with_zero_value = json.loads(
        tci.toJson("counter", {"class": "event", "ts": 123.45}, 0)
    )
    with_false_value = json.loads(
        tci.toJson("flag", {"class": "event", "ts": 123.45}, False)
    )

    assert "value" not in without_value
    assert with_empty_value["value"] == ""
    assert with_zero_value["value"] == 0
    assert with_false_value["value"] is False


def test_testerman_json_preserves_structures_and_binary_values():
    tci = load_tci()
    payload = {
        "text": "ça marche",
        "items": [1, True, None, ("choice", b"\x00\xff")],
    }

    value = json.loads(tci.testermanToJson(payload))

    assert value["text"] == "ça marche"
    assert value["items"][:3] == [1, True, None]
    assert value["items"][3]["choice"] == "choice"
    assert value["items"][3]["value"] == {
        "encoding": "base64",
        "value": base64.b64encode(b"\x00\xff").decode("ascii"),
    }


def test_tci_writes_one_json_object_per_line(tmp_path):
    tci = load_tci()
    log_path = tmp_path / "execution.jsonl"
    tci.initialize(str(log_path))

    tci.logAtsStarted("sample")
    tci.logUser("hello", tc="TC_1")
    tci.logSystemSent("P1", "label", b"\x00\xff", "tcp://sut")
    tci.finalize()

    events = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert [event["event"] for event in events] == [
        "ats-started",
        "user",
        "system-sent",
    ]
    assert events[0]["ts"] > 0
    assert "timestamp" not in events[0]
    assert "attributes" not in events[0]
    assert "value" not in events[0]
    assert events[1]["tc"] == "TC_1"
    assert events[2]["value"]["payload"] == {
        "encoding": "base64",
        "value": base64.b64encode(b"\x00\xff").decode("ascii"),
    }


def test_generated_te_contains_tci_and_emits_json_from_egg_and_directory(tmp_path):
    result = build_te(tmp_path)
    te_file = Path(result["te_file"])
    te_dir = te_file.parent / "te"

    assert te_file == tmp_path / "test.egg"
    assert set(result) == {"te_file"}
    assert (te_dir / "TestermanTCI.py").is_file()
    with zipfile.ZipFile(te_file) as egg:
        names = egg.namelist()
        assert names.count("TestermanTCI.py") == 1
        assert "TestermanTTCN3.py" in names
        assert len(names) == len(set(names))
        bundled_tci = egg.read("TestermanTCI.py")
    assert bundled_tci == TCI_PATH.read_bytes()

    for executable in (te_file, te_dir / "__main__.py"):
        process = subprocess.run(
            [sys.executable, executable, "--log-filename", "-"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert process.returncode == 0, process.stderr
        events = [json.loads(line) for line in process.stdout.splitlines()]
        assert events[0]["event"] == "ats-started"
        assert events[-1]["event"] == "ats-stopped"
        assert all("<ats-" not in line for line in process.stdout.splitlines())


def test_generic_builder_copies_runtime_modules(tmp_path):
    output_dir = tmp_path / "generic-te"
    source = (
        '# __METADATA__BEGIN__\n'
        '# {"ats_profile": "python3"}\n'
        '# __METADATA__END__\n'
    )

    te_file = get_te_generator(str(PROFILES_ROOT)).build(
        source, "generic", output_dir=str(output_dir)
    )

    assert Path(te_file).is_file()
    for module in TEGenerator._runtime_modules():
        assert (output_dir / module).is_file()
    assert (output_dir / "plugins" / "__init__.py").is_file()
    assert (output_dir / "plugins" / "codecs" / "__init__.py").is_file()
    assert (output_dir / "plugins" / "codecs" / "BuiltinCodecs.py").is_file()


def test_generator_requires_tci_module(tmp_path):
    profile_root = tmp_path / "te_profiles"
    profile_dir = profile_root / "python3"
    profile_dir.mkdir(parents=True)
    for name in TEGenerator._runtime_modules():
        if name != "TestermanTCI.py":
            (profile_dir / name).write_text("", encoding="utf-8")
    (profile_dir / "template.jinja2").write_text("", encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="TestermanTCI.py"):
        TEGenerator(str(profile_root))
