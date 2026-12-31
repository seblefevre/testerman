# Testerman Python 3 Modernization

This directory is the home of Testerman's Python 3 modernization project: the server, REST/WebSocket services, CLI tools, ATS profiles, tests, and documentation.

## Quick start

From this directory:

```bash
python3 -m pip install -r requirements.txt
python3 core/TestermanServer.py
```

Open http://127.0.0.1:8080/testerman/run/v1/docs for the TESTERMAN-RUN API documentation. See [QUICKSTART.md](QUICKSTART.md) for Docker, CLI, and troubleshooting instructions, and [the architecture guide](docs/ARCHITECTURE.md) for the logical API terminology.

## Documentation

- [Documentation index](docs/README.md) — user guides, development, testing, and references
- [ATS profiles](docs/ats-profiles.md) — ATS source profiles and TE generation
- [CLI tools](docs/cli-tools.md) — client and server command-line tools
- [Testing guide](docs/testing.md) — test layout and commands
- [Design documents](docs/design/README.md) — architecture, APIs, and protocols
- [Plans and historical reports](docs/plans/README.md) — phase plans and implementation reports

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
- See [DEVELOPMENT.md](docs/DEVELOPMENT.md) for setup, porting, and contribution guidance
- Run tests with `make test` or `pytest tests/`

## ATS profiles

The current ATS source profiles are `python3` and the deprecated `legacy` profile. The generated Test Executable is an opaque artifact; it is not a TE profile. See [ATS profiles](docs/ats-profiles.md) for selection and generation details.

## See also

- [Modernization overview](docs/design/modernization-overview.md)
- [Modernization spec-kit](docs/design/spec-kit.md)
- [REST + WebSocket API design](docs/design/api-rest-ws.md)
- [gRPC agent protocol](docs/design/agent-protocol.md)
