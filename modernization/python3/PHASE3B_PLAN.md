# Phase 3B — WebSocket Integration & Real-Time Event Streaming

**Status**: 🚀 IN PROGRESS  
**Estimated Duration**: 2 sprints (4 weeks)  
**Target Completion**: 2026-Q2  
**Sprint**: 5-6 (of 11)

## Executive Summary

Phase 3B completes the real-time capabilities of Testerman's modern REST + WebSocket architecture. While Phase 3A established the API contract and WebSocket infrastructure, Phase 3B integrates event publishing throughout the system and adds comprehensive WebSocket functionality.

**Key Goals**:
1. ✅ Complete WebSocket `/ws` endpoint implementation
2. ✅ Implement job scheduler with event publishing
3. ✅ Implement test executor with event publishing
4. ✅ Add pagination support for event history
5. ✅ Implement real-time log streaming
6. ✅ Add rate limiting middleware
7. ✅ Comprehensive integration testing
8. ✅ Load testing and performance validation

**Success Criteria**:
- All WebSocket events properly published by internal systems
- 20+ WebSocket integration tests with 95%+ pass rate
- 1000+ concurrent connections supported
- 10,000+ events/second throughput
- < 100ms event delivery latency (p95)
- Rate limiting properly enforced
- Zero memory leaks in long-running connections

---

## Architecture Overview

### Event Flow

```
┌─────────────────┐
│ Job Scheduler   │ ─┐
│                 │  │
└─────────────────┘  │
                     │
┌─────────────────┐  │  ┌──────────────────┐
│ Test Executor   │ ─┤─>│  EventManager    │
│                 │  │  │ (singleton)      │
└─────────────────┘  │  └──────────────────┘
                     │        │
┌─────────────────┐  │        │
│ Log Streamer    │ ─┘        ↓
│                 │  ┌──────────────────┐
└─────────────────┘  │  WebSocket Mgr   │
                     │  (subscriptions) │
                     └──────────────────┘
                            │
                            ↓
                     ┌──────────────────┐
                     │  WebSocket Clients
                     │  (browser, CLI)
                     └──────────────────┘
```

### Key Components

#### 1. Event Manager (Enhanced)
- **File**: `services/websocket_events.py`
- **Status**: Architecture exists, needs integration
- **Tasks**:
  - Add pagination support (offset/limit)
  - Add event filtering queries
  - Add performance monitoring
  - Thread-safe concurrent access

#### 2. Job Scheduler
- **File**: `services/job_scheduler.py` (NEW)
- **Lines of Code**: ~250 LOC
- **Responsibilities**:
  - Maintain job queue
  - Publish lifecycle events: `job.queued`, `job.running`, `job.paused`, `job.resumed`, `job.completed`, `job.failed`, `job.stopped`
  - Track job status
  - Return mock job results (Phase 4 will integrate real execution)

#### 3. Test Executor
- **File**: `services/test_executor.py` (NEW)
- **Lines of Code**: ~300 LOC
- **Responsibilities**:
  - Receive job execution commands
  - Publish test lifecycle events: `test.case_started`, `test.case_completed`
  - Publish verdict events: `test.verdict_passed`, `test.verdict_failed`, `test.verdict_error`, `test.verdict_inconc`
  - Publish log events: `log.message`, `log.debug`, `log.error`, `log.warning`
  - Simulate test execution with configurable delays

#### 4. Log Streamer
- **File**: `services/log_streamer.py` (NEW)
- **Lines of Code**: ~150 LOC
- **Responsibilities**:
  - Stream logs in real-time via WebSocket
  - Buffer logs efficiently (circular buffer)
  - Support log level filtering
  - Publish log events to EventManager

#### 5. WebSocket Endpoint (Enhanced)
- **File**: `services/rest_api.py` (modify `/ws` endpoint)
- **Current Status**: Skeleton only
- **Tasks**:
  - Handle connection lifecycle properly
  - Implement subscription protocol
  - Forward filtered events to clients
  - Handle graceful disconnection
  - Implement backpressure/flow control

#### 6. Rate Limiting Middleware
- **File**: `services/middleware.py` (NEW)
- **Lines of Code**: ~150 LOC
- **Responsibilities**:
  - Track requests per client/IP
  - Enforce rate limits (per-endpoint, per-client)
  - Return 429 Too Many Requests
  - Include X-RateLimit-* headers

---

## Detailed Implementation Plan

### Task 1: Create Job Scheduler (`services/job_scheduler.py`)

**Pseudo-code Structure**:
```python
class JobScheduler:
    _instance = None
    _jobs = {}  # Dict[str, JobInfo]
    _event_manager = EventManager.instance()
    
    def schedule_job(self, job_id: str, source: str, username: str) -> str:
        # Create job
        # Publish job.queued event
        # Add to queue
        # Start background execution
        return job_id
    
    def get_job_status(self, job_id: str) -> JobInfo:
        # Return current status from _jobs dict
        pass
    
    async def execute_job(self, job_id: str):
        # Publish job.running
        # Simulate execution (configurable delay)
        # Publish test.case_started for each test
        # Publish test.verdict_* for verdicts
        # Publish job.completed
        pass
    
    def stop_job(self, job_id: str):
        # Publish job.stopped
        pass
    
    async def _background_execution_loop(self):
        # Process queued jobs
        # Call execute_job() for each
        # Handle delays and failures
        pass
```

**Events Published**:
- `job.queued` - When job is scheduled
- `job.running` - When job starts executing
- `job.paused` - When job is paused (optional)
- `job.resumed` - When job resumes (optional)
- `job.completed` - When job finishes successfully
- `job.failed` - When job fails
- `job.stopped` - When job is manually stopped

**Test Cases**: 8-10
- Schedule multiple jobs
- Track job status transitions
- Handle concurrent job execution
- Mock job execution with delays
- Verify event publishing

### Task 2: Create Test Executor (`services/test_executor.py`)

**Pseudo-code Structure**:
```python
class TestExecutor:
    _instance = None
    _event_manager = EventManager.instance()
    
    async def execute_test_case(self, job_id: str, test_case: TestCase):
        # Publish test.case_started
        # Simulate test execution
        # Publish intermediate log events
        # Simulate test verdict (pass/fail/error)
        # Publish test.case_completed
        # Publish test.verdict_*
        pass
    
    async def generate_log_stream(self, job_id: str):
        # Generate mock log messages
        # Publish log.message events
        # Simulate different log levels
        pass
```

**Events Published**:
- `test.case_started` - When test case starts
- `test.case_completed` - When test case finishes
- `test.verdict_passed` - Test passed
- `test.verdict_failed` - Test failed
- `test.verdict_error` - Test error
- `test.verdict_inconc` - Test inconclusive
- `log.message` - Generic log entry
- `log.debug` - Debug level
- `log.error` - Error level
- `log.warning` - Warning level

**Test Cases**: 8-10
- Execute test case
- Verify verdict events
- Check log streaming
- Handle concurrent tests
- Simulate various verdicts

### Task 3: Implement WebSocket Endpoint (`services/rest_api.py`)

**Endpoint**: `GET /ws`

**Query Parameters**:
```
ws://localhost:8080/ws?client_id=cli1&job_ids=123,124&agent_names=agent-1&event_types=job.completed,log.message&history=50
```

**Parameters**:
- `client_id` (required): Unique client identifier
- `job_ids` (optional): Comma-separated job IDs to subscribe to
- `agent_names` (optional): Comma-separated agent names
- `event_types` (optional): Comma-separated event types
- `history` (optional): Number of historical events to receive (0-1000, default 10)

**Protocol**:

1. **Client connects**:
   ```json
   {
     "type": "subscribe",
     "client_id": "cli1",
     "filters": {
       "job_ids": [123, 124],
       "event_types": ["job.completed", "log.message"]
     }
   }
   ```

2. **Server sends historical events**:
   ```json
   {
     "type": "history",
     "count": 10,
     "events": [...]
   }
   ```

3. **Server streams real-time events**:
   ```json
   {
     "type": "event",
     "data": {
       "type": "job.completed",
       "timestamp": 1705324200.5,
       "job_id": 123,
       ...
     }
   }
   ```

4. **Client disconnects** (graceful or timeout)

**Implementation**:
```python
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    try:
        await websocket.accept()
        
        # Parse connection params
        params = websocket.query_params
        client_id = params.get("client_id")
        
        # Subscribe to EventManager
        manager = EventManager.instance()
        subscription = manager.subscribe(
            job_ids=parse_job_ids(params),
            agent_names=parse_agents(params),
            event_types=parse_event_types(params),
        )
        
        # Send history
        history = await manager.get_history(limit=int(params.get("history", 10)))
        for event in history:
            if subscription.matches(event):
                await websocket.send_json({
                    "type": "event",
                    "data": event.to_dict()
                })
        
        # Stream real-time events
        async for event in subscription.stream():
            await websocket.send_json({
                "type": "event",
                "data": event.to_dict()
            })
    
    except WebSocketDisconnect:
        manager.unsubscribe(subscription)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
```

**Test Cases**: 12-15
- Basic connection and disconnection
- Event filtering by job_id
- Event filtering by event_type
- Multiple concurrent clients
- Historical event delivery
- Real-time event streaming
- Subscription updates
- Connection timeout
- Malformed messages
- Large event volume
- Connection interleaving

### Task 4: Add Pagination Support

**Enhance EventManager**:
```python
async def get_history(self, offset: int = 0, limit: int = 100) -> List[Event]:
    """Get historical events with pagination."""
    return self._history[offset:offset+limit]

async def get_history_filtered(self, offset: int = 0, limit: int = 100,
                                filters: EventFilters = None) -> List[Event]:
    """Get filtered historical events."""
    filtered = [e for e in self._history if filters.matches(e)]
    return filtered[offset:offset+limit]
```

**New Endpoint**: `GET /api/v1/events`
```python
@app.get("/api/v1/events")
async def get_events(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    job_id: Optional[int] = None,
    event_type: Optional[str] = None,
    agent_name: Optional[str] = None,
) -> ApiResponse:
    """Get historical events with pagination."""
    manager = EventManager.instance()
    filters = EventFilters(
        job_ids=[job_id] if job_id else None,
        event_types=[event_type] if event_type else None,
        agent_names=[agent_name] if agent_name else None,
    )
    
    total = len(manager._history)
    events = await manager.get_history_filtered(offset, limit, filters)
    
    return create_response(
        200,
        data={
            "events": [e.to_dict() for e in events],
            "offset": offset,
            "limit": limit,
            "total": total,
            "has_more": offset + limit < total,
        }
    )
```

**Test Cases**: 5-7
- Pagination with defaults
- Pagination with custom offset/limit
- Pagination filtering
- Boundary conditions (offset > total)
- Large result sets

### Task 5: Implement Rate Limiting Middleware

**File**: `services/middleware.py`

**Strategy**: Token bucket per client

```python
class RateLimiter:
    def __init__(self, requests_per_second: int = 100, burst: int = 200):
        self.requests_per_second = requests_per_second
        self.burst = burst
        self._clients = {}  # Dict[client_id, TokenBucket]
    
    def is_allowed(self, client_id: str) -> bool:
        if client_id not in self._clients:
            self._clients[client_id] = TokenBucket(
                self.requests_per_second,
                self.burst
            )
        
        bucket = self._clients[client_id]
        return bucket.consume(1)

class TokenBucket:
    def __init__(self, refill_rate: float, capacity: float):
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.time()
    
    def consume(self, tokens: float = 1) -> bool:
        self._refill()
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False
    
    def _refill(self):
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.refill_rate
        )
        self.last_refill = now
```

**Middleware Integration**:
```python
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Get client identifier
    client_id = request.client.host
    
    # Check rate limit
    limiter = RateLimiter.instance()
    if not limiter.is_allowed(client_id):
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests"},
            headers={
                "X-RateLimit-Limit": "100",
                "X-RateLimit-Remaining": "0",
                "Retry-After": "1",
            }
        )
    
    response = await call_next(request)
    
    # Add rate limit headers
    response.headers["X-RateLimit-Limit"] = "100"
    response.headers["X-RateLimit-Remaining"] = str(int(limiter.get_remaining(client_id)))
    
    return response
```

**Test Cases**: 6-8
- Allow within limit
- Block exceeding limit
- Burst allowance
- Token refill
- Header presence
- Reset on new time window

### Task 6: Comprehensive WebSocket Integration Tests

**File**: `tests/integration/test_websocket_integration.py`

**Test Classes** (20+ tests):

```python
class TestWebSocketBasics:
    async def test_connect_and_disconnect()
    async def test_connection_params_required()
    async def test_invalid_client_id()

class TestWebSocketSubscriptions:
    async def test_subscribe_all_events()
    async def test_subscribe_by_job_id()
    async def test_subscribe_by_event_type()
    async def test_subscribe_by_agent_name()
    async def test_multiple_filters()
    async def test_subscribe_update()

class TestWebSocketEventStreaming:
    async def test_receive_real_time_events()
    async def test_event_delivery_order()
    async def test_event_timing()
    async def test_concurrent_clients()
    async def test_client_isolation()

class TestWebSocketHistoryAndPagination:
    async def test_receive_history_on_connect()
    async def test_history_limit()
    async def test_history_filtering()
    async def test_history_offset()

class TestWebSocketErrorHandling:
    async def test_malformed_json()
    async def test_invalid_filters()
    async def test_connection_timeout()
    async def test_server_error_recovery()

class TestWebSocketConcurrency:
    async def test_100_concurrent_connections()
    async def test_high_event_volume()
    async def test_memory_stability()
```

### Task 7: Load Testing

**File**: `tests/load/test_websocket_load.py`

**Scenarios**:
1. **Basic Load**: 100 concurrent connections, 1000 events/sec
2. **Stress**: 500 concurrent connections, 5000 events/sec
3. **Burst**: 1000 connections, 10,000 events/sec (spike)
4. **Sustained**: 200 connections for 5 minutes

**Metrics**:
- Event delivery latency (p50, p95, p99)
- Memory usage (baseline, peak, leak detection)
- CPU usage
- Event loss rate
- Connection success rate
- Disconnection handling

---

## Makefile Targets

```makefile
# Phase 3B targets
.PHONY: run-scheduler
run-scheduler:
	@echo "Starting job scheduler..."
	$(PYTHON_CMD) -m services.job_scheduler

.PHONY: run-executor
run-executor:
	@echo "Starting test executor..."
	$(PYTHON_CMD) -m services.test_executor

.PHONY: test-websocket
test-websocket:
	@echo "Running WebSocket integration tests..."
	$(PYTEST_CMD) tests/integration/test_websocket_integration.py -v

.PHONY: load-test-websocket
load-test-websocket:
	@echo "Running WebSocket load tests..."
	$(PYTEST_CMD) tests/load/test_websocket_load.py -v

.PHONY: phase3b
phase3b: test-rest test-websocket
	@echo "Phase 3B tests complete"
```

---

## Testing Strategy

### Unit Tests (per component)
- Job scheduler: 10 tests
- Test executor: 10 tests
- Log streamer: 8 tests
- Rate limiter: 8 tests
- Total: ~36 tests

### Integration Tests
- WebSocket functionality: 20+ tests
- Event flow end-to-end: 5 tests
- REST + WebSocket interaction: 5 tests
- Total: ~30 tests

### Load Tests
- Concurrent connections: 3 tests
- Event throughput: 2 tests
- Sustained load: 1 test
- Total: 6 tests

### Performance Targets
- REST endpoint: < 100ms (p95)
- WebSocket event delivery: < 50ms (p95)
- Event throughput: 10,000+ events/sec
- Concurrent connections: 1000+
- Memory: < 100MB for 1000 connections

---

## File Structure (New & Modified)

```
services/
├── rest_api.py           # MODIFY: enhance /ws endpoint
├── websocket_events.py   # MODIFY: add pagination, monitoring
├── job_scheduler.py      # NEW: job execution & events
├── test_executor.py      # NEW: test execution & events
├── log_streamer.py       # NEW: log streaming
└── middleware.py         # NEW: rate limiting

tests/
├── unit/
│   ├── test_job_scheduler.py           # NEW
│   ├── test_test_executor.py           # NEW
│   ├── test_log_streamer.py            # NEW
│   ├── test_rate_limiter.py            # NEW
│   └── test_rest_api.py                # MODIFY: add rate limiting tests
├── integration/
│   ├── test_websocket_integration.py   # NEW
│   └── test_rest_websocket_integration.py  # NEW
└── load/
    └── test_websocket_load.py          # NEW
```

---

## Acceptance Criteria

- ✅ Job scheduler publishes all required events
- ✅ Test executor publishes all test events
- ✅ Log streamer provides real-time log access
- ✅ WebSocket endpoint accepts connections and filters events
- ✅ Rate limiting enforced on REST endpoints
- ✅ 20+ integration tests pass
- ✅ Load test supports 1000+ concurrent WebSocket connections
- ✅ All events delivered with < 100ms latency (p95)
- ✅ No memory leaks in 1-hour sustained test
- ✅ 95%+ test pass rate
- ✅ All code has type hints and docstrings
- ✅ Comprehensive documentation in PHASE3B_COMPLETION.md

---

## Success Metrics

| Metric | Target | Status |
|--------|--------|--------|
| WebSocket Integration Tests | 20+ | 🔲 In Progress |
| Test Pass Rate | 95%+ | 🔲 In Progress |
| Event Delivery Latency (p95) | < 100ms | 🔲 In Progress |
| Max Concurrent Connections | 1000+ | 🔲 In Progress |
| Event Throughput | 10,000+/sec | 🔲 In Progress |
| Memory per Connection | < 100KB | 🔲 In Progress |
| Code Coverage | 85%+ | 🔲 In Progress |
| All Components Documented | 100% | 🔲 In Progress |

---

## Timeline

**Sprint 5** (Weeks 1-2):
- [ ] Job Scheduler implementation
- [ ] Test Executor implementation
- [ ] Log Streamer implementation
- [ ] WebSocket endpoint enhancement
- [ ] Unit tests (36 tests)

**Sprint 6** (Weeks 3-4):
- [ ] Pagination support
- [ ] Rate limiting middleware
- [ ] Integration tests (30 tests)
- [ ] Load testing
- [ ] Documentation & completion report

---

## Known Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| WebSocket memory leaks in long connections | Automated memory testing, connection pool cleanup |
| High event throughput overwhelming subscribers | Backpressure handling, connection buffering |
| Rate limiting too aggressive/lenient | Load testing to calibrate, monitoring |
| Event ordering issues | Timestamp-based ordering, sequence numbers |
| Client disconnection not cleaning up resources | Explicit cleanup in except handlers, timeout monitoring |

---

## Deliverables

### Code
- ✅ `services/job_scheduler.py` (~250 LOC)
- ✅ `services/test_executor.py` (~300 LOC)
- ✅ `services/log_streamer.py` (~150 LOC)
- ✅ `services/middleware.py` (~150 LOC)
- ✅ Enhanced `services/rest_api.py` (+100 LOC)
- ✅ Enhanced `services/websocket_events.py` (+80 LOC)

### Tests
- ✅ 36+ unit tests
- ✅ 30+ integration tests
- ✅ 6 load tests
- ✅ Total: 72+ tests

### Documentation
- ✅ PHASE3B_COMPLETION.md
- ✅ Component docstrings
- ✅ Test documentation
- ✅ Performance benchmarks

---

**Next Phase**: Phase 3C — Authentication & Security

---

**Report Version**: 1.0.0  
**Date**: 2026-03-15  
**Status**: 🚀 Phase 3B Ready to Implement
