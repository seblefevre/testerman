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


# Initialize module-level logger (will be reconfigured when setup_logging() is called)
logger = logging.getLogger('TestermanServer')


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
        
        # Calculate te_support_root path
        # __file__ is core/TestermanServer.py, so go up 2 levels to modernization/python3
        modernization_python3_root = os.path.dirname(os.path.dirname(__file__))
        self.te_support_root = os.path.join(modernization_python3_root, 'te_support')
        
        # Add te_support to sys.path for imports
        if self.te_support_root not in sys.path:
            sys.path.insert(0, self.te_support_root)
        
        # Create document root if needed
        os.makedirs(self.document_root, exist_ok=True)
        
        # Validate te_support structure
        if not os.path.exists(self.te_support_root):
            logger.warning(f"te_support directory not found at {self.te_support_root}")
        else:
            logger.debug(f"te_support initialized at {self.te_support_root}")
        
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
            
            language_api = validation.get('language_api', 'v3')
            detected_metadata = validation.get('metadata', {})
            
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
                te_result = self._create_te(job_id, ats_source, ats_file, language_api)
                
                # Store job metadata
                with self.lock:
                    self.jobs[job_id] = {
                        'name': name,
                        'ats_source': ats_source,
                        'ats_file': ats_file,
                        'te_file': te_result['te_file'],
                        'te_egg': te_result['te_egg'],
                        'language_api': language_api,
                        'ats_metadata': detected_metadata,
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
    
    def _extract_metadata(self, ats_source: str) -> Optional[Dict[str, Any]]:
        """
        Extract JSON metadata from ATS source.
        
        The metadata section is expected at the beginning of the file:
        # __METADATA__BEGIN__
        # { ... JSON metadata ... }
        # __METADATA__END__
        
        Returns:
            Parsed metadata dict, or None if not found
        """
        import json
        import re
        
        # Find metadata section
        metadata_pattern = r'^#\s*__METADATA__BEGIN__\s*\n((?:#.*\n)*)#\s*__METADATA__END__'
        match = re.search(metadata_pattern, ats_source, re.MULTILINE)
        
        if not match:
            return None
        
        # Extract metadata content (removing comment markers)
        metadata_text = match.group(1)
        # Remove '# ' prefix from each line
        lines = [line.lstrip('# ') for line in metadata_text.split('\n') if line.strip()]
        json_str = '\n'.join(lines)
        
        try:
            metadata = json.loads(json_str)
            return metadata
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse metadata JSON: {e}")
            return None
    
    def _validate_ats(self, ats_source: str) -> Dict[str, Any]:
        """
        Validate ATS source code and extract metadata.
        
        New validation model:
        - Requires JSON metadata section at the beginning
        - Metadata must contain a 'language_api' field (e.g. 'v3')
        - If 'language_api' field is missing, defaults to 'v3'
        - If no metadata is found, file is considered unsupported
        """
        try:
            # Basic validation
            if not ats_source or not ats_source.strip():
                return {
                    'valid': False,
                    'language_api': None,
                    'metadata': None,
                    'errors': ['ATS source is empty']
                }
            
            # Extract metadata
            metadata = self._extract_metadata(ats_source)
            
            if metadata is None:
                return {
                    'valid': False,
                    'language_api': None,
                    'metadata': None,
                    'errors': ['No JSON metadata found. ATS file must contain __METADATA__BEGIN__ / __METADATA__END__ section with JSON format.']
                }
            
            # Get language API from metadata, default to 'v3'
            language_api = metadata.get('language_api', 'v3')
            if not isinstance(language_api, str):
                language_api = f'v{language_api}'
            
            logger.debug(f"Extracted ATS metadata: language_api={language_api}")
            
            return {
                'valid': True,
                'language_api': language_api,
                'metadata': metadata,
                'errors': []
            }
        except Exception as e:
            logger.error(f"ATS validation error: {e}")
            return {
                'valid': False,
                'language_api': None,
                'metadata': None,
                'errors': [str(e)]
            }
    
    def build_te(
        self,
        ats_source: str,
        ats_name: str,
        job_id: str
    ) -> str:
        """
        Build a Test Executable from ATS source without running it.
        
        This is used by the CLI to build standalone TEs that can be packaged
        as egg files without the need to schedule and execute a job.
        
        Args:
            ats_source: ATS source code
            ats_name: Name for the ATS/TE
            job_id: Unique identifier for this TE build
        
        Returns:
            Path to the generated egg file
        """
        with self.lock:
            try:
                logger.debug(f"build_te() called: job_id={job_id}, ats_name={ats_name}")
                logger.debug(f"ATS source size: {len(ats_source)} bytes")
                
                # Validate ATS
                validation = self._validate_ats(ats_source)
                if not validation['valid']:
                    raise ValueError(f"Invalid ATS: {', '.join(validation.get('errors', []))}")
                
                language_api = validation.get('language_api', 'v3')
                detected_metadata = validation.get('metadata', {})
                logger.info(f"TE {job_id}: Language API: {language_api}")
                logger.debug(f"TE {job_id}: ATS metadata: {detected_metadata}")
                
                # Create temporary directory for TE
                import tempfile
                temp_dir = tempfile.mkdtemp(prefix=f"te_build_{job_id}_")
                logger.debug(f"TE {job_id}: Created temp directory: {temp_dir}")
                
                # Save ATS source
                ats_file = os.path.join(temp_dir, 'source.ats')
                with open(ats_file, 'w') as f:
                    f.write(ats_source)
                logger.debug(f"TE {job_id}: Saved ATS source to {ats_file}")
                
                # Create TE from ATS
                logger.info(f"TE {job_id}: Starting TE creation for language API {language_api}")
                te_result = self._create_te(job_id, ats_source, ats_file, language_api)
                
                logger.info(f"TE {job_id}: Built successfully at {te_result['te_egg']}")
                logger.debug(f"TE {job_id}: TE file: {te_result['te_file']}")
                
                return te_result['te_egg']
            
            except Exception as e:
                logger.error(f"Failed to build TE {job_id}: {e}")
                raise
    
    def _create_te(
        self,
        job_id: str,
        ats_source: str,
        ats_file: str,
        version: str
    ) -> Dict[str, str]:
        """
        Dispatcher to version-specific TE builders.
        
        Delegates TE creation to the appropriate language API version builder.
        Each version has its own builder in te_support/vX/builder.py
        
        @type  job_id: str
        @param job_id: unique job identifier
        @type  ats_source: str
        @param ats_source: the ATS source code
        @type  ats_file: str
        @param ats_file: path to the ATS source file
        @type  version: str
        @param version: language API version (e.g., 'v3')
        
        @rtype: dict
        @returns: dict with 'te_file' and 'te_egg' paths
        """
        try:
            # Get the builder for this version
            builder_module = self._get_version_builder(version)
            builder = builder_module.TeBuilder(self.te_support_root)
            
            # Delegate to version-specific builder
            return builder.create_te(job_id, ats_source, ats_file, version)
        
        except Exception as e:
            logger.error(f"Job {job_id}: Failed to create TE: {e}")
            raise
    
    def _get_version_builder(self, version: str):
        """
        Get the builder module for a specific language API version.
        
        @type  version: str
        @param version: language API version (e.g., 'v3')
        
        @rtype: module
        @returns: the builder module for the version
        """
        supported_versions = {
            'v3': 'v3',
            # Future versions can be added here: 'v2': 'v2', 'v4': 'v4'
        }
        
        if version not in supported_versions:
            raise ValueError(f"Unsupported language API version: {version}")
        
        try:
            # Import the version-specific builder module
            # The te_support directory is already in sys.path from __init__
            version_path = supported_versions[version]
            
            # Use importlib for dynamic import to avoid path issues
            import importlib
            builder_module = importlib.import_module(f'{version_path}.builder')
            
            logger.debug(f"Loaded builder for version {version}")
            return builder_module
        
        except ImportError as e:
            raise ImportError(f"Failed to load builder for version {version}: {e}")
    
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
