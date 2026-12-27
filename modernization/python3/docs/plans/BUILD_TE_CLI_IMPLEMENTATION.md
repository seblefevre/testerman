# Build-TE CLI Command Implementation

> **Historical implementation report.** The current architecture uses ATS profiles and `te_profiles/<profile>/generator.py`; see [ATS profiles](../ats-profiles.md).

## Overview

Implemented new CLI command `testerman ats build-te <ats-file> [-o <output.egg>]` that allows users to build Test Executables (TEs) directly from ATS files without scheduling and executing them as jobs.

## Command Usage

```bash
# Build TE with default output name (<ats-file>.egg)
testerman ats build-te samples/core_features.ats

# Build TE with custom output file
testerman ats build-te samples/core_features.ats -o /tmp/test.egg

# Get help
testerman ats build-te --help
```

## Architecture

### 1. CLI Layer (`modernization/python3/cli/testerman.py`)

#### Parser Addition (Lines 891-895)
Added `build-te` subcommand parser with arguments:
- `file`: Positional argument for the ATS file to build
- `-o/--output`: Optional output file path (defaults to `<ats-file>.egg`)

```python
build_te_parser = ats_subparsers.add_parser('build-te', help='Build Test Executable from ATS file')
build_te_parser.add_argument('file', help='ATS file to build')
build_te_parser.add_argument('-o', '--output', help='Output egg file (default: <ats-file>.egg)')
```

#### Command Handler (Lines 680-727)
Added `cmd_ats_build_te()` method to Commands class:
1. Validates ATS file exists
2. Reads ATS source code
3. Determines output file path (uses arg or defaults)
4. Calls `client.build_te()` API method
5. Verifies output file was created
6. Prints success message with file size

#### Dispatcher Update (Lines 957)
Added dispatcher case to route `build-te` subcommand to handler:
```python
elif args.ats_command == 'build-te':
    return commands.cmd_ats_build_te(args)
```

### 2. API Client Layer (`modernization/python3/cli/testerman.py`)

#### REST Client Method (Lines 254-305)
Added `build_te()` method to ApiClient class:
- Takes ATS source, name, and output file path
- POSTs to `/api/v1/jobs/build-te`
- Handles base64-encoded egg file response
- Writes egg file to disk
- Handles error responses gracefully

Signature:
```python
def build_te(self, ats_source: str, ats_name: str, output_file: str) -> Dict
```

### 3. REST API Layer (`modernization/python3/services/rest_api.py`)

#### New Endpoint (Lines 492-551)
Added POST `/api/v1/jobs/build-te` endpoint:
- Validates input (ATS source and name required)
- Gets job manager from app state
- Calls `job_manager.build_te()` method
- Returns base64-encoded egg file and metadata
- Proper error handling with appropriate HTTP status codes

Response format:
```json
{
  "status": 200,
  "data": {
    "egg_file": "<base64-encoded-egg>",
    "egg_size": 12345,
    "name": "test-name",
    "message": "TE built successfully"
  },
  "message": "Test Executable built successfully"
}
```

### 4. Job Manager Layer (`modernization/python3/core/TestermanServer.py`)

#### New Method (Lines 300-349)
Added `build_te()` method to TestermanJobManager:
- Validates ATS source using existing `_validate_ats()` method
- Auto-detects language API version
- Creates temporary directory for TE build
- Saves ATS source to file
- Delegates to version-specific builder via `_create_te()` dispatcher
- Returns path to generated egg file
- Proper logging and error handling

Signature:
```python
def build_te(self, ats_source: str, ats_name: str, job_id: str) -> str
```

Returns: Path to the generated egg file

## Integration with Existing Architecture

### Version Detection
Uses existing `_validate_ats()` method to detect language API version from ATS content.
Defaults to `v3` if version cannot be determined.

### TE Builder Dispatcher
Leverages the refactored `_create_te()` dispatcher method which:
1. Gets the appropriate version builder module
2. Instantiates the version-specific TeBuilder class
3. Calls `create_te()` on the builder
4. Returns egg file and metadata

### Language API v3 Integration
- Uses the existing v3 builder in `modernization/python3/te_support/v3/builder.py`
- Leverages Jinja2 templates and Python3 library imports
- Maintains consistency with job submission TE creation flow

## Data Flow

1. **CLI**: User runs `testerman ats build-te file.ats -o output.egg`
2. **Parser**: Argparse creates args with file and output attributes
3. **Handler**: `cmd_ats_build_te()` reads file and validates it exists
4. **API Client**: `build_te()` POST request to server with ATS source
5. **REST Endpoint**: `/api/v1/jobs/build-te` receives request
6. **Job Manager**: `build_te()` creates TE using version dispatcher
7. **TE Builder**: Version-specific builder (v3) creates egg file
8. **Response**: Egg file returned as base64 in JSON response
9. **API Client**: Decodes and writes egg file to disk
10. **CLI**: Reports success with file info

## Error Handling

### CLI Level
- File not found: Prints error and returns exit code 1
- API errors: Prints error message from server
- Missing output file: Indicates build failed

### API Client Level
- HTTP errors: Extracts server error message and re-raises
- Base64 decode errors: Falls back to binary write
- Network errors: Wrapped with helpful message

### Server/API Level
- Missing source: HTTP 400 with "ATS source cannot be empty"
- Invalid ATS: HTTP 400 with validation error details
- Builder errors: HTTP 500 with TE build failure reason
- Job manager errors: HTTP 500 with descriptive error

## Testing the Implementation

### Manual Testing
```bash
# Build with default output
testerman ats build-te samples/core_features.ats

# Check file was created
ls -lh core_features.egg

# Build with custom output
testerman ats build-te samples/core_features.ats -o /tmp/my_test.egg

# Verify egg file integrity
file /tmp/my_test.egg
```

### Expected Output
```
Building Test Executable from: samples/core_features.ats
Output file: /home/user/core_features.egg
✓ Test Executable built successfully
  File: /home/user/core_features.egg
  Size: 12345 bytes
```

## Files Modified

1. **modernization/python3/cli/testerman.py**
   - Added parser for build-te subcommand
   - Added `cmd_ats_build_te()` handler method
   - Added `build_te()` method to ApiClient class
   - Added dispatcher case for build-te routing

2. **modernization/python3/services/rest_api.py**
   - Added POST `/api/v1/jobs/build-te` endpoint

3. **modernization/python3/core/TestermanServer.py**
   - Added `build_te()` method to TestermanJobManager

## Dependencies

- Existing Language API v3 system with template and builder
- Existing ATS validation and version detection
- Existing TE builder dispatcher pattern
- FastAPI for REST endpoint
- urllib/urllib.request for HTTP (no external dependencies)

## Future Enhancements

1. **Async Support**: Make `build_te` async with FastAPI background tasks
2. **Streaming**: Return egg file as streaming download instead of base64
3. **Multiple Output Formats**: Support other packaging formats besides eggs
4. **Progress Reporting**: WebSocket endpoint for real-time build progress
5. **Batch Building**: Build multiple TEs in a single operation
6. **Build Caching**: Cache built TEs for identical sources
7. **Build History**: Track build history and statistics

## Architecture Notes

### Why Not Modify submit_job?
The build-te feature is separate from job submission because:
- Users may want to build TEs without executing them
- TEs might be built offline for later use
- Different error handling needs (no execution scheduling required)
- Cleaner separation of concerns

### Temporary Directory Cleanup
The current implementation uses `tempfile.mkdtemp()` for TE builds.
Consider adding a cleanup scheduler for orphaned build directories.

### Egg File Transport
Using base64 encoding in JSON for egg files allows:
- Single JSON response containing metadata and file
- Easier error message co-location with file data
- No need for separate binary endpoints
- Works with proxies that expect JSON responses

For large files, consider streaming response in future iterations.
