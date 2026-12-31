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
from typing import Dict, List, Optional, Any

# Add modernization/python3 to path for imports
_modernization_path = Path(__file__).parent.parent
sys.path.insert(0, str(_modernization_path))

from core.ConfigManager import ConfigManager, instance as get_config_instance
from services.testerman_run_api import app as testerman_run_app
from services.job_scheduler import JobScheduler, JobInfo, JobStatus
from services.log_streamer import LogStreamer, LogLevel
from services.testerman_events import EventManager, EventType
from core.Versions import getServerVersion
from core.JobQueueStore import JobQueueStore
from core.JobMetadata import normalize_job_record
from te_profiles.errors import ProfileNotImplementedError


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
    # Optional advertised base URL for TE-LOG. When empty, host/port are used.
    cm.register('testerman.server.base_url', '', dynamic=True)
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
    cm.register('testerman.scheduler.max_concurrent_jobs', 10, dynamic=False)
    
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
    Manages job lifecycle integrating with JobScheduler and LogStreamer.
    """
    
    def __init__(self, cm: ConfigManager):
        self.cm = cm
        self.log_streamer = LogStreamer()
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.RLock()
        self.document_root = cm.get('testerman.document_root')
        self.var_root = cm.get('testerman.var_root') or self.document_root
        self.queue_store = JobQueueStore(
            os.path.join(self.var_root, 'queue.sqlite')
        )
        self.jobs = self.queue_store.load_all()
        self.scheduler = JobScheduler(
            queue_store=self.queue_store,
            on_change=self._on_scheduler_job_change,
        )
        
        # Calculate te_profiles_root path
        # __file__ is core/TestermanServer.py, so go up 2 levels to modernization/python3
        modernization_python3_root = os.path.dirname(os.path.dirname(__file__))
        self.te_profiles_root = os.path.join(modernization_python3_root, 'te_profiles')
        
        # Add te_profiles to sys.path for imports
        if self.te_profiles_root not in sys.path:
            sys.path.insert(0, self.te_profiles_root)
        
        # Create document and persistent queue directories if needed.
        os.makedirs(self.document_root, exist_ok=True)
        os.makedirs(self.var_root, exist_ok=True)
        
        # Validate te_profiles structure
        if not os.path.exists(self.te_profiles_root):
            logger.warning(f"te_profiles directory not found at {self.te_profiles_root}")
        else:
            logger.debug(f"te_profiles initialized at {self.te_profiles_root}")
        
        logger.info("JobManager initialized")

    def _te_log_base_url(self) -> str:
        """Return the advertised server base URL used by TE-LOG clients."""
        cm = getattr(self, 'cm', None)

        def config_value(key: str, default: Any) -> Any:
            if cm is None:
                return default
            try:
                value = cm.get(key)
            except Exception:
                value = None
            return default if value is None else value

        base_url = str(config_value('testerman.server.base_url', '')).strip()
        if base_url:
            return base_url.rstrip('/')
        host = str(config_value('testerman.server.host', '127.0.0.1'))
        port = config_value('testerman.server.port', 8080)
        if host in ('0.0.0.0', '::'):
            host = '127.0.0.1'
        if ':' in host and not host.startswith('['):
            host = f'[{host}]'
        return f'http://{host}:{port}'
    
    def submit_job(
        self,
        name: str,
        ats_source: str,
        parameters: Optional[Dict[str, Any]] = None,
        username: str = 'testerman',
        ats_profile: Optional[str] = None,
        start_at: Optional[float] = None,
        groups: Optional[List[str]] = None,
    ) -> str:
        """
        Submit a new ATS job.
        
        Process:
        1. Validate ATS source
        2. Detect ATS profile
        3. Create job working directory
        4. Create TE from ATS
        5. Queue job for execution
        
        Args:
            name: Job name
            ats_source: ATS source code
            parameters: Test parameters
            username: User submitting the job
            ats_profile: Optional ATS source profile override
        
        Returns:
            job_id: The created job ID
        """
        with self.lock:
            # Step 1: Validate ATS
            validation = self._validate_ats(ats_source, ats_profile)
            if not validation['valid']:
                raise ValueError(f"Invalid ATS: {', '.join(validation.get('errors', []))}")
            
            ats_profile = validation.get('ats_profile', 'python3')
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
                te_result = self._create_te(job_id, ats_source, ats_file, ats_profile)
                te_log_url = self._te_log_base_url()
                
                # Store job metadata in memory and in the persistent queue.
                with self.lock:
                    job_info = {
                        'name': name,
                        'ats_source': ats_source,
                        'ats_file': ats_file,
                        'te_file': te_result['te_file'],
                        'te_profile': ats_profile,
                        'ats_profile': ats_profile,
                        'ats_metadata': detected_metadata,
                        'parameters': parameters or {},
                        'groups': groups or [],
                        'directory': job_dir,
                        'te_log_url': te_log_url,
                        'te_command_line': None,
                        'created_timestamp': time.time(),
                        'started_at': None,
                        'stopped_at': None,
                        'run_duration': None,
                        'state': 'queued',
                        'username': username,
                    }
                    self.queue_store.save(job_id, job_info, time.time())
                    self.jobs[job_id] = self.queue_store.get(job_id)
                    try:
                        self.scheduler.register_job(
                            job_id,
                            ats_source,
                            username=username,
                            start_at=start_at,
                            enqueue=False,
                            te_file=te_result['te_file'],
                            te_profile=ats_profile,
                            ats_profile=ats_profile,
                            parameters=parameters or {},
                            groups=groups or [],
                            te_log_url=te_log_url,
                            job_directory=job_dir,
                        )
                        self.scheduler.enqueue_job(job_id)
                    except Exception:
                        self.scheduler.delete_job(job_id)
                        self.queue_store.delete(job_id)
                        self.jobs.pop(job_id, None)
                        raise
                
                logger.info(f"Job {job_id}: TE created at {te_result['te_file']}")
                
                return job_id
            
            except ProfileNotImplementedError:
                # A known profile without a generator is a validation failure,
                # not a partially created job.
                shutil.rmtree(job_dir, ignore_errors=True)
                raise
            except Exception as e:
                logger.error(f"Job {job_id}: Failed to create TE: {e}")
                # Jobs are registered only after TE generation succeeds. Do not
                # mask the original error by updating a missing job entry.
                shutil.rmtree(job_dir, ignore_errors=True)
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
    
    @staticmethod
    def _has_metadata_section(ats_source: str) -> bool:
        """Return whether an ATS source contains a metadata section."""
        import re
        return re.search(
            r'^#\s*__METADATA__BEGIN__\s*\n(?:#.*\n)*#\s*__METADATA__END__',
            ats_source,
            re.MULTILINE,
        ) is not None

    def _validate_ats(self, ats_source: str, ats_profile: Optional[str] = None) -> Dict[str, Any]:
        """
        Validate ATS source code and extract metadata.
        
        The ATS source profile is selected by an explicit override, by the
        ``ats_profile`` metadata field, or by legacy source identification. It
        defaults to ``python3`` when neither is provided. A metadata section is
        still required; legacy XML metadata is accepted for identification.
        """
        try:
            # Basic validation
            if not ats_source or not ats_source.strip():
                return {
                    'valid': False,
                    'ats_profile': None,
                    'metadata': None,
                    'errors': ['ATS source is empty']
                }
            
            # JSON metadata is used by the Python 3 profile. Legacy ATS uses
            # XML metadata, which is parsed for identification and ats info.
            metadata = self._extract_metadata(ats_source)
            if metadata is None and self._has_metadata_section(ats_source):
                from te_profiles.legacy.generator import TEGenerator as LegacyTEGenerator
                if LegacyTEGenerator.matches(ats_source):
                    metadata = LegacyTEGenerator.parse_metadata(ats_source)
            
            if metadata is None:
                return {
                    'valid': False,
                    'ats_profile': None,
                    'metadata': None,
                    'errors': ['No metadata found. ATS file must contain a __METADATA__BEGIN__ / __METADATA__END__ section.']
                }
            
            # An explicit request takes precedence over ATS metadata. Otherwise,
            # use the profile declared by the ATS, or identify legacy sources
            # before applying the Python 3 default.
            selected_profile = ats_profile or metadata.get('ats_profile')
            if selected_profile is None:
                from te_profiles.legacy.generator import TEGenerator as LegacyTEGenerator
                selected_profile = 'legacy' if LegacyTEGenerator.matches(ats_source) else 'python3'
            if selected_profile == 2:
                selected_profile = 'legacy'
            elif selected_profile == 3:
                selected_profile = 'python3'
            elif not isinstance(selected_profile, str):
                selected_profile = f'v{selected_profile}'
            
            from te_profiles.metadata import normalize_metadata
            metadata = normalize_metadata(metadata, selected_profile)
            logger.debug(f"Extracted ATS metadata: ats_profile={selected_profile}")
            
            return {
                'valid': True,
                'ats_profile': selected_profile,
                'metadata': metadata,
                'errors': []
            }
        except Exception as e:
            logger.error(f"ATS validation error: {e}")
            return {
                'valid': False,
                'ats_profile': None,
                'metadata': None,
                'errors': [str(e)]
            }
    
    def build_te(
        self,
        ats_source: str,
        ats_name: str,
        job_id: str,
        ats_profile: Optional[str] = None
    ) -> str:
        """
        Build a Test Executable from ATS source without running it.
        
        This is used by the CLI to build standalone TEs that can be packaged
        as egg files without the need to schedule and execute a job.
        
        Args:
            ats_source: ATS source code
            ats_name: Name for the ATS/TE
            job_id: Unique identifier for this TE build
            ats_profile: Optional ATS source profile override
        
        Returns:
            Path to the generated egg file
        """
        with self.lock:
            temp_dir = None
            try:
                logger.debug(f"build_te() called: job_id={job_id}, ats_name={ats_name}")
                logger.debug(f"ATS source size: {len(ats_source)} bytes")
                
                # Validate ATS
                validation = self._validate_ats(ats_source, ats_profile)
                if not validation['valid']:
                    raise ValueError(f"Invalid ATS: {', '.join(validation.get('errors', []))}")
                
                ats_profile = validation.get('ats_profile', 'python3')
                detected_metadata = validation.get('metadata', {})
                logger.info(f"TE {job_id}: ATS profile: {ats_profile}")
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
                logger.info(f"TE {job_id}: Starting TE creation for ATS profile {ats_profile}")
                te_result = self._create_te(job_id, ats_source, ats_file, ats_profile)
                
                logger.info(f"TE {job_id}: Built successfully at {te_result['te_file']}")
                
                return te_result['te_file']
            
            except Exception as e:
                logger.error(f"Failed to build TE {job_id}: {e}")
                if temp_dir is not None:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                raise
    
    def _create_te(
        self,
        job_id: str,
        ats_source: str,
        ats_file: str,
        ats_profile: str
    ) -> Dict[str, str]:
        """
        Generate a TE using the generator for an ATS source profile.
        
        Each ATS profile has its own generator in te_profiles/<profile>/.
        The generated TE itself remains an opaque executable artifact.
        
        @type  job_id: str
        @param job_id: unique job identifier
        @type  ats_source: str
        @param ats_source: the ATS source code
        @type  ats_file: str
        @param ats_file: path to the ATS source file
        @type  ats_profile: str
        @param ats_profile: ATS source profile (e.g., 'python3')
        
        @rtype: dict
        @returns: dict with the executable TE path in 'te_file'
        """
        try:
            generator_module = self._get_profile_generator(ats_profile)
            generator = generator_module.TEGenerator(self.te_profiles_root)
            
            # Delegate to the profile-specific generator
            return generator.create_te(job_id, ats_source, ats_file, ats_profile)
        
        except Exception as e:
            logger.error(f"Job {job_id}: Failed to create TE: {e}")
            raise
    
    def _get_profile_generator(self, ats_profile: str):
        """
        Get the TE generator module for an ATS source profile.
        
        @type  ats_profile: str
        @param ats_profile: ATS source profile (e.g., 'python3')
        
        @rtype: module
        @returns: the generator module for the profile
        """
        supported_profiles = {
            'python3': 'python3',
            'legacy': 'legacy',
            'ttcn3': 'ttcn3',
        }
        
        if ats_profile not in supported_profiles:
            raise ValueError(f"Unsupported ATS profile: {ats_profile}")
        
        try:
            profile_path = supported_profiles[ats_profile]
            
            # Import through the package so profile names cannot collide with
            # top-level modules on sys.path.
            import importlib
            generator_module = importlib.import_module(f'te_profiles.{profile_path}.generator')
            
            logger.debug(f"Loaded generator for ATS profile {ats_profile}")
            return generator_module
        
        except ImportError as e:
            raise ImportError(f"Failed to load generator for ATS profile {ats_profile}: {e}")
    
    def _on_scheduler_job_change(
        self, job_id: str, record: Optional[Dict[str, Any]]
    ) -> None:
        """Keep the REST registry synchronized with scheduler mutations."""
        with self.lock:
            if record is None:
                self.jobs.pop(job_id, None)
                return
            current = normalize_job_record(self.jobs.get(job_id, {}))
            record = normalize_job_record(record)
            for name in (
                "te_file", "te_command_line", "te_profile", "ats_profile",
                "te_log_url", "log_filename", "directory",
            ):
                if record.get(name) is None and current.get(name) is not None:
                    record = dict(record)
                    record.pop(name, None)
            current.update(record)
            self.jobs[job_id] = current

    def resolve_job_id(self, job_id: str) -> Optional[str]:
        """Resolve ``latest`` to the most recently submitted job still present."""
        with self.lock:
            if job_id != "latest":
                return job_id
            if not self.jobs:
                return None
            # The enumeration index breaks timestamp ties in submission order.
            _, (latest_id, _) = max(
                enumerate(self.jobs.items()),
                key=lambda item: (
                    item[1][1].get("created_timestamp", 0), item[0]
                ),
            )
            return latest_id

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get job status and details from the submitted-job registry."""
        job_id = self.resolve_job_id(job_id)
        if job_id is None:
            return None
        with self.lock:
            job_info = self.jobs.get(job_id)
            if job_info is None:
                return None
            job_info = normalize_job_record(job_info)
            result = {
                'job_id': job_id,
                'state': job_info.get('state', 'unknown'),
                'retcode': job_info.get('retcode'),
                'error_message': job_info.get('error_message'),
            }
            for field in (
                'started_at', 'stopped_at', 'run_duration', 'te_file',
                'te_profile', 'ats_profile', 'te_command_line',
            ):
                if job_info.get(field) is not None:
                    result[field] = job_info[field]
            return result
    
    def get_job_logs(self, job_id: str) -> list:
        """Get job logs"""
        job_id = self.resolve_job_id(job_id)
        if job_id is None:
            return []
        return self.log_streamer.get_job_logs(job_id) or []
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a queued or running submitted job."""
        job_id = self.resolve_job_id(job_id)
        if job_id is None:
            return False
        with self.lock:
            job_info = self.jobs.get(job_id)
            if job_info is None:
                return False
            if normalize_job_record(job_info).get('state') in (
                JobStatus.COMPLETED.value,
                JobStatus.FAILED.value,
                JobStatus.STOPPED.value,
                'cancelled',
            ):
                return False

            updated = normalize_job_record(job_info)
            updated['state'] = JobStatus.STOPPED.value
            updated['cancelled_timestamp'] = time.time()
            self.queue_store.save(job_id, updated, time.time())
            self.jobs[job_id] = self.queue_store.get(job_id)
            scheduler = getattr(self, 'scheduler', None)
            if scheduler is not None:
                import asyncio
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None
                if loop is not None:
                    loop.create_task(scheduler.cancel_job(job_id))
                else:
                    asyncio.run(scheduler.cancel_job(job_id))
            logger.info(f"Job {job_id} cancelled")
            return True

    def update_job_status(self, job_id: str, status: str, **changes: Any) -> bool:
        """Persist a job state change and any additional job metadata."""
        job_id = self.resolve_job_id(job_id)
        if job_id is None:
            return False
        with self.lock:
            job_info = self.jobs.get(job_id)
            if job_info is None:
                return False
            updated = normalize_job_record(job_info)
            updated.update(normalize_job_record(changes))
            updated['state'] = status
            self.queue_store.save(job_id, updated, time.time())
            self.jobs[job_id] = self.queue_store.get(job_id)
            if getattr(self, 'scheduler', None) is not None:
                self.scheduler.sync_job(job_id, updated)
            return True

    def delete_job(self, job_id: str) -> bool:
        """Delete a job from memory and from the persistent queue."""
        job_id = self.resolve_job_id(job_id)
        if job_id is None:
            return False
        with self.lock:
            if job_id not in self.jobs:
                return False
            if getattr(self, 'scheduler', None) is not None:
                self.scheduler.delete_job(job_id)
            self.queue_store.delete(job_id)
            self.jobs.pop(job_id, None)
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
    job_manager.scheduler.max_concurrent_jobs = max(
        1, int(cm.get('testerman.scheduler.max_concurrent_jobs', 10))
    )
    
    # Configure REST API app
    # Add job_manager to FastAPI app state for endpoint access
    testerman_run_app.state.job_manager = job_manager
    testerman_run_app.state.config = cm
    
    logger.info("Server initialization complete")
    
    return cm, job_manager, testerman_run_app


# ============================================================================
# Main
# ============================================================================

def main():
    """Start the Testerman server"""
    global logger
    
    import argparse
    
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
                       version=f"testerman-server {getServerVersion()}",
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
    logger.info(f"TESTERMAN-RUN documentation: http://{host}:{port}/testerman/run/v1/docs")
    logger.info(f"Job working directory: {cm.get('testerman.document_root')}")
    
    try:
        # Import lazily so --version also works without the server dependencies.
        import uvicorn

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
                if self.path == '/testerman/run/v1/status':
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
