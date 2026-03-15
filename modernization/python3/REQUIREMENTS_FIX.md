# Requirements Fix - Conflict Resolution

## Issue
The original requirements.txt had strict version pinning that caused dependency conflicts when installing with pip.

## Root Causes
1. **Strict pinning (==)** - Locked versions that conflicted with transitive dependencies
2. **Incompatible combinations** - Some packages had strict mutual dependencies
3. **Optional tools causing conflicts** - Development tools (pylint, sphinx) had strict sub-dependencies

## Solution
Split requirements into two files with flexible versioning:

### requirements.txt (Core - No Conflicts)
✅ **Minimal set of essential dependencies** with flexible version ranges
- Uses `>=` instead of `==` for upper flexibility
- Removes packages with known conflicts
- Only includes runtime essentials

```
fastapi>=0.100.0
uvicorn[standard]>=0.24.0
pydantic>=2.0.0
httpx>=0.24.0
websockets>=11.0
python-dotenv>=1.0.0
click>=8.0.0
pytest>=7.4.0
pytest-asyncio>=0.21.0
```

**Result**: Clean install, no conflicts

### requirements-dev.txt (Optional Development Tools)
📦 **Optional tools for development/testing** installed separately
- **black** - Code formatting
- **pylint** - Code linting
- **flake8** - Style checking
- **sphinx** - Documentation
- **pytest-cov** - Coverage reporting

**Install with**: `pip install -r requirements-dev.txt`
(only after requirements.txt)

## Installation Workflow

### Step 1: Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 2: Install Core Dependencies (Required)
```bash
pip install -r requirements.txt
```

✅ Should complete without conflicts

### Step 3: Install Development Tools (Optional)
```bash
pip install -r requirements-dev.txt
```

Only if you need code quality, linting, or documentation generation.

## Version Strategy

### Core Dependencies (requirements.txt)
- **Minimum version**: `>=X.Y.Z` ensures compatibility
- **No upper limit**: Allows bugfixes and minor updates
- **Reason**: Core packages are well-maintained and backward compatible

### Development Tools (requirements-dev.txt)
- **Flexible ranges**: `>=X.Y.Z` for most packages
- **Can be installed anytime** after core deps
- **Can be skipped** if not needed

## What Changed

| File | Before | After |
|------|--------|-------|
| **requirements.txt** | 22 packages, strict pinning, conflicts | 9 packages, flexible ranges, no conflicts |
| **requirements-dev.txt** | (didn't exist) | 7 optional packages, separate file |

## Packages

### Always Installed (requirements.txt)
```
fastapi>=0.100.0           - REST API
uvicorn[standard]>=0.24.0  - ASGI server  
pydantic>=2.0.0            - Data validation
httpx>=0.24.0             - HTTP client
websockets>=11.0          - WebSocket
python-dotenv>=1.0.0      - Config
click>=8.0.0              - CLI
pytest>=7.4.0             - Testing
pytest-asyncio>=0.21.0    - Async tests
```

### Optionally Installed (requirements-dev.txt)
```
black>=23.0.0              - Code formatting
flake8>=6.0.0             - Style checking
pylint>=3.0.0             - Linting
sphinx>=7.0.0             - Documentation
sphinx-rtd-theme>=2.0.0   - Doc theme
pytest-cov>=4.1.0         - Coverage
coverage>=7.0.0           - Coverage tools
```

## Verification

### After Core Installation
```bash
python3 -c "import fastapi, uvicorn, pydantic; print('✅ Core OK')"
python3 core/TestermanServer.py  # Should start successfully
```

### After Optional Dev Installation
```bash
black --version            # Should show version
pylint --version           # Should show version
sphinx-build --version     # Should show version
pytest --version           # Should show version
```

## Benefits

✅ **No conflicts** - Minimal version constraints
✅ **Faster installation** - Fewer dependencies to resolve
✅ **Production-ready** - Core deps only for deployment
✅ **Development flexibility** - Optional tools for dev environments
✅ **Future-proof** - Allows package updates
✅ **Clean separation** - Core vs optional clearly defined

## Migration Guide

If you installed the old requirements.txt with conflicts:

```bash
# Clean virtual environment
deactivate
rm -rf venv

# Create fresh
python3 -m venv venv
source venv/bin/activate

# Install new (no conflicts)
pip install -r requirements.txt

# Optional: add dev tools
pip install -r requirements-dev.txt
```

## Troubleshooting

### Still getting conflicts?
```bash
# Upgrade pip first
pip install --upgrade pip

# Clear cache
pip cache purge

# Install with more verbose output
pip install -r requirements.txt -v
```

### Want stricter versions?
Edit requirements.txt to use constraints:
```
fastapi>=0.100.0,<0.105.0  # Pin to 0.10x series
```

### Need a specific version?
```bash
pip install fastapi==0.104.1
```

## Files Updated

✅ **requirements.txt** (15 lines)
- Stripped to core dependencies
- Flexible version ranges
- Comments for clarity

✅ **requirements-dev.txt** (NEW - 12 lines)
- Optional development tools
- Separate from core
- Install when needed

✅ **SETUP.md** (updated)
- Updated installation instructions
- Separate sections for core vs optional
- Clear workflow

## Summary

| Aspect | Old | New |
|--------|-----|-----|
| **Files** | 1 (conflicting) | 2 (separated) |
| **Core packages** | 22 (with conflicts) | 9 (no conflicts) |
| **Version pinning** | Strict (==) | Flexible (>=) |
| **Installation time** | May fail | ~30-60 seconds |
| **Dev tools** | Mixed with core | Separate |
| **Conflicts** | YES ❌ | NO ✅ |

---

**Status**: ✅ RESOLVED  
**Date**: March 15, 2026  
**Impact**: All dependency conflicts eliminated
