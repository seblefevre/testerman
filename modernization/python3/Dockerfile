# Testerman Server - Docker-first deployment
# Runs TestermanServer.py directly with foreground logging
FROM python:3.11-slim

LABEL maintainer="Testerman Contributors"
LABEL description="Testerman Test Automation Server - Python 3"

# Set working directory
WORKDIR /testerman

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Install testerman-core in development mode
RUN pip install --no-cache-dir -e .

# Create non-root user
RUN useradd -m -u 1000 testerman && \
    chown -R testerman:testerman /testerman

# Create persistent storage directories
RUN mkdir -p /data /var/run/testerman && \
    chown -R testerman:testerman /data /var/run/testerman

# Switch to non-root user
USER testerman

# Expose REST API port
EXPOSE 8080

# Health check - verify REST API is responsive
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/api/v1/status || exit 1

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Volume mounts for persistent storage
# /data        - document root (stores TE scripts, execution logs, server-side ATS)
# /var/run/testerman - var root (stores job queue, persistent state)
VOLUME ["/data", "/var/run/testerman"]

# Run TestermanServer.py directly in foreground with configuration
# Configuration via:
# --host: Server host (default 127.0.0.1)
# --port: Server port (default 8080)
# -v/--verbose: Enable debug logging
#
# Persistent volumes:
# /data        - Maps to testerman.document_root (stores test jobs, execution logs, server-side ATS)
# /var/run/testerman - Maps to testerman.var_root (stores job queue persistence)
#
# Override at runtime with docker run -e or --env options
ENTRYPOINT ["python3", "core/TestermanServer.py"]
CMD ["--host", "0.0.0.0", "--port", "8080"]
