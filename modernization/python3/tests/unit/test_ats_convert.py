"""Tests for legacy ATS conversion and its CLI/API integration."""

import argparse
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from cli.testerman import Commands, main
from services.ats_converter import AtsConversionError, AtsConverter
from services.testerman_run_api import app

PROJECT_ROOT = Path(__file__).parents[2]


def legacy_source(body="print 'legacy'\n"):
    return """# __METADATA__BEGIN__
# <?xml version="1.0" encoding="utf-8" ?>
# <metadata version="1.0">
# <description>Legacy example</description>
# <prerequisites>Python 2</prerequisites>
# <parameters>
# <parameter name="PX_COUNT" default="2" type="integer"><![CDATA[Count]]></parameter>
# <parameter name="PX_ENABLED" default="true" type="boolean"><![CDATA[Enabled]]></parameter>
# </parameters>
# <groups><group name="GX_EXAMPLE" /></groups>
# </metadata>
# __METADATA__END__
""" + body


def metadata_from(converted):
    block = converted.split("# __METADATA__BEGIN__\n", 1)[1].split("\n# __METADATA__END__", 1)[0]
    return json.loads("\n".join(line[2:] for line in block.splitlines()))


def test_conversion_migrates_metadata_and_core_python2_syntax():
    converted = AtsConverter().convert(
        legacy_source(
            "try:\n"
            "    print 'legacy'\n"
            "except Exception, error:\n"
            "    value = `error`\n"
            "    for number in xrange(2):\n"
            "        print number\n"
            "octal = 0755L\n"
            "print  # no values\n"
            "print (1, 2)\n"
            "print()\n"
        )
    )

    metadata = metadata_from(converted)
    assert metadata["ats_profile"] == "python3"
    assert metadata["description"] == "Legacy example"
    assert metadata["prerequisites"] == ["Python 2"]
    assert metadata["groups"] == ["GX_EXAMPLE"]
    assert metadata["parameters"]["PX_COUNT"] == {
        "default": 2,
        "type": "integer",
        "description": "Count",
    }
    assert metadata["parameters"]["PX_ENABLED"]["default"] is True
    assert "print('legacy')" in converted
    assert "except Exception as error:" in converted
    assert "value = repr(error)" in converted
    assert "for number in range(2):" in converted
    assert "octal = 0o755" in converted
    assert "print()  # no values" in converted
    assert "print((1, 2))" in converted
    assert "print(())" in converted
    assert "<metadata" not in converted
    compile(converted, "<converted>", "exec")


def test_conversion_handles_repository_legacy_sample():
    source = (PROJECT_ROOT / "samples/legacy/core_features.ats").read_text()

    converted = AtsConverter().convert(source)

    assert metadata_from(converted)["parameters"]["PX_FLOAT"]["default"] == 19.99
    assert "except Exception as e:" in converted
    assert "b'\\x12\\xff\\x00'" in converted
    compile(converted, "<legacy-sample>", "exec")


@pytest.mark.parametrize(
    "source",
    [
        '# __METADATA__BEGIN__\n# {"ats_profile": "python3"}\n# __METADATA__END__\n',
        "print('already python 3')\n",
        "",
    ],
)
def test_conversion_rejects_non_legacy_input(source):
    with pytest.raises(AtsConversionError, match="not a legacy ATS"):
        AtsConverter().convert(source)


def test_conversion_endpoint_returns_source_and_rejects_python3_input():
    client = TestClient(app)

    response = client.post("/testerman/run/v1/ats/convert", json={"source": legacy_source()})
    assert response.status_code == 200
    assert response.json()["data"]["ats_profile"] == "python3"
    assert "print('legacy')" in response.json()["data"]["source"]

    response = client.post("/testerman/run/v1/ats/convert", json={"source": "print('python 3')\n"})
    assert response.status_code == 400
    assert "not a legacy ATS" in response.json()["detail"]


def test_cli_convert_writes_only_converted_source_to_stdout(tmp_path, capsys):
    source = legacy_source()
    ats_file = tmp_path / "legacy.ats"
    ats_file.write_text(source)
    converted = "# converted ATS\nprint('legacy')\n"
    client = Mock()
    client.convert_ats.return_value = {"data": {"source": converted}}
    commands = Commands(client, Mock())

    assert commands.cmd_ats_convert(argparse.Namespace(file=str(ats_file))) == 0

    captured = capsys.readouterr()
    assert captured.out == converted
    assert captured.err == ""
    client.convert_ats.assert_called_once_with(source)


def test_cli_convert_rejects_non_legacy_input_without_stdout(tmp_path, capsys):
    ats_file = tmp_path / "python3.ats"
    ats_file.write_text("print('already python 3')\n")
    client = Mock()
    client.convert_ats.side_effect = Exception("Server error: not a legacy ATS")
    commands = Commands(client, Mock())

    assert commands.cmd_ats_convert(argparse.Namespace(file=str(ats_file))) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not a legacy ATS" in captured.err


def test_cli_convert_parser_dispatches_to_conversion_command(tmp_path):
    ats_file = tmp_path / "legacy.ats"
    ats_file.write_text(legacy_source())

    with (
        patch("sys.argv", ["testerman", "ats", "convert", str(ats_file)]),
        patch("cli.testerman.ConfigManager") as config_type,
        patch("cli.testerman.ApiClient"),
        patch("cli.testerman.Commands") as commands_type,
    ):
        config = config_type.return_value
        config.get_server_url.return_value = "http://localhost:8080"
        config.get_timeout.return_value = 1
        commands_type.return_value.cmd_ats_convert.return_value = 0

        assert main() == 0

    commands_type.return_value.cmd_ats_convert.assert_called_once()
