#!/usr/bin/env make
# Modernization/python3 Makefile
# Minimal setup for running tests and development tasks locally

.PHONY: help install-dev install-test lint check test test-cov mypy black clean pyenv-setup

SHELL := /bin/bash
PYTHON := python3
VENV := .venv

help:
	@echo "Testerman Python 3 Modernization - Makefile Targets"
	@echo ""
	@echo "Development:"
	@echo "  pyenv-setup    - Setup Python 3.10+ virtual environment"
	@echo "  install-dev    - Install all development dependencies"
	@echo "  install-test   - Install test dependencies only"
	@echo ""
	@echo "Code Quality:"
	@echo "  lint           - Run flake8 linter"
	@echo "  check          - Run mypy type checking"
	@echo "  black          - Run black code formatter (format)"
	@echo "  black-check    - Check if files are formatted"
	@echo ""
	@echo "Testing:"
	@echo "  test           - Run pytest test suite"
	@echo "  test-cov       - Run tests with coverage report"
	@echo "  test-unit      - Run unit tests only (no integration)"
	@echo "  test-integration - Run integration tests only"
	@echo ""
	@echo "Phase 3 (REST API):"
	@echo "  run-rest-api   - Start FastAPI REST server (dev mode)"
	@echo "  run-rest-prod  - Start FastAPI REST server (production)"
	@echo "  test-rest      - Run REST API endpoint tests"
	@echo ""
	@echo "Phase 3B (WebSocket & Events):"
	@echo "  run-scheduler     - Start job scheduler (background)"
	@echo "  run-executor      - Start test executor (background)"
	@echo "  test-websocket    - Run WebSocket integration tests"
	@echo "  load-test-websocket - Run WebSocket load tests"
	@echo "  phase3b           - Run all Phase 3B tests"
	@echo ""
	@echo "Phase 4 (Core TTCN3 Execution):"
	@echo "  test-ttcn3        - Run TTCN3 core tests (lexer, parser, types)"
	@echo "  test-tl           - Run Tl (logging) interface tests"
	@echo "  test-ti           - Run Ti (test info) interface tests"
	@echo "  test-phase4       - Run all Phase 4 core tests"
	@echo "  test-phase4-integration - Run Phase 4 integration tests"
	@echo "  phase4            - Full Phase 4 test and build suite"
	@echo ""
	@echo "Utilities:"
	@echo "  clean          - Remove cache and build artifacts"

pyenv-setup:
	@echo "Setting up virtual environment with Python 3..."
	@if [ ! -d "$(VENV)" ]; then \
		$(PYTHON) -m venv $(VENV); \
		echo "Created virtual environment at $(VENV)"; \
	else \
		echo "Virtual environment already exists at $(VENV)"; \
	fi
	@echo "Activating virtual environment..."
	@source $(VENV)/bin/activate; pip install --upgrade pip setuptools wheel

install-dev: pyenv-setup
	@echo "Installing development dependencies..."
	@source $(VENV)/bin/activate; pip install -e ".[dev]"

install-test: pyenv-setup
	@echo "Installing test dependencies only..."
	@source $(VENV)/bin/activate; pip install -e ".[dev]"

lint:
	@echo "Running flake8 linter..."
	@source $(VENV)/bin/activate; flake8 core/ tests/ --max-line-length=100

check:
	@echo "Running mypy type checking..."
	@source $(VENV)/bin/activate; mypy core/

black:
	@echo "Running black formatter..."
	@source $(VENV)/bin/activate; black core/ tests/

black-check:
	@echo "Checking if files are properly formatted..."
	@source $(VENV)/bin/activate; black --check core/ tests/

test:
	@echo "Running pytest test suite..."
	@source $(VENV)/bin/activate; pytest tests/ -v

test-cov:
	@echo "Running pytest with coverage..."
	@source $(VENV)/bin/activate; pytest tests/ -v --cov=core --cov-report=html

test-unit:
	@echo "Running unit tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/ -v

test-integration:
	@echo "Running integration tests..."
	@source $(VENV)/bin/activate; pytest tests/integration/ -v

run-rest-api:
	@echo "Starting FastAPI REST Server (development mode)..."
	@source $(VENV)/bin/activate; python -m uvicorn services.rest_api:app --reload --host 0.0.0.0 --port 8080

run-rest-prod:
	@echo "Starting FastAPI REST Server (production mode)..."
	@source $(VENV)/bin/activate; python -m uvicorn services.rest_api:app --host 0.0.0.0 --port 8080 --workers 4

test-rest:
	@echo "Running REST API endpoint tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_rest_api.py -v

run-scheduler:
	@echo "Starting Job Scheduler (background)..."
	@source $(VENV)/bin/activate; python -m services.job_scheduler

run-executor:
	@echo "Starting Test Executor (background)..."
	@source $(VENV)/bin/activate; python -m services.test_executor

test-websocket:
	@echo "Running WebSocket integration tests..."
	@source $(VENV)/bin/activate; pytest tests/integration/test_websocket_integration.py -v -s

load-test-websocket:
	@echo "Running WebSocket load tests..."
	@source $(VENV)/bin/activate; pytest tests/load/test_websocket_load.py -v -s

phase3b:
	@echo "Running Phase 3B test suite..."
	@source $(VENV)/bin/activate; pytest tests/ -k "websocket or scheduler or log_streamer or rate_limit" -v

test-ttcn3:
	@echo "Running TTCN3 core tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestTTCN3Lexer -v
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestTypeSystem -v
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestTTCN3Parser -v

test-tl:
	@echo "Running Tl (logging) interface tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestTlLogger -v

test-ti:
	@echo "Running Ti (test info) interface tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestTiInterface -v

test-phase4:
	@echo "Running all Phase 4 unit tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py -v

test-phase4-integration:
	@echo "Running Phase 4 integration tests..."
	@source $(VENV)/bin/activate; pytest tests/unit/test_phase4_core.py::TestPhase4Integration -v

phase4: test-phase4 test-phase4-integration
	@echo "Phase 4 test suite complete!"

clean:
	@rm -rf .pytest_cache .coverage htmlcov .mypy_cache
	@rm -rf build dist *.egg-info
	@find core/ -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find core/ -name "*.pyc" -delete 2>/dev/null || true
	@find tests/ -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find tests/ -name "*.pyc" -delete 2>/dev/null || true
	@echo "Clean complete"

test-all: lint check black-check test
	@echo "All checks passed!"
