# Design Documents

Technical documentation for the Testerman Python 3 modernization project.

## Modernization strategy

- [Purpose and vision](purpose.md) — project purpose and modernized architecture
- [Python 3 migration strategy](migration-python3.md) — migration approach and risks
- [Modernization spec-kit](spec-kit.md) — original specification overview
- [Modernization overview](modernization-overview.md) — original project overview

## APIs and protocols

- [Architecture and API terminology](../ARCHITECTURE.md) — logical API identifiers, directions, and bindings
- [REST + WebSocket API](api-rest-ws.md) — server-facing public API design
- [Agent protocol](agent-protocol.md) — agent/controller gRPC design
- [REST API endpoints](REST_API_DOCUMENTATION.md) — version and ATS endpoints
- [Phase 3 REST API design](PHASE3_REST_API.md) — REST and WebSocket design document

## Test execution and integration

- [JobManager integration](JOBMANAGER_INTEGRATION_GUIDE.md) — version-aware job integration
- [Integration guide](INTEGRATION_GUIDE.md) — integration with existing Testerman components
- [Phase 4 CLI design](PHASE4_CLI_DESIGN.md) — CLI architecture
- [TestermanServer redesign](TESTERMANSERVER_REDESIGN.md) — server design notes

## Related documentation

- [User documentation](../README.md)
- [ATS profiles](../ats-profiles.md)
- [Plans and historical reports](../plans/README.md)
