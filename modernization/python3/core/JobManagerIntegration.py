"""
Phase 4.2.6: JobManager Integration for Multi-Version Test Execution

Extends JobManager to support the multi-version test execution framework.
Provides version-aware test routing and execution via TestExecutableManager.

This module can be imported and used to enhance the existing JobManager
with multi-version support. It provides:
- Version detection from ATS files
- Handler routing based on detected version
- Integration with TestExecutableManager
- Statistics and reporting

Usage:
    from core.JobManager import AtsJob
    from modernization.python3.core.JobManagerIntegration import VersionAwareAtsJob
    
    # Use VersionAwareAtsJob instead of AtsJob for multi-version support
    job = VersionAwareAtsJob(name, source, path)

Module: modernization/python3/core/JobManagerIntegration.py
"""

import sys
import os
from pathlib import Path

# Add modernization/python3 to path for imports
_modernization_path = Path(__file__).parent
sys.path.insert(0, str(_modernization_path))

from core.TestExecutableVersions import VersionManager
from core.TestExecutableHandler import HandlerFactory, ExecutionResult
from core.TestExecutableMetadata import parse_metadata, validate_metadata
from core.TestExecutableManager import TestExecutableManager

import logging


def get_integration_logger():
    """Get logger for integration module"""
    return logging.getLogger('TS.JobManager.Integration')


class VersionAwareJobMixin:
    """
    Mixin to add multi-version support to JobManager classes.
    
    Provides:
    - Version detection from ATS content
    - Metadata extraction for all version formats
    - Version-aware timeout configuration
    - Statistics and reporting
    
    This mixin can be added to existing Job classes to enhance them
    with multi-version support without modifying core JobManager code.
    """
    
    def __init__(self):
        """Initialize version support"""
        self._version_manager = VersionManager()
        self._executable_manager = TestExecutableManager(timeout_default=300.0)
        self._detected_version = None
        self._version_metadata = None
        self._version_info = None
    
    def detect_version(self, source):
        """
        Detect ATS version from source content.
        
        Returns:
            str: Version name (v3, ttcn3, legacy, or None)
        """
        try:
            self._detected_version = self._version_manager.detect_ats_version(source)
            get_integration_logger().info(
                f"Detected ATS version: {self._detected_version}"
            )
            return self._detected_version
        except Exception as e:
            get_integration_logger().warning(
                f"Version detection failed: {e}. Assuming v3 (default)."
            )
            self._detected_version = 'v3'
            return self._detected_version
    
    def get_version(self):
        """Get detected version"""
        return self._detected_version
    
    def extract_version_metadata(self, source_file):
        """
        Extract metadata specific to detected version.
        
        Args:
            source_file: Path to ATS file
        
        Returns:
            dict: Version-specific metadata (name, timeout, parameters, etc.)
        """
        if not self._detected_version:
            return None
        
        try:
            metadata = parse_metadata(source_file, version=self._detected_version)
            
            if metadata:
                valid, errors = validate_metadata(metadata)
                if not valid:
                    get_integration_logger().warning(
                        f"Metadata validation failed: {errors}"
                    )
                
                self._version_metadata = {
                    'name': metadata.name,
                    'version': metadata.version,
                    'timeout': metadata.timeout,
                    'parameters': metadata.parameters,
                    'description': metadata.description,
                    'tags': metadata.tags,
                }
                
                return self._version_metadata
        
        except Exception as e:
            get_integration_logger().warning(
                f"Metadata extraction failed: {e}"
            )
        
        return None
    
    def get_version_info(self):
        """Get version information"""
        if not self._detected_version:
            return None
        
        try:
            self._version_info = self._version_manager.get_version_info(
                self._detected_version
            )
            return self._version_info
        except Exception as e:
            get_integration_logger().warning(f"Cannot get version info: {e}")
            return None
    
    def validate_ats_file(self, file_path):
        """
        Validate ATS file format and consistency.
        
        Args:
            file_path: Path to ATS file
        
        Returns:
            dict: Validation result with 'valid', 'version', 'errors'
        """
        try:
            result = self._version_manager.validate_ats_file(file_path)
            return result
        except Exception as e:
            get_integration_logger().error(f"ATS validation error: {e}")
            return {
                'valid': False,
                'version': None,
                'errors': [str(e)]
            }
    
    def get_timeout_for_version(self):
        """
        Get appropriate timeout for detected version.
        
        Returns:
            float: Timeout in seconds
        """
        if self._version_metadata and self._version_metadata.get('timeout'):
            return self._version_metadata['timeout']
        
        # Version-specific defaults
        version_timeouts = {
            'v3': 300.0,          # 5 minutes for Python v3
            'ttcn3': 600.0,       # 10 minutes for TTCN3
            'legacy': 600.0,      # 10 minutes for legacy
        }
        
        return version_timeouts.get(self._detected_version, 300.0)
    
    def get_version_statistics(self):
        """Get execution statistics for this version"""
        try:
            return self._executable_manager.get_statistics()
        except Exception as e:
            get_integration_logger().warning(f"Cannot get statistics: {e}")
            return None


class VersionAwareAtsJob:
    """
    Version-aware ATS Job handler.
    
    Wraps traditional AtsJob functionality with multi-version support.
    Provides:
    - Automatic version detection
    - Version-specific metadata extraction
    - Appropriate handler selection
    - Timeout management by version
    - Detailed execution results
    
    This can be used as a replacement for AtsJob or as a wrapper
    providing enhanced functionality.
    """
    
    def __init__(self, name, source, path):
        """
        Initialize version-aware ATS job.
        
        Args:
            name: Job name
            source: ATS source code (utf-8 string)
            path: Job path (docroot path or None)
        """
        self.name = name
        self.source = source
        self.path = path
        
        # Initialize version support
        self._version_manager = VersionManager()
        self._executable_manager = TestExecutableManager(timeout_default=300.0)
        
        # Version info
        self._detected_version = None
        self._version_metadata = None
        self._version_info = None
        
        # Execution info
        self._execution_result = None
        self._test_class_name = None
        
        get_integration_logger().info(
            f"Created VersionAwareAtsJob: {name} at {path}"
        )
    
    def prepare(self):
        """
        Prepare job for execution.
        
        Detects version, extracts metadata, validates format.
        
        Raises:
            Exception: If preparation fails
        """
        get_integration_logger().info(f"Preparing {self.name}...")
        
        try:
            # Detect version
            self._detected_version = self._version_manager.detect_ats_version(
                self.source
            )
            
            if not self._detected_version:
                raise Exception(
                    "Could not detect ATS version. File does not match any "
                    "supported format (v3, ttcn3, legacy)."
                )
            
            get_integration_logger().info(
                f"Detected version: {self._detected_version}"
            )
            
            # Get version info
            self._version_info = self._version_manager.get_version_info(
                self._detected_version
            )
            
            if not self._version_info:
                raise Exception(f"Unknown version: {self._detected_version}")
            
            if not self._version_info.supported:
                raise Exception(
                    f"Version {self._detected_version} is not supported"
                )
            
            # Extract metadata if available
            if self.path:
                try:
                    self._version_metadata = parse_metadata(
                        self.path,
                        version=self._detected_version
                    )
                except Exception as e:
                    get_integration_logger().warning(
                        f"Could not extract metadata: {e}"
                    )
            
            get_integration_logger().info(
                f"Job {self.name} prepared successfully for version "
                f"{self._detected_version}"
            )
        
        except Exception as e:
            get_integration_logger().error(f"Preparation failed: {e}")
            raise
    
    def execute_test(self, test_class_name, timeout=None, **kwargs):
        """
        Execute a test in this ATS.
        
        Args:
            test_class_name: Name of TestCase class to execute
            timeout: Execution timeout in seconds (uses version default if None)
            **kwargs: Additional handler-specific options
        
        Returns:
            ExecutionResult: Result with verdict, logs, duration, etc.
        """
        if not self._detected_version:
            raise Exception("Job not prepared. Call prepare() first.")
        
        self._test_class_name = test_class_name
        
        get_integration_logger().info(
            f"Executing {test_class_name} from {self.name} "
            f"(version: {self._detected_version})"
        )
        
        try:
            # Determine timeout
            if timeout is None:
                timeout = self._get_version_timeout()
            
            # Execute via manager
            self._execution_result = self._executable_manager.execute_test(
                ats_path=self.path or self.name,
                test_class_name=test_class_name,
                timeout=timeout
            )
            
            return self._execution_result
        
        except Exception as e:
            get_integration_logger().error(f"Execution failed: {e}")
            raise
    
    def batch_execute(self, test_specs, timeout=None):
        """
        Execute multiple tests from this ATS.
        
        Args:
            test_specs: List of (file_path, class_name) tuples
            timeout: Execution timeout in seconds
        
        Returns:
            List[ExecutionResult]: Results for each test
        """
        if timeout is None:
            timeout = self._get_version_timeout()
        
        get_integration_logger().info(
            f"Batch executing {len(test_specs)} tests from {self.name}"
        )
        
        try:
            results = self._executable_manager.batch_execute(
                test_specs,
                timeout=timeout
            )
            return results
        
        except Exception as e:
            get_integration_logger().error(f"Batch execution failed: {e}")
            raise
    
    def get_version(self):
        """Get detected ATS version"""
        return self._detected_version
    
    def get_version_info(self):
        """Get version information"""
        return self._version_info
    
    def get_metadata(self):
        """Get extracted metadata"""
        return self._version_metadata
    
    def get_execution_result(self):
        """Get last execution result"""
        return self._execution_result
    
    def get_statistics(self):
        """Get execution statistics"""
        try:
            return self._executable_manager.get_statistics()
        except Exception as e:
            get_integration_logger().warning(f"Cannot get statistics: {e}")
            return None
    
    def get_report(self):
        """Get comprehensive execution report"""
        try:
            return self._executable_manager.get_report()
        except Exception as e:
            get_integration_logger().warning(f"Cannot generate report: {e}")
            return None
    
    def _get_version_timeout(self):
        """Get default timeout for version"""
        version_timeouts = {
            'v3': 300.0,
            'ttcn3': 600.0,
            'legacy': 600.0,
        }
        return version_timeouts.get(self._detected_version, 300.0)


class JobManagerIntegrationAdapter:
    """
    Adapter to integrate multi-version support into existing JobManager.
    
    This adapter provides methods to patch or extend the existing JobManager
    class to use version-aware job handling.
    
    Usage:
        adapter = JobManagerIntegrationAdapter()
        adapter.patch_job_manager(JobManager)
    """
    
    def __init__(self):
        """Initialize adapter"""
        self.logger = get_integration_logger()
    
    @staticmethod
    def create_version_aware_job(name, source, path=None):
        """
        Factory method to create version-aware job.
        
        Args:
            name: Job name
            source: ATS source code
            path: Job path (optional)
        
        Returns:
            VersionAwareAtsJob: Version-aware job instance
        """
        return VersionAwareAtsJob(name, source, path)
    
    def patch_ats_job_class(self, AtsJobClass):
        """
        Patch existing AtsJob class to add version awareness.
        
        This method adds version detection capabilities to an existing
        AtsJob class without completely replacing it.
        
        Args:
            AtsJobClass: The original AtsJob class to patch
        
        Returns:
            type: Patched AtsJob class with version awareness
        """
        original_prepare = AtsJobClass.prepare
        original_run = AtsJobClass.run
        
        version_manager = VersionManager()
        executable_manager = TestExecutableManager()
        
        def patched_prepare(self):
            """Enhanced prepare with version detection"""
            # Store original result
            try:
                # Detect version before original prepare
                self._detected_version = version_manager.detect_ats_version(
                    self._source
                )
                self.logger.info(
                    f"Job {self.getName()}: Detected version "
                    f"{self._detected_version}"
                )
                
                # Call original prepare
                return original_prepare(self)
            
            except Exception as e:
                self.logger.error(f"Version detection failed: {e}")
                # Fall back to original prepare
                return original_prepare(self)
        
        def patched_run(self, inputSession={}):
            """Enhanced run with version-aware execution"""
            try:
                # Log version info if available
                if hasattr(self, '_detected_version'):
                    self.logger.info(
                        f"Job {self.getName()}: Running with version "
                        f"{self._detected_version}"
                    )
                
                # Call original run
                return original_run(self, inputSession)
            
            except Exception as e:
                self.logger.error(f"Version-aware run failed: {e}")
                # Fall back to original run
                return original_run(self, inputSession)
        
        # Apply patches
        AtsJobClass.prepare = patched_prepare
        AtsJobClass.run = patched_run
        
        return AtsJobClass


# Integration helper functions

def get_version_from_ats(source_content):
    """
    Quick utility to detect version from ATS source.
    
    Args:
        source_content: ATS source code as string
    
    Returns:
        str: Version name or None
    """
    try:
        vm = VersionManager()
        return vm.detect_ats_version(source_content)
    except:
        return None


def validate_ats_for_execution(file_path):
    """
    Validate ATS file before execution.
    
    Args:
        file_path: Path to ATS file
    
    Returns:
        tuple: (is_valid, version, errors_list)
    """
    try:
        vm = VersionManager()
        result = vm.validate_ats_file(file_path)
        return (
            result.get('valid', False),
            result.get('version'),
            result.get('errors', [])
        )
    except Exception as e:
        return (False, None, [str(e)])


def get_ats_metadata(file_path, version=None):
    """
    Extract metadata from ATS file.
    
    Args:
        file_path: Path to ATS file
        version: Version name (auto-detect if None)
    
    Returns:
        dict: Metadata or None
    """
    try:
        if version is None:
            vm = VersionManager()
            with open(file_path, 'r') as f:
                version = vm.detect_ats_version(f.read())
        
        if version:
            metadata = parse_metadata(file_path, version=version)
            if metadata:
                return {
                    'name': metadata.name,
                    'version': metadata.version,
                    'timeout': metadata.timeout,
                    'parameters': metadata.parameters,
                    'description': metadata.description,
                }
    except Exception as e:
        get_integration_logger().warning(f"Metadata extraction failed: {e}")
    
    return None
