# Phase 3: REST API & WebSocket - Design Document

**Status**: In Progress  
**Version**: 3.0.0-alpha  
**Last Updated**: 2024  

## 1. Executive Summary

Phase 3 modernizes Testerman's communication layer by replacing the legacy XML-RPC WebServices API with a contemporary REST + WebSocket architecture. This document specifies the complete REST API design and WebSocket event streaming system that replaces all 40+ XML-RPC methods with proper HTTP semantics.

### Key Design Decisions

1. **No Backwards Compatibility**: Legacy XML-RPC API is completely replaced (not shimmed)
2. **Feature Parity**: All 40+ XML-RPC methods mapped to REST endpoints with equivalent functionality
3. **Async-First**: All endpoints and WebSocket handlers use async/await patterns
4. **HTTP Semantics**: Proper use of HTTP methods, status codes, and content negotiation
5. **Real-Time Events**: WebSocket channel for job progress, log streaming, agent updates
6. **Modern Stack**: FastAPI + Starlette + gRPC (future) + Pydantic models

## 2. API Architecture

### 2.1 Base URL Structure

```
REST: /testerman/run/v1/<resource>/<action>
WebSocket: /ws?client_id=<id>&filters=<json>
gRPC: grpc://host:9090/<service>/<method> [Phase 3b+]
```

### 2.2 Standard Response Format

All responses wrapped in standard envelope:

```json
{
  "status": 200,
  "data": { ... },
  "message": "Success",
  "error": null
}
```

### 2.3 Error Handling

| Status | Meaning | Scenarios |
|--------|---------|-----------|
| 200 | Success | Request succeeded |
| 201 | Created | Resource created (jobs scheduled) |
| 204 | No Content | Successful with no body |
| 400 | Bad Request | Invalid parameters, missing required fields |
| 401 | Unauthorized | Missing/invalid authentication token (Phase 3c) |
| 403 | Forbidden | Insufficient permissions (Phase 3c) |
| 404 | Not Found | Resource not found |
| 409 | Conflict | Resource conflict (e.g., file exists) |
| 500 | Server Error | Internal server error |
| 503 | Unavailable | Server temporarily unavailable |

## 3. REST Endpoint Specification

### 3.1 Status & Information Endpoints

#### `GET /testerman/run/v1/health`
**Health Check** - Verify server is running

**Response**:
```json
{
  "status": 200,
  "data": {
    "server_version": "1.4.8",
    "rest_api_version": "1.0",
    "ws_version": "1.0",
    "xc_version": "1.0",
    "grpc_version": "1.0"
  },
  "message": "Server is healthy"
}
```

**XML-RPC Equivalent**: `getWsVersion()`, `getXcVersion()`, `getXcInterfaceAddress()`

---

#### `GET /testerman/run/v1/version`
**Version Information** - Get comprehensive version details

**Response**:
```json
{
  "server_version": "1.4.8",
  "rest_api_version": "1.0",
  "ws_version": "1.0",
  "xc_version": "1.0",
  "grpc_version": "1.0"
}
```

**XML-RPC Equivalent**: `getVersion()`

---

#### `GET /testerman/run/v1/status`
**Server Status** - Get server statistics and status

**Response**:
```json
{
  "status": 200,
  "data": {
    "version": "1.4.8",
    "api_version": "1.0",
    "timestamp": "2024-01-15T10:30:00Z",
    "uptime_seconds": 86400,
    "active_jobs": 5
  },
  "message": "Server status"
}
```

---

#### `GET /testerman/run/v1/config`
**Configuration** - Get server configuration

**Response**:
```json
{
  "status": 200,
  "data": {
    "version": "1.4.8",
    "timestamp": "2024-01-15T10:30:00Z"
  },
  "message": "Configuration retrieved"
}
```

**XML-RPC Equivalent**: `getConfigInformation()`

---

#### `GET /testerman/run/v1/backend-info`
**Backend Information** - Get storage backend details

**Response**:
```json
{
  "status": 200,
  "data": {
    "type": "filesystem",
    "version": "1.0",
    "description": "Filesystem-based storage backend"
  },
  "message": "Backend information retrieved"
}
```

**XML-RPC Equivalent**: `getBackendInformation()`

---

#### `GET /testerman/run/v1/system-info`
**System Information** - Get system and platform details

**Response**:
```json
{
  "status": 200,
  "data": {
    "platform": "linux",
    "python_version": "3.10+",
    "resource_limits": {
      "max_open_files": 1024,
      "max_jobs": 1000
    }
  },
  "message": "System information retrieved"
}
```

**XML-RPC Equivalent**: `getSystemInformation()`

---

### 3.2 Job Management Endpoints

#### `POST /testerman/run/v1/jobs/schedule-ats`
**Schedule ATS** - Schedule automated test script execution

**Request**:
```json
{
  "source": "ats TestSuite { ..code.. }",
  "job_id": "test-run-001",
  "username": "api",
  "start_at": 1705324200,
  "session": [
    {"key": "var1", "value": "value1"}
  ],
  "groups": ["group1", "group2"]
}
```

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "job_uri": "ats:/test-run-001",
    "job_id": 12345,
    "status": "queued",
    "message": "ATS scheduled for execution"
  },
  "message": "Job scheduled successfully"
}
```

**XML-RPC Equivalent**: `scheduleAts()`

---

#### `POST /testerman/run/v1/jobs/schedule-campaign`
**Schedule Campaign** - Schedule campaign execution

**Request**:
```json
{
  "source": "campaign TestCampaign { ..code.. }",
  "job_id": "campaign-001",
  "username": "api",
  "start_at": 1705324200
}
```

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "job_uri": "campaign:/campaign-001",
    "job_id": 12346,
    "status": "queued"
  },
  "message": "Campaign scheduled successfully"
}
```

**XML-RPC Equivalent**: `scheduleCampaign()`

---

#### `GET /testerman/run/v1/jobs/{job_id}`
**Get Job Information** - Get detailed job status and metadata

**Response**:
```json
{
  "status": 200,
  "data": {
    "job_id": 12345,
    "status": "running",
    "start_time": 1705324200.5,
    "end_time": null,
    "progress": 45,
    "username": "api",
    "script_type": "ats"
  },
  "message": "Job information retrieved"
}
```

**XML-RPC Equivalent**: `getJobInfo()`, `getJobDetails()`

---

#### `GET /testerman/run/v1/jobs/{job_id}/log`
**Get Job Log** - Retrieve execution log

**Query Parameters**:
- `compress` (bool): Return gzip-compressed log (base64-encoded)
- `tail` (int): Return last N lines

**Response**:
```json
{
  "status": 200,
  "data": {
    "job_id": 12345,
    "log": "Test execution started...\nTest case 1: PASS\n...",
    "compressed": false,
    "size": 2048,
    "lines": 50
  },
  "message": "Job log retrieved"
}
```

**XML-RPC Equivalent**: `getJobLog()`

---

#### `POST /testerman/run/v1/jobs/{job_id}/signal`
**Send Job Signal** - Send control signal to running job

**Query Parameters**:
- `signal` (string): Signal type - `pause`, `resume`, `stop`, `kill`

**Response**:
```json
{
  "status": 200,
  "data": {
    "job_id": 12345,
    "signal": "stop",
    "sent": true
  },
  "message": "Signal 'stop' sent to job 12345"
}
```

**XML-RPC Equivalent**: `sendSignal()`

---

#### `POST /testerman/run/v1/jobs/{job_id}/reschedule`
**Reschedule Job** - Update job start time

**Query Parameters**:
- `start_at` (float): Unix timestamp for new start time

**Response**:
```json
{
  "status": 200,
  "data": {
    "job_id": 12345,
    "new_start_time": 1705328000,
    "rescheduled": true
  },
  "message": "Job 12345 rescheduled"
}
```

**XML-RPC Equivalent**: `rescheduleJob()`

---

### 3.3 File Management Endpoints

#### `GET /testerman/run/v1/files`
**List Directory** - Get directory contents

**Query Parameters**:
- `path` (string): Directory path (default: "/")

**Response**:
```json
{
  "status": 200,
  "data": {
    "path": "/",
    "items": [
      {
        "name": "test.ats",
        "type": "file",
        "size": 1024,
        "modified": 1705324200.5
      },
      {
        "name": "campaign.cmp",
        "type": "file",
        "size": 2048
      },
      {
        "name": "subdir",
        "type": "directory"
      }
    ]
  },
  "message": "Directory listing retrieved"
}
```

**XML-RPC Equivalent**: `getDirectoryListing()`

---

#### `GET /testerman/run/v1/files/info`
**Get File Information** - Get file metadata

**Query Parameters**:
- `path` (string): File path

**Response**:
```json
{
  "status": 200,
  "data": {
    "path": "/test.ats",
    "size": 1024,
    "created": 1705324200.5,
    "modified": 1705324200.5
  },
  "message": "File information retrieved"
}
```

**XML-RPC Equivalent**: `getFileInfo()`

---

#### `GET /testerman/run/v1/files/content`
**Get File Content** - Retrieve file content

**Query Parameters**:
- `path` (string): File path
- `compress` (bool): Return gzip-compressed (base64-encoded)

**Response**:
```json
{
  "status": 200,
  "data": {
    "path": "/test.ats",
    "content": "ats TestScript { ... }",
    "compressed": false,
    "size": 1024
  },
  "message": "File content retrieved"
}
```

**XML-RPC Equivalent**: `getFile()`

---

#### `POST /testerman/run/v1/files/content`
**Create/Update File** - Write file content

**Query Parameters**:
- `path` (string): File path
- `content` (string): File content (base64 if compressed)
- `compress` (bool): Content is gzip-compressed
- `username` (string): Author username

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "path": "/test.ats",
    "size": 1024,
    "created": true,
    "username": "api"
  },
  "message": "File created/updated successfully"
}
```

**XML-RPC Equivalent**: `putFile()`

---

#### `DELETE /testerman/run/v1/files`
**Delete File** - Remove file or directory

**Query Parameters**:
- `path` (string): File or directory path

**Response** (204 No Content):
```json
{
  "status": 200,
  "data": {
    "path": "/test.ats",
    "deleted": true
  },
  "message": "File/directory deleted successfully"
}
```

**XML-RPC Equivalent**: `removeFile()`, `removeDirectory()`

---

#### `POST /testerman/run/v1/files/operations`
**File Operations** - Batch file operations

**Request**:
```json
{
  "operations": [
    {"type": "copy", "source": "/file1.ats", "destination": "/backup.ats"},
    {"type": "move", "source": "/file2.ats", "destination": "/newdir/file2.ats"},
    {"type": "rename", "source": "/old.ats", "destination": "/new.ats"}
  ]
}
```

**Response**:
```json
{
  "status": 200,
  "data": {
    "operations": [
      {"type": "copy", "status": "success"},
      {"type": "move", "status": "success"},
      {"type": "rename", "status": "success"}
    ]
  },
  "message": "Operations completed"
}
```

**XML-RPC Equivalent**: `copy()`, `move()`, `rename()`, `makeDirectory()`

---

### 3.4 Package Management Endpoints

#### `POST /testerman/run/v1/packages/create`
**Create Package** - Create new package

**Request**:
```json
{
  "package_name": "TestPackage",
  "description": "Test package",
  "version": "1.0.0"
}
```

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "package_id": "TestPackage/1.0.0",
    "created": true
  },
  "message": "Package created successfully"
}
```

**XML-RPC Equivalent**: `createPackage()`

---

#### `GET /testerman/run/v1/packages/{package_id}/dependencies`
**Get Dependencies** - Get package dependencies

**Response**:
```json
{
  "status": 200,
  "data": {
    "package_id": "TestPackage/1.0.0",
    "dependencies": ["BasePackage/1.0", "UtilsPackage/2.0"]
  },
  "message": "Dependencies retrieved"
}
```

**XML-RPC Equivalent**: `getDependencies()`, `getReverseDependencies()`

---

#### `POST /testerman/run/v1/packages/schedule`
**Schedule Package** - Execute package tests

**Request**:
```json
{
  "package_id": "TestPackage/1.0.0",
  "job_id": "pkg-test-001"
}
```

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "job_id": 12347,
    "package_id": "TestPackage/1.0.0",
    "status": "queued"
  },
  "message": "Package scheduled for execution"
}
```

**XML-RPC Equivalent**: `schedulePackage()`

---

### 3.5 Agent Management Endpoints

#### `GET /testerman/run/v1/agents`
**List Agents** - Get all registered agents

**Response**:
```json
{
  "status": 200,
  "data": {
    "agents": [
      {
        "name": "agent-1",
        "status": "online",
        "version": "1.4.8",
        "probes": 5
      },
      {
        "name": "agent-2",
        "status": "offline",
        "version": "1.4.8",
        "probes": 0
      }
    ]
  },
  "message": "Agents retrieved"
}
```

**XML-RPC Equivalent**: `getRegisteredAgents()`

---

#### `GET /testerman/run/v1/probes`
**List Probes** - Get all available probes

**Response**:
```json
{
  "status": 200,
  "data": {
    "probes": [
      {
        "name": "TcpProbe",
        "type": "tcp",
        "version": "1.0",
        "agents": ["agent-1", "agent-2"]
      },
      {
        "name": "HttpClientProbe",
        "type": "http",
        "version": "2.0",
        "agents": ["agent-1"]
      }
    ]
  },
  "message": "Probes retrieved"
}
```

**XML-RPC Equivalent**: `getRegisteredProbes()`

---

#### `POST /testerman/run/v1/agents/{agent_name}/deploy`
**Deploy Probe** - Deploy probe to agent

**Request**:
```json
{
  "probe_name": "CustomProbe",
  "probe_path": "/probes/custom.py"
}
```

**Response** (201 Created):
```json
{
  "status": 201,
  "data": {
    "agent": "agent-1",
    "probe": "CustomProbe",
    "deployed": true
  },
  "message": "Probe deployed successfully"
}
```

**XML-RPC Equivalent**: `deployProbe()`

---

#### `DELETE /testerman/run/v1/agents/{agent_name}/probes/{probe_name}`
**Undeploy Probe** - Remove probe from agent

**Response**:
```json
{
  "status": 200,
  "data": {
    "agent": "agent-1",
    "probe": "CustomProbe",
    "undeployed": true
  },
  "message": "Probe undeployed successfully"
}
```

**XML-RPC Equivalent**: `undeployProbe()`

---

#### `POST /testerman/run/v1/agents/{agent_name}/restart`
**Restart Agent** - Restart agent

**Response**:
```json
{
  "status": 200,
  "data": {
    "agent": "agent-1",
    "restarted": true
  },
  "message": "Agent 'agent-1' restart initiated"
}
```

**XML-RPC Equivalent**: `restartAgent()`

---

#### `POST /testerman/run/v1/agents/{agent_name}/update`
**Update Agent** - Update agent software

**Request**:
```json
{
  "version": "1.5.0",
  "package_url": "https://..."
}
```

**Response**:
```json
{
  "status": 200,
  "data": {
    "agent": "agent-1",
    "update": "1.5.0",
    "initiated": true
  },
  "message": "Agent update initiated"
}
```

**XML-RPC Equivalent**: `updateAgent()`

---

### 3.6 Counter Endpoints

#### `GET /testerman/run/v1/counters/{counter_name}`
**Get Counter** - Get single counter value

**Response**:
```json
{
  "status": 200,
  "data": {
    "name": "test.executed",
    "value": 42
  },
  "message": "Counter retrieved"
}
```

**XML-RPC Equivalent**: `getCounter()`

---

#### `GET /testerman/run/v1/counters`
**Get Counters** - Get multiple counter values

**Query Parameters**:
- `names` (string[]): Counter names (comma-separated or repeated param)

**Response**:
```json
{
  "status": 200,
  "data": {
    "counters": {
      "test.executed": 42,
      "test.passed": 40,
      "test.failed": 2
    }
  },
  "message": "Counters retrieved"
}
```

**XML-RPC Equivalent**: `getCounters()`

---

## 4. WebSocket Event Streaming (Phase 3b)

### 4.1 WebSocket Endpoint

```
ws://host:8080/ws?client_id=<id>&filters=<json>&history=10
```

### 4.2 Event Types

| Event Type | Data | Trigger |
|------------|------|---------|
| `job.queued` | job_id | Job scheduled |
| `job.running` | job_id, progress | Job starts executing |
| `job.paused` | job_id | Job paused by signal |
| `job.resumed` | job_id | Job resumed |
| `job.completed` | job_id, result, duration | Job finishes successfully |
| `job.failed` | job_id, error, reason | Job fails |
| `job.stopped` | job_id, reason | Job stopped by signal |
| `test.case_started` | job_id, test_case | Test starts |
| `test.case_completed` | job_id, test_case, duration | Test completes |
| `test.verdict_passed` | job_id, test_case | Test PASS verdict |
| `test.verdict_failed` | job_id, test_case, reason | Test FAIL verdict |
| `test.verdict_error` | job_id, test_case, error | Test ERROR verdict |
| `test.verdict_inconc` | job_id, test_case | Test INCONC verdict |
| `log.message` | job_id, message, level | Log message |
| `agent.connected` | agent_name, version | Agent connects |
| `agent.disconnected` | agent_name | Agent disconnects |
| `agent.updated` | agent_name, old_version, new_version | Agent updated |
| `system.alert` | message, severity | System alert |
| `system.error` | message, error_code | System error |
| `system.probe_registered` | probe_name, agent_name | Probe registered |
| `system.probe_unregistered` | probe_name, agent_name | Probe unregistered |

### 4.3 Event Message Format

```json
{
  "type": "job.running",
  "timestamp": 1705324200.5,
  "job_id": 12345,
  "agent_name": null,
  "data": {
    "progress": 45,
    "current_test": "TestCase1"
  }
}
```

### 4.4 Subscription Filtering

Connect with query parameters to filter events:

```javascript
// Subscribe to all events
const ws = new WebSocket("ws://localhost:8080/ws?client_id=client1");

// Subscribe to specific job's events
const ws = new WebSocket("ws://localhost:8080/ws?client_id=client1&job_ids=12345,12346");

// Subscribe to agent-related events
const ws = new WebSocket("ws://localhost:8080/ws?client_id=client1&agent_names=agent-1,agent-2");

// Subscribe to specific event types
const ws = new WebSocket("ws://localhost:8080/ws?client_id=client1&event_types=job.completed,job.failed");
```

### 4.5 Client-Side Update Subscription

```json
{
  "action": "subscribe",
  "filters": {
    "job_ids": [12345],
    "agent_names": ["agent-1"],
    "event_types": ["job.running", "test.verdict_passed"]
  }
}
```

## 5. HTTP Methods & Status Codes

| Method | Purpose | Status Codes |
|--------|---------|-------------|
| GET | Retrieve resource | 200, 304, 404, 500 |
| POST | Create/execute action | 201, 202, 400, 409, 500 |
| PUT | Update resource | 200, 204, 400, 404, 500 |
| PATCH | Partial update | 200, 204, 400, 404, 500 |
| DELETE | Remove resource | 204, 400, 404, 500 |
| HEAD | Check resource exists | 200, 404 |
| OPTIONS | Get available methods | 200 |

## 6. Content Negotiation

### Supported Formats

- **JSON**: `application/json` (default)
- **Gzip**: `Content-Encoding: gzip` (automatic compression)
- **Text**: `text/plain` (logs)

### Compression

Large responses can be gzip-compressed:

```bash
# Request compressed response
curl -H "Accept-Encoding: gzip" \
     "http://localhost:8080/testerman/run/v1/jobs/12345/log?compress=true"

# Server returns:
# Content-Encoding: gzip
# Content-Type: application/json
# body: [gzip-compressed JSON]
```

## 7. Pagination (Phase 3b)

Large result sets support pagination:

```
GET /testerman/run/v1/jobs?page=1&page_size=50

{
  "status": 200,
  "data": {
    "items": [...],
    "pagination": {
      "page": 1,
      "page_size": 50,
      "total": 1000,
      "pages": 20
    }
  }
}
```

## 8. Rate Limiting (Phase 3c)

Rate limiting headers:

```
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1705328000
```

## 9. Authentication & Authorization (Phase 3c)

### JWT Token

```bash
curl -H "Authorization: Bearer <token>" \
     "http://localhost:8080/testerman/run/v1/version"
```

Token payload:
```json
{
  "sub": "username",
  "role": "admin",
  "permissions": ["job.schedule", "file.read"],
  "exp": 1705328000
}
```

## 10. OpenAPI/Swagger Documentation

Automatic OpenAPI documentation available at:

```
http://localhost:8080/testerman/run/v1/docs
```

Swagger UI with interactive API testing included.

## 11. Migration Path from XML-RPC

| XML-RPC Call | REST Endpoint | Method |
|--------------|---------------|--------|
| `getVersion()` | `/testerman/run/v1/version` | GET |
| `getWsVersion()` | `/testerman/run/v1/version` | GET |
| `scheduleAts(...)` | `/testerman/run/v1/jobs/schedule-ats` | POST |
| `scheduleCampaign(...)` | `/testerman/run/v1/jobs/schedule-campaign` | POST |
| `getJobInfo(...)` | `/testerman/run/v1/jobs/{job_id}` | GET |
| `getJobLog(...)` | `/testerman/run/v1/jobs/{job_id}/log` | GET |
| `sendSignal(...)` | `/testerman/run/v1/jobs/{job_id}/signal` | POST |
| `rescheduleJob(...)` | `/testerman/run/v1/jobs/{job_id}/reschedule` | POST |
| `getFile(...)` | `/testerman/run/v1/files/content` | GET |
| `putFile(...)` | `/testerman/run/v1/files/content` | POST |
| `getDirectoryListing(...)` | `/testerman/run/v1/files` | GET |
| `removeFile(...)` | `/testerman/run/v1/files` | DELETE |
| `getRegisteredAgents()` | `/testerman/run/v1/agents` | GET |
| `getRegisteredProbes()` | `/testerman/run/v1/probes` | GET |
| `restartAgent(...)` | `/testerman/run/v1/agents/{agent}/restart` | POST |
| `updateAgent(...)` | `/testerman/run/v1/agents/{agent}/update` | POST |
| `deployProbe(...)` | `/testerman/run/v1/agents/{agent}/deploy` | POST |
| `undeployProbe(...)` | `/testerman/run/v1/agents/{agent}/probes/{probe}` | DELETE |
| `getCounter(...)` | `/testerman/run/v1/counters/{name}` | GET |
| `getCounters(...)` | `/testerman/run/v1/counters` | GET |

## 12. Implementation Phases

### Phase 3a: Core REST API (Current)
- ✅ REST server with FastAPI
- ✅ Core endpoints: version, status, jobs, files, counters, agents
- ✅ Request/response validation with Pydantic
- ✅ OpenAPI documentation
- ✅ Comprehensive test suite

### Phase 3b: WebSocket Events & Features
- ⏳ Real-time event streaming
- ⏳ Event subscriptions and filtering
- ⏳ Pagination and filtering
- ⏳ Rate limiting

### Phase 3c: Authentication & Security
- ⏳ JWT token generation and validation
- ⏳ Role-based access control (RBAC)
- ⏳ Request signing for agent communication
- ⏳ HTTPS enforcement

### Phase 3d: gRPC Agent Protocol
- ⏳ gRPC service definition
- ⏳ Agent streaming support
- ⏳ Bidirectional streaming for events

## 13. Performance Targets

- **Response Time**: < 100ms (p95) for standard requests
- **Throughput**: 1000+ requests/second
- **WebSocket Connections**: 1000+ concurrent
- **File Operations**: Streaming for large files
- **Log Retrieval**: Efficient pagination and compression

## 14. Error Responses

### Standard Error Response

```json
{
  "status": 400,
  "data": null,
  "message": "Bad Request",
  "error": "Invalid job_id: must be a positive integer"
}
```

### Error Codes

| Code | Meaning |
|------|---------|
| `INVALID_PARAM` | Invalid parameter value |
| `MISSING_PARAM` | Required parameter missing |
| `NOT_FOUND` | Resource not found |
| `CONFLICT` | Resource conflict |
| `UNAUTHORIZED` | Authentication required |
| `FORBIDDEN` | Insufficient permissions |
| `SERVER_ERROR` | Internal server error |
| `SERVICE_UNAVAILABLE` | Service temporarily unavailable |

---

## Appendix A: XML-RPC to REST Examples

### Example 1: Schedule ATS

**XML-RPC**:
```xml
<?xml version="1.0"?>
<methodCall>
  <methodName>scheduleAts</methodName>
  <params>
    <param><value><string>ats TestSuite { ... }</string></value></param>
    <param><value><string>test-001</string></value></param>
    <param><value><string>admin</string></value></param>
    <param><value><double>1705324200</double></value></param>
    <param><value><array>...</array></value></param>
    <param><value><array>...</array></value></param>
  </params>
</methodCall>
```

**REST**:
```bash
curl -X POST "http://localhost:8080/testerman/run/v1/jobs/schedule-ats" \
  -H "Content-Type: application/json" \
  -d '{
    "source": "ats TestSuite { ... }",
    "job_id": "test-001",
    "username": "admin",
    "start_at": 1705324200,
    "session": [...],
    "groups": [...]
  }'
```

### Example 2: Get Job Log

**XML-RPC**:
```xml
<?xml version="1.0"?>
<methodCall>
  <methodName>getJobLog</methodName>
  <params>
    <param><value><i4>12345</i4></value></param>
    <param><value><boolean>true</boolean></value></param>
  </params>
</methodCall>
```

**REST**:
```bash
curl "http://localhost:8080/testerman/run/v1/jobs/12345/log?compress=true"
```

---

**Document Version**: 3.0.0-alpha  
**Next Review**: Phase 3b completion  
**Maintainer**: Testerman Team
