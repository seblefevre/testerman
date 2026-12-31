# Testerman Server Architecture and API Terminology

## Scope

This document defines the logical APIs exposed by the Python 3 Testerman Server
(TS). The agent-controller functionality is part of TS; there is no independent
TACS process in the modernized architecture.

A **logical API identifier** describes the contract and its participants. A
**transport binding** describes how that contract is exposed, such as REST/JSON
or WebSocket/JSON. The same web-server listener can host several bindings.

## Logical APIs and bindings

| Logical ID | API | Participants and purpose | Initial binding | Context root / endpoint |
| --- | --- | --- | --- | --- |
| `TESTERMAN-RUN` | Testerman Management API | Testerman client ↔ TS: job and ATS management, repository/files, counters, server configuration, and agent/probe management | REST/JSON | `/testerman/run/v1` |
| `TESTERMAN-EVENTS` | Testerman Client Events API | TS → Testerman client: subscribed job, test, log, agent, and probe events | WebSocket/JSON | No REST context root; current endpoint `/ws` |
| `TE-LOG` | TE Log Ingestion API | Test Executable (TE) → TS Test Logger: ingestion of execution logs and events | WebSocket/JSON | `/te/log/v1?job_id=<job-id>` |

`TESTERMAN-RUN` replaces the legacy `Ws` management interface. It is not a
WebSocket API, and `Ws` should not be reused as an abbreviation for WebSocket.

`TESTERMAN-EVENTS` replaces the legacy client notification role of `Xc`. The
name `Xc over WebSocket` is appropriate only when the WebSocket binding is
wire-compatible with Xc; the JSON event stream is otherwise a new logical API.

`TE-LOG` replaces the legacy `Il` role. It is the TE-to-server ingestion path,
not the server-to-client log streaming path. The TE connects to
`/te/log/v1?job_id=<job-id>` and sends one JSON object per WebSocket text
message. The server accepts only registered jobs, appends each valid event to
the job's `execution.jsonl`, and then forwards it to matching
`TESTERMAN-EVENTS` subscribers. No authentication is required for this initial
binding.

The scheduler passes the TE a server base URL through `--te-log-url`; the TE
client converts HTTP(S) URLs to WS(S), appends `/te/log/v1`, and adds the job
ID. The server assigns `execution.jsonl` in the job data directory when the TE
starts. The TE does not receive a remote log filename. Standalone TE execution
continues to use `--log-filename` for local JSONL output.

Scheduled-job details use `state` for the job lifecycle state and
`te_command_line` for the actual TE launch command. The command field is
omitted when no command has been defined. `te_file` identifies the executable
TE artifact (the Python 3 egg), and `te_profile` identifies the profile used to
build it; `ats_profile` remains available as the source-profile name. The HTTP
response envelope continues to use `status` for the HTTP status code.

## Event and log flows

```mermaid
flowchart LR
    Client[Testerman client]
    TS[Testerman Server]
    TE[Test Executable]

    Client -- TESTERMAN-RUN --> TS
    TS -- TESTERMAN-EVENTS --> Client
    TE -- TE-LOG --> TS
```

Logs follow two distinct paths:

1. `TE → TS Test Logger` through `TE-LOG`.
2. `TS Test Logger → Testerman client` through `TESTERMAN-EVENTS`.

Agent and probe events are likewise delivered to clients through
`TESTERMAN-EVENTS`; they are not client calls to the agent runtime interface.
The agent/probe runtime API identifier and its binding are intentionally not
specified in this initial document.

Historical event queries remain a management read operation at
`/testerman/run/v1/events`. They are distinct from the live WebSocket binding
at `/ws`.

## Implementation map

- `services/testerman_run_api.py` implements the `TESTERMAN-RUN` REST
  application and includes the events and TE-LOG routers on the same listener.
- `services/testerman_events.py` implements the event model, event manager, and
  `TESTERMAN-EVENTS` WebSocket endpoint.
- `services/te_log_api.py` implements `TE-LOG` ingestion, job validation,
  JSONL persistence, and forwarding to event subscribers.
- `services/job_scheduler.py` builds and persists the TE command and assigns
  the server-owned execution log path when execution starts.
- `te_profiles/python3/TestermanTCI.py` provides `TeLogClient` for TE-LOG and
  `LocalTeLogClient` for standalone JSONL logging.

## Versioning

Each logical API has its own version. Transport names such as REST or
WebSocket do not replace logical API version identifiers. The `v1` in the
`TE-LOG` endpoint identifies the initial binding version.
