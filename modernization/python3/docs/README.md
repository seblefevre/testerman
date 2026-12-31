# Testerman Python 3 Documentation

This directory contains the user-facing documentation for the Python 3 modernization project.

## Getting started

- [Project README](../README.md) — project overview and quick start
- [Quick start](../QUICKSTART.md) — server, Docker, CLI, and troubleshooting
- [Setup guide](SETUP.md) — installation and configuration
- [Development guide](DEVELOPMENT.md) — development workflow and Python 3 porting
- [Requirements guide](REQUIREMENTS_GUIDE.md) — dependency installation

## Using Testerman

- [CLI tools](cli-tools.md) — client and server command-line tools
- [Getting started with the CLI](GETTING_STARTED_PHASE4.md) — submit and monitor jobs
- [ATS profiles](ats-profiles.md) — ATS source profiles and TE generation
- [Docker guide](DOCKER.md) — containerized server deployment
- [Server configuration](SERVER_CONFIG_MANAGEMENT.md) — configuration management
- [Configuration quick reference](CONFIG_MANAGEMENT_QUICKREF.md) — configuration commands
- [Server quick reference](TESTERMANSERVER_QUICKREF.md) — server commands and operations
- [General quick reference](QUICKREF.md) — commands and code snippets
- [Quick reference](QUICK_REFERENCE.md) — additional command examples

## Testing

- [Testing guide](testing.md) — test layout and commands

## Design and planning

- [Architecture and API terminology](ARCHITECTURE.md) — logical API identifiers, directions, and bindings
- [Design documents](design/README.md) — architecture, APIs, and protocols
- [Plans and historical reports](plans/README.md) — phase plans and implementation reports
- [Modernization overview](design/modernization-overview.md) — original modernization specification overview

## Project structure

```text
modernization/python3/
├── README.md                 # Project overview and quick start
├── QUICKSTART.md             # Root quick-start entry point
├── docs/                     # User documentation
│   ├── design/               # Architecture, API, and protocol documents
│   └── plans/                # Phase plans and historical reports
├── core/                     # Server and core modules
├── services/                 # REST and real-time services
├── cli/                      # Client CLI
├── te_profiles/              # ATS profiles and TE generators
└── tests/                    # Tests
```
