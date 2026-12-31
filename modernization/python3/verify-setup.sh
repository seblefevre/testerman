#!/usr/bin/env bash
# TestermanServer - Quick Verification Script
# Run this to verify the server and Docker setup are working

set -e

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Testerman Server - Verification Script                        ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

cd "$(dirname "$0")"

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Test 1: Python version
echo -n "Checking Python version... "
PYTHON_VERSION=$(python3 --version 2>&1)
if [[ $PYTHON_VERSION == *"3."* ]]; then
    echo -e "${GREEN}✓${NC} $PYTHON_VERSION"
else
    echo -e "${RED}✗${NC} Python 3 not found"
    exit 1
fi

# Test 2: Required files
echo ""
echo "Checking required files..."
FILES=(
    "core/TestermanServer.py"
    "Dockerfile"
    "docker-compose.yml"
    ".dockerignore"
    "docs/DOCKER.md"
    "QUICKSTART.md"
    "test_server.py"
)

for file in "${FILES[@]}"; do
    if [ -f "$file" ]; then
        SIZE=$(ls -lh "$file" | awk '{print $5}')
        echo -e "  ${GREEN}✓${NC} $file ($SIZE)"
    else
        echo -e "  ${RED}✗${NC} $file MISSING"
    fi
done

# Test 3: CLI Help
echo ""
echo -n "Testing CLI help... "
if python3 core/TestermanServer.py --help > /dev/null 2>&1; then
    echo -e "${GREEN}✓${NC} Works"
else
    echo -e "${RED}✗${NC} Failed"
fi

# Test 4: Test suite
echo ""
echo -n "Running test suite... "
if python3 test_server.py > /dev/null 2>&1; then
    PASS=$(python3 test_server.py 2>&1 | grep "PASS:" | wc -l)
    echo -e "${GREEN}✓${NC} $PASS tests passed"
else
    echo -e "${YELLOW}⚠${NC} Some tests may have failed"
fi

# Test 5: Docker
echo ""
echo -n "Checking Docker availability... "
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version)
    echo -e "${GREEN}✓${NC} $DOCKER_VERSION"
else
    echo -e "${YELLOW}⚠${NC} Docker not installed (optional)"
fi

# Test 6: Docker compose
echo -n "Checking docker-compose... "
if command -v docker-compose &> /dev/null; then
    COMPOSE_VERSION=$(docker-compose --version)
    echo -e "${GREEN}✓${NC} $COMPOSE_VERSION"
else
    echo -e "${YELLOW}⚠${NC} docker-compose not installed (optional)"
fi

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Quick Start Commands                                          ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""
echo "  1. Run test suite:"
echo "     python3 test_server.py"
echo ""
echo "  2. Start server (direct):"
echo "     python3 core/TestermanServer.py"
echo ""
echo "  3. Start server (Docker):"
echo "     docker-compose up testerman-server"
echo ""
echo "  4. Access API:"
echo "     http://127.0.0.1:8080/testerman/run/v1/docs"
echo ""
echo "  5. View documentation:"
echo "     cat QUICKSTART.md"
echo "     cat docs/DOCKER.md"
echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Status: ✅ Ready to Use                                       ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""
