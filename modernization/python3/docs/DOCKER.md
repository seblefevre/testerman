# Testerman Server - Docker Guide

## Overview

The Testerman Server can be easily deployed using Docker. This guide covers building, running, and managing the server in containers.

## Quick Start

### Using Docker Compose (Recommended)

```bash
# Production server
docker-compose up testerman-server

# Development server with debug tools and source code mounting
docker-compose up testerman-dev

# View logs
docker-compose logs -f testerman-server

# Stop
docker-compose down

# Clean up volumes
docker-compose down -v
```

### Using Docker Directly

```bash
# Build the runtime image
docker build -t testerman:latest --target runtime .

# Run the server
docker run -d \
  --name testerman-server \
  -p 8080:8080 \
  -v testerman-jobs:/var/testerman/jobs \
  testerman:latest

# View logs
docker logs -f testerman-server

# Stop and remove
docker stop testerman-server
docker rm testerman-server

# Clean up volume
docker volume rm testerman-jobs
```

## Docker Images

### Runtime Image (Production)
- **Tag**: `testerman:latest` (default)
- **Size**: ~800MB (Python 3.11 slim + dependencies)
- **User**: `testerman` (non-root for security)
- **Port**: 8080
- **Health Check**: Built-in HTTP health check

```dockerfile
# Build target
docker build -t testerman:prod --target runtime .
```

### Development Image
- **Tag**: `testerman:dev`
- **Includes**: Debug tools (vim, less), dev dependencies (black, flake8, pylint)
- **Verbose Logging**: Enabled by default
- **Source Mounting**: Code changes reflected immediately

```dockerfile
# Build target
docker build -t testerman:dev --target development .
```

## Configuration

### Environment Variables

```bash
# Network
TESTERMAN_HOST=0.0.0.0          # Listen on all interfaces
TESTERMAN_PORT=8080              # Server port

# Storage
TESTERMAN_JOB_DIR=/var/testerman/jobs  # Job working directory

# Logging
PYTHONUNBUFFERED=1              # Real-time stdout/stderr
```

### Docker Compose Override

Create `.env` file:
```bash
TESTERMAN_PORT=9000
```

Then run:
```bash
docker-compose up
```

### Command Line Arguments

All CLI arguments are supported:

```bash
docker run testerman:latest --help
docker run testerman:latest --port 9000
docker run testerman:latest --host 0.0.0.0
docker run testerman:latest --verbose
```

## Volumes

### Job Storage
- **Path in container**: `/var/testerman/jobs`
- **Mount point**: Named volume `testerman-jobs`
- **Persistence**: Data survives container restart

```bash
# Inspect volume
docker volume inspect testerman-jobs

# Backup jobs
docker run --rm -v testerman-jobs:/jobs -v $(pwd):/backup \
  alpine tar czf /backup/testerman-jobs.tar.gz -C /jobs .

# Restore jobs
docker run --rm -v testerman-jobs:/jobs -v $(pwd):/backup \
  alpine tar xzf /backup/testerman-jobs.tar.gz -C /jobs
```

## Networking

### Port Mapping
```bash
# Standard
docker run -p 8080:8080 testerman:latest

# Custom host port
docker run -p 9000:8080 testerman:latest

# All interfaces
docker run -p 0.0.0.0:8080:8080 testerman:latest
```

### Docker Network
```bash
# Create network
docker network create testerman-net

# Connect containers
docker run --network testerman-net \
  --name testerman \
  testerman:latest

# Access from host
curl http://127.0.0.1:8080/testerman/run/v1/status

# Access from other containers
curl http://testerman:8080/testerman/run/v1/status
```

## Resource Limits

In `docker-compose.yml`:
```yaml
deploy:
  resources:
    limits:
      cpus: '2.0'      # Max 2 CPUs
      memory: 1G       # Max 1GB RAM
    reservations:
      cpus: '0.5'      # Reserved 0.5 CPUs
      memory: 256M     # Reserved 256MB RAM
```

## Monitoring and Logging

### Health Check
```bash
# Check container health
docker ps

# Manual health check
curl http://localhost:8080/testerman/run/v1/status

# In logs - HEALTHY or UNHEALTHY
docker logs testerman-server | grep -i "health"
```

### Log Viewing
```bash
# Real-time logs
docker-compose logs -f testerman-server

# Last N lines
docker-compose logs --tail=100 testerman-server

# Timestamps
docker-compose logs -t testerman-server

# No newlines
docker logs --follow --timestamps testerman-server | grep ERROR
```

### Log Files
In container: `/tmp/testerman_server.log`

Mount to host:
```bash
docker run -v /var/log/testerman:/tmp:ro testerman:latest
```

## Development Workflow

### Source Code Mounting
```bash
# Mount entire project (dev image)
docker-compose up testerman-dev

# Or manually
docker run -v $(pwd):/testerman testerman:dev
```

### Testing Inside Container
```bash
# Interactive shell
docker run -it testerman:dev bash

# Run tests
docker run testerman:dev python3 -m pytest tests/

# Code quality checks
docker run testerman:dev python3 -m black --check .
docker run testerman:dev python3 -m flake8 .
docker run testerman:dev python3 -m pylint core/
```

### Building for Development
```bash
# Build with dev dependencies
docker build -t testerman:dev --target development .

# Run with live code reload (mount source)
docker run -v $(pwd):/testerman testerman:dev
```

## Production Deployment

### Kubernetes
See `k8s/` directory for Kubernetes manifests:
- Deployment
- Service
- ConfigMap
- PersistentVolumeClaim

```bash
kubectl apply -f k8s/
kubectl get pods
kubectl logs -f deployment/testerman-server
```

### Docker Swarm
```bash
docker service create \
  --name testerman \
  --publish 8080:8080 \
  --mount type=volume,source=testerman-jobs,target=/var/testerman/jobs \
  testerman:latest
```

### Best Practices
1. **Use specific version tags** (not `latest`)
   ```bash
   docker build -t testerman:1.4.8-py3.0 .
   ```

2. **Sign images** (for security)
   ```bash
   docker trust signer add --key /path/to/key testerman
   ```

3. **Use private registry**
   ```bash
   docker tag testerman:latest myregistry.com/testerman:1.4.8
   docker push myregistry.com/testerman:1.4.8
   ```

4. **Monitor resource usage**
   ```bash
   docker stats testerman-server
   ```

5. **Regular backups**
   ```bash
   docker volume create testerman-backup
   docker run --rm -v testerman-jobs:/source \
     -v testerman-backup:/backup \
     alpine tar czf /backup/jobs.tar.gz -C /source .
   ```

## Troubleshooting

### Container won't start
```bash
# Check logs
docker logs testerman-server

# Inspect image
docker inspect testerman:latest

# Run in debug mode
docker run -it testerman:latest bash
```

### Port already in use
```bash
# Find process on port 8080
lsof -i :8080

# Use different port
docker run -p 9000:8080 testerman:latest
```

### Volume permission issues
```bash
# Fix permissions
docker run --rm -v testerman-jobs:/jobs \
  alpine chown 1000:1000 /jobs

# Or run as root (not recommended)
docker run --user root testerman:latest
```

### Memory limit exceeded
```bash
# Increase container memory limit
docker run -m 2G testerman:latest

# In docker-compose.yml
services:
  testerman:
    deploy:
      resources:
        limits:
          memory: 2G
```

## Advanced Topics

### Multi-Stage Build Benefits
1. **Runtime image** - Minimal, production-ready (~800MB)
2. **Development image** - Full tools for debugging
3. **Builder pattern** - Can extend for custom builds

### Custom Builds
```dockerfile
# Extend runtime image
FROM testerman:latest

RUN pip install custom-plugin
COPY custom-config.yml /etc/testerman/
```

### CI/CD Integration
```bash
# Build and test
docker build --target development -t testerman:test .
docker run testerman:test python3 -m pytest tests/

# Build for production
docker build --target runtime -t testerman:prod .

# Push to registry
docker push myregistry.com/testerman:prod
```

## FAQ

**Q: Can I run multiple instances?**
A: Yes, use different port mappings:
```bash
docker run -p 8080:8080 testerman:latest &
docker run -p 8081:8080 testerman:latest &
```

**Q: How do I persist job data between restarts?**
A: Use named volumes (default in docker-compose.yml)

**Q: Can I use an external database?**
A: Upcoming in Phase 4.3 - Job Execution Engine

**Q: Is non-root execution required?**
A: No, but recommended for security. Use `--user root` if needed.

**Q: How do I update to a new version?**
A: Rebuild image and restart container:
```bash
docker-compose pull
docker-compose up -d
```

---

For more information, see:
- [Dockerfile](../Dockerfile) - Build configuration
- [docker-compose.yml](../docker-compose.yml) - Orchestration
- [SETUP.md](SETUP.md) - Manual installation
- [core/TestermanServer.py](../core/TestermanServer.py) - Source code
