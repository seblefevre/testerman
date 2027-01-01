"""Tests for codecs bundled with the Python 3 Test Executable."""

import importlib.util
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from te_profiles.python3.generator import TEGenerator


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"
RUNTIME_ROOT = PROFILES_ROOT / "python3"
PLUGIN_ROOT = PROFILES_ROOT.parent / "plugins"
BUILTIN_CODECS_PATH = PLUGIN_ROOT / "codecs" / "BuiltinCodecs.py"


def load_runtime_module(name):
    """Load a TE runtime or bundled plugin module with its dependencies."""
    import sys

    sys.path.insert(0, str(RUNTIME_ROOT))
    sys.path.insert(0, str(PROFILES_ROOT.parent))
    try:
        if name.startswith("plugins.codecs."):
            module_path = PLUGIN_ROOT.joinpath(*name.split(".")[1:]).with_suffix(".py")
        else:
            module_path = RUNTIME_ROOT / f"{name}.py"
        spec = importlib.util.spec_from_file_location(name, module_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)
        sys.path.pop(0)


@pytest.fixture
def codec_manager():
    """Return an isolated codec manager with all bundled codecs registered."""
    manager_module = load_runtime_module("CodecManager")
    manager_module.TheInstance = manager_module.CodecManager()
    for module_name in (
        "BuiltinCodecs",
        "Gzip",
        "Http",
        "MapCodec",
        "Rtsp",
        "Sdp",
        "Sip",
        "SipBasic",
        "SmsTpdu",
        "SnmpCodecs",
        "TcapCodec",
        "Telephony",
        "XerLite",
    ):
        load_runtime_module(f"plugins.codecs.{module_name}")
    return manager_module


def test_sample_codecs_round_trip(codec_manager):
    value = {
        "text": "comment ça va ?",
        "list": [1, 2, 3],
        "tuple": ("choiceName", "value"),
    }

    encoded, summary = codec_manager.encode("pickle", value)
    assert isinstance(encoded, bytes)
    assert summary == "pickle data"
    assert codec_manager.decode("pickle", encoded) == (value, None)

    encoded, summary = codec_manager.encode("json", value)
    assert isinstance(encoded, str)
    assert summary == "json data"
    json_value = json.loads(json.dumps(value))
    assert codec_manager.decode("json", encoded) == (json_value, None)
    assert codec_manager.decode("json", encoded.encode("utf-8")) == (json_value, None)


def test_base64_preserves_text_and_binary_types(codec_manager):
    text_encoded, _ = codec_manager.encode("base64", "hello")
    assert text_encoded == "aGVsbG8="
    assert codec_manager.decode("base64", text_encoded) == ("hello", None)

    binary = b"\x12\xff\x00"
    binary_encoded, _ = codec_manager.encode("base64", binary)
    assert isinstance(binary_encoded, bytes)
    assert codec_manager.decode("base64", binary_encoded) == (binary, None)

    # A text base64 value may also represent non-UTF-8 binary data.
    assert codec_manager.decode("base64", "Ev8A") == (binary, None)


def test_nested_codec_templates_round_trip(codec_manager):
    tci = load_runtime_module("TestermanTCI")
    tci.initialize(logFilename=None)
    cd = load_runtime_module("TestermanCD")
    ttc = load_runtime_module("TestermanTTCN3")

    template = ttc.with_(
        "pickle",
        {"base64": ttc.with_("base64", "hello"), "no-encoding": "yo"},
    )
    encoded = ttc._encodeTemplate(template)

    assert isinstance(encoded, bytes)
    matched, decoded, _ = ttc.templateMatch(encoded, template)
    assert matched
    assert decoded == {"base64": "hello", "no-encoding": "yo"}


def test_generated_egg_contains_builtin_codecs(tmp_path):
    source = tmp_path / "sample.ats"
    source.write_text(
        '# __METADATA__BEGIN__\n'
        '# {"ats_profile": "python3"}\n'
        '# __METADATA__END__\n',
        encoding="utf-8",
    )
    result = TEGenerator(str(PROFILES_ROOT)).create_te(
        "job-codecs", source.read_text(encoding="utf-8"), str(source)
    )

    te_dir = Path(result["te_file"]).parent / "te"
    assert (te_dir / "plugins" / "codecs" / "BuiltinCodecs.py").is_file()
    with zipfile.ZipFile(result["te_file"]) as egg:
        names = egg.namelist()
        assert "plugins/__init__.py" in names
        assert "plugins/codecs/__init__.py" in names
        assert "plugins/codecs/BuiltinCodecs.py" in names
        assert "BuiltinCodecs.py" not in names
        assert "Samples.py" not in names
        bundled = egg.read("plugins/codecs/BuiltinCodecs.py")
    assert bundled == BUILTIN_CODECS_PATH.read_bytes()


def test_core_features_sample_passes_with_bundled_codecs(tmp_path):
    source = PROFILES_ROOT.parent / "samples" / "core_features.ats"
    ats_file = tmp_path / "source.ats"
    ats_file.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    result = TEGenerator(str(PROFILES_ROOT)).create_te(
        "job-core-features", source.read_text(encoding="utf-8"), str(ats_file)
    )

    te_dir = Path(result["te_file"]).parent / "te"
    for executable in (result["te_file"], te_dir / "__main__.py"):
        process = subprocess.run(
            [sys.executable, str(executable), "--log-filename", "-"],
            capture_output=True,
            text=True,
            timeout=120,
        )

        assert process.returncode == 0, process.stderr
        events = [json.loads(line) for line in process.stdout.splitlines()]
        stopped = [event for event in events if event.get("event") == "testcase-stopped"]
        assert len(stopped) == 41
        assert all(event["verdict"] == "pass" for event in stopped)
        assert events[-1]["event"] == "ats-stopped"
        assert events[-1]["result"] == "0"


def test_external_samples_plugin_still_loads(tmp_path):
    source = tmp_path / "sample.ats"
    source.write_text(
        '# __METADATA__BEGIN__\n'
        '# {"ats_profile": "python3"}\n'
        '# __METADATA__END__\n'
        'class TC_ExternalCodec(TestCase):\n'
        '    def body(self):\n'
        '        p01 = self.mtc["port01"]\n'
        '        p02 = self.mtc["port02"]\n'
        '        connect(p01, p02)\n'
        '        template = with_("external", {"value": "ok"})\n'
        '        p01.send(template)\n'
        '        p02.receive(template)\n'
        '        setverdict("pass")\n'
        'TC_ExternalCodec().execute()\n',
        encoding="utf-8",
    )
    plugin_dir = tmp_path / "plugins"
    plugin_dir.mkdir()
    (plugin_dir / "Samples.py").write_text(
        'import CodecManager\n'
        'import json\n'
        'class ExternalCodec(CodecManager.Codec):\n'
        '    def encode(self, template):\n'
        '        return json.dumps(template), "external"\n'
        '    def decode(self, data):\n'
        '        return json.loads(data), None\n'
        'CodecManager.registerCodecClass("external", ExternalCodec)\n',
        encoding="utf-8",
    )
    result = TEGenerator(str(PROFILES_ROOT)).create_te(
        "job-external-codec", source.read_text(encoding="utf-8"), str(source)
    )

    process = subprocess.run(
        [
            sys.executable,
            result["te_file"],
            "--log-filename",
            "-",
            "--codec-paths",
            str(plugin_dir),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert process.returncode == 0, process.stderr
    events = [json.loads(line) for line in process.stdout.splitlines()]
    stopped = [event for event in events if event.get("event") == "testcase-stopped"]
    assert len(stopped) == 1
    assert stopped[0]["id"] == "TC_ExternalCodec"
    assert stopped[0]["verdict"] == "pass"
