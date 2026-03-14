**Purpose and Vision — Testerman Modernization**

- **Project Purpose (respecified):**
  - Testerman is a distributed test automation platform for protocol
    and system testing focused on TTCN-3 workloads and flexible probe-based
    instrumentation. It orchestrates test execution, agents, and probe
    interactions; stores and shares test artifacts; and provides both GUI and
    programmatic clients.

- **Modernized Vision:**
  - A Python 3-based, modular test automation control plane exposing:
    - A RESTful management API for CRUD operations (jobs, repositories, probes,
      agents, artifacts).
    - A WebSocket (or WebTransport) channel for real-time events and job
      streaming to web and rich clients.
    - A gRPC (or modern streaming RPC) backend for high-performance,
      bi-directional, typed communication with agents and probes.
  - Maintain TTCN-3 execution support as an optional execution engine; test
    definitions (ATS) can be executed either by new Python3 TE runner or via
    backwards-compatibility agent adapters.

- **Non-goals:**
  - Preserving Python 2 runtime compatibility for server components.
  - Translating every user ATS from Python 2 to Python 3 — ATS compatibility
    will be considered out-of-scope for the migration; documented breaking
    changes will be accepted.

- **Primary Benefits:**
  - Modern ecosystem (asyncio, type hints, improved packaging) and security
    improvements.
  - Web-native client support without XML-RPC shim layers.
  - A typed, efficient agent-controller protocol enabling polyglot agents.
