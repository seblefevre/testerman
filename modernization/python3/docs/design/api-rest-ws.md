**TESTERMAN-RUN and TESTERMAN-EVENTS Design (Server-facing public API)**

See [the architecture guide](../ARCHITECTURE.md) for the logical API identifiers and the distinction between client-facing APIs and TE/backend interfaces.

Goals
-----
- Replace XML-RPC `WebServices` interface with a REST-first design for management and a WebSocket channel for real-time events and job streams.
- Provide JSON over HTTPS for all REST endpoints.
- Use JWT or OAuth2 bearer tokens for authentication (start with JWT for simplicity).

API surface
-----------
Base URL: `https://<server>/testerman/run/v1`

Resources (REST)
- `GET /testerman/run/v1/version` — server & API version
- `GET /testerman/run/v1/jobs` — list jobs (filters query params)
- `POST /testerman/run/v1/jobs` — schedule job (body: { type: "ats"|"campaign", source, atsId, username, session, at, path, groups })
- `GET /testerman/run/v1/jobs/{jobId}` — job details
- `POST /testerman/run/v1/jobs/{jobId}/actions` — actions: cancel/pause/resume
- `GET /testerman/run/v1/repository/*` — browse repository (folder listing)
- `GET /testerman/run/v1/repository/*/file` — download file
- `POST /testerman/run/v1/repository/*/upload` — upload file
- `GET /testerman/run/v1/agents` — list agents
- `GET /testerman/run/v1/agents/{agentId}` — agent details
- `POST /testerman/run/v1/agents/{agentId}/deploy` — deploy package to agent
- `GET /testerman/run/v1/probes` — list probes
- `POST /testerman/run/v1/auth/login` — returns JWT token

Schemas
-------
- Use JSON Schema for request/response payloads. Keep schemas small and stable.

Real-time channel (WebSocket)
-----------------------------
- Endpoint: `wss://<server>/ws` (authenticated using the `Authorization: Bearer <jwt>` header during handshake)
- Function: push job events, logs, probe notifications, subscriptions
- Message format: JSON envelope { "type": "notification|event|log|job-output", "topic": "<uri or job-id>", "payload": {...}, "timestamp": <epoch-ms> }
- Subscriptions: client sends { "action": "subscribe", "topic": "/repository/..." } or { "action":"subscribe", "topic":"job:{id}" }
- Server verifies authorization and then sends events; supports wildcard topics.

Migration notes
--------------
- Provide an XML-RPC compatibility shim for older clients which maps XML-RPC methods to the new REST/WebSocket primitives. The shim lives in `compat/xmlrpc_adapter.py` and is deprecated.

Security & Auth
---------------
- Start with JWT using RS256 keys. Add token expiry and refresh tokens.
- Enforce HTTPS.

Versioning
----------
- API base path includes `v1` for major changes. Use semantic versioning for schemas.
