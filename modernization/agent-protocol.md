**Agent <-> Controller Protocol Redesign**

Recommendation
--------------
- Use gRPC with Protocol Buffers for a typed, efficient, bi-directional streaming protocol between the Controller (TACS/TS) and Agents (PyAgent and other implementations).

Why gRPC
--------
- Bi-directional streaming builtin (server->agent and agent->server).  
- Strong typing via protobuf: schemas for messages, requests, notifications.  
- Cross-language support: enables future agents in Go, Java, Rust, etc.  
- TLS support and authentication integration.

High-level API surface
----------------------
- Service: AgentController
  - rpc RegisterAgent(RegisterRequest) returns (RegisterResponse)
  - rpc Stream(stream StreamEnvelope) returns (stream StreamEnvelope)  // bidi streaming for requests/notifications
  - rpc GetAgentStatus(GetAgentStatusRequest) returns (GetAgentStatusResponse)

Message model (examples)
- StreamEnvelope { oneof payload { Request request; Response response; Notification notification; } uint64 seq; uint64 ts; }
- Request { string method; string uri; bytes body; map<string,string> headers }
- Response { int32 status; string reason; bytes body; map<string,string> headers }
- Notification { string method; string uri; bytes body; map<string,string> headers }

Profiles & Payloads
--------------------
- Use well-known content types: JSON, protobuf, or application/gzip for binary payloads.
- Avoid `pickle` for on-wire encoding to permit polyglot clients and for security.

Authentication & Security
-------------------------
- Use mTLS (mutual TLS) for agent authentication where possible. Alternatively, use JWT signed tokens exchanged during bootstrapping.
- Authorize actions at controller based on agent identity & ACLs.

Migration approach
------------------
1. Define `.proto` files and generate server/client stubs.  
2. Implement a gRPC proxy in TACS that translates older Xa/Ia messages into the new gRPC StreamEnvelope for a transitional period.  
3. Implement agent-side gRPC client in PyAgent (Python 3) and update the register process.  
4. Provide a fallback adapter in the server to interact with legacy agents until all agents are migrated.

Operational notes
-----------------
- Version the proto files; ensure backwards compatibility whenever possible; add deprecation notices.
- Add metrics & health-check endpoints.  

Alternative
-----------
- If gRPC is not suitable, consider WebTransport (HTTP/3) or WebSocket-based binary protocol with protobuf framing. However, gRPC is preferred for typed APIs and easy tooling.
