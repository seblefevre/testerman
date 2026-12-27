# Testerman Python 3 Modernization

This directory is the home of Testerman's Python 3 modernization project: the server, REST/WebSocket services, CLI tools, ATS profiles, tests, and documentation.

## Quick start

From this directory:

```bash
python3 -m pip install -r requirements.txt
python3 core/TestermanServer.py
```

Open http://127.0.0.1:8080/api/v1/docs for the API documentation. See [QUICKSTART.md](../../QUICKSTART.md) for Docker, CLI, and troubleshooting instructions.

## Documentation

- [Documentation index](../README.md) — user guides, development, testing, and references
- [ATS profiles](../ats-profiles.md) — ATS source profiles and TE generation
- [CLI tools](../cli-tools.md) — client and server command-line tools
- [Testing guide](../testing.md) — test layout and commands
- [Design documents](../design/README.md) — architecture, APIs, and protocols
- [Plans and historical reports](README.md) — phase plans and implementation reports

## Project layout

```text
.
├── bin/                 # Executable entry points
├── cli/                 # Client CLI
├── core/                # Server and core Python modules
├── services/            # REST, scheduling, logging, and WebSocket services
├── te_profiles/         # ATS profile metadata, generators, and runtimes
├── tests/               # Unit and integration tests
├── samples/             # ATS examples
├── docs/                # User documentation, design documents, and plans
├── Makefile
├── pyproject.toml
└── requirements.txt
```

## Requirements and development

- Python 3.10 or newer
- Dependencies are declared in `pyproject.toml` and `requirements.txt`
- See [DEVELOPMENT.md](../DEVELOPMENT.md) for setup, porting, and contribution guidance
- Run tests with `make test` or `pytest tests/`

## ATS profiles

The current ATS source profiles are `python3` and the deprecated `legacy` profile. The generated Test Executable is an opaque artifact; it is not a TE profile. See [ATS profiles](../ats-profiles.md) for selection and generation details.

## Additional development notes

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

- [Modernization overview](../design/modernization-overview.md)
- [Modernization spec-kit](../design/spec-kit.md)
- [REST + WebSocket API design](../design/api-rest-ws.md)
- [gRPC agent protocol](../design/agent-protocol.md)
