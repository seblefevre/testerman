#!/usr/bin/env python3
# -*- coding: utf-8 -*-
##
# This file is part of Testerman, a test automation system.
# Copyright (c) 2008-2025 Sebastien Lefevre and other contributors
#
# This program is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation; either version 2 of the License, or (at your option) any later
# version.
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
##

"""
Testerman Server - Main Entry Point (Phase 4.2 - Multi-Version Support)

Testerman server combining:
- ConfigManager for configuration management
- Services (REST API, Job Scheduler, Log Streamer)
- Test Executable creation and execution
- Job lifecycle management

This server integrates with the modernization/python3 framework to provide:
1. REST API endpoints for test job submission and monitoring
2. Real ATS-to-TE conversion and execution
3. Job working directories with proper TE storage
4. Complete logging and status tracking
5. Multi-version test execution support

Architecture:
- ConfigManager: Configuration and transient variables
- RESTApiServer: HTTP server with REST endpoints
- JobScheduler: Job lifecycle and execution
- LogStreamer: Real-time log management
- WebSocketEvents: Event publishing
- TestExecutableManager: Version-aware TE creation/execution

Usage:
    python3 core/TestermanServer.py
    
    Default configuration: 127.0.0.1:8080
    Configuration file: ~/.testerman/config
    Job working directory: /tmp/testerman_jobs/
"""

import sys
import os
import logging
import threading
import time
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Optional, Any

# Add modernization/python3 to path for imports
_modernization_path = Path(__file__).parent.parent
sys.path.insert(0, str(_modernization_path))

from core.ConfigManager import ConfigManager, instance as get_config_instance
from services.rest_api import app as rest_api_app
from services.job_scheduler import JobScheduler, JobInfo, JobStatus
from services.log_streamer import LogStreamer, LogLevel
from services.websocket_events import EventManager, EventType
from core.TestExecutableManager import TestExecutableManager
from core.TestExecutableVersions import VersionManager
from core.Versions import getServerVersion


# ============================================================================
# Logging Setup
# ============================================================================

def setup_logging(verbose: bool = False) -> logging.Logger:
    """Configure logging for the server"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('/tmp/testerman_server.log')
        ]
    )
    return logging.getLogger('TestermanServer')


logger = None


# ============================================================================
# Server Configuration
# ============================================================================

def setup_config() -> ConfigManager:
    """Initialize and register configuration variables"""
    cm = get_config_instance()
    
    # Server configuration
    cm.register('testerman.server.host', '127.0.0.1', dynamic=True)
    cm.register('testerman.server.port', 8080, dynamic=False)
    cm.register('testerman.server.threads', 10, dynamic=False)
    
    # Paths - allow environment variable overrides for Docker
    home = str(Path.home())
    config_file = os.path.join(home, '.testerman', 'config')
    
    # Document root: used for test jobs, execution logs, server-side ATS
    # Docker: override with -e TESTERMAN_DOCUMENT_ROOT=/data
    document_root = os.getenv('TESTERMAN_DOCUMENT_ROOT', '/data')
    
    # Var root: used for persisting job queue and state across restarts
    # Docker: override with -e TESTERMAN_VAR_ROOT=/var/run/testerman
    var_root = os.getenv('TESTERMAN_VAR_ROOT', '/var/run/testerman')
    
    cm.register('testerman.config_file', config_file)
    cm.register('testerman.document_root', document_root)
    cm.register('testerman.var_root', var_root)
    cm.register('testerman.home', home)
    
    # Job configuration
    cm.register('testerman.job.timeout', 600.0, dynamic=True)  # 10 minutes default
    cm.register('testerman.job.max_retries', 3, dynamic=True)
    cm.register('testerman.job.queue_size', 100, dynamic=False)
    
    # Scheduler configuration
    cm.register('testerman.scheduler.interval', 100, dynamic=True)  # milliseconds
    cm.register('testerman.scheduler.enabled', True, dynamic=True)
    
    # API configuration
    cm.register('testerman.api.version', '1.0', dynamic=False)
    cm.register('testerman.api.enable_cors', True, dynamic=True)
    cm.register('testerman.api.rate_limit', 100, dynamic=True)  # requests/sec
    
    # Logging configuration
    cm.register('testerman.logging.level', 'INFO', dynamic=True)
    cm.register('testerman.logging.file', '/tmp/testerman_jobs.log', dynamic=False)
    cm.register('testerman.logging.max_size', '10MB', dynamic=False)
    
    # TE execution configuration
    cm.register('testerman.te.max_execution_time', 600, dynamic=True)
    cm.register('testerman.te.enable_sandbox', True, dynamic=True)
    cm.register('testerman.te.capture_stdout', True, dynamic=True)
    
    logger.info("Configuration registered")
    return cm


# ============================================================================
# Job Manager
# ============================================================================

class TestermanJobManager:
    """
    Manages job lifecycle integrating with JobScheduler, LogStreamer,
    and TestExecutableManager for real TE execution.
    """
    
    def __init__(self, cm: ConfigManager):
        self.cm = cm
        self.scheduler = JobScheduler()
        self.log_streamer = LogStreamer()
        self.te_manager = TestExecutableManager()
        self.version_manager = VersionManager()
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.RLock()
        self.document_root = cm.get('testerman.document_root')
        
        # Create document root if needed
        os.makedirs(self.document_root, exist_ok=True)
        
        logger.info("JobManager initialized")
    
    def submit_job(
        self,
        name: str,
        ats_source: str,
        parameters: Optional[Dict[str, Any]] = None,
        username: str = 'testerman'
    ) -> str:
        """
        Submit a new ATS job.
        
        Process:
        1. Validate ATS source
        2. Detect ATS version
        3. Create job working directory
        4. Create TE from ATS
        5. Queue job for execution
        
        Args:
            name: Job name
            ats_source: ATS source code
            parameters: Test parameters
            username: User submitting the job
        
        Returns:
            job_id: The created job ID
        """
        with self.lock:
            # Step 1: Validate ATS
            validation = self._validate_ats(ats_source)
            if not validation['valid']:
                raise ValueError(f"Invalid ATS: {', '.join(validation.get('errors', []))}")
            
            detected_version = validation.get('version', 'v3')
            
            # Step 2: Generate job ID
            import uuid
            job_id = f"job-{uuid.uuid4().hex[:8]}"
            
            # Step 3: Create job working directory
            job_dir = os.path.join(self.document_root, job_id)
            os.makedirs(job_dir, exist_ok=True)
            
            # Save ATS source
            ats_file = os.path.join(job_dir, 'source.ats')
            with open(ats_file, 'w') as f:
                f.write(ats_source)
            
            logger.info(f"Job {job_id}: Created working directory {job_dir}")
            
            # Step 4: Create TE from ATS
            try:
                te_result = self._create_te(job_id, ats_source, ats_file, detected_version)
                
                # Store job metadata
                with self.lock:
                    self.jobs[job_id] = {
                        'name': name,
                        'ats_source': ats_source,
                        'ats_file': ats_file,
                        'te_file': te_result['te_file'],
                        'te_egg': te_result['te_egg'],
                        'version': detected_version,
                        'parameters': parameters or {},
                        'directory': job_dir,
                        'created_at': time.time(),
                        'status': 'queued',
                        'username': username,
                    }
                
                logger.info(f"Job {job_id}: TE created at {te_result['te_egg']}")
                
                return job_id
            
            except Exception as e:
                logger.error(f"Job {job_id}: Failed to create TE: {e}")
                # Mark job as failed
                self.jobs[job_id]['status'] = 'failed'
                raise
    
    def _validate_ats(self, ats_source: str) -> Dict[str, Any]:
        """Validate ATS source code"""
        try:
            # For now, just detect version from content
            # A simple validation check
            if not ats_source or not ats_source.strip():
                return {
                    'valid': False,
                    'version': None,
                    'errors': ['ATS source is empty']
                }
            
            # Detect version by checking imports and content
            if 'from core.TestermanTTCN3 import' in ats_source or 'TestCase' in ats_source:
                version = 'v3'
            else:
                version = 'v3'  # Default to v3
            
            return {
                'valid': True,
                'version': version,
                'errors': []
            }
        except Exception as e:
            logger.error(f"ATS validation error: {e}")
            return {
                'valid': False,
                'version': None,
                'errors': [str(e)]
            }
    
    def _create_te(
        self,
        job_id: str,
        ats_source: str,
        ats_file: str,
        version: str
    ) -> Dict[str, str]:
        """
        Create TE from ATS source.
        
        For v3 (Python-based ATS), the TE is essentially the ATS itself
        with minimal wrapping for execution.
        
        Returns:
            dict with 'te_file' and 'te_egg' paths
        """
        job_dir = os.path.dirname(ats_file)
        te_dir = os.path.join(job_dir, 'te')
        os.makedirs(te_dir, exist_ok=True)
        
        # For v3, create a wrapper that imports and executes the ATS
        te_code = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test Executable for job {job_id}
Auto-generated from ATS source
"""

import sys
import os

# Add ATS directory to path for imports
ats_dir = os.path.dirname(os.path.dirname(__file__))
if ats_dir not in sys.path:
    sys.path.insert(0, ats_dir)

# Import test executor
from core.TestermanTTCN3 import TestExecutor

# Execute ATS
if __name__ == '__main__':
    try:
        # Execute the ATS file directly
        exec_globals = {{'__name__': '__main__', '__file__': '{ats_file}'}}
        with open('{ats_file}', 'r') as f:
            ats_code = f.read()
        exec(ats_code, exec_globals)
        sys.exit(0)
    except Exception as e:
        print(f"Error executing ATS: {{e}}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
'''
        
        # Write TE Python file
        te_file = os.path.join(te_dir, '__main__.py')
        with open(te_file, 'w') as f:
            f.write(te_code)
        
        logger.info(f"Job {job_id}: TE code written to {te_file}")
        
        # Create Python egg package from TE directory
        te_egg = os.path.join(job_dir, 'test.egg')
        import zipfile
        with zipfile.ZipFile(te_egg, 'w', zipfile.ZIP_DEFLATED) as egg:
            for root, dirs, files in os.walk(te_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, te_dir)
                    egg.write(file_path, arcname)
        
        logger.info(f"Job {job_id}: TE egg created at {te_egg}")
        
        return {
            'te_file': te_file,
            'te_egg': te_egg,
        }
    
    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get job status and details"""
        job_info = self.scheduler.get_job(job_id)
        if not job_info:
            return None
        
        logs = self.log_streamer.get_logs(job_id)
        
        return {
            'job_id': job_id,
            'status': job_info.status.value,
            'logs': logs,
            'verdicts': job_info.verdicts if hasattr(job_info, 'verdicts') else {},
        }
    
    def get_job_logs(self, job_id: str) -> list:
        """Get job logs"""
        return self.log_streamer.get_logs(job_id)
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a job"""
        job_info = self.scheduler.get_job(job_id)
        if not job_info:
            return False
        
        if job_info.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.STOPPED]:
            return False
        
        self.scheduler.update_job_status(job_id, JobStatus.STOPPED)
        logger.info(f"Job {job_id} cancelled")
        return True
    
    def list_jobs(self) -> list:
        """List all jobs"""
        jobs = []
        for job_id in self.jobs:
            status = self.get_job_status(job_id)
            if status:
                jobs.append(status)
        return jobs


# ============================================================================
# Server Initialization
# ============================================================================

def initialize_server() -> tuple:
    """
    Initialize all server components.
    
    Returns:
        (cm, job_manager, rest_app)
    """
    global logger
    
    logger = setup_logging(verbose=False)
    logger.info(f"Testerman Server v{getServerVersion()} starting")
    
    # Setup configuration
    cm = setup_config()
    
    # Initialize job manager
    job_manager = TestermanJobManager(cm)
    
    # Configure REST API app
    # Add job_manager to FastAPI app state for endpoint access
    rest_api_app.state.job_manager = job_manager
    rest_api_app.state.config = cm
    
    logger.info("Server initialization complete")
    
    return cm, job_manager, rest_api_app


# ============================================================================
# Main
# ============================================================================

def main():
    """Start the Testerman server"""
    global logger
    
    import argparse
    import uvicorn
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description='Testerman Server - Multi-Version Test Automation Framework',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 core/TestermanServer.py                 # Start server on 127.0.0.1:8080
  python3 core/TestermanServer.py --host 0.0.0.0   # Listen on all interfaces
  python3 core/TestermanServer.py --port 9000      # Use custom port
  python3 core/TestermanServer.py --verbose        # Enable debug logging
  python3 core/TestermanServer.py --help           # Show this help message
        """)
    
    parser.add_argument('--host', default='127.0.0.1', 
                       help='Server host (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=8080,
                       help='Server port (default: 8080)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose debug logging')
    parser.add_argument('--version', action='version',
                       help='Show version and exit')
    
    args = parser.parse_args()
    
    logger = setup_logging(verbose=args.verbose)
    cm, job_manager, app = initialize_server()
    
    # Override config with command-line arguments
    cm.register('testerman.server.host', args.host, dynamic=True)
    cm.register('testerman.server.port', args.port, dynamic=False)
    
    host = cm.get('testerman.server.host')
    port = cm.get('testerman.server.port')
    
    logger.info(f"Starting REST API server on {host}:{port}")
    logger.info(f"REST API documentation: http://{host}:{port}/api/v1/docs")
    logger.info(f"Job working directory: {cm.get('testerman.document_root')}")
    
    try:
        # Run with Uvicorn
        uvicorn.run(
            app,
            host=host,
            port=port,
            log_level='info',
            access_log=True,
        )
    except ImportError:
        # Fallback: Use simple HTTP server if uvicorn not available
        logger.warning("uvicorn not found, using http.server fallback")
        logger.info("Note: Full REST API requires: pip install fastapi uvicorn")
        
        # Simple HTTP server for basic testing
        import http.server
        
        class SimpleHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/api/v1/status':
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    response = {
                        'status': 'ok',
                        'version': getServerVersion(),
                        'jobs': len(job_manager.jobs),
                    }
                    self.wfile.write(str(response).encode())
                else:
                    self.send_error(404)
            
            def log_message(self, format, *args):
                pass  # Suppress default logging
        
        server = http.server.HTTPServer((host, port), SimpleHandler)
        logger.info("Basic HTTP server running (limited functionality)")
        server.serve_forever()


if __name__ == '__main__':
    main()
