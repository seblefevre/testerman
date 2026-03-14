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

clean:
	@echo "Cleaning up cache and artifacts..."
	@rm -rf .pytest_cache .coverage htmlcov .mypy_cache
	@rm -rf build dist *.egg-info
	@find core/ -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find core/ -name "*.pyc" -delete 2>/dev/null || true
	@find tests/ -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	@find tests/ -name "*.pyc" -delete 2>/dev/null || true
	@echo "Clean complete"

test-all: lint check black-check test
	@echo "All checks passed!"
