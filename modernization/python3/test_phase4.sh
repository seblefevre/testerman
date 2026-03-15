#!/bin/bash
# Quick test script for Phase 4 CLI tools
# Usage: ./test_phase4.sh [start|client|status|submit|list|logs]

set -e

BASE_DIR="/home/seb/Documents/dev/testerman/master/modernization/python3"
SERVER_HOST="127.0.0.1"
SERVER_PORT="8080"
SERVER_URL="http://$SERVER_HOST:$SERVER_PORT"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

function print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

function print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

function print_step() {
    echo -e "${YELLOW}» $1${NC}"
}

function setup_config() {
    print_step "Setting up client configuration..."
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
    print_success "Configuration created at ~/.testerman/config"
}

function create_sample_test() {
    print_step "Creating sample test file..."
    mkdir -p /tmp/testerman_tests
    cat > /tmp/testerman_tests/sample_test.py << 'EOF'
#!/usr/bin/env python3
"""Sample test for Testerman Phase 4 testing"""

def test_sample():
    """Simple test example"""
    print("Executing test_sample...")
    result = 2 + 2
    assert result == 4, f"Math error: {result} != 4"
    print("✓ Test passed!")
    return True

if __name__ == '__main__':
    test_sample()
EOF
    print_success "Sample test created at /tmp/testerman_tests/sample_test.py"
}

function start_server() {
    print_step "Starting TestermanServer on $SERVER_URL..."
    cd "$BASE_DIR"
    exec python3 core/TestermanServer.py --host $SERVER_HOST --port $SERVER_PORT --foreground
}

function test_server_status() {
    print_step "Testing server connectivity..."
    cd "$BASE_DIR"
    
    # Wait for server to start
    sleep 2
    
    # Test connection
    if python3 bin/testerman server status > /dev/null 2>&1; then
        print_success "Server is running and responding"
    else
        echo "ERROR: Server is not responding"
        exit 1
    fi
}

function submit_test() {
    print_step "Submitting sample test..."
    cd "$BASE_DIR"
    
    # Submit and capture job ID
    OUTPUT=$(python3 bin/testerman job submit /tmp/testerman_tests/sample_test.py --name "Phase 4 Test")
    echo "$OUTPUT"
    
    # Extract job ID (format: "Job ID: job_001")
    JOB_ID=$(echo "$OUTPUT" | grep "Job ID:" | awk '{print $NF}')
    
    if [ -z "$JOB_ID" ]; then
        echo "ERROR: Could not extract job ID"
        exit 1
    fi
    
    print_success "Test submitted with Job ID: $JOB_ID"
    echo "$JOB_ID"
}

function list_jobs() {
    print_step "Listing all jobs..."
    cd "$BASE_DIR"
    python3 bin/testerman job list
}

function get_job_logs() {
    JOB_ID=${1:-job_001}
    print_step "Retrieving logs for $JOB_ID..."
    cd "$BASE_DIR"
    python3 bin/testerman job logs "$JOB_ID"
}

function show_help() {
    cat << 'EOF'
Phase 4 CLI Tools - Quick Test Script

Usage: ./test_phase4.sh [COMMAND]

Commands:
  setup      - Setup configuration and sample test
  start      - Start the TestermanServer
  status     - Check if server is running
  submit     - Submit a sample test job
  list       - List all jobs
  logs [ID]  - Get logs for a job (default: job_001)
  full       - Run complete test sequence
  help       - Show this help message

Examples:
  # Terminal 1: Start server
  ./test_phase4.sh start

  # Terminal 2: Run tests
  ./test_phase4.sh setup
  ./test_phase4.sh submit
  ./test_phase4.sh list
  ./test_phase4.sh logs job_001

  # Or run everything at once in background
  ./test_phase4.sh full &

EOF
}

function run_full_test() {
    print_info "Running full Phase 4 test sequence"
    
    setup_config
    create_sample_test
    
    # Start server in background
    print_step "Starting server in background..."
    cd "$BASE_DIR"
    python3 core/TestermanServer.py --host $SERVER_HOST --port $SERVER_PORT &
    SERVER_PID=$!
    print_success "Server started with PID: $SERVER_PID"
    
    # Wait for server to start
    sleep 3
    
    # Run tests
    print_step "Running test sequence..."
    
    test_server_status
    print_success "Server connectivity check passed"
    
    JOB_ID=$(submit_test)
    
    # Wait for job to complete
    sleep 3
    
    list_jobs
    
    get_job_logs "$JOB_ID"
    
    # Cleanup
    print_step "Cleaning up..."
    kill $SERVER_PID 2>/dev/null || true
    
    print_success "Phase 4 test sequence completed!"
}

# Main
COMMAND=${1:-help}

case "$COMMAND" in
    setup)
        setup_config
        create_sample_test
        ;;
    start)
        setup_config
        create_sample_test
        start_server
        ;;
    status)
        test_server_status
        ;;
    submit)
        create_sample_test
        JOB_ID=$(submit_test)
        sleep 2
        echo ""
        print_step "Job details:"
        cd "$BASE_DIR"
        python3 bin/testerman job status "$JOB_ID"
        ;;
    list)
        cd "$BASE_DIR"
        list_jobs
        ;;
    logs)
        get_job_logs "$2"
        ;;
    full)
        run_full_test
        ;;
    help)
        show_help
        ;;
    *)
        echo "Unknown command: $COMMAND"
        show_help
        exit 1
        ;;
esac
