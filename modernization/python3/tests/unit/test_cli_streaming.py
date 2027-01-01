"""Tests for CLI job log and job-state streaming."""

import argparse
import json
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

import pytest

from cli.testerman import Commands, WebSocketClient


class FakeSocket:
    def __init__(self, messages):
        self.messages = iter(messages)
        self.closed = False

    def recv(self, timeout=None):
        try:
            message = next(self.messages)
        except StopIteration:
            if timeout == 0:
                raise TimeoutError
            return None
        if isinstance(message, BaseException):
            raise message
        return message

    def close(self):
        self.closed = True


class DelayedSocket(FakeSocket):
    """Return no messages during the initial drain, then deliver later ones."""

    def __init__(self, later_messages):
        super().__init__([])
        self.later_messages = iter(later_messages)
        self.drained = False

    def recv(self, timeout=None):
        if timeout == 0 and not self.drained:
            self.drained = True
            raise TimeoutError
        if timeout != 0 and self.drained:
            try:
                message = next(self.later_messages)
            except StopIteration:
                return None
            if isinstance(message, BaseException):
                raise message
            return message
        return super().recv(timeout)


def make_commands():
    client = Mock()
    config = Mock()
    config.get_server_url.return_value = "http://localhost:8080"
    config.get_timeout.return_value = 1
    return Commands(client, config), client


def test_events_url_separates_log_and_job_streams():
    log_url = WebSocketClient.events_url(
        "http://localhost:8080", "job-1", WebSocketClient.LOG_EVENT_TYPES
    )
    job_url = WebSocketClient.events_url(
        "http://localhost:8080", "job-1", WebSocketClient.JOB_EVENT_TYPES
    )
    combined_url = WebSocketClient.events_url(
        "http://localhost:8080", "job-1", WebSocketClient.JOB_AND_LOG_EVENT_TYPES
    )

    assert urlparse(log_url).path == "/testerman/events/v1"
    assert urlparse(job_url).path == "/testerman/events/v1"
    assert urlparse(combined_url).path == "/testerman/events/v1"
    log_types = parse_qs(urlparse(log_url).query)["event_types"][0].split(",")
    job_types = parse_qs(urlparse(job_url).query)["event_types"][0].split(",")
    combined_types = parse_qs(urlparse(combined_url).query)["event_types"][0].split(",")
    assert "log.debug" in log_types
    assert "job.completed" in log_types
    assert "job.queued" not in log_types
    assert "job.queued" in job_types
    assert "log.message" not in job_types
    assert set(combined_types) == set(log_types) | set(job_types)


def test_job_logs_without_watch_only_prints_current_logs(capsys):
    commands, client = make_commands()
    client.get_job_logs.return_value = '{"event":"user","value":"old"}\n'
    args = argparse.Namespace(job_id="job-1", watch=False)

    assert commands.cmd_job_logs(args) == 0

    assert capsys.readouterr().out == '{"event":"user","value":"old"}\n'
    client.get_job_status.assert_not_called()


def test_job_logs_watch_prints_current_then_new_log_events(capsys):
    commands, client = make_commands()
    client.get_job_logs.return_value = '{"event":"user","value":"old"}\n'
    client.get_job_status.return_value = {"data": {"status": "running"}}
    events = [
        json.dumps({
            "type": "log.message",
            "job_id": "job-1",
            "data": {"event": "user", "ts": 2.0, "value": "new"},
        }),
        json.dumps({"type": "job.completed", "job_id": "job-1", "data": {}}),
    ]
    socket = FakeSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket) as connect:
        args = argparse.Namespace(job_id="job-1", watch=True)
        assert commands.cmd_job_logs(args) == 0

    output = capsys.readouterr().out
    assert output.index("old") < output.index("new")
    assert '"ts":2.0' in output
    assert "job.completed" not in output
    assert socket.closed
    assert "job.completed" in connect.call_args.args[0]


def test_job_watch_prints_only_job_states_and_stops_on_completion(capsys):
    commands, client = make_commands()
    client.get_job_status.return_value = {"data": {"status": "running"}}
    events = [
        json.dumps({"type": "job.running", "timestamp": 1.0, "job_id": "job-1"}),
        json.dumps({"type": "log.message", "job_id": "job-1", "data": {"value": "not state"}}),
        json.dumps({"type": "job.completed", "timestamp": 2.0, "job_id": "job-1"}),
    ]
    socket = FakeSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket):
        args = argparse.Namespace(job_id="job-1")
        assert commands.cmd_job_watch(args) == 0

    output = capsys.readouterr().out
    assert "1.0 running" in output
    assert "2.0 completed" in output
    assert "not state" not in output
    assert socket.closed


def test_watch_does_not_wait_for_an_already_finished_job(capsys):
    commands, client = make_commands()
    client.get_job_status.return_value = {"data": {"state": "completed"}}
    client.get_job_logs.return_value = ""

    with patch("websockets.sync.client.connect") as connect:
        assert commands.cmd_job_watch(argparse.Namespace(job_id="job-1")) == 0
        assert commands.cmd_job_logs(
            argparse.Namespace(job_id="job-1", watch=True)
        ) == 0

    connect.assert_not_called()
    client.get_job_logs.assert_called_once_with("job-1")


def test_latest_job_id_is_resolved_before_streaming():
    commands, client = make_commands()
    client.get_job_status.side_effect = [
        {"data": {"job_id": "job-new", "status": "running"}},
        {"data": {"status": "running"}},
    ]
    client.get_job_logs.return_value = ""
    socket = FakeSocket([])

    with patch("websockets.sync.client.connect", return_value=socket) as connect:
        assert commands.cmd_job_logs(
            argparse.Namespace(job_id="latest", watch=True)
        ) == 0

    client.get_job_logs.assert_called_once_with("job-new")
    assert "job_ids=job-new" in connect.call_args.args[0]


def test_ctrl_c_stops_watching_and_closes_socket(capsys):
    commands, client = make_commands()
    client.get_job_status.return_value = {"data": {"status": "running"}}
    socket = FakeSocket([KeyboardInterrupt()])

    with patch("websockets.sync.client.connect", return_value=socket):
        assert commands.cmd_job_watch(argparse.Namespace(job_id="job-1")) == 130

    assert "Stream ended" in capsys.readouterr().err
    assert socket.closed


def test_log_watch_connects_before_reading_snapshot_and_deduplicates_ts_records(capsys):
    commands, client = make_commands()
    client.get_job_status.return_value = {"data": {"status": "running"}}
    snapshot = (
        '{"event":"user","ts":1.0,"value":"old"}\n'
        '{"event":"user","value":"repeat"}\n'
    )
    events = [
        json.dumps({
            "type": "log.message", "job_id": "job-1",
            "data": {"event": "user", "ts": 1.0, "value": "old"},
        }),
        json.dumps({
            "type": "log.message", "job_id": "job-1",
            "data": {"event": "user", "value": "repeat"},
        }),
        json.dumps({
            "type": "log.message", "job_id": "job-1",
            "data": {"event": "user", "value": "repeat"},
        }),
        json.dumps({"type": "job.completed", "job_id": "job-1"}),
    ]
    socket = FakeSocket(events)
    connected = []

    def connect(*args, **kwargs):
        connected.append(True)
        return socket

    def get_logs(job_id):
        assert connected
        return snapshot

    client.get_job_logs.side_effect = get_logs
    with patch("websockets.sync.client.connect", side_effect=connect):
        assert commands.cmd_job_logs(
            argparse.Namespace(job_id="job-1", watch=True)
        ) == 0

    output = capsys.readouterr().out
    assert output.count('"value":"old"') == 1
    # The snapshot contains one untimestamped record; both subsequent identical
    # messages are new and must remain visible.
    assert output.count('"value":"repeat"') == 3


def test_watch_stops_on_terminal_status_after_receive_timeout(capsys):
    commands, client = make_commands()
    client.get_job_status.side_effect = [
        {"data": {"status": "running"}},
        {"data": {"status": "completed"}},
    ]
    socket = FakeSocket([TimeoutError()])

    with patch("websockets.sync.client.connect", return_value=socket):
        assert commands.cmd_job_watch(argparse.Namespace(job_id="job-1")) == 0

    assert socket.closed
    assert capsys.readouterr().out == ""


def test_log_watch_deduplicates_delayed_snapshot_event_but_not_new_identical_log(capsys):
    commands, client = make_commands()
    client.get_job_status.return_value = {"data": {"status": "running"}}
    record = {"event": "user", "ts": 1.0, "value": "old"}
    client.get_job_logs.return_value = json.dumps(record, separators=(",", ":")) + "\n"
    events = [
        json.dumps({
            "type": "log.message", "timestamp": 99.0, "job_id": "job-1",
            "data": record,
        }),
        json.dumps({
            "type": "log.message", "timestamp": 101.0, "job_id": "job-1",
            "data": record,
        }),
        json.dumps({"type": "job.completed", "timestamp": 102.0, "job_id": "job-1"}),
    ]
    socket = DelayedSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket), patch(
        "cli.testerman.time.time", return_value=100.0
    ):
        assert commands.cmd_job_logs(
            argparse.Namespace(job_id="job-1", watch=True)
        ) == 0

    # One copy came from the snapshot. The delayed copy was suppressed, while
    # the later identical record is a new log and must be printed.
    assert capsys.readouterr().out.count('"value":"old"') == 2
    assert socket.closed


def make_ats_args(tmp_path, watch=False, logs_only=False, job_events_only=False):
    ats_file = tmp_path / "demo.ats"
    ats_file.write_text("test { test := 1; }", encoding="utf-8")
    return argparse.Namespace(
        file=str(ats_file), name="demo", param=[], groups=None,
        ats_profile=None, json=False, watch=watch, logs_only=logs_only,
        job_events_only=job_events_only,
    )


def test_ats_run_without_watch_only_submits_job(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }

    assert commands.cmd_ats_run(make_ats_args(tmp_path)) == 0

    output = capsys.readouterr().out
    assert "job-new" in output
    client.get_job_logs.assert_not_called()
    client.get_job_status.assert_not_called()


def test_ats_run_watch_prints_job_states_and_logs_until_completion(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }
    client.get_job_logs.return_value = ""
    events = [
        json.dumps({
            "type": "job.queued", "timestamp": 1.0, "job_id": "job-new",
        }),
        json.dumps({
            "type": "job.running", "timestamp": 2.0, "job_id": "job-new",
        }),
        json.dumps({
            "type": "log.message", "timestamp": 3.0, "job_id": "job-new",
            "data": {"event": "user", "ts": 3.0, "value": "new log"},
        }),
        json.dumps({
            "type": "job.completed", "timestamp": 4.0, "job_id": "job-new",
        }),
    ]
    socket = FakeSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket) as connect:
        assert commands.cmd_ats_run(make_ats_args(tmp_path, watch=True)) == 0

    output = capsys.readouterr().out
    assert "1.0 queued" in output
    assert "2.0 running" in output
    assert '"value":"new log"' in output
    assert "4.0 completed" in output
    assert output.index("2.0 running") < output.index("new log")
    assert output.index("new log") < output.index("4.0 completed")
    assert socket.closed
    client.get_job_logs.assert_called_once_with("job-new")
    event_types = parse_qs(urlparse(connect.call_args.args[0]).query)["event_types"][0]
    assert "job.running" in event_types.split(",")
    assert "log.message" in event_types.split(",")


def test_ats_run_watch_requires_job_id_in_submission_response(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {"data": {"status": "queued"}}

    assert commands.cmd_ats_run(make_ats_args(tmp_path, watch=True)) == 1

    assert "did not include a job ID" in capsys.readouterr().err


def test_ats_run_logs_only_watch_prints_snapshot_and_logs_without_job_states(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }
    client.get_job_logs.return_value = '{"event":"user","ts":1.0,"value":"old"}\n'
    events = [
        json.dumps({
            "type": "job.running", "timestamp": 2.0, "job_id": "job-new",
        }),
        json.dumps({
            "type": "log.message", "timestamp": 3.0, "job_id": "job-new",
            "data": {"event": "user", "ts": 3.0, "value": "new log"},
        }),
        json.dumps({
            "type": "job.completed", "timestamp": 4.0, "job_id": "job-new",
        }),
    ]
    socket = FakeSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket) as connect:
        assert commands.cmd_ats_run(
            make_ats_args(tmp_path, watch=True, logs_only=True)
        ) == 0

    output = capsys.readouterr().out
    assert "job-new" in output
    assert output.count('"value":"old"') == 1
    assert '"value":"new log"' in output
    assert "2.0 running" not in output
    assert "4.0 completed" not in output
    assert socket.closed
    event_types = parse_qs(urlparse(connect.call_args.args[0]).query)["event_types"][0].split(",")
    assert "log.message" in event_types
    assert "job.running" not in event_types
    assert "job.completed" in event_types


def test_ats_run_logs_only_without_watch_has_no_effect(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }

    with patch("websockets.sync.client.connect") as connect:
        assert commands.cmd_ats_run(
            make_ats_args(tmp_path, watch=False, logs_only=True)
        ) == 0

    output = capsys.readouterr().out
    assert "job-new" in output
    assert "old" not in output
    connect.assert_not_called()
    client.get_job_logs.assert_not_called()
    client.get_job_status.assert_not_called()


def test_ats_run_parser_accepts_combined_watch_and_logs_only_flags(tmp_path):
    from cli.testerman import main

    ats_file = tmp_path / "demo.ats"
    ats_file.write_text("test { test := 1; }", encoding="utf-8")
    for flags in (["-wl"], ["-w", "-l"], ["-lw"]):
        with patch("sys.argv", ["testerman", "ats", "run", str(ats_file), *flags]), patch(
            "cli.testerman.ConfigManager"
        ) as config_type, patch("cli.testerman.ApiClient"), patch(
            "cli.testerman.Commands"
        ) as commands_type:
            config = config_type.return_value
            config.get_server_url.return_value = "http://localhost:8080"
            config.get_timeout.return_value = 1
            commands_type.return_value.cmd_ats_run.return_value = 0

            assert main() == 0
            args = commands_type.return_value.cmd_ats_run.call_args.args[0]
            assert args.watch is True
            assert args.logs_only is True


def test_ats_run_job_events_only_watch_prints_states_without_logs(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }
    events = [
        json.dumps({
            "type": "job.queued", "timestamp": 1.0, "job_id": "job-new",
        }),
        json.dumps({
            "type": "job.running", "timestamp": 2.0, "job_id": "job-new",
        }),
        json.dumps({
            "type": "log.message", "timestamp": 3.0, "job_id": "job-new",
            "data": {"event": "user", "ts": 3.0, "value": "not shown"},
        }),
        json.dumps({
            "type": "job.completed", "timestamp": 4.0, "job_id": "job-new",
        }),
    ]
    socket = FakeSocket(events)

    with patch("websockets.sync.client.connect", return_value=socket) as connect:
        assert commands.cmd_ats_run(
            make_ats_args(tmp_path, watch=True, job_events_only=True)
        ) == 0

    output = capsys.readouterr().out
    assert "job-new" in output
    assert "1.0 queued" in output
    assert "2.0 running" in output
    assert "4.0 completed" in output
    assert "not shown" not in output
    assert socket.closed
    client.get_job_logs.assert_not_called()
    event_types = parse_qs(urlparse(connect.call_args.args[0]).query)["event_types"][0].split(",")
    assert "job.running" in event_types
    assert "job.completed" in event_types
    assert "log.message" not in event_types


def test_ats_run_job_events_only_without_watch_has_no_effect(tmp_path, capsys):
    commands, client = make_commands()
    client.submit_job.return_value = {
        "data": {"job_id": "job-new", "status": "queued"}
    }

    with patch("websockets.sync.client.connect") as connect:
        assert commands.cmd_ats_run(
            make_ats_args(tmp_path, watch=False, job_events_only=True)
        ) == 0

    assert "job-new" in capsys.readouterr().out
    connect.assert_not_called()
    client.get_job_logs.assert_not_called()
    client.get_job_status.assert_not_called()


def test_ats_run_parser_accepts_combined_watch_and_job_events_only_flags(tmp_path):
    from cli.testerman import main

    ats_file = tmp_path / "demo.ats"
    ats_file.write_text("test { test := 1; }", encoding="utf-8")
    for flags in (["-wj"], ["-w", "-j"], ["-jw"]):
        with patch("sys.argv", ["testerman", "ats", "run", str(ats_file), *flags]), patch(
            "cli.testerman.ConfigManager"
        ) as config_type, patch("cli.testerman.ApiClient"), patch(
            "cli.testerman.Commands"
        ) as commands_type:
            config = config_type.return_value
            config.get_server_url.return_value = "http://localhost:8080"
            config.get_timeout.return_value = 1
            commands_type.return_value.cmd_ats_run.return_value = 0

            assert main() == 0
            args = commands_type.return_value.cmd_ats_run.call_args.args[0]
            assert args.watch is True
            assert args.job_events_only is True
            assert args.logs_only is False


def test_ats_run_parser_rejects_logs_only_and_job_events_only_together(tmp_path, capsys):
    from cli.testerman import main

    ats_file = tmp_path / "demo.ats"
    ats_file.write_text("test { test := 1; }", encoding="utf-8")
    for flags in (["-l", "-j"], ["-lj"], ["-w", "-l", "-j"]):
        with patch("sys.argv", ["testerman", "ats", "run", str(ats_file), *flags]), patch(
            "cli.testerman.ConfigManager"
        ), patch("cli.testerman.ApiClient"), patch("cli.testerman.Commands") as commands_type:
            with pytest.raises(SystemExit) as error:
                main()

            assert error.value.code == 2
            assert "not allowed with argument" in capsys.readouterr().err
            commands_type.assert_not_called()
