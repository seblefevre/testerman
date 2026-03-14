**Modernization Roadmap & Tasklist**

Overview
--------
This roadmap splits the modernization into three main phases over ~6-12 sprints depending on team size. Each sprint is 2 weeks by default.

Phase 0 — Preparation (1 sprint)
- Add repo metadata: `pyproject.toml`, CODEOWNERS, CONTRIBUTING.md.
- Add CI: GitHub Actions for lint, unit tests, Python 3.10+.
- Baseline: run static analysis (flake8, bandit).

Phase 1 — Python 3 port (2-4 sprints)
Sprint 1
- Create branch `modernize/python3`.
- Run automated modernization tools, commit bulk changes.
- Replace deprecated stdlib imports (`BaseHTTPServer` -> `http.server`).

Sprint 2
- Fix bytes/str issues in WebServices, WebServer, TestermanMessages.
- Replace `cPickle` usage; define new safe serialization (JSON/protobuf).
- Add `six` only if necessary; prefer native Python3.

Sprint 3
- Port PyAgent to Python 3; implement gRPC client scaffold (proto files later).
- Add compatibility shim for old agents (optional containerized Python2 runner).

Phase 2 — Public API modernization (2-3 sprints)
Sprint 4
- Implement the REST API skeleton using `FastAPI` (async), or `Flask` if sync preferred.
- Add JWT-based auth and basic endpoints: `/api/v1/version`, `/api/v1/jobs`.

Sprint 5
- Implement WebSocket endpoint for real-time events using `FastAPI` + `websockets` or `Starlette`.
- Implement subscription model and forward internal notifications onto WebSocket.

Sprint 6
- Implement XML-RPC compatibility adapter that maps legacy `WebServices` functions to new REST endpoints for a deprecation period.

Phase 3 — Agent protocol migration (2-3 sprints)
Sprint 7
- Define `.proto` files and message models.
- Implement server-side gRPC service for AgentController with `grpcio`.

Sprint 8
- Implement gRPC client in PyAgent, enable TLS/mTLS authentication and registration.
- Implement StreamEnvelope-based bidi streaming and map existing Ia/Xa commands.

Sprint 9
- Implement graceful migration tooling: a server-side proxy that translates between legacy TACS messages and gRPC agents.

Phase 4 — Hardening & polish (2 sprints)
Sprint 10
- Add logging, metrics (Prometheus), tracing (OpenTelemetry).
- Run security audit (dependabot, bandit, secret scanning).

Sprint 11
- Documentation: admin, upgrade guides, developer onboarding, sample docker-compose for development with Python3 agents.

Cross-cutting tasks
- Update packaging: create `setup.cfg`/`pyproject.toml`, and publish to internal package index.
- Provide migration guide for ATS authors; optional tooling to run Python2 ATS in an isolated compatibility runner.

Acceptance criteria
- CI green on Python 3.10+.
- REST + WebSocket endpoints implemented and documented.
- gRPC agent protocol defined and a working PyAgent client implemented.
- XML-RPC shim available and marked deprecated.
