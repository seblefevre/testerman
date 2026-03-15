# Phase 4 CLI Quick Reference

## Installation

```bash
# Copy CLI tools to system PATH
sudo cp modernization/python3/bin/testerman /usr/local/bin/
sudo cp modernization/python3/bin/testermanctl /usr/local/bin/

# Make executable
sudo chmod +x /usr/local/bin/testerman /usr/local/bin/testermanctl

# Create directories
mkdir -p ~/.testerman
sudo mkdir -p /var/log/testerman /var/run/testerman
```

## Client CLI (testerman) - For Users

### Basic Commands

```bash
# Show help
testerman --help
testerman job --help

# Submit a test
testerman job submit tests/smoke_test.py
testerman job submit tests/smoke_test.py --name "My Test Run"

# List jobs
testerman job list
testerman job list --status running
testerman job list --limit 50

# Check status
testerman job status job_001

# View logs
testerman job logs job_001

# Watch live logs
testerman job watch job_001

# Cancel job
testerman job cancel job_001
```

### Configuration

```bash
# Show config
testerman config show

# Update config
testerman config set server.url http://other-server:8080
testerman config set client.output_format json

# Edit config directly
nano ~/.testerman/config
```

### Server Operations

```bash
# Check server health
testerman server status
```

### Output Options

```bash
# Default: table format
testerman job list

# JSON format
testerman job list --json

# Override server URL
testerman --server http://other:8080 job list
```

## Server CLI (testermanctl) - For Admins

### Server Control

```bash
# Start server
testermanctl server start

# Start in foreground (debugging)
testermanctl server start --foreground

# Stop server gracefully
testermanctl server stop

# Force stop
testermanctl server stop --force

# Restart
testermanctl server restart
```

### Server Status

```bash
# Quick status
testermanctl server status

# Full status with config
testermanctl status
```

### Logs

```bash
# View last 50 lines
testermanctl logs

# View last 100 lines
testermanctl logs -n 100

# Follow logs (tail -f)
testermanctl logs --follow
```

### Configuration

```bash
# Show server config
testermanctl config show

# Edit directly
sudo nano /etc/testerman/testerman.conf
```

## Configuration Files

### Client Config (~/.testerman/config)

```ini
[server]
url = http://localhost:8080
timeout = 30
api_version = v1

[client]
output_format = table
log_level = info
verbosity = 1
```

### Server Config (/etc/testerman/testerman.conf)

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

## Exit Codes

```
0   - Success
1   - General error
2   - Invalid arguments
4   - Connection error
5   - Timeout
130 - Interrupted (Ctrl+C)
```

## Common Tasks

### Submit a test with parameters

```bash
testerman job submit tests/test.py \
  --name "Production Test" \
  --param env=prod \
  --param user=admin
```

### Monitor test execution

```bash
# In terminal 1: submit
testerman job submit tests/test.py

# In terminal 2: watch logs
testerman job watch job_001
```

### Check all running jobs

```bash
testerman job list --status running
```

### View test results

```bash
testerman job status job_001
testerman job logs job_001
```

### Restart server

```bash
sudo testermanctl server restart
```

### Check server resources

```bash
testermanctl status
```

### Follow server logs

```bash
sudo testermanctl logs --follow
```

## Troubleshooting

### "Connection refused"
- Check server is running: `testermanctl status`
- Check URL: `testerman config show`
- Check port: `netstat -tlnp | grep 8080`

### "Command not found"
- Add to PATH: `export PATH=$PATH:/usr/local/bin`
- Or use full path: `/usr/local/bin/testerman job list`

### "Permission denied" (testermanctl)
- Use sudo: `sudo testermanctl server start`
- Or login as testerman user

### WebSocket connection failed
- Check firewall rules
- Check server logs: `testermanctl logs`
- Verify WebSocket is enabled on server

## File Locations

```
Installation:
  /usr/local/bin/testerman
  /usr/local/bin/testermanctl

Configuration:
  ~/.testerman/config                    (user config)
  /etc/testerman/testerman.conf         (server config)

Runtime:
  /var/run/testerman/server.pid         (server PID)
  /var/log/testerman/server.log         (server logs)

Data:
  /var/lib/testerman/archives/          (test archives)
  /var/lib/testerman/documents/         (test documents)
```

## Getting Help

```bash
# General help
testerman --help
testermanctl --help

# Command-specific help
testerman job --help
testerman job submit --help
testermanctl server --help

# Full documentation
man testerman
man testermanctl
```

## Environment Variables

```bash
# Override config file location
export TESTERMAN_CONFIG=/path/to/config

# Override server URL
export TESTERMAN_SERVER=http://other:8080
```

## Integration Examples

### With Cron (regular test runs)

```bash
# Run test daily at midnight
0 0 * * * /usr/local/bin/testerman job submit /tests/daily.py --name "Daily Tests"
```

### With Jenkins

```bash
# In Jenkins job
/usr/local/bin/testerman job submit $WORKSPACE/tests.py \
  --name "Build $BUILD_NUMBER" \
  --param branch=$GIT_BRANCH
```

### With GitLab CI

```yaml
test:
  script:
    - testerman job submit ./tests/regression.py --name "Pipeline $CI_PIPELINE_ID"
    - sleep 5
    - testerman job list --status running
```

---

For complete documentation, see:
- [PHASE4_CLI_TOOLS.md](PHASE4_CLI_TOOLS.md) - Comprehensive guide
- [PHASE4_CLI_DESIGN.md](PHASE4_CLI_DESIGN.md) - Architecture & design
- [PHASE4_IMPLEMENTATION.md](PHASE4_IMPLEMENTATION.md) - Implementation details
