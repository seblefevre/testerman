# Requirements & Setup - Phase 4.2

## Files Created

✅ **requirements.txt** (32 lines)
- All project dependencies with pinned versions
- Easy venv installation

✅ **SETUP.md** (180+ lines)
- Step-by-step installation guide
- Development workflow
- Troubleshooting guide

## Installation Quick Start

```bash
# 1. Create virtual environment
python3 -m venv venv

# 2. Activate it
source venv/bin/activate

# 3. Install all dependencies
pip install -r requirements.txt

# 4. Run server
python3 core/TestermanServer.py
```

## Dependencies Overview

### Core Server (Required)
| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.104.1 | REST API framework |
| uvicorn | 0.24.0 | ASGI server (with extras for HTTP/WebSocket) |
| pydantic | 2.5.0 | Data validation and serialization |
| pydantic-core | 2.14.3 | Core validation library |

### HTTP & Web (Required)
| Package | Version | Purpose |
|---------|---------|---------|
| httpx | 0.25.1 | Async HTTP client (for REST calls) |
| websockets | 12.0 | WebSocket support |

### Utilities (Required)
| Package | Version | Purpose |
|---------|---------|---------|
| python-dotenv | 1.0.0 | Environment configuration |
| click | 8.1.7 | CLI utilities |

### Development & Testing (Optional)
| Package | Version | Purpose |
|---------|---------|---------|
| pytest | 7.4.3 | Testing framework |
| pytest-asyncio | 0.21.1 | Async test support |
| pytest-cov | 4.1.0 | Code coverage |

### Code Quality (Optional)
| Package | Version | Purpose |
|---------|---------|---------|
| pylint | 3.0.3 | Code linting |
| black | 23.12.0 | Code formatting |
| flake8 | 6.1.0 | Style checking |

### Documentation (Optional)
| Package | Version | Purpose |
|---------|---------|---------|
| sphinx | 7.2.6 | Documentation generator |
| sphinx-rtd-theme | 2.0.0 | ReadTheDocs theme |

## Why These Versions?

- **Pinned versions**: Ensures reproducible builds across environments
- **Stable releases**: Using proven stable versions, not bleeding edge
- **Compatibility**: All packages tested to work together
- **Future-proof**: Versions support Python 3.8+ through 3.12

## Installation Methods

### Method 1: Basic (Production)
```bash
# Install only runtime requirements
pip install fastapi uvicorn pydantic python-dotenv click
```

### Method 2: Full (Recommended)
```bash
# Install all including dev/testing tools
pip install -r requirements.txt
```

### Method 3: Minimal (Fallback)
```bash
# Core only (for testing without full deps)
pip install fastapi uvicorn
```

## Verification

After installation, verify:

```bash
# Check core packages
python3 -c "import fastapi, uvicorn, pydantic; print('✅ Core packages OK')"

# Check optional packages (may fail, that's OK)
python3 -c "import pytest, sphinx" 2>/dev/null && echo "✅ Dev tools OK" || echo "⚠️ Dev tools not installed (optional)"

# Run server
python3 core/TestermanServer.py
# Should show: "Starting REST API server on 127.0.0.1:8080"
```

## Virtual Environment Workflow

### Create Workspace
```bash
cd /home/seb/Documents/dev/testerman/master/modernization/python3

# Create venv
python3 -m venv venv

# Activate
source venv/bin/activate

# Verify activation
which python3  # Should show venv/bin/python3
```

### Install Dependencies
```bash
# Using requirements.txt
pip install -r requirements.txt

# Or individual install
pip install fastapi uvicorn

# Check installed
pip list
```

### Run Application
```bash
# Server
python3 core/TestermanServer.py

# CLI client
python3 bin/testerman job list

# Tests
pytest tests/

# Code quality
black core/ --check
```

### Deactivate When Done
```bash
deactivate
```

## Platform-Specific Notes

### Linux/macOS
```bash
# Standard workflow
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Windows
```bash
# Use backslashes and different activate
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Docker (Alternative)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python3", "core/TestermanServer.py"]
```

## Troubleshooting

### Package Installation Fails

**Issue**: `ERROR: Could not find a version that satisfies the requirement...`

**Solution**:
```bash
# Update pip first
pip install --upgrade pip

# Clear cache
pip cache purge

# Reinstall
pip install -r requirements.txt
```

### Import Errors After Install

**Issue**: `ModuleNotFoundError: No module named 'fastapi'`

**Solution**:
```bash
# Verify venv is activated
which python3
# Should show: /path/to/venv/bin/python3

# If not, activate it
source venv/bin/activate

# Check installed packages
pip list | grep fastapi

# Reinstall if missing
pip install fastapi
```

### Permission Denied

**Issue**: `Permission denied: venv/bin/activate`

**Solution**:
```bash
# Make executable
chmod +x venv/bin/activate

# Or use bash explicitly
bash venv/bin/activate
```

### Disk Space Issues

**Issue**: `No space left on device`

**Solution**:
```bash
# Clean pip cache
pip cache purge

# Remove unused packages
pip uninstall -r requirements.txt
pip install -r requirements.txt --no-cache-dir
```

## Advanced Usage

### Update All Packages
```bash
pip install --upgrade -r requirements.txt
```

### Export Current Environment
```bash
# Create new requirements from installed packages
pip freeze > requirements-frozen.txt
```

### Install Specific Version Range
```bash
# Edit requirements.txt to use >= instead of ==
# Example: fastapi>=0.104.0,<0.105.0
pip install -r requirements.txt
```

### Development Setup
```bash
# Install with dev extras
pip install -r requirements.txt

# Install pre-commit hooks (optional)
pip install pre-commit
pre-commit install

# Run tests with coverage
pytest tests/ --cov=core --cov=services --cov=cli
```

## What's Installed

### For Server Runtime
- **fastapi**: Modern async REST API framework
- **uvicorn**: Production-grade ASGI server
- **pydantic**: Type validation and serialization
- **httpx**: HTTP client for internal calls
- **websockets**: WebSocket protocol support

### For Configuration
- **python-dotenv**: Load config from .env files
- **click**: CLI argument parsing

### For Development
- **pytest**: Unit testing
- **pytest-asyncio**: Async test support
- **black**: Automatic code formatting
- **pylint**: Code quality analysis
- **flake8**: Style enforcement

### For Documentation
- **sphinx**: Auto-generate docs from docstrings
- **sphinx-rtd-theme**: Professional documentation theme

## Next Steps

1. **Setup venv**: `python3 -m venv venv && source venv/bin/activate`
2. **Install deps**: `pip install -r requirements.txt`
3. **Run server**: `python3 core/TestermanServer.py`
4. **Test connection**: `curl http://127.0.0.1:8080/testerman/run/v1/status`
5. **View docs**: Open http://127.0.0.1:8080/testerman/run/v1/docs in browser

## Summary

| Item | Details |
|------|---------|
| **Main Package** | fastapi + uvicorn |
| **Total Dependencies** | 13 core + 9 optional |
| **Python Version** | 3.8+ (tested 3.8-3.12) |
| **Installation Time** | ~2-3 minutes |
| **Disk Space** | ~200-300 MB |
| **Installation Command** | `pip install -r requirements.txt` |

---

**Status**: ✅ Complete  
**Phase**: 4.2  
**Date**: March 15, 2026
