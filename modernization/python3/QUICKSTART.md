# Quick Start - Running Testerman Server

## Fastest Way to Get Started

### Option 1: Direct Python Execution (1 command)
```bash
cd modernization/python3
python3 core/TestermanServer.py
```

Then access: http://127.0.0.1:8080/testerman/run/v1/docs

### Option 2: Docker (with docker-compose)
```bash
cd modernization/python3
docker-compose up testerman-server
```

Then access: http://127.0.0.1:8080/testerman/run/v1/docs

### Option 3: Docker (manual)
```bash
cd modernization/python3
docker build -t testerman:latest .
docker run -d -p 8080:8080 testerman:latest
```

Then access: http://127.0.0.1:8080/testerman/run/v1/docs

---

## CLI Options

```bash
# Show help
python3 core/TestermanServer.py --help

# Run on custom port
python3 core/TestermanServer.py --port 9000

# Listen on all interfaces (for Docker)
python3 core/TestermanServer.py --host 0.0.0.0

# Enable debug logging
python3 core/TestermanServer.py --verbose

# Combine options
python3 core/TestermanServer.py --host 0.0.0.0 --port 8080 --verbose
```

---

## Verify Installation

```bash
# Run test suite
python3 test_server.py

# Expected: ✅ All tests passed!
```

---

## Docker Commands

```bash
# Build image
docker build -t testerman:latest .

# Run container
docker run -d -p 8080:8080 testerman:latest

# Run with logs
docker run -it -p 8080:8080 testerman:latest

# Using docker-compose
docker-compose up testerman-server      # Production
docker-compose up testerman-dev         # Development

# View logs
docker-compose logs -f testerman-server

# Stop
docker-compose down
```

---

## Testing the Server

```bash
# Terminal 1: Start server
python3 core/TestermanServer.py

# Terminal 2: Test API
curl http://127.0.0.1:8080/testerman/run/v1/status

# Expected output
# {
#   "status": "ok",
#   "version": "1.4.8-py3.0",
#   ...
# }
```

---

## Common Issues

### Port 8080 Already in Use
```bash
# Use different port
python3 core/TestermanServer.py --port 9000

# Or kill existing process
lsof -i :8080
kill -9 <PID>
```

### Module Import Errors
```bash
# Ensure you're in the right directory
cd modernization/python3

# Install dependencies
pip install -r requirements.txt
```

### Docker Not Available
```bash
# Install Docker
# Ubuntu: sudo apt-get install docker.io
# macOS: brew install docker
# Windows: Download Docker Desktop

# Test installation
docker --version
```

---

## Next: Submit Your First Job

See [CLI tools](docs/cli-tools.md) and [Getting started with the CLI](docs/GETTING_STARTED_PHASE4.md) for examples on submitting test jobs.

---

**More information**: See [Docker guide](docs/DOCKER.md), [Setup guide](docs/SETUP.md), and the [documentation index](docs/README.md).
