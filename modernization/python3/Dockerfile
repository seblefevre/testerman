# Multi-stage build for Testerman Server
# Stage 1: Base image with Python and dependencies
FROM python:3.11-slim as base

# Set working directory
WORKDIR /testerman

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements files
COPY requirements.txt requirements-dev.txt* ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt


# Stage 2: Runtime image with code
FROM base as runtime

# Copy application code
COPY . .

# Create non-root user for security
RUN useradd -m -u 1000 testerman && \
    chown -R testerman:testerman /testerman

# Create job working directory
RUN mkdir -p /var/testerman/jobs && \
    chown -R testerman:testerman /var/testerman

# Switch to non-root user
USER testerman

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/api/v1/status || exit 1

# Default environment variables
ENV PYTHONUNBUFFERED=1 \
    TESTERMAN_HOST=0.0.0.0 \
    TESTERMAN_PORT=8080 \
    TESTERMAN_JOB_DIR=/var/testerman/jobs \
    PYTHONDONTWRITEBYTECODE=1

# Run the server
ENTRYPOINT ["python3", "core/TestermanServer.py"]
CMD ["--host", "0.0.0.0", "--port", "8080"]


# Stage 3: Development image (optional)
FROM runtime as development

USER root

# Install development dependencies
RUN pip install --no-cache-dir -r requirements-dev.txt

# Development tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    vim \
    less \
    && rm -rf /var/lib/apt/lists/*

USER testerman

# Development entrypoint with verbose logging
CMD ["--host", "0.0.0.0", "--port", "8080", "--verbose"]
