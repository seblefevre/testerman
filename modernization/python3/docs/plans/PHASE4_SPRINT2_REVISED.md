# Phase 4 - Test Executable (TE) Framework - Sprint 2 (REVISED)

**Status**: Specification & Planning  
**Updated**: 2025-01-13  
**Focus**: Unified TE Framework supporting MULTIPLE ATS models

## Context Update

After analysis of the Testerman codebase, we now understand:

1. **Legacy Model (v3)**: Python code with TTCN3-like APIs via TestermanTTCN3.py library
2. **Future Model (ttcn3)**: Pure TTCN3 syntax (to be interpreted/compiled)
3. **Both must coexist** in the TE framework

The Phase 4 Sprint 2 work must support **TE versioning** to handle multiple ATS models.

---

## Sprint 2 Goal

Create a **unified Test Executable framework** that:
- Manages multiple TE versions (legacy v3, future ttcn3, etc.)
- Provides version-agnostic TE interface
- Supports TE migration/upgrading
- Enables smooth transition from v3 to ttcn3

---

## Deliverables

### D1: TE Version Management System
**Status**: `not-started`  
**Folder**: `modernization/python3/core/`  
**Files**:
- `TestExecutableVersions.py` - TE version registry & loader
  - `VersionRegistry` - manages supported TE versions
  - `VersionLoader` - loads TE code for specific version
  - Version detection from ATS metadata

**Acceptance Criteria**:
- [ ] Registry supports v3, ttcn3, future versions
- [ ] Auto-detects ATS version from metadata/syntax
- [ ] Loads correct TE handler for version
- [ ] Fallback to legacy if version unavailable

---

### D2: TE Handler Abstraction
**Status**: `not-started`  
**Folder**: `modernization/python3/core/`  
**Files**:
- `TestExecutableHandler.py` - abstract TE handler interface
  - `TEHandler` (ABC) - defines TE execution interface
  - `v3Handler` - legacy Python+TTCN3-like API handler
  - `ttcn3Handler` - pure TTCN3 handler (future)

**Acceptance Criteria**:
- [ ] TEHandler defines execute(), prepare(), cleanup() interface
- [ ] v3Handler wraps TestermanTTCN3 execution
- [ ] ttcn3Handler prepared for pure TTCN3 (links to Phase 4 Sprint 3)
- [ ] Handlers integrate with JobManager

---

### D3: Ported v3 Sample - core_feature.ats
**Status**: `not-started`  
**Folder**: `modernization/python3/samples/`  
**Files**:
- `core_feature_v3.py` - Python3 port of legacy core_feature.ats
  - Uses TestermanTTCN3 TTCN3-like APIs
  - Demonstrates v3 pattern
  - Ready for test execution

**Details**:
```python
from TestermanTTCN3 import *

class core_feature(TestCase):
    def body(self):
        action("Initialize test")
        # Python code with TTCN3-like API calls
        setverdict(pass)
```

**Acceptance Criteria**:
- [ ] Ported from legacy syntax to Python3
- [ ] Uses TestermanTTCN3 library APIs
- [ ] Executes successfully via TE framework
- [ ] Results match expected test behavior

---

### D4: TE Metadata & Configuration
**Status**: `not-started`  
**Folder**: `modernization/python3/core/`  
**Files**:
- `TestExecutableMetadata.py` - TE metadata handling
  - Version specification in ATS files
  - Timeout configuration
  - Port mapping declarations
  - Codec/profile dependencies

**Example in ATS**:
```python
"""
Testerman ATS
Name: core_feature
Version: v3
Timeout: 30s
"""
```

**Acceptance Criteria**:
- [ ] Parses metadata from ATS comments/decorators
- [ ] Validates version compatibility
- [ ] Configures TE runtime based on metadata
- [ ] Reports incompatibilities

---

### D5: TE Execution Manager (Enhanced)
**Status**: `not-started`  
**Folder**: `modernization/python3/core/`  
**Files**:
- `TestExecutableManager.py` (enhanced)
  - Version-aware execution
  - Handler selection based on version
  - Execution scheduling & timeout

**Acceptance Criteria**:
- [ ] Routes to correct handler based on ATS version
- [ ] Timeout enforcement per TE
- [ ] Exception handling & cleanup
- [ ] Results aggregation across versions

---

### D6: Integration with JobManager
**Status**: `not-started`  
**Folder**: `modernization/python3/core/`  
**Files**:
- Integration points in `JobManager.py`
  - Version-aware job execution
  - Result storage for multiple versions
  - Version compatibility reporting

**Acceptance Criteria**:
- [ ] JobManager recognizes TE versions
- [ ] Routes jobs to VersionedTEManager
- [ ] Stores results with version metadata
- [ ] Reports version compatibility in UI

---

### D7: Migration Tooling
**Status**: `not-started`  
**Folder**: `modernization/python3/tools/`  
**Files**:
- `migrate_ats_to_v3.py` - Legacy ATS to v3 Python migration tool
  - Syntax transformation
  - API mapping (old→new)
  - Compatibility validation
  - Migration report

**Features**:
- Parse legacy ATS format
- Convert to Python3 + TestermanTTCN3
- Identify potential issues
- Generate migration warnings

**Acceptance Criteria**:
- [ ] Migrates basic legacy ATS to v3 Python
- [ ] Identifies syntax incompatibilities
- [ ] Reports unmigrated constructs
- [ ] Generates valid Python3 code

---

### D8: Testing & Validation
**Status**: `not-started`  
**Location**: `modernization/python3/tests/`  
**Files**:
- `test_te_versions.py` - Version system tests
- `test_v3_handler.py` - v3 handler tests
- `test_metadata.py` - Metadata parsing tests
- `test_migration.py` - Migration tool tests

**Test Coverage**:
- [ ] Version detection accuracy
- [ ] Handler routing correctness
- [ ] v3 execution with TestermanTTCN3
- [ ] Metadata parsing edge cases
- [ ] Migration tool on real ATS files
- [ ] Integration with JobManager

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                   Job Manager (Core)                         │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │                             │
┌───────▼────────────┐      ┌────────▼──────────┐
│ Test Executable    │      │ Version Registry  │
│ Manager            │      │ & Loader          │
└─────────┬──────────┘      └────────┬──────────┘
          │                         │
    ┌─────┴────────┐         ┌──────▼──────────┐
    │ Metadata     │         │ Version Handler │
    │ Parser       │         │ Factory         │
    └──────────────┘         └──────┬──────────┘
                                    │
          ┌─────────────────────────┼─────────────────────────┐
          │                         │                         │
    ┌─────▼──────┐           ┌─────▼──────┐           ┌─────▼──────┐
    │ v3 Handler │           │ ttcn3      │           │ Future     │
    │ (Python+   │           │ Handler    │           │ Handler    │
    │ TTCN3-like │           │ (Pure      │           │            │
    │ APIs)      │           │ TTCN3)     │           │            │
    └────────────┘           └────────────┘           └────────────┘
          │                        │                        │
    ┌─────▼──────────┐      ┌──────▼────────┐       ┌───────▼──────┐
    │ TestermanTTCN3 │      │ TTCN3 Parser/ │       │ TBD          │
    │ Library        │      │ Compiler      │       │              │
    └────────────────┘      └───────────────┘       └──────────────┘
```

---

## Implementation Sequence

1. **Phase 4.2.1**: Version management system (D1)
2. **Phase 4.2.2**: Handler abstraction (D2)
3. **Phase 4.2.3**: v3 handler implementation (D2 part 2)
4. **Phase 4.2.4**: Metadata system (D4)
5. **Phase 4.2.5**: TE Execution Manager (D5)
6. **Phase 4.2.6**: Sample porting (D3)
7. **Phase 4.2.7**: JobManager integration (D6)
8. **Phase 4.2.8**: Migration tooling (D7)
9. **Phase 4.2.9**: Testing suite (D8)
10. **Phase 4.2.10**: Sprint review & demo

---

## Dependencies & Prerequisites

- Phase 4.1: Complete TE framework foundation ✓
- TestermanTTCN3.py library ✓ (created in this context)
- JobManager integration hooks
- Codec & Profile managers (available in core)

---

## Success Metrics

- [ ] Multiple TE versions co-exist & execute correctly
- [ ] v3 handler successfully executes Python+TTCN3-like code
- [ ] Legacy ATS file ported and passes tests
- [ ] Version detection >95% accuracy
- [ ] Migration tool handles 80%+ of legacy syntax
- [ ] Zero test failures across version handlers
- [ ] Documentation updated with multi-version approach

---

## Next Phase (Sprint 3)

**Phase 4.3: Pure TTCN3 Interpretation & Compilation**

- ttcn3Handler full implementation
- TTCN3 parser/lexer completion
- TTCN3→Python IR compilation
- ttcn3 sample porting and execution

---

## Notes

- This Sprint provides the **infrastructure** for multiple models
- v3 handler makes use of existing TestermanTTCN3 library (ported to Python3)
- ttcn3 handler prepared but detailed implementation in Sprint 3
- Migration path clear: legacy → v3 (Python) → ttcn3 (future)
- All versions report unified results via TE Manager
