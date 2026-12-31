# Phase 4 CLI Tools - Implementation Guide

## Overview

Phase 4 introduces two complementary CLI tools for Testerman:

1. **testerman** - Client-side tool for remote users
2. **testermanctl** - Server-side tool for administrators

These tools provide complete job lifecycle management and server administration capabilities.

## testerman - Client CLI Tool

### Purpose

The `testerman` command-line tool is designed for end-users to:
- Submit test jobs remotely
- Query job status and results
- Monitor test execution
- View job logs
- Manage test parameters and configurations

### Installation

```bash
# Copy to system bin directory
sudo cp modernization/python3/bin/testerman /usr/local/bin/
sudo chmod +x /usr/local/bin/testerman
```

### Configuration

Configuration file: `~/.testerman/config`

```ini
[server]
url = http://testerman-server:8080
timeout = 30
api_version = v1

[client]
output_format = table
log_level = info
verbosity = 1
```

### Usage Examples

#### Job Management

Submit a test:
```bash
testerman ats run tests/my_test.py --name "Smoke Tests"
testerman ats run tests/my_test.py --param user=admin --param env=prod
testerman ats run tests/my_test.py -w  # Watch job states and logs
testerman ats run tests/my_test.py -wl # Watch logs only
testerman ats run tests/my_test.py -wj # Watch job events only
```

With `-w`, the command prints the submission result, then streams both job-state
changes and log events until the job reaches a terminal state or Ctrl+C is pressed.
Adding `-l` (or `--logs-only`) restricts the stream to logs; `-wj` (or
`-w -j` / `--job-events-only`) restricts it to job events. `-wl` and `-wj` are
equivalent to their separated forms. Without `-w`, either filter has no effect.
`-l` and `-j` are mutually exclusive and produce a CLI parsing error together.

List jobs:
```bash
testerman job list
testerman job list --status running
testerman job list --limit 50
```

Check job status:
```bash
testerman job status job_001
```

View job logs:
```bash
testerman job logs job_001
testerman job logs job_001 -w  # Print current logs, then follow new logs
```

Watch job state changes only (queued, running, paused, completed, failed, stopped):
```bash
testerman job watch job_001
```

Both watch commands stop on Ctrl+C. Log watching also stops automatically when
the job reaches a terminal state.

Cancel a job:
```bash
testerman job cancel job_001
```

#### ATS Operations

Validate ATS file:
```bash
testerman ats validate tests/my_test.py
```

Detect ATS version:
```bash
testerman ats detect tests/my_test.py
```

#### Configuration

Display configuration:
```bash
testerman config show
```

Set configuration value:
```bash
testerman config set server.url http://other-server:8080
testerman config set client.output_format json
```

#### Server Operations

Check server status:
```bash
testerman server status
```

### Output Formats

Default output is a formatted table:

```
ID    Name            Status      Duration  Verdict
────────────────────────────────────────────────────
job1  Smoke Tests     COMPLETED   45.3s     PASS
job2  Regression      RUNNING     120.0s    -
job3  Performance     FAILED      89.2s     FAIL
```

JSON output:
```bash
testerman job list --json
```

```json
{
  "jobs": [
    {
      "id": "job1",
      "name": "Smoke Tests",
      "status": "completed",
      "verdict": "pass",
      "duration": 45.3
    }
  ]
}
```

### API Communication

The client communicates with the server via:

1. **REST API** (JSON over HTTP)
   - Job submission: `POST /testerman/run/v1/jobs`
   - Job queries: `GET /testerman/run/v1/jobs`, `GET /testerman/run/v1/jobs/{id}`
   - Job control: `POST /testerman/run/v1/jobs/{id}/cancel`
   - Server status: `GET /testerman/run/v1/status`

2. **WebSocket** (for streaming logs)
   - Live logs: `WS /ws/jobs/{job_id}/logs`
   - Auto-reconnect on failure
   - Automatic message framing and deframing

### Configuration Precedence

1. Command-line arguments (highest priority)
2. Environment variables: `TESTERMAN_*`
3. Configuration file: `~/.testerman/config`
4. Built-in defaults (lowest priority)

### Error Handling

Exit codes:
- `0` - Success
- `1` - General error
- `2` - Invalid arguments
- `130` - Interrupted by user (Ctrl+C)
- `4` - Connection error
- `5` - Timeout

Error messages are printed to stderr with context:
```bash
$ testerman ats run missing.py
Error: File not found: missing.py
```

---

## testermanctl - Server Administration CLI

### Purpose

The `testermanctl` command-line tool is designed for administrators to:
- Start, stop, and restart the server
- Monitor server health and resources
- View server logs
- Manage server configuration
- Perform administrative maintenance

### Installation

```bash
# Copy to system bin directory (or use with sudo)
sudo cp modernization/python3/bin/testermanctl /usr/local/bin/
sudo chmod +x /usr/local/bin/testermanctl

# Create required directories
sudo mkdir -p /var/log/testerman
sudo mkdir -p /var/lib/testerman/{archives,documents}
sudo mkdir -p /var/run/testerman
```

### Configuration

Configuration file: `/etc/testerman/testerman.conf`

```ini
[server]
host = 0.0.0.0
port = 8080
workers = 4

[logging]
level = INFO
file = /var/log/testerman/server.log

[paths]
archive_root = /var/lib/testerman/archives
document_root = /var/lib/testerman/documents
```

### Usage Examples

#### Server Control

Start the server:
```bash
testermanctl server start
testermanctl server start --foreground  # Run in foreground (for debugging)
```

Stop the server:
```bash
testermanctl server stop
testermanctl server stop --force  # Force terminate
```

Restart the server:
```bash
testermanctl server restart
```

Check server status:
```bash
testermanctl server status
testermanctl status  # Full status with config info
```

#### Log Management

View recent logs:
```bash
testermanctl logs
testermanctl logs -n 100  # Last 100 lines
```

Follow logs in real-time:
```bash
testermanctl logs --follow  # Like 'tail -f'
```

#### Configuration Management

Display configuration:
```bash
testermanctl config show
```

### Output Examples

Server Status:
```
Server Status
  State: RUNNING
  PID: 12345
  Memory: 127.3 MB
  Threads: 8

Server Configuration
  Host: 0.0.0.0
  Port: 8080
  Workers: 4

Paths
  Archive Root: /var/lib/testerman/archives
  Document Root: /var/lib/testerman/documents
```

### Process Management

The server is managed via PID file: `/var/run/testerman/server.pid`

Key operations:
- **Start**: Forks process, writes PID file, waits for startup
- **Stop**: Sends SIGTERM, waits for graceful shutdown
- **Force Stop**: Sends SIGKILL if SIGTERM fails
- **Status**: Checks /proc file system for process details

### Logging

Server logs are written to: `/var/log/testerman/server.log`

Log levels:
- `DEBUG` - Detailed debugging information
- `INFO` - General informational messages (default)
- `WARNING` - Warning messages
- `ERROR` - Error messages
- `CRITICAL` - Critical errors

### Error Handling

Exit codes:
- `0` - Success
- `1` - General error
- `130` - Interrupted by user (Ctrl+C)

Error messages provide context:
```bash
$ testermanctl server stop
Error: Server is not running

$ testermanctl logs
Error: Log file not found: /var/log/testerman/server.log
```

### Systemd Integration (Optional)

Create `/etc/systemd/system/testerman.service`:

```ini
[Unit]
Description=Testerman Test Server
After=network.target

[Service]
Type=simple
User=testerman
Group=testerman
ExecStart=/usr/local/bin/testermanctl server start
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable testerman
sudo systemctl start testerman
sudo systemctl status testerman
```

---

## Implementation Architecture

### Directory Structure

```
modernization/python3/
├── cli/
│   ├── __init__.py
│   ├── testerman.py              # Client CLI
│   └── testermanctl.py           # Server CLI
├── bin/
│   ├── testerman                 # Client entry point
│   └── testermanctl              # Server entry point
├── tests/
│   └── test_cli_integration.py   # Comprehensive tests
└── docs/
    └── PHASE4_CLI_TOOLS.md       # This file
```

### Client Architecture

**testerman.py** Components:

1. **ConfigManager**
   - Load/save config from `~/.testerman/config`
   - Support INI format
   - Method: `load()`, `save()`, `get()`, `set()`

2. **ApiClient**
   - Uses `urllib.request` (no external dependencies)
   - REST endpoint methods: submit_job, list_jobs, get_job_status, etc.
   - JSON request/response handling
   - Timeout support

3. **WebSocketClient**
   - Pure socket-based WebSocket implementation
   - Frame parsing and assembly
   - UTF-8 message support
   - Timeout and error handling

4. **OutputFormatter**
   - Table formatting with auto-sized columns
   - JSON pretty-printing
   - Extensible for CSV, YAML

5. **Commands**
   - Command implementations (cmd_job_submit, etc.)
   - Error handling with meaningful messages
   - Return proper exit codes

6. **main()**
   - argparse-based CLI parsing
   - Subcommand dispatching
   - Configuration management
   - Error handling

### Server Architecture

**testermanctl.py** Components:

1. **ServerConfig**
   - Load/save config from `/etc/testerman/testerman.conf`
   - Support INI format
   - Default values with override capability

2. **ServerManager**
   - Process lifecycle management (start/stop/restart)
   - PID file handling
   - Signal management (SIGTERM, SIGKILL)
   - Subprocess monitoring

3. **ServerMonitor**
   - Process status checking
   - Resource usage (memory, threads)
   - /proc file system integration
   - Status reporting

4. **Commands**
   - Command implementations (cmd_server_start, etc.)
   - Configuration display
   - Log tailing and following
   - Error handling

5. **main()**
   - argparse-based CLI parsing
   - Subcommand dispatching
   - Configuration loading
   - Error handling

### Communication Flow

**Client → Server (testerman → REST API)**:

```
User runs: testerman ats run test.py
           ↓
ConfigManager loads ~/.testerman/config
           ↓
ApiClient creates HTTP POST request
           ↓
urllib.request sends to http://server:8080/testerman/run/v1/jobs
           ↓
Server responds with job_id and status
           ↓
OutputFormatter displays result to user
```

**Live Log and State Streaming (WebSocket)**:

```
User runs: testerman job logs job_001 -w
           ↓
WebSocketClient subscribes to log events for job_001
           ↓
Client prints the current log snapshot, then new log events
           ↓
Ctrl+C or a terminal job state closes the connection gracefully
```

`testerman job watch job_001` uses the same event stream with a job-state
filter. It prints state transitions only and never prints log messages.
`testerman ats run <ats-file> -w` subscribes to both categories after submitting
the job and prints job states and logs in one stream. Use `-wl` to print only
the current log snapshot and subsequent log events, or `-wj` to print only job
state transitions. Both modes still stop on a terminal job state.

**Server Administration (testermanctl)**:

```
Admin runs: testermanctl server start
            ↓
ServerConfig loads /etc/testerman/testerman.conf
            ↓
ServerManager starts process via subprocess.Popen()
            ↓
Writes PID to /var/run/testerman/server.pid
            ↓
Waits for process to stabilize
            ↓
Returns success/failure to user
```

---

## Testing

Run the comprehensive test suite:

```bash
python3 -m pytest modernization/python3/tests/test_cli_integration.py -v

# Run specific test class
python3 -m pytest tests/test_cli_integration.py::TestClientCLI -v

# Run with coverage
python3 -m pytest tests/test_cli_integration.py --cov=cli
```

Test coverage includes:
- Configuration management (load, save, defaults)
- API client functionality (all endpoints)
- WebSocket client (connection, message handling)
- Command dispatch and argument parsing
- Error handling and edge cases
- Output formatting
- Process management

---

## Dependencies and Compatibility

### No External Dependencies

Both CLI tools use Python standard library only:
- `urllib.request` - HTTP client (instead of requests)
- `socket` - WebSocket implementation
- `subprocess` - Process management
- `argparse` - CLI parsing
- `configparser` - INI file handling
- `json` - JSON serialization
- `pathlib` - File path operations

### Python Version

Requires Python 3.8+ (for f-strings, type hints, etc.)

### Platform Support

- Linux: Full support (systemd integration available)
- macOS: Full support (no systemd)
- Windows: Partial support (process management differs)

---

## Security Considerations

1. **Configuration Files**
   - `~/.testerman/config` - User-readable (contains server URL, not credentials)
   - Create with `chmod 600` to restrict access
   - Support for separate credentials file

2. **Server Communication**
   - Use HTTPS/WSS in production
   - Support TLS certificate validation
   - Implement authentication/authorization at server level

3. **Log Access**
   - Server logs may contain sensitive information
   - Restrict `/var/log/testerman/` to admin users
   - Support log filtering/redaction

4. **Process Permissions**
   - testermanctl should run as root or testerman user
   - Restrict server process permissions
   - Use systemd security features (e.g., PrivateTmp, NoNewPrivileges)

---

## Future Enhancements

Phase 4.2 and beyond may include:

1. **Authentication**
   - API token support
   - Credentials file encryption
   - OAuth2 integration

2. **Advanced Features**
   - Job scheduling
   - Batch job submission
   - Test result comparison
   - Performance trending

3. **Output Formats**
   - CSV export
   - YAML output
   - XML support

4. **Monitoring**
   - Metrics export (Prometheus)
   - Health check endpoints
   - Performance profiling

5. **Automation**
   - Continuous integration plugins
   - Jenkins integration
   - GitLab CI/CD integration

---

## Troubleshooting

### testerman Command Not Found

```bash
# Add to PATH
export PATH="$PATH:/usr/local/bin"

# Or use full path
/usr/local/bin/testerman job list
```

### Connection Refused

```bash
# Check server is running
testermanctl status

# Check server URL configuration
testerman config show
testerman config set server.url http://correct-server:8080
```

### WebSocket Connection Failed

```bash
# Verify WebSocket port is open
telnet server 8080

# Check server logs
testermanctl logs --follow

# Look for WebSocket handler in server
```

### Permission Denied (testermanctl)

```bash
# testermanctl needs elevated privileges
sudo testermanctl server start

# Or run as testerman user
sudo -u testerman testermanctl status
```

### Log File Not Found

```bash
# Create log directory
sudo mkdir -p /var/log/testerman
sudo chown testerman:testerman /var/log/testerman
sudo chmod 755 /var/log/testerman
```

---

## Version Information

- **Phase**: Phase 4 (CLI Tools)
- **Sprint**: 4.1 (Client CLI), 4.2 (Server CLI)
- **Framework Version**: 4.0.0
- **Last Updated**: 2026-03-15

See PHASE4_CLI_DESIGN.md for detailed design specifications.
