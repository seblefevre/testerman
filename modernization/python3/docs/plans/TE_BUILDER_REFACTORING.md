# TE Builder Refactoring - Architecture Update

> **Historical implementation report.** The current architecture uses ATS profiles and `te_profiles/<profile>/generator.py`; see [ATS profiles](../ats-profiles.md).

## Summary

The `_create_te()` method in TestermanJobManager has been refactored to be a **dispatcher** that delegates to version-specific builders. This provides:

- **Separation of concerns**: Each language API version is self-contained
- **Extensibility**: Easy to add new versions (v2, v4, etc.) without modifying core logic
- **Maintainability**: Version-specific logic stays in `te_support/vX/builder.py`
- **Clean paths**: No circular dependencies or path manipulation issues

## Architecture

### Before (Monolithic)
```
TestermanJobManager._create_te()
    ├─ Import language_api
    ├─ Get te_builder
    ├─ Render template
    ├─ Write TE file
    └─ Create egg package
```

### After (Dispatcher Pattern)
```
TestermanJobManager._create_te(job_id, ats_source, ats_file, version)
    │
    ├─ _get_version_builder(version)
    │   └─ importlib.import_module(f'{version}.builder')
    │       ↓
    │   Returns: v3.builder module
    │
    └─ builder.create_te(job_id, ats_source, ats_file, version)
        │
        └─ V3TeBuilder.create_te()
            ├─ _render_template()
            ├─ Write TE file
            └─ _create_egg_package()
```

## File Structure

```
modernization/python3/
├── core/
│   └── TestermanServer.py
│       └── TestermanJobManager
│           ├── __init__()
│           │   └── Initializes te_support_root path
│           ├── _create_te()
│           │   └── Dispatcher
│           └── _get_version_builder()
│               └── Dynamic version loader
│
└── te_support/
    └── v3/
        ├── __init__.py
        │   └── Exports TeBuilder
        ├── builder.py
        │   └── TeBuilder class with create_te() method
        ├── TestermanTTCN3.py
        └── template.jinja2
```

## Key Changes

### 1. TestermanJobManager.__init__()
- Calculates `self.te_support_root` path
- Adds te_support to `sys.path` for imports
- Validates te_support directory exists

**Path Calculation**:
```python
# __file__ = .../modernization/python3/core/TestermanServer.py
modernization_python3_root = os.path.dirname(os.path.dirname(__file__))
self.te_support_root = os.path.join(modernization_python3_root, 'te_support')
# Result: .../modernization/python3/te_support
```

### 2. TestermanJobManager._create_te()
Now a clean dispatcher:
```python
def _create_te(self, job_id, ats_source, ats_file, version):
    builder_module = self._get_version_builder(version)
    builder = builder_module.TeBuilder(self.te_support_root)
    return builder.create_te(job_id, ats_source, ats_file, version)
```

### 3. TestermanJobManager._get_version_builder()
New method for version routing:
```python
def _get_version_builder(self, version):
    supported_versions = {'v3': 'v3'}  # Easy to extend
    
    if version not in supported_versions:
        raise ValueError(f"Unsupported version: {version}")
    
    import importlib
    builder_module = importlib.import_module(f'{version}.builder')
    return builder_module
```

### 4. te_support/v3/builder.py (NEW)
Self-contained V3 builder:
- `TeBuilder` class
- `create_te()`: Main entry point
- `_render_template()`: Template rendering logic
- `_create_egg_package()`: Packaging logic
- No external dependencies beyond Jinja2

### 5. te_support/v3/__init__.py (NEW)
Package initialization:
```python
from .builder import TeBuilder
__all__ = ['TeBuilder']
```

## Import Flow (No Circular Dependencies)

```
TestermanServer.__init__
    └─ self.te_support_root = .../te_support
    └─ sys.path.insert(0, te_support_root)

submit_job() → _create_te()
    └─ _get_version_builder('v3')
        └─ importlib.import_module('v3.builder')
            └─ from v3.builder import TeBuilder
                └─ from v3 import builder
                    ├─ No circular imports
                    ├─ te_support in sys.path
                    └─ Clean import
            └─ TeBuilder(te_support_root)
                └─ builder._validate_structure()
                    └─ Checks template.jinja2, TestermanTTCN3.py exist
```

## Extensibility Example

To add support for v4 (e.g., async Python):

1. Create `te_support/v4/` directory
2. Create `te_support/v4/builder.py` with `TeBuilder` class
3. Create `te_support/v4/__init__.py`
4. Update `_get_version_builder()`:
   ```python
   supported_versions = {'v3': 'v3', 'v4': 'v4'}
   ```

No other changes needed!

## Error Handling

- **Unsupported version**: Raises `ValueError`
- **Missing builder module**: Raises `ImportError`
- **Missing required files**: `TeBuilder._validate_structure()` raises `FileNotFoundError`
- **Template rendering**: Caught and logged with stack trace
- **Egg creation**: Caught and logged with stack trace

## Testing Done

✅ Path calculation verified
✅ v3.builder import works correctly
✅ TeBuilder instantiation works
✅ Required files validation works
✅ Version dispatcher logic works
✅ Unsupported version rejection works
✅ No circular dependencies

## Benefits

1. **Clean Separation**: Each version is independent
2. **Easy Testing**: Can test v3 builder in isolation
3. **Future Proof**: Adding v4, v5 doesn't touch core code
4. **Maintainable**: Version-specific bugs isolated to that version
5. **No Path Issues**: Using importlib, proper sys.path setup

## Backward Compatibility

- `submit_job()` behavior unchanged
- `_create_te()` signature unchanged
- ATS submission flow unchanged
- Job creation flow unchanged

Only the internal implementation changed from monolithic to dispatcher.
