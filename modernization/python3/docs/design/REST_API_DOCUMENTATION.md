# Phase 4.2.7: REST API Endpoints Documentation

## Overview

Phase 4.2.7 provides a comprehensive REST API for the multi-version test framework. These endpoints enable:

- Version detection and listing
- ATS validation and metadata extraction
- Framework status monitoring
- Integration with web-based test management systems

All endpoints follow RESTful conventions and return JSON responses.

## API Base URL

```
http://testerman-server:8080/testerman/run/v1/test
```

## Response Format

All responses follow a standard envelope:

### Success Response (200, 201)
```json
{
    "status": "success",
    "data": {
        // endpoint-specific data
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

### Error Response (400, 404, 500)
```json
{
    "status": "error",
    "error": {
        "code": "ERROR_CODE",
        "message": "Human-readable error message",
        "details": "Additional error details"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

## Endpoints

### 1. List Supported Versions

**Endpoint**
```
GET /testerman/run/v1/test/versions
```

**Description**
Returns all supported test versions with their capabilities.

**Query Parameters**
- None

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "versions": [
            {
                "name": "v3",
                "display_name": "Python v3 with TTCN3-like APIs",
                "supported": true,
                "description": "Modern Python-based test format",
                "api_version": "1.0"
            },
            {
                "name": "ttcn3",
                "display_name": "Pure TTCN3",
                "supported": true,
                "description": "Pure TTCN3 format (future support)",
                "api_version": "3.1"
            },
            {
                "name": "legacy",
                "display_name": "Legacy TTCN3-like",
                "supported": false,
                "description": "Deprecated - use v3 instead",
                "api_version": "0.9"
            }
        ],
        "default_version": "v3",
        "total_versions": 3
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X GET http://localhost:8080/testerman/run/v1/test/versions
```

---

### 2. Get Version Details

**Endpoint**
```
GET /testerman/run/v1/test/versions/<version_name>
```

**Description**
Get detailed information about a specific version.

**Path Parameters**
- `version_name`: Version identifier (v3, ttcn3, legacy)

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "name": "v3",
        "display_name": "Python v3 with TTCN3-like APIs",
        "supported": true,
        "description": "Modern Python-based test format",
        "api_version": "1.0",
        "features": [
            "Python 3.8+ support",
            "TTCN3-like APIs",
            "Timer management",
            "Port communication",
            "Async execution"
        ],
        "file_extensions": [".py"],
        "dependencies": [
            "TestermanTTCN3",
            "Python 3.8+"
        ],
        "migration": {
            "from_legacy": true,
            "tool": "migrate_ats_to_v3.py"
        }
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Response** (404 Not Found)
```json
{
    "status": "error",
    "error": {
        "code": "VERSION_NOT_FOUND",
        "message": "Version 'v4' not found",
        "details": "Supported versions: v3, ttcn3, legacy"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X GET http://localhost:8080/testerman/run/v1/test/versions/v3
```

---

### 3. Detect ATS Version

**Endpoint**
```
POST /testerman/run/v1/test/detect
```

**Description**
Detect the version of an ATS file from its source content.

**Request Body**
```json
{
    "source": "from core.TestermanTTCN3 import *\n\nclass MyTest(TestCase):\n    def body(self):\n        setverdict(\"pass\")",
    "encoding": "raw"
}
```

Or with base64 encoding:
```json
{
    "source": "Zm9yIGRrIG9udmllIFRlc3RtYW4gVENjbgo=",
    "encoding": "base64"
}
```

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "version": "v3",
        "confidence": 0.95,
        "patterns_matched": [
            "from core.TestermanTTCN3 import",
            "class ... TestCase",
            "def body(self)"
        ]
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Response** (400 Bad Request)
```json
{
    "status": "error",
    "error": {
        "code": "VERSION_NOT_DETECTED",
        "message": "Could not detect ATS version from source",
        "details": "Source does not match any known ATS format"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X POST http://localhost:8080/testerman/run/v1/test/detect \
    -H "Content-Type: application/json" \
    -d '{"source": "class Test(TestCase): def body(self): setverdict(\"pass\")"}'
```

---

### 4. Validate ATS File

**Endpoint**
```
POST /testerman/run/v1/test/validate
```

**Description**
Validate an ATS file for format correctness and consistency.

**Request Body**
```json
{
    "file_path": "/repository/my_test.py"
}
```

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "valid": true,
        "version": "v3",
        "errors": [],
        "warnings": [],
        "file_size": 1024,
        "line_count": 42
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Response** (400 Bad Request)
```json
{
    "status": "error",
    "error": {
        "code": "VALIDATE_ERROR",
        "message": "Failed to validate ATS",
        "details": "Syntax error on line 15: invalid Python syntax"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X POST http://localhost:8080/testerman/run/v1/test/validate \
    -H "Content-Type: application/json" \
    -d '{"file_path": "/repository/my_test.py"}'
```

---

### 5. Extract ATS Metadata

**Endpoint**
```
POST /testerman/run/v1/test/metadata
```

**Description**
Extract metadata from an ATS file.

**Request Body**
```json
{
    "file_path": "/repository/my_test.py",
    "version": "v3"
}
```

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "name": "MyTest",
        "version": "v3",
        "description": "Test description from docstring",
        "timeout": 60.0,
        "parameters": [
            {
                "name": "param1",
                "type": "string",
                "default": "default_value",
                "description": "First parameter"
            },
            {
                "name": "param2",
                "type": "integer",
                "default": 42,
                "description": "Second parameter"
            }
        ],
        "tags": ["smoke", "critical"],
        "dependencies": ["common.utils", "lib.helpers"]
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Response** (400 Bad Request)
```json
{
    "status": "error",
    "error": {
        "code": "METADATA_ERROR",
        "message": "Failed to extract metadata",
        "details": "File not found or not readable"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X POST http://localhost:8080/testerman/run/v1/test/metadata \
    -H "Content-Type: application/json" \
    -d '{"file_path": "/repository/my_test.py"}'
```

---

### 6. Get Framework Status

**Endpoint**
```
GET /testerman/run/v1/test/status
```

**Description**
Get overall framework status and statistics.

**Query Parameters**
- None

**Response** (200 OK)
```json
{
    "status": "success",
    "data": {
        "framework_version": "4.2",
        "active": true,
        "statistics": {
            "total_tests": 100,
            "passed": 85,
            "failed": 10,
            "errors": 5,
            "success_rate": 0.85
        },
        "versions_supported": ["v3", "ttcn3"],
        "uptime": "3 days, 4 hours"
    },
    "timestamp": "2026-03-15T10:30:45.123456"
}
```

**Example Request**
```bash
curl -X GET http://localhost:8080/testerman/run/v1/test/status
```

---

## Integration with Existing REST APIs

### Adding to RestApis.py

```python
from modernization.python3.core.RestApiEndpoints import register_version_endpoints

# In your Flask/HTTP server initialization
app = Flask(__name__)

# ... register existing endpoints ...

# Register new version endpoints
register_version_endpoints(app, url_prefix='/testerman/run/v1/test')

app.run()
```

### Adding to HTTP Server

```python
from modernization.python3.core.RestApiEndpoints import VersionEndpoints
import json

class CustomHTTPHandler:
    def do_GET(self, path):
        endpoints = VersionEndpoints()
        
        if path == '/testerman/run/v1/test/versions':
            response, status = endpoints.list_versions()
            return self._send_response(response, status)
        
        elif path.startswith('/testerman/run/v1/test/versions/'):
            version = path.split('/')[-1]
            response, status = endpoints.get_version(version)
            return self._send_response(response, status)
        
        elif path == '/testerman/run/v1/test/status':
            response, status = endpoints.get_status()
            return self._send_response(response, status)
```

## Usage Examples

### Example 1: Detect and Validate ATS

```bash
#!/bin/bash

# Read ATS file
SOURCE=$(cat /repository/my_test.py)

# Detect version
VERSION=$(curl -s -X POST http://localhost:8080/testerman/run/v1/test/detect \
    -H "Content-Type: application/json" \
    -d "{\"source\": \"$SOURCE\"}" | jq '.data.version')

echo "Detected version: $VERSION"

# Validate
curl -X POST http://localhost:8080/testerman/run/v1/test/validate \
    -H "Content-Type: application/json" \
    -d '{"file_path": "/repository/my_test.py"}'
```

### Example 2: Get All Available Versions

```python
import requests
import json

response = requests.get('http://localhost:8080/testerman/run/v1/test/versions')
data = response.json()

for version in data['data']['versions']:
    if version['supported']:
        print(f"✓ {version['name']}: {version['description']}")
    else:
        print(f"✗ {version['name']}: {version['description']} (deprecated)")
```

### Example 3: Extract Test Metadata

```javascript
fetch('http://localhost:8080/testerman/run/v1/test/metadata', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json'
    },
    body: JSON.stringify({
        file_path: '/repository/my_test.py'
    })
})
.then(r => r.json())
.then(data => {
    if (data.status === 'success') {
        console.log(`Test: ${data.data.name}`);
        console.log(`Timeout: ${data.data.timeout}s`);
        console.log(`Parameters:`, data.data.parameters);
    }
});
```

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `LIST_VERSIONS_ERROR` | 500 | Failed to list versions |
| `GET_VERSION_ERROR` | 500 | Failed to get version details |
| `VERSION_NOT_FOUND` | 404 | Version does not exist |
| `MISSING_SOURCE` | 400 | Missing 'source' field in request |
| `DETECT_VERSION_ERROR` | 500 | Failed to detect version |
| `VERSION_NOT_DETECTED` | 400 | Could not determine version from source |
| `MISSING_FILE_PATH` | 400 | Missing 'file_path' field in request |
| `VALIDATE_ERROR` | 500 | Failed to validate ATS |
| `METADATA_ERROR` | 500 | Failed to extract metadata |
| `METADATA_EXTRACTION_FAILED` | 400 | Could not parse metadata |
| `STATUS_ERROR` | 500 | Failed to get framework status |

## Rate Limiting

No rate limiting is currently implemented. For production, consider:

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

@app.route('/testerman/run/v1/test/detect', methods=['POST'])
@limiter.limit("10 per minute")
def detect_version():
    ...
```

## Security Considerations

### Input Validation

All endpoints validate input:
- File paths are validated to prevent directory traversal
- Source content is sanitized before processing
- File sizes are limited

### Authentication

Add authentication middleware:

```python
from functools import wraps

def require_api_key(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'X-API-Key' not in request.headers:
            return {'error': 'Missing API key'}, 401
        return f(*args, **kwargs)
    return decorated_function

@app.route('/testerman/run/v1/test/versions')
@require_api_key
def list_versions():
    ...
```

## Performance

### Caching

Implement response caching:

```python
from flask_caching import Cache

cache = Cache(app, config={'CACHE_TYPE': 'simple'})

@app.route('/testerman/run/v1/test/versions')
@cache.cached(timeout=3600)  # Cache for 1 hour
def list_versions():
    ...
```

### Timeouts

All API calls have timeouts:
- Version detection: 5 seconds
- File validation: 10 seconds
- Metadata extraction: 5 seconds

## Testing

### Unit Tests

See `tests/test_integration.py` for endpoint testing.

### Manual Testing

```bash
# List versions
curl http://localhost:8080/testerman/run/v1/test/versions

# Get v3 details
curl http://localhost:8080/testerman/run/v1/test/versions/v3

# Detect version
curl -X POST http://localhost:8080/testerman/run/v1/test/detect \
    -H "Content-Type: application/json" \
    -d '{"source": "class Test(TestCase): pass"}'

# Get status
curl http://localhost:8080/testerman/run/v1/test/status
```

## Next Steps

1. ✓ Phase 4.2.7 complete (REST API endpoints)
2. → Phase 4.2.10: Sprint completion

---

**Phase 4 Sprint 2 Status**: Phase 4.2.7 ✓ Complete
