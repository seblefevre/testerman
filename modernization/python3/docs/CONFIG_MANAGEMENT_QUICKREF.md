# Quick Reference: Server Configuration Management

## CLI Commands

```bash
# Get help
testerman server config help

# Show all configuration
testerman server config show

# Get specific value
testerman server config get testerman.server.port

# Set a value
testerman server config set testerman.server.port 9000
```

## REST API Endpoints

### Get All Configuration
```bash
curl -X GET http://localhost:8080/testerman/run/v1/config
```

### Get Specific Value
```bash
curl -X GET http://localhost:8080/testerman/run/v1/config/testerman.server.port
```

### Set Configuration Value
```bash
curl -X PUT http://localhost:8080/testerman/run/v1/config/testerman.server.port \
  -H "Content-Type: application/json" \
  -d '{"value": 9000}'
```

## Python API

```python
from core import ConfigManager
from cli.testerman import ApiClient

# Direct ConfigManager access
cm = ConfigManager.instance()
if cm.exists('testerman.server.port'):
    value = cm.get('testerman.server.port')
    cm.set('testerman.server.port', 9000)

# Remote server access via ApiClient
client = ApiClient('http://localhost:8080')
all_config = client.get_server_config()
value = client.get_server_config('testerman.server.port')
client.set_server_config('testerman.server.port', 9000)
```

## Response Format

### Success (200 OK)
```json
{
  "status": 200,
  "data": 8080,
  "message": "Configuration value for 'testerman.server.port'",
  "error": null
}
```

### Error (404 Not Found)
```json
{
  "detail": "Configuration key 'nonexistent.key' not found"
}
```

## Configuration Keys

Common configuration keys:
- `testerman.server.port` - Server port (default: 8080)
- `testerman.server.host` - Server host (default: localhost)
- `testerman.server.workers` - Number of workers
- `testerman.max_jobs` - Maximum jobs (default: 100)

## Error Codes

- **200** - Success
- **404** - Configuration key not found
- **500** - Server error

## Tips

1. Configuration changes persist only for the current server session
2. Use `testerman server config show` to list all available keys
3. Configuration values are validated by ConfigManager transformation rules
4. CLI provides user-friendly output formatting
5. API provides JSON for programmatic access
