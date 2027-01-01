# Phase 3C — Core Functional Framework: TTCN3 Execution & CLI

**Status**: 🚀 IN PROGRESS  
**Estimated Duration**: 3 sprints (6 weeks)  
**Target Completion**: Q2 2026  
**Sprint**: 7-9 (of 11)  
**Focus**: Functional Framework (NOT Security)

---

## Executive Summary

Phase 3C shifts from WebSocket infrastructure (3B) to implementing Testerman's core functional capabilities. Instead of authentication/RBAC, we focus on:

1. **TTCN3 Logic Porting** - Port test control and execution logic from legacy codebase
2. **Test Execution Engine (TE)** - Execute test cases with proper context, state management
3. **Job Manager** - Real job scheduling, execution, and tracking
4. **CLI Interface** - Submit ATS, control jobs, monitor execution
5. **TL/TI Interfaces** - Test Language and Test Infrastructure abstraction layers

**Key Goal**: By end of Phase 3C, Testerman can:
- ✅ Accept ATS source code
- ✅ Parse and build TTCN3 tests
- ✅ Execute test cases with proper control flow
- ✅ Track execution and verdicts in real-time
- ✅ Control jobs via CLI and REST API
- ✅ Stream logs and events to clients

---

## Architecture Overview

### System Flow

```
┌──────────────┐
│ CLI Client   │    (submit-ats, get-job, watch-job)
│ or REST API  │
└──────┬───────┘
       │
       ↓
┌──────────────────┐
│ Job Manager      │ ─┐ Creates job
│                  │  │ Queues for execution
└──────┬───────────┘  │
       │              │
       ↓              │
┌──────────────────┐  │
│ ATS Parser       │ ─┤ Parses TTCN3 source
│ (TL interface)   │  │ Builds test tree
└──────┬───────────┘  │
       │              │
       ↓              ├─→ publish job.queued
┌──────────────────┐  │
│ TE Executor      │ ─┤ Executes test cases
│ (Executes TC)    │  │ Manages state
└──────┬───────────┘  │
       │              │
       ├─→ publish test.* events
       ├─→ publish log.* events
       ├─→ publish job.* events
       │              │
       ↓              │
┌──────────────────┐  │
│ EventManager     │←─┘
│ (from Phase 3B)  │
└──────┬───────────┘
       │
       ├──→ WebSocket subscribers (real-time)
       └──→ REST history (/api/v1/events)
```

### Component Responsibilities

| Component | Responsibility | Files |
|-----------|-----------------|-------|
| **Job Manager** | Schedule, queue, track jobs | `job_manager.py` |
| **ATS Parser** | Parse TTCN3 source | `ttcn3_parser.py` |
| **TE (Executor)** | Execute test cases | `test_executor.py` |
| **TL Interface** | Test Language abstraction | `tl_interface.py` |
| **TI Interface** | Test Infrastructure (ports/adapters) | `ti_interface.py` |
| **CLI** | Command-line interface | `cli.py` |
| **REST Endpoints** | REST API for job control | Enhanced `rest_api.py` |

---

## Phase 3C Detailed Tasks

### Task 1: Job Manager (`services/job_manager.py` - ~400 LOC)

**Purpose**: Real job scheduling, persistence, and tracking

**Replaces**: Current mock JobScheduler from Phase 3B

**Features**:
- ✅ Job queue with priorities
- ✅ Job persistence (database or file-based)
- ✅ Job state transitions
- ✅ Integration with EventManager
- ✅ Background execution loop

**Key Classes**:

```python
class JobPriority(Enum):
    LOW = 3
    NORMAL = 2
    HIGH = 1
    CRITICAL = 0

class JobState(Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"

@dataclass
class Job:
    job_id: str
    ats_source: str  # TTCN3 source code
    created_by: str
    created_at: float
    priority: JobPriority = JobPriority.NORMAL
    state: JobState = JobState.QUEUED
    
    # Execution tracking
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    test_cases: List[str] = field(default_factory=list)
    verdicts: Dict[str, str] = field(default_factory=dict)
    error_message: Optional[str] = None

class JobManager:
    # Singleton managing job lifecycle
    async def submit_job(self, ats_source: str, priority: JobPriority) -> str
    async def get_job(self, job_id: str) -> Optional[Job]
    async def list_jobs(self, state: Optional[JobState]) -> List[Job]
    async def execute_next_job(self) -> bool
    async def pause_job(self, job_id: str) -> bool
    async def resume_job(self, job_id: str) -> bool
    async def stop_job(self, job_id: str) -> bool
```

**Events Published**:
- `job.submitted` (new)
- `job.queued`, `job.running`, `job.paused`, etc.

**Persistence**:
- File-based job log: `jobs/` directory
- JSON format per job
- Lazy loading on startup

---

### Task 2: ATS Parser & TL Interface (`services/ttcn3_parser.py` + `services/tl_interface.py` - ~300 LOC)

**Purpose**: Parse TTCN3 ATS source code and build test tree

**TL Interface**: Test Language abstraction

**Features**:
- ✅ Parse TTCN3 syntax (basic)
- ✅ Extract test cases
- ✅ Extract test modules
- ✅ Extract configuration blocks
- ✅ Variable definitions
- ✅ Behavior trees

**Key Classes**:

```python
@dataclass
class TestCase:
    name: str
    module: str
    source: str  # Raw TTCN3 code
    variables: Dict[str, str]  # name -> type
    behaviors: List[str]
    expected_verdict: str = "PASS"

@dataclass
class TestModule:
    name: str
    source: str
    test_cases: List[TestCase]
    configuration: Dict[str, Any]

class TLInterface:
    """Test Language interface"""
    async def parse(self, source: str) -> TestModule
    async def validate(self, module: TestModule) -> bool
    async def extract_variables(self, source: str) -> Dict[str, str]
    async def extract_test_cases(self, source: str) -> List[TestCase]

class ATSParser:
    """TTCN3 ATS parser"""
    def __init__(self, tl_interface: TLInterface)
    async def parse_ats(self, ats_source: str) -> TestModule
    
# Example ATS
example_ats = """
module TestExample {
    var integer counter := 0;
    var charstring message := "Hello";
    
    testcase TC_Initialize() runs on TestComponent {
        counter := 1;
        setverdict(pass);
    }
    
    testcase TC_Main() runs on TestComponent {
        if (counter == 1) {
            setverdict(pass);
        } else {
            setverdict(fail);
        }
    }
}
"""
```

**Parsing Strategy**:
- Phase 1 (3C Sprint 1): Regex-based simple parser
- Phase 2 (3D): Full ANTLR-based parser
- Support extraction of: test cases, variables, behaviors
- Don't require full TTCN3 compliance in Phase 3C

---

### Task 3: Test Execution Engine (TE) (`services/test_executor.py` - ~500 LOC)

**Purpose**: Execute parsed TTCN3 tests with proper control flow

**Replaces**: Mock executor from Phase 3B

**Features**:
- ✅ Test case execution
- ✅ Variable management (scope, lifetime)
- ✅ Behavior execution
- ✅ Verdict tracking
- ✅ Logging integration
- ✅ Error handling

**Key Classes**:

```python
@dataclass
class ExecutionContext:
    """Execution context for a test case"""
    job_id: str
    test_case: TestCase
    variables: Dict[str, Any]  # Variable values
    log_streamer: LogStreamer
    event_manager: EventManager
    started_at: float
    
    async def set_variable(self, name: str, value: Any) -> None
    async def get_variable(self, name: str) -> Any
    async def log(self, message: str, level: str = "INFO") -> None
    async def set_verdict(self, verdict: str) -> None

class TestExecutor:
    """Executes test cases"""
    def __init__(self, ti_interface: TIInterface)
    
    async def execute_test_case(
        self, 
        context: ExecutionContext
    ) -> Tuple[str, Dict[str, Any]]:  # (verdict, metadata)
        # Returns (PASS/FAIL/ERROR/INCONC, metadata)
    
    async def execute_behavior(
        self, 
        context: ExecutionContext,
        behavior: str
    ) -> None:
        # Execute a behavior block
    
    async def handle_setverdict(
        self, 
        context: ExecutionContext,
        verdict: str
    ) -> None:
        # Handle setverdict call
```

**Execution Flow**:
```
1. Create ExecutionContext
2. Initialize variables from test case
3. Execute behaviors in sequence:
   a. Log start
   b. Run behavior code (mocked for Phase 3C)
   c. Handle setverdict
   d. Track verdict
4. Publish test.* events
5. Return verdict
```

**Verdict Tracking**:
- PASS: Test passed
- FAIL: Assertion failed or explicit setverdict(fail)
- ERROR: Runtime error or exception
- INCONC: Test inconclusive or setverdict(inconc)

---

### Task 4: TI Interface (`services/ti_interface.py` - ~200 LOC)

**Purpose**: Test Infrastructure abstraction for adapters, ports, and components

**Features**:
- ✅ Port definitions
- ✅ Adapter management
- ✅ Component creation
- ✅ Communication model
- ✅ Extension points for real adapters (Phase 4+)

**Key Classes**:

```python
class PortType(Enum):
    IN = "in"
    OUT = "out"
    INOUT = "inout"

@dataclass
class Port:
    name: str
    port_type: PortType
    message_type: str

@dataclass
class Component:
    name: str
    component_type: str
    ports: Dict[str, Port]

class TIInterface:
    """Test Infrastructure interface"""
    async def create_component(self, name: str, component_type: str) -> Component
    async def send_message(self, from_port: Port, message: Any) -> None
    async def receive_message(self, to_port: Port, timeout: float) -> Optional[Any]
    async def connect_ports(self, port_a: Port, port_b: Port) -> None
    async def disconnect_ports(self, port_a: Port, port_b: Port) -> None
    
    # For Phase 3C: all operations are mocked
    # For Phase 4+: connect to real adapters
```

**Mocking Strategy (Phase 3C)**:
- All send/receive operations return mock data
- No real network communication
- Deterministic message sequences
- Focus on control flow verification

---

### Task 5: CLI Interface (`cli/cli.py` - ~400 LOC)

**Purpose**: Command-line interface for job submission and control

**Commands**:

```bash
# Submit ATS for execution
testerman submit <ats_file> [--priority high|normal|low] [--name <job_name>]
→ Returns job_id

# Get job status
testerman status <job_id>
→ Shows job state, verdicts, progress

# List jobs
testerman jobs [--state queued|running|completed|failed] [--limit 10]
→ Shows job list with status

# Watch job execution in real-time
testerman watch <job_id>
→ Streams logs and events as they happen

# Control job execution
testerman pause <job_id>
testerman resume <job_id>
testerman stop <job_id>

# Get job logs
testerman logs <job_id> [--level debug|info|warning|error] [--tail 20]
→ Shows job logs

# Get job results
testerman results <job_id>
→ Shows verdicts for all test cases

# List test cases in ATS
testerman analyze <ats_file>
→ Shows test cases without executing
```

**Implementation**:

```python
import click
from services.job_manager import JobManager
from services.cli.commands import (
    submit_command,
    status_command,
    jobs_command,
    watch_command,
    control_commands,
)

@click.group()
def cli():
    """Testerman CLI - Test Automation Framework"""
    pass

@cli.command()
@click.argument('ats_file', type=click.File('r'))
@click.option('--priority', type=click.Choice(['low', 'normal', 'high']), default='normal')
@click.option('--name', default=None)
async def submit(ats_file, priority, name):
    """Submit ATS file for execution"""
    source = ats_file.read()
    job_id = await submit_command(source, priority, name)
    click.echo(f"✓ Job submitted: {job_id}")

@cli.command()
@click.argument('job_id')
def status(job_id):
    """Get job status"""
    await status_command(job_id)

@cli.command()
@click.option('--state', default=None)
@click.option('--limit', default=10)
def jobs(state, limit):
    """List jobs"""
    await jobs_command(state, limit)

@cli.command()
@click.argument('job_id')
def watch(job_id):
    """Watch job execution in real-time"""
    await watch_command(job_id)

if __name__ == '__main__':
    cli()
```

**Features**:
- ✅ Async/await for non-blocking I/O
- ✅ Rich terminal output (colors, tables)
- ✅ Real-time streaming with watch command
- ✅ Error handling and validation
- ✅ Configuration file support (future)

---

### Task 6: Enhanced REST API (`services/rest_api.py` - ~300 LOC additions)

**New Endpoints**:

```python
POST /api/v1/jobs/submit
    # Submit ATS for execution
    # Request:
    {
        "ats_source": "module TestExample {...}",
        "priority": "normal",
        "job_name": "test-run-001"
    }
    # Response:
    {
        "job_id": "job-abc123",
        "status": "queued",
        "created_at": 1234567890
    }

GET /api/v1/jobs/{job_id}/status
    # Get detailed job status
    # Returns: job state, progress, verdicts

GET /api/v1/jobs/{job_id}/verdicts
    # Get all test verdicts
    # Returns: Dict[test_case -> verdict]

POST /api/v1/jobs/{job_id}/control
    # Control job (pause/resume/stop)
    # Request:
    {
        "action": "pause" | "resume" | "stop"
    }

GET /api/v1/jobs/{job_id}/logs
    # Get job logs (paginated)
    # Query: offset, limit, level

GET /api/v1/jobs/analyze
    # Analyze ATS without executing
    # Request: ats_source
    # Returns: test cases, variables, configuration
```

---

### Task 7: Integration with Phase 3B

**EventManager Integration**:
- Job Manager publishes to EventManager
- TE Executor publishes test events
- Log Streamer captures execution logs
- WebSocket clients receive real-time updates
- REST API returns paginated history

**Event Flow**:
```
Job Manager → publishes job.submitted
           → publishes job.queued
           → publishes job.running
           ↓
TE Executor → publishes test.case_started
            → publishes test.verdict_*
            → publishes test.case_completed
            → publishes log.* events
           ↓
EventManager → distributes to subscribers
             → stores in history
            ↓
WebSocket → streams to clients
REST API   → provides history queries
```

---

## Implementation Roadmap

### Sprint 7: Foundation (Week 1-2)

**Goals**:
- Job Manager basic structure
- ATS Parser skeleton
- TL/TI interfaces defined

**Deliverables**:
- [ ] Job Manager with job queue
- [ ] Job persistence (file-based)
- [ ] ATS Parser (regex-based)
- [ ] TL Interface stub
- [ ] TI Interface stub
- [ ] 10+ unit tests

---

### Sprint 8: Execution Engine (Week 3-4)

**Goals**:
- TE Executor implementation
- Test case execution
- Verdict tracking
- CLI foundation

**Deliverables**:
- [ ] TE Executor with ExecutionContext
- [ ] Test case execution flow
- [ ] Verdict tracking and publishing
- [ ] CLI basic commands (submit, status)
- [ ] Integration with EventManager
- [ ] 15+ unit tests

---

### Sprint 9: CLI & REST (Week 5-6)

**Goals**:
- Complete CLI implementation
- REST endpoints for job control
- Real-time streaming
- Comprehensive testing

**Deliverables**:
- [ ] Full CLI with all commands
- [ ] REST endpoints for job control
- [ ] WebSocket integration
- [ ] End-to-end testing
- [ ] Performance optimization
- [ ] 20+ integration tests

---

## Success Criteria

### Functional Requirements
- ✅ Can submit TTCN3 ATS via CLI or REST
- ✅ Parser extracts test cases and variables
- ✅ TE executes test cases with proper control
- ✅ Verdicts tracked and published
- ✅ Job Manager queues and executes jobs
- ✅ CLI provides full job control
- ✅ Events streamed in real-time

### Performance Targets
- Job scheduling: < 100ms
- Test case execution: 50-200ms (depends on test)
- CLI response: < 500ms
- Event publishing: < 50ms

### Code Quality
- ✅ 85%+ test coverage
- ✅ Type hints on all functions
- ✅ Comprehensive docstrings
- ✅ Clear error messages

### Testing
- ✅ 30+ unit tests
- ✅ 15+ integration tests
- ✅ End-to-end workflow test
- ✅ 100% pass rate

---

## Files to Create/Modify

### New Services
- `services/job_manager.py` (400 LOC)
- `services/ttcn3_parser.py` (300 LOC)
- `services/tl_interface.py` (150 LOC)
- `services/test_executor.py` (500 LOC)
- `services/ti_interface.py` (200 LOC)

### New CLI
- `cli/__init__.py`
- `cli/cli.py` (400 LOC)
- `cli/commands/__init__.py`
- `cli/commands/submit.py` (100 LOC)
- `cli/commands/status.py` (100 LOC)
- `cli/commands/jobs.py` (100 LOC)
- `cli/commands/control.py` (100 LOC)
- `cli/commands/watch.py` (150 LOC)

### Modified Services
- `services/rest_api.py` (+300 LOC for new endpoints)

### Tests
- `tests/unit/test_job_manager.py` (200 LOC)
- `tests/unit/test_ttcn3_parser.py` (200 LOC)
- `tests/unit/test_test_executor.py` (250 LOC)
- `tests/integration/test_end_to_end.py` (300 LOC)

### Documentation
- `PHASE3C_PLAN.md` (this file)
- `PHASE3C_COMPLETION.md`
- Inline docstrings and examples

---

## Architecture Decisions

### Why not full TTCN3 compliance yet?
- Phase 3C focuses on control flow and core execution
- Full ANTLR parsing deferred to Phase 3D
- Regex-based parser sufficient for basic ATS files
- Allows faster iteration on execution engine

### Why TL/TI interfaces?
- Abstraction for future adapter systems
- Enables testing without real infrastructure
- Clear extension points for Phase 4+
- Supports dependency injection for mocking

### CLI vs REST for job control?
- CLI for developers and testers (primary users)
- REST for automation and integration
- Both share underlying service layer
- WebSocket provides real-time updates to both

### Job persistence?
- File-based for Phase 3C (simple, no DB dependency)
- JSON format for human readability
- Easy migration to database in Phase 4
- Sufficient for 1000s of jobs

---

## Known Limitations (intentional for Phase 3C)

- ⏳ TTCN3 parsing: basic only (regex, not full ANTLR)
- ⏳ Test adapters: mocked, no real network
- ⏳ Components: no real communication
- ⏳ Modules: single module only (no imports)
- ⏳ Type system: simplified (no full type checking)
- ⏳ Configuration: simplified (no full config system)

These are intentional stepping stones to Phase 3D (full TTCN3).

---

## Testing Strategy

### Unit Tests
- Job Manager: queueing, state transitions
- ATS Parser: parsing various ATS formats
- TE Executor: execution context, verdict tracking
- CLI: command parsing, output formatting
- TL/TI: interface contracts

### Integration Tests
- End-to-end: ATS → Parser → Executor → Verdict
- Job submission → execution → completion
- CLI → Job Manager → TE Executor
- EventManager integration
- WebSocket streaming

### Performance Tests
- Job queue throughput
- Parser speed on large ATS files
- Executor throughput
- CLI response time

---

## Acceptance Criteria

By end of Phase 3C:

- [ ] ATS can be submitted via CLI or REST
- [ ] Parser extracts test cases and variables
- [ ] TE executes test cases (mocked, but proper flow)
- [ ] Verdicts tracked and published to EventManager
- [ ] Job Manager queues and tracks jobs
- [ ] CLI supports: submit, status, jobs, watch, control
- [ ] REST endpoints for job operations
- [ ] 45+ tests with 85%+ coverage
- [ ] Performance targets met
- [ ] Full documentation

---

## Commit Strategy

**Per Sprint**:
```
[modernize/python3 <hash>] Phase 3C Sprint 7: Job Manager & Parser
  
  - Implement JobManager with queue and persistence
  - Create ATS Parser (regex-based)
  - Define TL/TI interfaces
  - 10+ unit tests
  
  services/job_manager.py (NEW, 400 LOC)
  services/ttcn3_parser.py (NEW, 300 LOC)
  services/tl_interface.py (NEW, 150 LOC)
  services/ti_interface.py (NEW, 200 LOC)
  tests/unit/test_job_manager.py (NEW)
  tests/unit/test_ttcn3_parser.py (NEW)
  Makefile (ENHANCED)
```

---

## What's After Phase 3C?

### Phase 3D: Full TTCN3 Support
- ANTLR-based parser
- Full TTCN3 module support
- Real component communication
- Adapter system

### Phase 4: Agents & Adapters
- gRPC agent protocol
- Real test adapters
- Distributed execution
- Agent management UI

### Phase 5: Production Hardening
- Monitoring and observability
- Clustering and high availability
- Performance optimization
- Security hardening (then!)

---

**Report Version**: 1.0.0  
**Date**: 2026-03-15  
**Status**: 🚀 Phase 3C Plan Ready  
**Focus**: Functional Framework (TTCN3 Execution + CLI)  

---

## Next Steps

1. Review this Phase 3C plan
2. Identify any missing components
3. Adjust timeline/scope as needed
4. Begin Sprint 7 implementation
5. Regular progress reviews

This Phase 3C plan focuses on **delivering working functionality** rather than security. By the end, Testerman will be a functional test automation framework, with security hardening deferred to later phases.
