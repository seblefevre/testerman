# Phase 4.2.6: JobManager Integration Guide

## Overview

Phase 4.2.6 implements multi-version support in the core JobManager without requiring modifications to the existing JobManager codebase. The integration is provided through:

1. **VersionAwareAtsJob** - Standalone replacement for traditional AtsJob
2. **VersionAwareJobMixin** - Can be mixed into existing Job classes
3. **JobManagerIntegrationAdapter** - Patches existing JobManager to add version awareness
4. **Utility Functions** - Helper functions for common operations

This approach maintains backward compatibility while adding new capabilities.

## Architecture

```
Traditional JobManager                 Enhanced JobManager (Phase 4.2.6)
├── AtsJob                            ├── AtsJob (unchanged)
│   ├── prepare()                     │   └── (optionally patched)
│   ├── run()                         │
│   └── cleanup()                     ├── VersionAwareAtsJob (NEW)
│                                     │   ├── prepare() (version-aware)
├── JobManager                        │   ├── execute_test()
│   ├── submitJob()                   │   ├── batch_execute()
│   ├── getJob()                      │   └── get_report()
│   └── (job execution)               │
                                      ├── Integration Functions
                                      │   ├── get_version_from_ats()
                                      │   ├── validate_ats_for_execution()
                                      │   └── get_ats_metadata()
                                      
                                      └── Underlying Frameworks
                                          ├── VersionManager
                                          ├── TestExecutableManager
                                          ├── HandlerFactory
                                          └── MetadataParser
```

## Integration Points

### 1. Version Detection

**Problem**: JobManager doesn't know about ATS version (legacy, v3, ttcn3)

**Solution**: Detect version on job prepare

```python
# Traditional way
job = AtsJob(name, source, path)
job.prepare()  # Only checks Python syntax

# With Phase 4.2.6
job = VersionAwareAtsJob(name, source, path)
job.prepare()  # Detects version (v3, ttcn3, legacy)
version = job.get_version()  # Returns 'v3'
```

### 2. Metadata Extraction

**Problem**: JobManager doesn't parse format-specific metadata

**Solution**: Extract version-specific metadata during prepare

```python
metadata = job.get_metadata()
# Returns:
# {
#   'name': 'MyTest',
#   'version': 'v3',
#   'timeout': 60.0,
#   'parameters': [...],
#   'tags': ['smoke', 'critical']
# }
```

### 3. Timeout Management

**Problem**: Fixed timeout doesn't account for test complexity

**Solution**: Use version-specific timeout defaults

```python
# v3: 300s (5 min) - fast Python execution
# ttcn3: 600s (10 min) - compiled TTCN3 can be slower
# legacy: 600s (10 min) - compatibility

timeout = job._get_version_timeout()  # Returns appropriate timeout
```

### 4. Handler Selection

**Problem**: JobManager doesn't route to version-specific handlers

**Solution**: Select handler based on detected version

```python
# Inside execute_test()
handler = HandlerFactory.create_handler(self._detected_version)
result = handler.execute(ats_path, test_class_name)
```

### 5. Statistics & Reporting

**Problem**: No per-version execution statistics

**Solution**: Aggregate statistics by version

```python
stats = job.get_statistics()
# Returns:
# {
#   'total_tests': 10,
#   'passed': 8,
#   'failed': 2,
#   'by_version': {
#     'v3': {'total': 10, 'passed': 8, 'failed': 2}
#   }
# }

report = job.get_report()  # Comprehensive execution report
```

## Usage Patterns

### Pattern 1: Direct Replacement

Use `VersionAwareAtsJob` directly as replacement for `AtsJob`:

```python
from modernization.python3.core.JobManagerIntegration import VersionAwareAtsJob

# Old code
# job = AtsJob(name, source, path)

# New code
job = VersionAwareAtsJob(name, source, path)
job.prepare()

# Execute tests
result = job.execute_test("MyTest", timeout=60.0)
print(f"Verdict: {result.verdict}")
```

### Pattern 2: Mixin Enhancement

Add version awareness to existing Job class:

```python
from core.JobManager import AtsJob
from modernization.python3.core.JobManagerIntegration import VersionAwareJobMixin

class EnhancedAtsJob(AtsJob, VersionAwareJobMixin):
    def __init__(self, name, source, path):
        AtsJob.__init__(self, name, source, path)
        VersionAwareJobMixin.__init__(self)
    
    def prepare(self):
        # Add version detection
        self.detect_version(self._source)
        
        # Extract metadata
        self.extract_version_metadata(self._path)
        
        # Call original prepare
        return super().prepare()
```

### Pattern 3: Adapter-based Patching

Patch existing JobManager automatically:

```python
from core.JobManager import AtsJob
from modernization.python3.core.JobManagerIntegration import \
    JobManagerIntegrationAdapter

# Apply patches
adapter = JobManagerIntegrationAdapter()
adapter.patch_ats_job_class(AtsJob)

# Now AtsJob has version detection automatically
job = AtsJob(name, source, path)
job.prepare()  # Version detection happens automatically
version = job._detected_version  # Access version info
```

### Pattern 4: Utility Functions

Quick operations without job wrapper:

```python
from modernization.python3.core.JobManagerIntegration import *

# Detect version
version = get_version_from_ats(source_code)

# Validate
is_valid, detected_version, errors = validate_ats_for_execution(file_path)

# Extract metadata
metadata = get_ats_metadata(file_path)
```

## Integration with Existing JobManager

### Option A: Parallel Implementation

Keep existing JobManager untouched, use new classes:

```python
# JobManager unchanged
jobs = JobManager()
jobs.submitJob(AtsJob(...))  # Traditional jobs work as before

# Use new version-aware jobs elsewhere
modern_job = VersionAwareAtsJob(...)
modern_job.prepare()
```

**Pros**: No risk of breaking existing code
**Cons**: Duplicate job classes

### Option B: Soft Patching

Enhance existing AtsJob with optional version support:

```python
from core.JobManager import AtsJob
from modernization.python3.core.JobManagerIntegration import \
    JobManagerIntegrationAdapter

# Apply patches to existing AtsJob class
adapter = JobManagerIntegrationAdapter()
adapter.patch_ats_job_class(AtsJob)

# Now all AtsJob instances get version detection
# Existing code continues to work unchanged
```

**Pros**: Upgrade existing code transparently
**Cons**: Modifies built-in classes

### Option C: Full Integration

Replace JobManager's job creation:

```python
# In JobManager.submitJob()

from modernization.python3.core.JobManagerIntegration import \
    JobManagerIntegrationAdapter

adapter = JobManagerIntegrationAdapter()

# Use version-aware job if source looks like new format
if self._shouldUseVersionAware(source):
    job_class = adapter.create_version_aware_job
else:
    job_class = AtsJob

job = job_class(name, source, path)
```

**Pros**: Automatic selection based on content
**Cons**: More complex JobManager modifications

## Implementation Checklist

### Phase 4.2.6 Deliverables

- [x] **JobManagerIntegration.py** - Core integration module
  - VersionAwareAtsJob class
  - VersionAwareJobMixin class  
  - JobManagerIntegrationAdapter class
  - Utility functions

- [ ] **Integration with existing JobManager** (optional)
  - Can be done incrementally
  - Doesn't block Phase 4.2.7 or 4.2.10

### Integration Levels

**Level 1: Available** (What we deliver)
- Integration module ready
- Can be imported and used
- Backward compatible
- No changes to core JobManager required

**Level 2: Soft Integration** (Optional enhancement)
- Patch AtsJob with mixin
- Version detection happens automatically
- No API changes

**Level 3: Full Integration** (Future enhancement)
- Replace job creation in JobManager
- Seamless multi-version support
- Requires JobManager review

## Example: Complete Integration Flow

```python
"""
Complete example of Phase 4.2.6 integration
"""

from modernization.python3.core.JobManagerIntegration import (
    VersionAwareAtsJob,
    get_version_from_ats,
    validate_ats_for_execution,
    get_ats_metadata
)

# Step 1: Create version-aware job
job_name = "MyATS"
ats_source = open('my_test.py').read()
ats_path = '/repository/my_test.py'

job = VersionAwareAtsJob(job_name, ats_source, ats_path)

# Step 2: Prepare job (detects version, extracts metadata)
job.prepare()

print(f"Version: {job.get_version()}")
print(f"Metadata: {job.get_metadata()}")

# Step 3: Execute tests
tests_to_run = [
    ('test_basic.py', 'TC_Basic'),
    ('test_advanced.py', 'TC_Advanced'),
]

results = job.batch_execute(tests_to_run)

# Step 4: Analyze results
for result in results:
    print(f"Test: {result.test_id}")
    print(f"Verdict: {result.verdict}")
    print(f"Duration: {result.duration}s")

# Step 5: Get statistics and report
stats = job.get_statistics()
print(f"Success rate: {stats.success_rate():.1%}")

report = job.get_report()
print(f"Report:\n{report}")
```

## Testing

### Unit Tests

See `tests/test_integration.py` for:
- Version detection from files
- Metadata extraction by version
- Batch execution
- Statistics accumulation
- Error handling

### Integration Testing

```bash
cd modernization/python3
python run_tests.py --module test_integration -v
```

## Migration Path

### For Existing Systems

1. **Phase 1**: Deploy Phase 4.2.6 module (no changes to JobManager)
2. **Phase 2**: Enable for new jobs using VersionAwareAtsJob
3. **Phase 3**: Gradually migrate existing jobs with adapter
4. **Phase 4**: (Optional) Full integration with JobManager

### For New Systems

Use VersionAwareAtsJob directly from the start.

## Performance Considerations

**Version Detection Overhead**: ~1-5ms (regex matching)
- Minimal compared to job preparation time
- Cached after first detection

**Handler Selection Overhead**: <1ms
- Simple registry lookup
- No dynamic loading

**Total Integration Overhead**: <10ms
- Negligible compared to test execution time

## Troubleshooting

### Problem: Version not detected

**Cause**: ATS doesn't match any detection pattern

**Solution**: 
1. Check file format matches expected pattern
2. Ensure imports are present (for v3)
3. Check module syntax (for ttcn3)

```python
# Debug
version = job.get_version()
info = job.get_version_info()
print(f"Detected: {version}, Info: {info}")
```

### Problem: Metadata extraction fails

**Cause**: Metadata format incorrect for version

**Solution**:
1. Validate metadata format matches version
2. Use parse_metadata with correct version
3. Check logs for specific errors

```python
metadata = job.get_metadata()
if metadata is None:
    print("Metadata extraction failed")
```

### Problem: Handler not found

**Cause**: Version not supported or invalid

**Solution**:
1. Check version in get_version_info()
2. Verify handler is registered
3. Check supported versions list

```python
info = job.get_version_info()
print(f"Supported: {info.supported if info else 'unknown'}")
```

## Reference

### Module Path
```
/home/seb/Documents/dev/testerman/master/
└── modernization/
    └── python3/
        └── core/
            └── JobManagerIntegration.py
```

### Dependencies
- `TestExecutableVersions.py` - Version management
- `TestExecutableManager.py` - Test orchestration
- `TestExecutableHandler.py` - Version handlers
- `TestExecutableMetadata.py` - Metadata parsing

### Next Steps

1. ✓ Phase 4.2.6 complete
2. → Phase 4.2.7: REST API endpoints
3. → Phase 4.2.10: Sprint completion

---

**Phase 4 Sprint 2 Status**: Phase 4.2.6 ✓ Complete
