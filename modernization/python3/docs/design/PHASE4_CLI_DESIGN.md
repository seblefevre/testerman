# Phase 4: CLI Tools & Client Infrastructure

**Status**: Planning  
**Date**: March 15, 2026  
**Focus**: Two complementary CLI tools for different audiences

---

## Overview

Phase 4 introduces two specialized CLI applications:

1. **`testerman`** - Client-side tool (end-users, remote)
   - Submit and manage test jobs
   - Query test information and results
   - Monitor server health
   - Watch live logs via WebSocket

2. **`testermanctl`** - Server-side tool (administrators, local)
   - Manage Testerman server (start/stop)
   - Monitor server health and status
   - Configure server settings
   - View server logs and statistics

---

## Architecture

```
Remote Client (User)
    ↓
    └─→ [testerman CLI]
         ├─→ REST API (HTTP)
         │   ├── Submit jobs
         │   ├── Query results
         │   ├── Server status
         │   └── Test metadata
         │
         └─→ WebSocket (WS)
             └── Watch live logs
                 (for running jobs)

Local Server (Administrator)
    ↓
    └─→ [testermanctl CLI]
         ├── Process management
         │   ├── Start server
         │   ├── Stop server
         │   └── Restart server
         │
         ├── Direct API calls
         │   └── No HTTP overhead
         │
         ├── File system access
         │   ├── Job archives
         │   ├── Config files
         │   └── Log files
         │
         └── System integration
             ├── systemd
             ├── Docker
             └── Direct execution
```

---

## Tool 1: `testerman` (Client-side)

### Purpose
Remote command-line client for interacting with Testerman server. End-users use this to submit tests, query results, and monitor execution.

### Location
```
bin/testerman  (symlink to modernization/python3/bin/testerman.py)
modernization/python3/bin/testerman.py
modernization/python3/bin/testerman_cli/
```

### Commands

#### Job Management
```bash
testerman ats run <ats-file>
    --name "Test name"
    --param KEY=VALUE
    --selected-groups GROUP1,GROUP2
    --dry-run (validate but don't run)

testerman job list
    --status [waiting|running|completed|error]
    --limit 10
    --sort [id|name|date|status]

testerman job status <job-id>
testerman job info <job-id>          # Detailed info
testerman job logs <job-id>          # Complete logs
testerman job watch <job-id>         # Live logs (WebSocket)
testerman job cancel <job-id>
testerman job pause <job-id>
testerman job resume <job-id>
testerman job delete <job-id>
```

#### ATS Management
```bash
testerman ats validate <file>        # Check format
testerman ats detect <file>          # Detect version
testerman ats metadata <file>        # Extract metadata
testerman ats migrate <file>         # Legacy → v3
```

#### Server Operations
```bash
testerman server status              # Health check
testerman server info                # Server info & stats
testerman server config              # Show config
testerman version                    # CLI version
testerman help                       # Help
```

#### Configuration
```bash
testerman config set
    SERVER_URL "http://localhost:8080"
    API_KEY "token-here"
    DEFAULT_TIMEOUT 300
    LOG_LEVEL DEBUG

testerman config get [KEY]
testerman config list
testerman config reset
```

### Implementation Details

**Architecture**:
```python
# testerman_cli/
├── __init__.py
├── main.py                    # Entry point
├── config.py                  # Configuration management
├── api.py                     # REST API client
├── websocket.py               # WebSocket client
├── commands/
│   ├── __init__.py
│   ├── job.py                 # Job commands
│   ├── ats.py                 # ATS commands
│   ├── server.py              # Server commands
│   └── config.py              # Config commands
└── utils.py                   # Helpers (table formatting, etc)
```

**Key Classes**:
```python
class TestermanClient:
    """Main client for REST API communication"""
    - submit_job(ats_source, params)
    - get_job_status(job_id)
    - get_job_logs(job_id)
    - cancel_job(job_id)
    - list_jobs(filters)
    - server_status()

class WebSocketClient:
    """WebSocket client for live logs"""
    - connect(url)
    - watch_logs(job_id, callback)
    - disconnect()

class ConfigManager:
    """Local configuration"""
    - load()
    - save()
    - get(key)
    - set(key, value)
```

**Output Formats**:
- Human-readable tables (default)
- JSON (`--json`)
- CSV (`--csv`)
- YAML (`--yaml`)

**Configuration Files**:
```
~/.testerman/config          # User config
~/.testerman/credentials     # API tokens (restricted)
~/.testerman/cache/          # Cached data
```

### Examples

```bash
# Submit a test
$ testerman ats run tests/my_test.py --name "Smoke Test"
Job ID: job_001
Status: waiting

# Watch execution
$ testerman job watch job_001
[2026-03-15 10:30:45] Starting test execution...
[2026-03-15 10:30:46] Port P_Main opened
[2026-03-15 10:30:47] Sending message...
[2026-03-15 10:30:48] Verdict: PASS
Test completed in 3.2s

# List jobs
$ testerman job list --status completed
ID        Name           Duration  Verdict
────────────────────────────────────
job_001   Smoke Test     3.2s      PASS
job_002   Critical Test  12.5s     FAIL
job_003   Perf Test      45.3s     PASS

# Live logs
$ testerman job logs job_001
[2026-03-15 10:30:45] INFO: Starting test execution...
```

---

## Tool 2: `testermanctl` (Server-side)

### Purpose
Local command-line administration tool for managing Testerman server. Server administrators use this for operations, configuration, and monitoring.

### Location
```
bin/testermanctl (symlink to modernization/python3/bin/testermanctl.py)
modernization/python3/bin/testermanctl.py
modernization/python3/bin/testermanctl_cli/
```

### Commands

#### Server Lifecycle
```bash
testermanctl server start              # Start server
    --config /etc/testerman/testerman.conf
    --log-level DEBUG
    --foreground                       # Don't daemonize

testermanctl server stop               # Graceful shutdown
testermanctl server restart            # Stop & start
testermanctl server status             # Is it running?
testermanctl server reload             # Reload config
```

#### Server Monitoring
```bash
testermanctl status                    # Full status
    ├── Server state (running/stopped)
    ├── Uptime
    ├── Memory usage
    ├── CPU usage
    └── Job queue stats

testermanctl info                      # Server information
testermanctl logs [--follow]           # Server logs
testermanctl stats                     # Aggregated stats
testermanctl health                    # Health check
```

#### Configuration
```bash
testermanctl config show               # Display config
testermanctl config validate           # Check config validity
testermanctl config set KEY VALUE      # Update setting
testermanctl config reset              # Reset to defaults
```

#### Maintenance
```bash
testermanctl cache clear               # Clear caches
testermanctl job cleanup               # Remove old jobs
testermanctl db backup                 # Backup database
testermanctl migrate                   # Database migrations
```

#### Debugging
```bash
testermanctl debug enable/disable
testermanctl trace start/stop
testermanctl profile start/stop
```

### Implementation Details

**Architecture**:
```python
# testermanctl_cli/
├── __init__.py
├── main.py                    # Entry point
├── server.py                  # Server control
├── api.py                     # Direct API access (local)
├── monitor.py                 # System monitoring
├── config.py                  # Server config management
├── commands/
│   ├── __init__.py
│   ├── lifecycle.py           # start/stop/restart
│   ├── monitoring.py          # status/logs/stats
│   ├── config.py              # Configuration
│   └── maintenance.py         # Cleanup/maintenance
└── utils.py                   # Helpers
```

**Key Classes**:
```python
class ServerManager:
    """Server process management"""
    - start()
    - stop()
    - restart()
    - is_running()
    - get_pid()

class LocalApiClient:
    """Direct API access (no HTTP)"""
    - get_status()
    - get_jobs()
    - cancel_job(job_id)
    - get_logs(job_id)

class ServerMonitor:
    """System monitoring"""
    - get_cpu_usage()
    - get_memory_usage()
    - get_uptime()
    - get_job_stats()

class ConfigManager:
    """Server configuration"""
    - load()
    - validate()
    - save()
```

**Exit Codes**:
```python
0    - Success
1    - General error
2    - Configuration error
3    - Server not running
4    - Permission denied
5    - Database error
```

### Examples

```bash
# Start server
$ testermanctl server start
Starting Testerman server...
Server started on PID 12345
Listening on 0.0.0.0:8080

# Check status
$ testermanctl status
Server Status:
  State: running
  PID: 12345
  Uptime: 5 days 3 hours
  
Performance:
  CPU: 2.3%
  Memory: 145 MB
  
Queue:
  Waiting: 3
  Running: 1
  Completed: 156

# Watch logs
$ testermanctl logs --follow
[2026-03-15 10:30:45] Server started
[2026-03-15 10:30:46] Listening on 0.0.0.0:8080
[2026-03-15 10:30:47] Job job_001 started
[2026-03-15 10:30:48] Job job_001 completed: PASS

# View stats
$ testermanctl stats
Jobs Completed: 1543
  Passed: 1201 (77.9%)
  Failed: 234 (15.2%)
  Errors: 108 (7.0%)

Average Duration: 8.3s
Peak Memory: 2.1 GB
Uptime: 25 days 14 hours
```

---

## Communication Protocol

### REST API (testerman → Server)

**Base URL**: `http://server:8080/testerman/run/v1`

#### Job Submission
```http
POST /jobs
Content-Type: application/json

{
    "name": "MyTest",
    "ats_source": "base64-encoded",
    "parameters": {...},
    "selected_groups": ["smoke", "critical"]
}

Response:
{
    "job_id": "job_001",
    "status": "waiting",
    "created_at": "2026-03-15T10:30:45Z"
}
```

#### Job Query
```http
GET /jobs/job_001
GET /jobs?status=running
GET /jobs/job_001/logs
```

#### Server Status
```http
GET /status
GET /health
```

### WebSocket (testerman → Server)

**URL**: `ws://server:8080/ws/jobs/job_001/logs`

**Messages**:
```json
{
    "type": "log",
    "timestamp": "2026-03-15T10:30:45Z",
    "level": "INFO",
    "message": "Test started"
}

{
    "type": "status",
    "status": "running",
    "progress": 0.5
}

{
    "type": "verdict",
    "verdict": "pass",
    "reason": "All checks passed"
}

{
    "type": "complete",
    "duration": 3.2,
    "verdict": "pass"
}
```

---

## Configuration

### testerman (Client)

**File**: `~/.testerman/config`
```ini
[server]
url = http://localhost:8080
api_key = optional-token

[defaults]
timeout = 300
output_format = table
verbosity = info

[cache]
enabled = true
ttl = 3600
```

### testermanctl (Server)

**File**: `/etc/testerman/testerman.conf` (or environment)
```ini
[server]
host = 0.0.0.0
port = 8080
workers = 4

[database]
url = sqlite:///var/lib/testerman/db.sqlite

[logging]
level = INFO
file = /var/log/testerman/server.log

[paths]
archive_root = /var/lib/testerman/archives
plugins_dir = /usr/lib/testerman/plugins
```

---

## Implementation Plan

### Sprint 4.1: Client CLI Foundation
1. Create `testerman` CLI framework
2. Implement REST API client
3. Basic job commands (submit, list, status)
4. Configuration management
5. Output formatting

### Sprint 4.2: Client Advanced Features
1. WebSocket client for live logs
2. ATS validation/metadata commands
3. Server commands
4. Interactive prompts and autocomplete

### Sprint 4.3: Server CLI & Integration
1. Create `testermanctl` CLI framework
2. Server lifecycle management (start/stop)
3. Status and monitoring commands
4. Integration with REST API
5. Testing and documentation

---

## Dependencies

### testerman (Client)
- requests (HTTP client) - WAIT, no external deps!
- Use urllib instead
- json (built-in)
- argparse (built-in)
- configparser (built-in)
- websocket-client → or built-in?

### testermanctl (Server)
- Direct Python imports (no external)
- subprocess (built-in)
- psutil → use os/sys instead
- Pure stdlib only

---

## File Structure

```
modernization/python3/
├── bin/
│   ├── testerman                        (symlink)
│   ├── testermanctl                     (symlink)
│   ├── testerman.py                     ← NEW entry point
│   └── testermanctl.py                  ← NEW entry point
│
├── cli/
│   ├── testerman_client.py              ← NEW client framework
│   ├── testermanctl_server.py           ← NEW server framework
│   │
│   ├── testerman_commands/
│   │   ├── __init__.py
│   │   ├── job.py
│   │   ├── ats.py
│   │   ├── server.py
│   │   └── config.py
│   │
│   ├── testermanctl_commands/
│   │   ├── __init__.py
│   │   ├── lifecycle.py
│   │   ├── monitoring.py
│   │   ├── config.py
│   │   └── maintenance.py
│   │
│   └── common/
│       ├── __init__.py
│       ├── api_client.py
│       ├── websocket_client.py
│       ├── config.py
│       └── formatters.py
```

---

## Success Criteria

### testerman (Client)
- [x] Submit jobs via CLI
- [x] Query job status and results
- [x] Watch live logs via WebSocket
- [x] Format output (table, JSON, CSV, YAML)
- [x] Configuration management
- [x] Help and documentation
- [x] Error handling and reporting

### testermanctl (Server)
- [x] Start/stop/restart server
- [x] Display server status and health
- [x] View server logs
- [x] Configuration management
- [x] Maintenance operations
- [x] Integration with systemd
- [x] Exit codes for scripting

### Testing
- [x] Unit tests for both CLIs
- [x] Integration tests with real server
- [x] End-to-end scenarios

---

## Next Steps

1. **Phase 4.1**: Implement `testerman` client CLI
2. **Phase 4.2**: Add WebSocket support and advanced features
3. **Phase 4.3**: Implement `testermanctl` server CLI
4. **Phase 4.4**: Full integration testing
5. **Phase 4.5**: Documentation and examples

---

**Status**: Ready for implementation  
**Target Completion**: 2026 Q2-Q3
