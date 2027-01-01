# Server Configuration Management - Phase 4.3

## Overview

Remote server configuration management feature allows administrators to view and modify Testerman server settings via the testerman client CLI and REST API, without needing direct server access or systemctl operations.

## Features Implemented

### 1. REST API Endpoints

New configuration endpoints added to `/testerman/run/v1/config`:

#### GET /testerman/run/v1/config
Retrieve all server configuration settings.

**Response:**
```json
{
  "status": 200,
  "data": {
    "testerman.server.port": 8080,
    "testerman.server.host": "localhost",
    "testerman.server.workers": 4,
    "testerman.max_jobs": 100
  },
  "message": "Configuration retrieved",
  "error": null
}
```

#### GET /testerman/run/v1/config/{key}
Retrieve a specific configuration value.

**Request:**
```
GET /testerman/run/v1/config/testerman.server.port
```

**Response (Success):**
```json
{
  "status": 200,
  "data": 8080,
  "message": "Configuration value for 'testerman.server.port'",
  "error": null
}
```

**Response (Key Not Found):**
```json
Status: 404
{
  "detail": "Configuration key 'nonexistent.key' not found"
}
```

#### PUT /testerman/run/v1/config/{key}
Set a configuration value.

**Request:**
```
PUT /testerman/run/v1/config/testerman.server.port
{
  "value": 9000
}
```

**Response:**
```json
{
  "status": 200,
  "data": 9000,
  "message": "Configuration 'testerman.server.port' updated successfully",
  "error": null
}
```

### 2. CLI Commands

Extended `testerman` CLI with server configuration management:

```bash
# Show all server configuration
testerman server config show

# Get specific configuration value
testerman server config get testerman.server.port

# Set configuration value
testerman server config set testerman.server.port 9000

# Show help for config subcommands
testerman server config help
```

### 3. ConfigManager API Extensions

Added new methods to core/ConfigManager.py:

#### exists(key: str) -> bool
Check if a configuration key is registered.

```python
from core import ConfigManager
cm = ConfigManager.instance()
if cm.exists('testerman.server.port'):
    print("Key exists")
```

#### set(key: str, value: Any) -> None
Set a configuration value (convenience method).

```python
cm.set('testerman.server.port', 9000)
```

#### _config property
Access all configuration as a dictionary.

```python
all_config = cm._config  # Dict[str, Any]
```

## Implementation Details

### Files Modified

1. **services/rest_api.py**
   - Enhanced `/testerman/run/v1/config` endpoint to return all configuration
   - Added `GET /testerman/run/v1/config/{key}` endpoint
   - Added `PUT /testerman/run/v1/config/{key}` endpoint with ConfigSetRequest model
   - Proper HTTP error codes (404 for missing keys, 500 for server errors)

2. **core/ConfigManager.py**
   - Added `exists()` method for key existence checking
   - Added `set()` method for convenience value setting
   - Added `_config` property to access all configuration as dictionary

3. **cli/testerman.py**
   - Added `cmd_server_config()` method to dispatch config subcommands
   - Added `cmd_server_config_show()` to list all remote configuration
   - Added `cmd_server_config_get()` to retrieve specific values
   - Added `cmd_server_config_set()` to modify remote values
   - Extended ApiClient with `get_server_config()` and `set_server_config()` methods
   - Updated argument parser to support `server config` subcommands

### Design Patterns

1. **REST API**: Standard REST patterns with proper HTTP status codes
2. **CLI**: Subcommand hierarchy (server → config → show/get/set)
3. **Error Handling**: HTTPException for REST errors, exception messages for CLI
4. **Thread Safety**: ConfigManager maintains thread safety with mutex locks

## Usage Examples

### CLI Usage

```bash
# View all server configuration
$ testerman server config show
Server Configuration
------------------------------------------------------------
  testerman.max_jobs: 100
  testerman.server.host: localhost
  testerman.server.port: 8080
  testerman.server.workers: 4

# Get specific value
$ testerman server config get testerman.server.port
testerman.server.port: 8080

# Set a value
$ testerman server config set testerman.server.port 9000
Successfully set testerman.server.port = 9000

# Verify change
$ testerman server config get testerman.server.port
testerman.server.port: 9000
```

### API Usage (curl)

```bash
# Get all configuration
curl http://localhost:8080/testerman/run/v1/config

# Get specific value
curl http://localhost:8080/testerman/run/v1/config/testerman.server.port

# Set value
curl -X PUT http://localhost:8080/testerman/run/v1/config/testerman.server.port \
  -H "Content-Type: application/json" \
  -d '{"value": 9000}'

# Handle errors
curl -i http://localhost:8080/testerman/run/v1/config/nonexistent.key
# Returns: 404 Not Found
```

### Python API Usage

```python
from cli.testerman import ApiClient, Commands
from core import ConfigManager

# Direct API usage
client = ApiClient('http://localhost:8080')
config_data = client.get_server_config()  # Get all
value = client.get_server_config('testerman.server.port')  # Get one
client.set_server_config('testerman.server.port', 9000)  # Set

# CLI command usage
config = ConfigManager.instance()
commands = Commands(client, config)
commands.cmd_server_config_show()  # List all
commands.cmd_server_config_get('testerman.server.port')  # Get
commands.cmd_server_config_set('testerman.server.port', '9000')  # Set
```

## Testing

Comprehensive integration tests verify:

✅ REST API endpoints return correct status codes
✅ Configuration values persist across requests
✅ Missing keys return 404 errors
✅ CLI commands properly dispatch to subcommands
✅ ConfigManager API provides thread-safe access
✅ Configuration retrieval and modification work end-to-end

Run tests:
```bash
cd modernization/python3
python -c "
import sys
sys.path.insert(0, '.')
# ... test code ...
"
```

## Migration from testermanctl

The new configuration management approach:
- **Before**: Had to use testermanctl with config commands
- **Now**: Use `testerman server config` for remote management
- **testermanctl**: Simplified to systemctl-like operations only (start/stop/status/restart)

## Configuration Persistence

Configuration values modified via API/CLI are stored in ConfigManager's:
- **Persistent storage**: For registered config keys (with defaults)
- **Transient storage**: For runtime-only values

Values persist for the lifetime of the server process.

## Future Enhancements

Potential improvements:
1. Configuration profiles (save/load sets of values)
2. Configuration validation rules per key
3. Audit logging of configuration changes
4. Configuration hot-reload (apply changes without restart)
5. Configuration backup/restore operations
6. Permission-based access control per key

## Related Features

- TestermanServer: Server orchestration
- ConfigManager: Core configuration management
- REST API: HTTP API foundation
- CLI: Command-line interface

## References

- [TestermanServer documentation](plans/TESTERMANSERVER_TEST_RESULTS.md)
- [REST API documentation](../services/rest_api.py)
- [ConfigManager API](../core/ConfigManager.py)
- [CLI Implementation](../cli/testerman.py)
