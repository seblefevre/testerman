# Development Guide — Testerman Python 3 Port

This guide explains how to develop and contribute to the Testerman Python 3 modernization.

## Getting Started

### Prerequisites

- Python 3.10+ (Python 3.11+ recommended for best performance)
- `pip` and `venv` (or your preferred virtual environment tool)
- `make` (for running Makefile targets)

### Initial Setup

```bash
cd modernization/python3

# Create and activate virtual environment
make pyenv-setup
source .venv/bin/activate

# Install all development dependencies
make install-dev
```

### Verify Setup

```bash
# Run all tests
make test

# Should see output like:
# ====== X passed in Y.XXs ======
```

## Porting Python 2 → Python 3

This section explains how to systematically port Python 2 modules to Python 3.

### Key Python 2 → 3 Changes

| Python 2 | Python 3 | Notes |
|----------|----------|-------|
| `import StringIO` | `from io import StringIO` | String buffer handling |
| `except Exception, e` | `except Exception as e` | Exception syntax |
| `basestring` | `str` | No basestring in Python 3 |
| `print "text"` | `print("text")` | Print is now a function |
| `dict.keys()` returns list | `dict.keys()` returns view | Use `list(dict.keys())` if needed |
| `dict.has_key('x')` | `'x' in dict` | Different membership test |
| `map()` returns list | `map()` returns iterator | Wrap in `list()` if needed |
| `unicode` strings | `str` is unicode | All strings are unicode by default |
| `xrange()` | `range()` | xrange removed |

### Import Changes

Replace these imports:

```python
# Old (Python 2)
import StringIO
import cPickle as pickle
import BaseHTTPServer
import SimpleXMLRPCServer
import SocketServer
import urllib
import urlparse

# New (Python 3)
from io import StringIO
import pickle
from http import server as BaseHTTPServer
from xmlrpc import server as SimpleXMLRPCServer
import socketserver
import urllib
from urllib import parse as urlparse
```

### Checklist for Porting a Module

When porting a module from Python 2:

1. **Update imports**
   - Replace deprecated modules (see table above)
   - Use absolute imports
   - Add `from __future__ import annotations` for type hints

2. **Fix syntax**
   - Change `except X, e` to `except X as e`
   - Change `print` statements to `print()` functions
   - Replace `.iteritems()` with `.items()`
   - Replace `.itervalues()` with `.values()`
   - Replace `.iterkeys()` with `.keys()`

3. **Add type hints**
   - Add return type hints to functions
   - Add parameter type hints
   - Use `typing` module for complex types

4. **Handle bytes vs strings**
   - Identify where binary data is expected
   - Use explicit `.encode()` and `.decode()` calls
   - Avoid implicit conversions between bytes and strings

5. **Test thoroughly**
   - Write unit tests covering all major paths
   - Run `make test-cov` to check coverage
   - Aim for 90%+ coverage on new code

### Example Porting

**Before (Python 2):**

```python
import StringIO
import cPickle as pickle

def process_data(data):
    """Process some data and return result."""
    buf = StringIO.StringIO()
    buf.write(data)
    return pickle.dumps(buf.getvalue())
```

**After (Python 3):**

```python
from io import StringIO
import json
from typing import Union

def process_data(data: str) -> bytes:
    """Process some data and return result."""
    buf = StringIO()
    buf.write(data)
    # Prefer JSON over pickle for security
    return json.dumps(buf.getvalue()).encode('utf-8')
```

## Writing Tests

Tests should be placed in `tests/` with organization by type:

- `tests/unit/test_*.py` — Unit tests for individual modules
- `tests/integration/test_*.py` — Integration tests for module interactions

### Unit Test Template

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for module X."""

import os
import pytest
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import SomeModule


class TestSomeFeature:
    """Test description."""
    
    def test_something(self):
        """Test description."""
        result = SomeModule.function()
        assert result == expected_value
    
    def test_edge_case(self):
        """Test edge case."""
        with pytest.raises(ValueError):
            SomeModule.function(invalid_arg)
```

### Running Tests

```bash
# Run all tests
make test

# Run with coverage report
make test-cov

# Open coverage report in browser
open htmlcov/index.html

# Run only unit tests
make test-unit

# Run only integration tests
make test-integration

# Run specific test file
source .venv/bin/activate
pytest tests/unit/test_tools.py -v

# Run specific test
pytest tests/unit/test_tools.py::TestFormatTimestamp::test_format_timestamp_basic -v
```

## Code Quality

Maintain code quality with these tools:

### Linting

```bash
# Run flake8 linter
make lint

# Specific checks
source .venv/bin/activate
flake8 core/ --max-line-length=100 --count --show-source
```

### Type Checking

```bash
# Run mypy type checker
make check

# Check specific module
source .venv/bin/activate
mypy core/ConfigManager.py
```

### Formatting

```bash
# Format code with black
make black

# Check if formatting is needed
make black-check

# Format and sort imports
make black
```

### All Checks

```bash
# Run all quality checks and tests
make test-all
```

## Module Development Workflow

### 1. Create the Module

Create new module in `core/MyModule.py`:

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MyModule - Brief description.

Detailed description of what this module does.
"""

# Imports
from typing import Optional

# Implementation
class MyClass:
    """Class description."""
    
    def my_method(self, arg: str) -> Optional[str]:
        """Method description."""
        return arg.upper()
```

### 2. Create Tests

Create `tests/unit/test_mymodule.py`:

```python
#!/usr/bin/env python3
import os
import pytest
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core import MyModule


class TestMyClass:
    def test_my_method(self):
        obj = MyModule.MyClass()
        result = obj.my_method("hello")
        assert result == "HELLO"
```

### 3. Run Tests

```bash
make test-unit
```

### 4. Check Code Quality

```bash
make lint
make check
make black-check
```

### 5. Update `core/__init__.py`

Add export to `core/__init__.py`:

```python
from . import MyModule

__all__ = [
    # ... existing exports
    'MyModule',
]
```

### 6. Commit

```bash
git add core/MyModule.py tests/unit/test_mymodule.py core/__init__.py
git commit -m "Port MyModule to Python 3

- Ported from Python 2 syntax
- Added comprehensive unit tests (95% coverage)
- Added type hints throughout
"
```

## Common Issues and Fixes

### Issue: `UnicodeEncodeError` in File I/O

**Cause:** Python 2 `str` defaulted to bytes; Python 3 requires explicit handling.

**Fix:**

```python
# Always specify encoding
with open('file.txt', 'r', encoding='utf-8') as f:
    content = f.read()

# For binary files
with open('file.bin', 'rb') as f:
    content = f.read()
```

### Issue: `AttributeError: 'dict' object has no attribute 'iteritems'`

**Cause:** `iteritems()` was removed in Python 3.

**Fix:**

```python
# Old
for key, value in d.iteritems():
    pass

# New
for key, value in d.items():
    pass
```

### Issue: `TypeError: cannot use % formatting with bytes`

**Cause:** Python 3 distinguishes between strings and bytes.

**Fix:**

```python
# Old (works in Python 2)
msg = b"error: %s" % err

# New (Python 3)
msg = ("error: %s" % err).encode('utf-8')
# OR
msg = f"error: {err}".encode('utf-8')
```

### Issue: `ImportError: No module named X`

**Cause:** Moved to different location or renamed in Python 3.

**Fix:** Use absolute imports and check Python 3 docs:

```bash
python3 -c "import http.server; print(http.server.__file__)"
```

## Performance Considerations

- Python 3 has better performance for string operations
- Use f-strings for formatting (they're faster than `%` or `.format()`)
- Avoid unnecessary `.decode()` / `.encode()` cycles
- Use type hints for better IDE support and potential mypy optimizations

## Documentation

Write clear docstrings following Google style:

```python
def my_function(arg1: str, arg2: int = 5) -> bool:
    """
    Brief one-line description.
    
    Longer description if needed. Can span multiple lines.
    Should explain the purpose, behavior, and any side effects.
    
    Args:
        arg1: Description of arg1.
        arg2: Description of arg2. Defaults to 5.
        
    Returns:
        bool: Description of return value.
        
    Raises:
        ValueError: When arg1 is empty.
        TypeError: When arg2 is not an integer.
        
    Example:
        >>> my_function("test", 10)
        True
    """
    if not arg1:
        raise ValueError("arg1 cannot be empty")
    return len(arg1) > arg2
```

## Contributing

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make changes and write tests
3. Run `make test-all` to verify
4. Push and create a pull request

## Resources

- [Python 3 Migration Guide](https://docs.python.org/3/howto/pyporting.html)
- [Python 3 What's New](https://docs.python.org/3/whatsnew/)
- [Type Hints PEP 484](https://www.python.org/dev/peps/pep-0484/)
- [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)

## Support

For questions or issues:
1. Check existing documentation
2. Review test cases for usage examples
3. Create an issue on the project tracker
