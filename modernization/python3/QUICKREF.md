# Quick Reference — Python 3 Port Development

## One-Minute Setup

```bash
cd modernization/python3
make pyenv-setup
source .venv/bin/activate
make install-dev
make test
```

## Common Makefile Commands

| Command | Purpose |
|---------|---------|
| `make help` | Show all available targets |
| `make pyenv-setup` | Create virtual environment |
| `make install-dev` | Install all dev dependencies |
| `make test` | Run all tests |
| `make test-cov` | Run tests + coverage report |
| `make test-unit` | Run unit tests only |
| `make test-integration` | Run integration tests only |
| `make lint` | Run flake8 linter |
| `make check` | Run mypy type checker |
| `make black` | Format code with black |
| `make black-check` | Check formatting |
| `make test-all` | All checks + tests |
| `make clean` | Remove caches |

## Quick Testing

```bash
# All tests
pytest

# Specific test file
pytest tests/unit/test_tools.py -v

# Specific test
pytest tests/unit/test_tools.py::TestFormatTimestamp::test_format_timestamp_basic -v

# With coverage
pytest --cov=core --cov-report=html

# Only unit tests
pytest tests/unit/

# Only integration tests
pytest tests/integration/

# Verbose output
pytest -vv

# Stop on first failure
pytest -x

# Show print statements
pytest -s
```

## Porting a Module Checklist

1. Create `core/NewModule.py`:
   - Use Python 3 idioms
   - Add full type hints
   - Add docstrings

2. Create `tests/unit/test_newmodule.py`:
   - Write tests first (TDD)
   - Aim for 95%+ coverage
   - Test both normal and edge cases

3. Update `core/__init__.py`:
   - Add `from . import NewModule`
   - Add to `__all__`

4. Run checks:
   ```bash
   make lint
   make check
   make black-check
   make test
   ```

5. Commit with message describing changes

## Python 2 → 3 Replacements

```python
# Imports
import StringIO          → from io import StringIO
import cPickle as pickle → import pickle
import BaseHTTPServer    → from http import server
import SimpleXMLRPCServer → from xmlrpc import server

# Exception handling
except Exception, e: → except Exception as e:

# Dictionary methods
d.iteritems() → d.items()
d.iterkeys()  → d.keys()
d.itervalues() → d.values()
d.has_key(x)  → x in d

# Types
basestring → str
unicode → str

# Built-ins
xrange() → range()
map() returns list → wrap in list()
print "x" → print("x")

# String handling
"string".encode() → "string" (is unicode by default)
b"bytes".decode() → explicitly when needed
```

## Type Hints Quick Guide

```python
from typing import Optional, Dict, List, Tuple, Any, Union, Callable

# Function signatures
def my_func(
    arg1: str,                          # Required string
    arg2: int = 5,                      # Optional int with default
    arg3: Optional[str] = None,         # Can be str or None
    arg4: List[str] = None,             # List of strings
    arg5: Dict[str, int] = None,        # Dict mapping str to int
) -> bool:                              # Returns bool
    """Docstring."""
    pass

# Complex types
callback: Callable[[int, str], bool]    # Function takes (int, str) → bool
result: Union[str, int]                 # Can be str or int
anything: Any                           # Any type
```

## Common Test Patterns

```python
import pytest
from core import MyModule

# Basic test
def test_something():
    result = MyModule.function()
    assert result == expected

# Testing exceptions
def test_raises():
    with pytest.raises(ValueError):
        MyModule.function(bad_arg)

# Using fixtures
@pytest.fixture
def temp_config():
    cm = ConfigManager.instance()
    yield cm
    ConfigManager.reset_instance()

def test_with_fixture(temp_config):
    temp_config.register('key', 'value')
    assert temp_config.get('key') == 'value'

# Parametrized tests
@pytest.mark.parametrize('input,expected', [
    ('a', 'A'),
    ('b', 'B'),
])
def test_parametrized(input, expected):
    assert transform(input) == expected

# Mocking
from unittest.mock import patch, MagicMock

def test_with_mock():
    with patch('module.external_function') as mock_func:
        mock_func.return_value = 42
        result = my_function()
        assert result == expected
```

## Debugging Tips

```bash
# Run with print statements visible
pytest -s tests/unit/test_tools.py

# Drop into debugger on failure
pytest --pdb

# Verbose output
pytest -vv

# Show local variables on failure
pytest -l

# Only run failed tests from last run
pytest --lf

# Stop on first error
pytest -x

# Run tests matching keyword
pytest -k "test_format"
```

## File Structure

```
modernization/python3/
├── Makefile              # Build & test targets
├── pyproject.toml        # Project configuration
├── setup.py              # Legacy setup
├── README.md             # Getting started
├── DEVELOPMENT.md        # Detailed guide
├── SUMMARY.md            # Project overview
├── CHECKLIST.md          # Status checklist
├── core/                 # Core modules
│   ├── __init__.py
│   ├── Tools.py
│   ├── Versions.py
│   ├── ConfigManager.py
│   └── CounterManager.py
└── tests/
    ├── conftest.py       # pytest config
    ├── unit/             # Unit tests
    └── integration/      # Integration tests
```

## Troubleshooting

### Virtual environment issues
```bash
# Remove and recreate
rm -rf .venv
make pyenv-setup
```

### Module not found
```bash
# Ensure you're in activated venv
source .venv/bin/activate
# Or check sys.path in tests
```

### Tests fail with import error
```bash
# Make sure conftest.py adds path correctly
pytest -vv tests/unit/test_example.py
```

### Type checking errors
```bash
# Run mypy on specific file
source .venv/bin/activate
mypy core/MyModule.py
```

### Formatting issues
```bash
# Auto-format all files
make black

# Check without formatting
make black-check
```

## Key Modules

| Module | Purpose | LOC | Tests |
|--------|---------|-----|-------|
| Tools | Utilities (format, files, process) | 170 | 14 |
| Versions | Version information | 80 | 8 |
| ConfigManager | Configuration management | 280 | 26 |
| CounterManager | Metrics counters | 150 | 18 |

## Development Workflow

1. **Create feature branch**
   ```bash
   git checkout -b feature/my-feature
   ```

2. **Write tests first** (TDD)
   ```python
   def test_new_feature():
       assert my_new_function() == expected
   ```

3. **Implement feature**
   - Add Python 3 compatible code
   - Add type hints
   - Add docstrings

4. **Run all checks**
   ```bash
   make test-all
   ```

5. **Commit with message**
   ```bash
   git commit -m "Implement feature X
   
   - Brief description
   - Includes N tests
   - 95%+ coverage
   "
   ```

## Resources

- [Python 3 Docs](https://docs.python.org/3/)
- [Type Hints (PEP 484)](https://www.python.org/dev/peps/pep-0484/)
- [pytest Documentation](https://docs.pytest.org/)
- [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)

---

**Need help?** See [DEVELOPMENT.md](DEVELOPMENT.md) for detailed guidance.
