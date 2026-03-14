# Testerman Python 3 Port — Core Modules

This directory contains the Python 3 port of Testerman's core modules, excluding web clients, GUI, probes, and agents.

## Structure

```
.
├── Makefile                 # Pythonic build/test targets
├── pyproject.toml           # Modern Python project configuration
├── core/                    # Core Python 3 modules
│   ├── __init__.py
│   ├── Tools.py            # Utility functions
│   ├── Versions.py         # Version information
│   ├── ConfigManager.py    # Configuration management
│   └── ...
├── tests/                  # Unit and integration tests
│   ├── unit/               # Unit tests
│   ├── integration/        # Integration tests
│   └── conftest.py         # pytest configuration
└── README.md
```

## Quick Start

### Setup

```bash
# Create and activate virtual environment (optional but recommended)
make pyenv-setup
source .venv/bin/activate

# Install all development dependencies
make install-dev
```

### Running Tests

```bash
# Run all tests with coverage
make test-cov

# Run only unit tests
make test-unit

# Run tests with specific markers
make test
```

### Code Quality

```bash
# Lint with flake8
make lint

# Type checking with mypy
make check

# Format code with black
make black

# Check formatting (without modifying)
make black-check

# Run all checks
make test-all
```

### Clean

```bash
# Remove cache, build artifacts, etc.
make clean
```

## Requirements

- Python 3.10+
- See `pyproject.toml` for dependencies

## Development

This port focuses on:

1. **Python 3 compatibility** — replacing Python 2 syntax and standard library calls
2. **Type hints** — adding type annotations for clarity
3. **Minimal dependencies** — reusing only essential third-party libraries
4. **Testing** — comprehensive unit and integration tests using pytest

### Key Changes from Python 2

- `StringIO` → `from io import StringIO`
- `except Exception, e` → `except Exception as e`
- `basestring` → `str`
- `map()` returns iterator → use `list(map())`
- `dict.has_key()` → `key in dict`
- Import paths updated (`BaseHTTPServer` → `http.server`)

## Testing Strategy

Tests are organized by:

- **Unit tests** (`tests/unit/`) — test individual modules in isolation
- **Integration tests** (`tests/integration/`) — test module interactions

Use pytest fixtures and markers for organization:

```python
@pytest.mark.unit
def test_something():
    pass

@pytest.mark.integration  
def test_integration():
    pass
```

## Coverage

Current test coverage targets:

- Core utilities: `Tools.py` — 95%+
- Configuration: `ConfigManager.py` — 95%+
- Versions: `Versions.py` — 100%

## Contributing

When adding new modules:

1. Port the module maintaining Python 3 idioms
2. Add type hints to function signatures
3. Create comprehensive unit tests in `tests/unit/test_<module>.py`
4. Run `make test-all` to ensure quality

## Notes

- This is a **breaking change** for existing TTCN-3 ATS files written in Python 2. A compatibility layer or separate Python 2 runner may be provided later.
- Web services, agent protocol, and client interfaces are being redesigned separately (REST, WebSocket, gRPC).

## See Also

- [Modernization spec-kit](../README.spec-kit.md)
- [REST + WebSocket API design](../api-rest-ws.md)
- [gRPC agent protocol](../agent-protocol.md)
