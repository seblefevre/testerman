# Language API v3 - Test Executable Building System

This directory contains the Test Executable (TE) support infrastructure for building and executing test cases with the Testerman TTCN-3 API v3.

## Directory Structure

```
te_support/
├── languages.yaml           # Language API configuration metadata
├── language_api.py         # Language API Manager and TE Builder
├── v3/
│   ├── TestermanTTCN3.py   # Python3 port of core TTCN-3 library
│   └── template.jinja2     # TE generation template
└── __init__.py             # Package initialization
```

## Quick Start

### 1. Configuration

The `languages.yaml` file defines supported language APIs and their metadata:

```yaml
language_apis:
  v3:
    name: "TTCN-3 API v3"
    description: "Python3 port of the original TTCN-3 API"
    python_version: "3.6+"
    executable: "python3"
    template: "template.jinja2"
    libraries:
      - "TestermanTTCN3.py"
```

### 2. TE Building

The `language_api.py` module provides:

- **LanguageAPIManager**: Loads and manages language API metadata
- **TEBuilder**: Builds Test Executables using Jinja2 templates

#### Example Usage:

```python
from te_support.language_api import get_te_builder

# Initialize TE builder
te_builder = get_te_builder('/path/to/te_support')

# Build TE from ATS source
te_code = te_builder.build(
    ats_source=ats_source,
    ats_name='my_test',
    version='v3',
    parameters={'param1': 'value1'},
    output_dir='/tmp/job-123/te'
)
```

### 3. Test Executable Structure

Generated TEs have the following structure:

```
job-xxxx/
├── source.ats              # Original ATS source
├── te/
│   └── __main__.py        # Generated Test Executable (Jinja2 template output)
└── test.egg               # Python egg package containing the TE
```

### 4. TTCN-3 API v3 (TestermanTTCN3.py)

The `v3/TestermanTTCN3.py` is a Python3 port of the original TestermanTTCN3 with:

- **Timer class**: TTCN-3 compliant timer implementation
- **TestCase class**: Base class for test cases
- **TestComponent class**: Test components (MTC and PTCs)
- **Port class**: Port communication interface
- **Behaviour class**: Parallel behavior execution
- **Global functions**:
  - `log()`: Log messages
  - `setverdict()`: Set test verdict
  - `alt()`: Alternative waiting
  - `connect()`, `disconnect()`: Port connections
  - `stop()`: Stop test execution

### 5. Template System

The Jinja2 template (`v3/template.jinja2`) generates runnable TEs with:

- Automatic imports of TestermanTTCN3 library
- Embedded ATS source code
- Test case discovery and execution
- Parameter passing
- Logging configuration
- Error handling

## Server Integration

The TestermanJobManager integrates with the Language API system:

```python
def submit_job(self, name, ats_source, parameters=None, username='testerman'):
    """Submit a new ATS job"""
    # 1. Validate ATS
    # 2. Detect language version (defaults to v3)
    # 3. Create job working directory
    # 4. Create TE using language_api.TEBuilder
    # 5. Package as Python egg
    # 6. Queue job for execution
```

## Dependencies

- Python 3.6+
- Jinja2 (for TE template rendering)
- PyYAML (for configuration parsing)

Install dependencies:

```bash
pip install jinja2 pyyaml
```

## API Reference

### LanguageAPIManager

```python
api_manager = LanguageAPIManager('path/to/languages.yaml')

# Get supported versions
versions = api_manager.get_supported_versions()  # ['v3', 'v2']

# Get API metadata
api = api_manager.get_api('v3')

# Check if deprecated
is_deprecated = api_manager.is_deprecated('v2')
```

### TEBuilder

```python
builder = TEBuilder(api_manager, te_support_root)

# Build TE
te_path = builder.build(
    ats_source='class MyTest(TestCase): ...',
    ats_name='MyTest',
    version='v3',
    parameters={'param1': 'value'},
    output_dir='/tmp/job-123/te'
)
```

## Test Case Execution

To execute a generated TE:

```bash
cd /tmp/job-xxxx/te
python3 __main__.py --test TC_MyTest --log-level INFO
```

## Architecture

```
ATS Source
    ↓
[Language API Detector] → Determines version (default: v3)
    ↓
[Language API Manager] → Loads metadata for v3
    ↓
[TE Builder] → Loads template (template.jinja2)
    ↓
[Jinja2 Renderer] → Renders with ATS source + metadata
    ↓
[TE Code] → Generated __main__.py
    ↓
[Egg Packager] → Creates test.egg for distribution
    ↓
[Job Executor] → Executes TE on demand
```

## Future Enhancements

- **Additional Language APIs**: Support for other test frameworks (pytest, unittest, etc.)
- **ATS Validation**: Enhanced ATS source validation with linting
- **Test Discovery**: Automatic test case discovery and filtering
- **Logging Improvements**: Structured logging with rich formatting
- **Remote Execution**: Support for remote TE execution on distributed agents
- **Dependency Management**: Automatic dependency installation for TEs

## References

- [TTCN-3 Standard](https://www.etsi.org/deliver/etsi_es/201800_201899/201873/01.02.01_60/es_201873v010201p.pdf)
- [Testerman Documentation](https://testerman.readthedocs.io/)
- [Jinja2 Template Engine](https://jinja.palletsprojects.com/)

## License

This file is part of Testerman, a test automation system.
Copyright (c) 2008-2024 Sebastien Lefevre and other contributors

Licensed under the GNU General Public License v2.0
