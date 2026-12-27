#!/usr/bin/env make
# Modernization/python3 Makefile
# Development tasks and Docker image builds.

.PHONY: help pyenv-setup install-dev install-test lint check black black-check test test-cov test-unit test-integration test-all dev-run dev-start dev-restart dev-stop docker-build docker-rebuild clean

SHELL := /bin/bash
PYTHON := python3
VENV := .venv
DEV_ROOT := $(CURDIR)/.dev
DEV_DATA_DIR := $(DEV_ROOT)/data
DEV_RUN_DIR := $(DEV_ROOT)/run
DEV_PID_FILE := $(DEV_RUN_DIR)/server.pid
DEV_LOG_FILE := $(DEV_RUN_DIR)/server.log
DEV_PYTHON ?= $(VENV)/bin/python
DEV_HOST ?= 127.0.0.1
DEV_PORT ?= 8080
DOCKER_IMAGE ?= testerman:latest
DOCKERFILE ?= Dockerfile

help:
	@echo "Testerman Python 3 Modernization - Makefile Targets"
	@echo ""
	@echo "Development:"
	@echo "  pyenv-setup    - Setup Python 3.10+ virtual environment"
	@echo "  install-dev    - Install all development dependencies"
	@echo "  install-test   - Install test dependencies only"
	@echo "  dev-run        - Start dev server in foreground (Ctrl-C to stop)"
	@echo "  dev-start      - Start dev server in background"
	@echo "  dev-restart    - Restart background dev server"
	@echo "  dev-stop       - Stop background dev server"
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
	@echo "  test-all       - Run all checks and tests"
	@echo ""
	@echo "Docker:"
	@echo "  docker-build   - Build the Testerman Docker image"
	@echo "  docker-rebuild - Rebuild the Docker image without cache"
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

dev-run:
	@mkdir -p "$(DEV_DATA_DIR)" "$(DEV_RUN_DIR)"
	@echo "Starting dev server on $(DEV_HOST):$(DEV_PORT) (Ctrl-C to stop)"
	@TESTERMAN_DOCUMENT_ROOT="$(DEV_DATA_DIR)" TESTERMAN_VAR_ROOT="$(DEV_RUN_DIR)" "$(DEV_PYTHON)" core/TestermanServer.py --host "$(DEV_HOST)" --port "$(DEV_PORT)" --verbose

dev-start:
	@mkdir -p "$(DEV_DATA_DIR)" "$(DEV_RUN_DIR)"
	@if [ -f "$(DEV_PID_FILE)" ] && kill -0 "$$(cat "$(DEV_PID_FILE)")" 2>/dev/null; then \
		echo "Dev server already running (PID $$(cat "$(DEV_PID_FILE)"))"; \
		exit 0; \
	fi
	@rm -f "$(DEV_PID_FILE)"
	@nohup env TESTERMAN_DOCUMENT_ROOT="$(DEV_DATA_DIR)" TESTERMAN_VAR_ROOT="$(DEV_RUN_DIR)" "$(DEV_PYTHON)" core/TestermanServer.py --host "$(DEV_HOST)" --port "$(DEV_PORT)" --verbose >>"$(DEV_LOG_FILE)" 2>&1 & \
	echo $$! > "$(DEV_PID_FILE)"
	@echo "Started dev server on $(DEV_HOST):$(DEV_PORT) (PID $$(cat "$(DEV_PID_FILE)"))"
	@echo "Log: $(DEV_LOG_FILE)"

dev-restart: dev-stop
	@$(MAKE) --no-print-directory dev-start

dev-stop:
	@if [ -f "$(DEV_PID_FILE)" ]; then \
		pid="$$(cat "$(DEV_PID_FILE)")"; \
		if kill -0 "$$pid" 2>/dev/null; then \
			kill "$$pid"; \
			echo "Stopped dev server (PID $$pid)"; \
		else \
			echo "Removed stale dev server PID file"; \
		fi; \
		rm -f "$(DEV_PID_FILE)"; \
	else \
		echo "Dev server is not running"; \
	fi

docker-build:
	@echo "Building Docker image $(DOCKER_IMAGE)..."
	docker build -f "$(DOCKERFILE)" -t "$(DOCKER_IMAGE)" .

docker-rebuild:
	@echo "Rebuilding Docker image $(DOCKER_IMAGE) without cache..."
	docker build --no-cache -f "$(DOCKERFILE)" -t "$(DOCKER_IMAGE)" .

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
