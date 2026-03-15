"""
Test Executable Manager - Orchestrates test execution with version management

Bridges VersionManager to JobManager and other systems. Handles:
- Version detection & handler selection
- Timeout enforcement
- Exception handling & recovery
- Result normalization
- Execution orchestration

Module: modernization/python3/core/TestExecutableManager.py
"""

import threading
import time
import signal
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .TestExecutableVersions import get_version_manager
from .TestExecutableHandler import HandlerFactory, ExecutionResult, HandlerState
from .TestExecutableMetadata import parse_metadata, validate_metadata


# ============================================================================
# Execution Context & Monitoring
# ============================================================================

class ExecutionMonitor:
    """Monitors test execution for timeout and resource issues"""
    
    def __init__(self, timeout: float, on_timeout: Optional[Callable] = None):
        self.timeout = timeout
        self.on_timeout = on_timeout
        self.start_time = None
        self.monitor_thread = None
        self.is_running = False
        self.lock = threading.Lock()
    
    def start(self):
        """Start monitoring"""
        self.start_time = time.time()
        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop(self):
        """Stop monitoring"""
        with self.lock:
            self.is_running = False
    
    def _monitor_loop(self):
        """Background monitoring loop"""
        while self.is_running:
            if self.start_time:
                elapsed = time.time() - self.start_time
                if elapsed > self.timeout:
                    if self.on_timeout:
                        self.on_timeout()
                    self.is_running = False
                    break
            time.sleep(0.1)
    
    def get_elapsed(self) -> float:
        """Get elapsed time since start"""
        if self.start_time:
            return time.time() - self.start_time
        return 0.0
    
    def is_expired(self) -> bool:
        """Check if timeout exceeded"""
        if self.start_time:
            return self.get_elapsed() > self.timeout
        return False


# ============================================================================
# Execution Statistics
# ============================================================================

@dataclass
class ExecutionStats:
    """Statistics from test execution"""
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    inconclusive: int = 0
    errors: int = 0
    total_duration: float = 0.0
    
    # Breakdown by version
    by_version: Dict[str, Dict[str, int]] = field(default_factory=dict)
    
    def add_result(self, result: ExecutionResult):
        """Add a result to statistics"""
        self.total_tests += 1
        self.total_duration += result.duration
        
        if result.verdict == "pass":
            self.passed += 1
        elif result.verdict == "fail":
            self.failed += 1
        elif result.verdict == "inconc":
            self.inconclusive += 1
        elif result.verdict == "error":
            self.errors += 1
        
        # Track by version
        if result.version not in self.by_version:
            self.by_version[result.version] = {
                "total": 0, "passed": 0, "failed": 0,
                "inconc": 0, "error": 0
            }
        
        self.by_version[result.version]["total"] += 1
        if result.verdict == "pass":
            self.by_version[result.version]["passed"] += 1
        elif result.verdict == "fail":
            self.by_version[result.version]["failed"] += 1
        elif result.verdict == "inconc":
            self.by_version[result.version]["inconc"] += 1
        elif result.verdict == "error":
            self.by_version[result.version]["error"] += 1
    
    def success_rate(self) -> float:
        """Get success rate (0.0 to 1.0)"""
        if self.total_tests == 0:
            return 0.0
        return self.passed / self.total_tests
    
    def average_duration(self) -> float:
        """Get average test duration"""
        if self.total_tests == 0:
            return 0.0
        return self.total_duration / self.total_tests


# ============================================================================
# Test Execution Manager
# ============================================================================

class TestExecutableManager:
    """
    High-level test execution manager.
    
    Orchestrates:
    - Test validation & preparation
    - Version detection
    - Handler selection & execution
    - Timeout enforcement
    - Exception handling
    - Result normalization
    
    Public API:
    - prepare_test(ats_path, test_class, timeout)
    - execute_test(ats_path, test_class, timeout)
    - batch_execute(test_list)
    - get_statistics()
    """
    
    def __init__(self, timeout_default: float = 60.0):
        self.version_manager = get_version_manager()
        self.timeout_default = timeout_default
        self.stats = ExecutionStats()
        self.execution_log: List[Dict[str, Any]] = []
    
    # ========================================================================
    # Public API
    # ========================================================================
    
    def execute_test(
        self,
        ats_path: str,
        test_class_name: str,
        timeout: Optional[float] = None,
        **execution_params
    ) -> ExecutionResult:
        """
        Execute a single test end-to-end.
        
        Args:
            ats_path: Path to ATS file
            test_class_name: Test class to execute
            timeout: Timeout in seconds (uses default if None)
            **execution_params: Additional parameters for test
        
        Returns:
            ExecutionResult with test outcome
        """
        if timeout is None:
            timeout = self.timeout_default
        
        # Log execution
        exec_info = {
            'timestamp': time.time(),
            'ats_path': ats_path,
            'test_class': test_class_name,
            'timeout': timeout,
            'status': 'started',
        }
        
        try:
            # Validate ATS file exists
            if not Path(ats_path).exists():
                result = ExecutionResult(
                    test_id=test_class_name,
                    version="unknown",
                    verdict="error",
                    reason=f"ATS file not found: {ats_path}",
                    duration=0.0,
                )
                self._log_execution(exec_info, result)
                return result
            
            # Detect version
            with open(ats_path, 'r') as f:
                content = f.read()
            
            version = self.version_manager.detect_ats_version(content)
            if not version:
                result = ExecutionResult(
                    test_id=test_class_name,
                    version="unknown",
                    verdict="error",
                    reason="Could not detect ATS version",
                    duration=0.0,
                )
                self._log_execution(exec_info, result)
                return result
            
            # Check version support
            if not self.version_manager.is_version_supported(version):
                warning = self.version_manager.registry.get_deprecation_warning(version)
                result = ExecutionResult(
                    test_id=test_class_name,
                    version=version,
                    verdict="error",
                    reason=warning or f"Version {version} not supported",
                    duration=0.0,
                )
                self._log_execution(exec_info, result)
                return result
            
            # Get handler
            handler = self.version_manager.get_handler(
                version,
                test_id=test_class_name,
                timeout=timeout
            )
            if not handler:
                result = ExecutionResult(
                    test_id=test_class_name,
                    version=version,
                    verdict="error",
                    reason=f"Could not load handler for {version}",
                    duration=0.0,
                )
                self._log_execution(exec_info, result)
                return result
            
            # Prepare test
            if not handler.prepare(ats_path, test_class_name):
                result = ExecutionResult(
                    test_id=test_class_name,
                    version=version,
                    verdict="error",
                    reason="Test preparation failed",
                    duration=0.0,
                )
                self._log_execution(exec_info, result)
                return result
            
            # Execute with timeout monitoring
            start_time = time.time()
            monitor = ExecutionMonitor(timeout)
            
            try:
                monitor.start()
                result = handler.execute()
                monitor.stop()
                
                # Check if execution exceeded timeout
                if monitor.is_expired():
                    result.verdict = "error"
                    result.reason = f"Test execution exceeded timeout ({timeout}s)"
                
            except Exception as e:
                monitor.stop()
                result = ExecutionResult(
                    test_id=test_class_name,
                    version=version,
                    verdict="error",
                    reason=f"Execution error: {str(e)}",
                    error_trace=str(e),
                    duration=time.time() - start_time,
                )
            
            # Cleanup
            try:
                handler.cleanup()
            except Exception as e:
                result.reason = f"{result.reason} (cleanup error: {e})"
            
            # Log execution
            exec_info['status'] = 'completed'
            exec_info['result_verdict'] = result.verdict
            exec_info['result_duration'] = result.duration
            
            self._log_execution(exec_info, result)
            self.stats.add_result(result)
            
            return result
            
        except Exception as e:
            # Catch-all for unexpected errors
            result = ExecutionResult(
                test_id=test_class_name,
                version="unknown",
                verdict="error",
                reason=f"Unexpected error: {str(e)}",
                error_trace=str(e),
                duration=0.0,
            )
            exec_info['status'] = 'error'
            exec_info['error'] = str(e)
            self._log_execution(exec_info, result)
            return result
    
    def prepare_test(
        self,
        ats_path: str,
        test_class_name: str,
        timeout: Optional[float] = None
    ) -> tuple[bool, str, Any]:
        """
        Prepare test without executing.
        
        Returns:
            (success: bool, message: str, metadata: dict)
        """
        if timeout is None:
            timeout = self.timeout_default
        
        # Validate file
        if not Path(ats_path).exists():
            return False, f"ATS file not found: {ats_path}", None
        
        # Read content
        try:
            with open(ats_path, 'r') as f:
                content = f.read()
        except IOError as e:
            return False, f"Cannot read ATS file: {e}", None
        
        # Detect version
        version = self.version_manager.detect_ats_version(content)
        if not version:
            return False, "Could not detect ATS version", None
        
        # Check support
        if not self.version_manager.is_version_supported(version):
            warning = self.version_manager.registry.get_deprecation_warning(version)
            return False, warning or f"Version {version} not supported", None
        
        # Parse metadata
        try:
            metadata = parse_metadata(ats_path, version)
            valid, errors = validate_metadata(metadata)
            if not valid:
                return False, f"Metadata validation failed: {errors[0]}", metadata
        except Exception as e:
            return False, f"Metadata parsing failed: {e}", None
        
        # Try to prepare handler
        try:
            handler = self.version_manager.get_handler(
                version,
                test_id=test_class_name,
                timeout=timeout
            )
            if not handler:
                return False, f"Could not load handler for {version}", metadata
            
            if not handler.prepare(ats_path, test_class_name):
                return False, "Handler preparation failed", metadata
            
            handler.cleanup()
            
            return True, "Test prepared successfully", metadata
            
        except Exception as e:
            return False, f"Preparation failed: {e}", metadata
    
    def batch_execute(
        self,
        test_list: List[Dict[str, Any]]
    ) -> List[ExecutionResult]:
        """
        Execute multiple tests.
        
        Args:
            test_list: List of dicts with 'ats_path', 'test_class', optional 'timeout'
        
        Returns:
            List of ExecutionResult
        """
        results = []
        for test_spec in test_list:
            result = self.execute_test(
                ats_path=test_spec['ats_path'],
                test_class_name=test_spec['test_class'],
                timeout=test_spec.get('timeout'),
            )
            results.append(result)
        return results
    
    # ========================================================================
    # Statistics & Logging
    # ========================================================================
    
    def get_statistics(self) -> ExecutionStats:
        """Get cumulative execution statistics"""
        return self.stats
    
    def get_execution_log(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get execution log"""
        log = self.execution_log
        if limit:
            log = log[-limit:]
        return log
    
    def reset_statistics(self):
        """Reset statistics"""
        self.stats = ExecutionStats()
        self.execution_log = []
    
    def _log_execution(self, exec_info: Dict[str, Any], result: ExecutionResult):
        """Log execution details"""
        exec_info['result'] = {
            'verdict': result.verdict,
            'reason': result.reason,
            'duration': result.duration,
        }
        exec_info['completed_at'] = time.time()
        self.execution_log.append(exec_info)
    
    # ========================================================================
    # Reporting
    # ========================================================================
    
    def get_report(self) -> Dict[str, Any]:
        """
        Generate execution report.
        
        Returns:
            Comprehensive report with statistics and summary
        """
        return {
            'timestamp': time.time(),
            'statistics': {
                'total_tests': self.stats.total_tests,
                'passed': self.stats.passed,
                'failed': self.stats.failed,
                'inconclusive': self.stats.inconclusive,
                'errors': self.stats.errors,
                'success_rate': self.stats.success_rate(),
                'average_duration': self.stats.average_duration(),
                'total_duration': self.stats.total_duration,
            },
            'by_version': self.stats.by_version,
            'execution_log_size': len(self.execution_log),
        }


# ============================================================================
# Module Export
# ============================================================================

__all__ = [
    'ExecutionMonitor',
    'ExecutionStats',
    'TestExecutableManager',
]
