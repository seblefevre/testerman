# Quick Start: Running testerman with TestermanServer

## Setup (One-time)

```bash
cd /home/seb/Documents/dev/testerman/master/modernization/python3

# Create client config
mkdir -p ~/.testerman

cat > ~/.testerman/config << 'EOF'
[server]
url = http://127.0.0.1:8080
timeout = 30
api_version = v1

[client]
output_format = table
log_level = info
EOF

# Create a sample test file
mkdir -p /tmp/testerman_tests

cat > /tmp/testerman_tests/sample_test.py << 'EOF'
#!/usr/bin/env python3
"""Sample test for Testerman"""

def test_example():
    """Simple test example"""
    print("Running test_example...")
    result = 2 + 2
    assert result == 4, f"Expected 4, got {result}"
    print("Test passed!")

if __name__ == '__main__':
    test_example()
EOF
```

## Run (Two terminals)

### Terminal 1: Start the Server

```bash
cd /home/seb/Documents/dev/testerman/master/modernization/python3

python3 core/TestermanServer.py --host 127.0.0.1 --port 8080 --foreground
```

You should see:
```
2026-03-15 XX:XX:XX,XXX - TestermanServer - INFO - Testerman Server starting on 127.0.0.1:8080
2026-03-15 XX:XX:XX,XXX - TestermanServer - INFO - Endpoints available:
...
```

### Terminal 2: Use the Client

```bash
cd /home/seb/Documents/dev/testerman/master/modernization/python3

# Test the server is running
python3 bin/testerman server status

# Submit a test
python3 bin/testerman job submit /tmp/testerman_tests/sample_test.py --name "Sample Test"

# List jobs
python3 bin/testerman job list

# Get job status (replace job_id with actual ID from submit output)
python3 bin/testerman job status job_001

# View logs
python3 bin/testerman job logs job_001

# Watch logs in real-time
python3 bin/testerman job watch job_001
```

## Expected Output

### Server Status
```
Server Status
  Active: Yes
  Framework Version: 4.0.0
  
Statistics
  Total Tests: 1
  Passed: 1
  Failed: 0
  Success Rate: 100%

Supported Versions: ttcn3, legacy, 3.0, 3.1, 4.0
```

### Job List
```
ID      Name          Status     Duration  Verdict
────────────────────────────────────────────────────
job_001 Sample Test   COMPLETED  2.5s      PASS
```

### Job Logs
```
Test 'Sample Test' submitted successfully.
Job ID: job_001
Status: waiting
Created: 2026-03-15T18:XX:XX.XXXXXX

[2026-03-15T18:XX:XX.XXXXXX] Test execution started...
[2026-03-15T18:XX:XX.XXXXXX] Test execution completed.
Verdict: PASS
Duration: 2.5s
```

## Troubleshooting

### "Connection refused"
- Make sure server is running (Terminal 1)
- Check port 8080 is available: `lsof -i :8080`

### "Command not found: testerman"
- Use full path: `python3 bin/testerman`
- Or add alias: `alias testerman='python3 bin/testerman'`

### Server not responding
- Check firewall: `sudo ufw allow 8080`
- Verify config: `cat ~/.testerman/config`

## Features You Can Test

### Job Management
```bash
# Submit with parameters
python3 bin/testerman job submit test.py --param env=prod --param user=admin

# Filter by status
python3 bin/testerman job list --status completed

# Cancel a job
python3 bin/testerman job cancel job_001
```

### Configuration
```bash
# View current config
python3 bin/testerman config show

# Change server URL
python3 bin/testerman config set server.url http://other-server:8080

# Override on command line
python3 bin/testerman --server http://other:9000 job list
```

### Output Formats
```bash
# Table (default)
python3 bin/testerman job list

# JSON
python3 bin/testerman job list --json

# Pretty-printed
python3 bin/testerman --json job list
```

## Next Steps

1. **Test Core Feature ATS**: Create a proper TTCN-3 test and submit it
2. **Server Admin**: Try `testermanctl` for server management
3. **Integration**: Integrate TestermanServer with your actual test framework
4. **Production**: Deploy server and CLI tools to your environment

## Files Reference

- Server: `core/TestermanServer.py`
- Client CLI: `cli/testerman.py`
- Admin CLI: `cli/testermanctl.py`
- Config: `~/.testerman/config`
- Docs: `docs/PHASE4_CLI_TOOLS.md`
