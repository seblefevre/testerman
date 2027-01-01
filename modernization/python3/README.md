# Testerman 3

This directory contains Testerman 3, a python3 port of of the old Testerman server and its TE building logic.

## Main changes

Major changes from the legacy Testerman version:

- The server side is now running on python3 (3.10+).
- The Testerman Server (TS) and the TACS (Testerman Agent Controller Server) are now merged, no longer running as two independent services.
- The TS exposes the following interfaces:
    - TESTERMAN-RUN, a now JSON-based API for Testerman clients to consume and control ATS submissions, job controls, etc. This replaces the older Ws interface (that was based on XML-RPC).
    - TESTERMAN-EVENTS, which is a websocket-based API designed to be consumed by Testerman clients to get job state changes ("job events") and logs ("TE logs") in real time. This replaces the older "Xc" interface. Both TESTERMAN-RUN and TESTERMAN-EVENTS are now exposed on the same HTTP listener. This simplifies client to server network integration.
    - TE-LOG, which is websocket-based API designed to be consumed by TEs during their execution. This is how they post log events back to the server, for it to persist along with the run data and served to Testerman clients. This is actually more than just log events as TE-related events (such as probe related events) are expected to be transported over this link (TS to TE in that case), but right now only used for logs. Likely to be renamed into TE-EVENTS then.
- Logs are now stored as JSONL format, instead of XML based. Log records are JSON documents documented in TE-LOG-format.md. This TE-LOG format is used over TE-LOG (soon TE-EVENTS then) and over TESTERMAN-EVENTS.
- Introducing ATS and TE profiles. An ATS (the authoritative source that is used to build a TE) has an "ATS profile" defined as part of its metadata. When submitting an ATS to the server, the server builds a TE (Test Executable) using a TE profile that is mapped from this ATS profile. For now the mapping is one to one: an ATS profile "python3" (the new default) is mapped to a TE profile "python3". The TE profile defines how the source ATS should be parsed and processed to build a TE, and how the resulting TE can be executed.
- We introduce the following ATS profiles:
    - "python3": new default profile for Testerman 3. The source ATS is a python-3 compliant source code, using the Testerman TTCN-3 libraries. The metadata are defined as JSON metadata as python comments at the beginning of the ATS source.
    - "legacy": a legacy profile used to identify ATSes that have been written with a previous Testerman version. The source ATS is a python-2 compliant source code, using the Testerman TTCN-3 libraries. The metadata are defined as XML metadata as python comments at the beginning of the ATS source. This profile is currently not fully supported/executable yet. Use `testerman ats convert <ats-file>` to convert a single legacy ATS to the python3 profile before building a TE; imported modules are not converted automatically.
    - "ttcn3": a potential new profile that might or might not be ultimately implemented, or only for experimentation, based on real TTCN-3 syntax (no longer python code). Would be expected to be transpiled into a python3 code first I guess.

The documentation is for now a little bit scattered and not fully completed, a mix of curated manually written docs and AI-generated slop to improve.

Also, not everything is ported. See [PORT_STATUS](PORT_STATUS.md) for details about what is available or not.

## Using Testerman

Server startup guide to redo.

For now, only one client has been ported: a CLI client, in cli/ and wrapped as bin/testerman. With some online help for now.

Later, a native web (SPA/rich client) should be created, consuming TESTERMAN-RUN and TESTERMAN-EVENTS, to replace the older QTesterman client. 

Users are free to AI-generate VS code plugins too.

## Quick start

From this directory:

```bash
python3 -m pip install -r requirements.txt
python3 core/TestermanServer.py
```

Open http://127.0.0.1:8080/testerman/run/v1/docs for the TESTERMAN-RUN API documentation. See [QUICKSTART.md](QUICKSTART.md) for Docker, CLI, and troubleshooting instructions, and [the architecture guide](docs/ARCHITECTURE.md) for the logical API terminology.

## Documentation

- [Architecture and API terminology](docs/architecture.md) — logical API identifiers, directions, and bindings
- [ATS profiles](docs/ats-profiles.md) — ATS source profiles and TE generation
- [TE-LOG format](docs/TE-LOG-format.md) — TE-LOG format specification

## Project layout

```text
.
├── bin/                 # Executable entry points
├── cli/                 # Client CLI
├── core/                # Server and core Python modules
├── services/            # REST, scheduling, logging, and WebSocket services
├── te_profiles/         # ATS profile metadata, generators, and runtimes
├── plugins/             # Shared Python 3 codecs and future probe plugins
├── tests/               # Unit and integration tests
├── samples/             # ported (or not) sample/testing ATSes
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

