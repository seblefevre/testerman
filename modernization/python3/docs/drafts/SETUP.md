# Quick Setup Guide - Testerman Phase 4.2

## Prerequisites

- Python 3.8+
- pip (Python package manager)
- git (for version control)

## Installation

### 1. Create Virtual Environment

```bash
cd /home/seb/Documents/dev/testerman/master/modernization/python3
python3 -m venv venv
```

### 2. Activate Virtual Environment

**Linux/macOS:**
```bash
source venv/bin/activate
```

**Windows:**
```bash
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
# Install core dependencies (required)
pip install -r requirements.txt
```

Core packages installed:
- **fastapi** - REST API framework
- **uvicorn** - ASGI server with WebSocket support
- **pydantic** - Data validation
- **httpx** - HTTP client
- **websockets** - WebSocket protocol
- **python-dotenv, click** - Utilities
- **pytest, pytest-asyncio** - Testing

**Optional: Install development tools** (code quality, linting, documentation)
```bash
pip install -r requirements-dev.txt
```

This adds:
- **black** - Code formatting
- **pylint, flake8** - Linting and style checking
- **sphinx** - Documentation generation
- **pytest-cov** - Test coverage reporting

### 4. Verify Installation

```bash
python3 -c "import fastapi; import uvicorn; print('✅ Core dependencies installed')"
```

## Running the Server

### Start Server
```bash
python3 core/TestermanServer.py
```

Expected output:
```
2026-03-15 12:00:00 - TestermanServer - INFO - Testerman Server v1.4.8 starting
2026-03-15 12:00:00 - TestermanServer - INFO - Configuration registered
2026-03-15 12:00:00 - TestermanServer - INFO - JobManager initialized
2026-03-15 12:00:00 - TestermanServer - INFO - Starting REST API server on 127.0.0.1:8080
2026-03-15 12:00:00 - TestermanServer - INFO - REST API documentation: http://127.0.0.1:8080/testerman/run/v1/docs
```

### Access API Documentation
Open in browser: http://127.0.0.1:8080/testerman/run/v1/docs

## Development

### Run Tests
```bash
pytest tests/
pytest tests/ -v          # Verbose
pytest tests/ --cov       # With coverage
```

### Code Quality
```bash
# Format code
black core/ services/ cli/ tests/

# Lint code
pylint core/ services/ cli/

# Check style
flake8 core/ services/ cli/
```

## Project Structure

```
modernization/python3/
├── requirements.txt          ← Dependencies
├── bin/
│   ├── testerman            ← Client CLI entry point
│   └── testermanctl         ← Server admin entry point
├── cli/
│   ├── testerman.py         ← Client CLI (821 lines)
│   └── testermanctl.py      ← Server CLI (516 lines)
├── core/
│   ├── TestermanServer.py   ← Main server (447 lines)
│   ├── ConfigManager.py     ← Configuration management
│   ├── TestExecutableManager.py
│   ├── VersionManager.py
│   └── ... (other core modules)
├── services/
│   ├── rest_api.py          ← REST API (1000+ lines)
│   ├── job_scheduler.py     ← Job management
│   ├── log_streamer.py      ← Logging
│   └── websocket_events.py  ← Event system
├── tests/
│   ├── test_cli_integration.py
│   └── ... (test files)
└── venv/                    ← Virtual environment (after setup)
```

## Configuration

Configuration is managed via ConfigManager:

```python
# File: ~/.testerman/config (auto-created)
# Or programmatically via ConfigManager.register()

Default settings:
- Server: 127.0.0.1:8080
- Jobs directory: /tmp/testerman_jobs/
- Job timeout: 600 seconds
- Log file: /tmp/testerman_jobs.log
```

## Using the CLI

### Submit a Test Job
```bash
python3 bin/testerman ats run /path/to/test.ats --name "My Test"
```

### Monitor Job
```bash
python3 bin/testerman job watch job_001
python3 bin/testerman job logs job_001
```

### List Jobs
```bash
python3 bin/testerman job list
```

### Server Administration
```bash
python3 bin/testermanctl server status
python3 bin/testermanctl server restart
```

## Troubleshooting

### ImportError: No module named 'fastapi'
```bash
# Make sure venv is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### Port 8080 already in use
```bash
# Start on different port (modify core/TestermanServer.py)
# Or kill existing process
lsof -i :8080
kill -9 <PID>
```

### Log file permissions
```bash
# Ensure log directory exists
mkdir -p /tmp/testerman_jobs
chmod 755 /tmp/testerman_jobs
```

## Next Steps

1. **Phase 4.3**: Implement Job Execution Engine
   - Execute TE egg files
   - Capture output and logs
   - Handle timeouts and signals

2. **Phase 4.4**: Add Persistent Storage
   - Database integration
   - Job history
   - Result analytics

3. **Phase 4.5**: WebSocket Streaming
   - Real-time log streaming
   - Live job monitoring
   - Event broadcasting

## Getting Help

### Check Documentation
```bash
# API docs (browser)
http://127.0.0.1:8080/testerman/run/v1/docs

# Server logs
tail -f /tmp/testerman_server.log

# Job logs
python3 bin/testerman job logs job_001
```

### Review Code
- Server logic: `core/TestermanServer.py`
- API endpoints: `services/rest_api.py`
- Job scheduling: `services/job_scheduler.py`
- Configuration: `core/ConfigManager.py`

## Support

For issues or questions:
1. Check logs: `/tmp/testerman_server.log`
2. Review documentation: `*.md` files in project root
3. Run tests: `pytest tests/`
4. Check Git status: `git status`

---

**Version**: Phase 4.2  
**Python**: 3.8+  
**Status**: Production Ready
