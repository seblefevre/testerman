"""
Test Executable Handler Abstraction

Defines abstract handler interface and concrete implementations for different
TE versions (v3, ttcn3, legacy).

Module: modernization/python3/core/TestExecutableHandler.py
"""

import sys
import traceback
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import importlib.util
import time


# ============================================================================
# Handler State & Result
# ============================================================================

class HandlerState(Enum):
    """Handler execution state"""
    IDLE = "idle"
    PREPARING = "preparing"
    RUNNING = "running"
    COMPLETED = "completed"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class ExecutionResult:
    """Result of test execution"""
    test_id: str
    version: str
    verdict: str  # pass, fail, inconc, error
    reason: Optional[str] = None
    duration: float = 0.0
    logs: List[Dict[str, Any]] = None
    coverage: Optional[Dict[str, Any]] = None
    error_trace: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.logs is None:
            self.logs = []


# ============================================================================
# Abstract Handler
# ============================================================================

class TEHandler(ABC):
    """
    Abstract base class for Test Executable handlers.
    
    Each TE version (v3, ttcn3, legacy, etc.) has a handler that
    implements this interface.
    """
    
    def __init__(
        self,
        version: str,
        test_id: str = "",
        timeout: float = 60.0,
        **config
    ):
        self.version = version
        self.test_id = test_id
        self.timeout = timeout
        self.config = config
        self.state = HandlerState.IDLE
        self.logs: List[Dict[str, Any]] = []
        self.start_time = None
        self.verdict = "inconc"
        self.reason = None
    
    @abstractmethod
    def prepare(self, ats_path: str, test_class_name: str) -> bool:
        """
        Prepare test for execution.
        
        Args:
            ats_path: Path to ATS file
            test_class_name: Test class to execute
        
        Returns:
            True if successful, False otherwise
        """
        pass
    
    @abstractmethod
    def execute(self) -> ExecutionResult:
        """
        Execute test and return results.
        
        Returns:
            ExecutionResult with test outcome
        """
        pass
    
    @abstractmethod
    def cleanup(self) -> bool:
        """
        Clean up after test execution.
        
        Returns:
            True if successful, False otherwise
        """
        pass
    
    def get_state(self) -> HandlerState:
        """Get current execution state"""
        return self.state
    
    def log_message(self, message: str, level: str = "INFO"):
        """Log a message"""
        self.logs.append({
            'timestamp': time.time(),
            'level': level,
            'message': message,
        })
    
    def get_result(self) -> ExecutionResult:
        """Get execution result"""
        duration = 0.0
        if self.start_time:
            duration = time.time() - self.start_time
        
        return ExecutionResult(
            test_id=self.test_id,
            version=self.version,
            verdict=self.verdict,
            reason=self.reason,
            duration=duration,
            logs=self.logs,
        )


# ============================================================================
# v3 Handler: Python + TTCN3-like APIs
# ============================================================================

class v3Handler(TEHandler):
    """
    Handler for v3 version (legacy Python with TTCN3-like APIs).
    
    Executes Python test classes that inherit from TestCase and use
    TestermanTTCN3 library for TTCN3-like operations.
    """
    
    def __init__(self, test_id: str = "", timeout: float = 60.0, **config):
        super().__init__("v3", test_id, timeout, **config)
        self.ats_module = None
        self.test_class = None
        self.test_instance = None
    
    def prepare(self, ats_path: str, test_class_name: str) -> bool:
        """
        Prepare v3 test for execution.
        
        Loads the Python module and finds the test class.
        """
        self.state = HandlerState.PREPARING
        self.log_message(f"Preparing v3 test: {test_class_name} from {ats_path}")
        
        try:
            # Load Python module dynamically
            spec = importlib.util.spec_from_file_location(
                "ats_module",
                ats_path
            )
            self.ats_module = importlib.util.module_from_spec(spec)
            sys.modules["ats_module"] = self.ats_module
            spec.loader.exec_module(self.ats_module)
            
            self.log_message(f"Loaded ATS module: {ats_path}")
            
            # Get test class
            if not hasattr(self.ats_module, test_class_name):
                self.log_message(
                    f"Test class not found: {test_class_name}",
                    "ERROR"
                )
                return False
            
            self.test_class = getattr(self.ats_module, test_class_name)
            self.log_message(f"Found test class: {test_class_name}")
            
            # Instantiate test
            self.test_instance = self.test_class()
            self.log_message(f"Instantiated test: {test_class_name}")
            
            self.state = HandlerState.IDLE
            return True
            
        except Exception as e:
            self.log_message(f"Preparation failed: {e}", "ERROR")
            self.log_message(traceback.format_exc(), "ERROR")
            self.state = HandlerState.ERROR
            self.verdict = "error"
            self.reason = str(e)
            return False
    
    def execute(self) -> ExecutionResult:
        """
        Execute v3 test.
        
        Calls the body() method of the test class and captures results.
        """
        if self.test_instance is None:
            return ExecutionResult(
                test_id=self.test_id,
                version=self.version,
                verdict="error",
                reason="Test not prepared",
            )
        
        self.state = HandlerState.RUNNING
        self.start_time = time.time()
        self.log_message("Starting v3 test execution")
        
        try:
            # Execute test body with timeout
            self.test_instance.run()
            
            # Get verdict from test instance
            if hasattr(self.test_instance, 'verdict'):
                self.verdict = self.test_instance.verdict.value
            
            if hasattr(self.test_instance, 'verdict_reason'):
                self.reason = self.test_instance.verdict_reason
            
            # Collect logs from test instance
            if hasattr(self.test_instance, 'logs'):
                self.logs.extend(self.test_instance.logs)
            
            self.log_message(f"Test completed with verdict: {self.verdict}")
            self.state = HandlerState.COMPLETED
            
        except Exception as e:
            self.log_message(f"Test execution error: {e}", "ERROR")
            self.log_message(traceback.format_exc(), "ERROR")
            self.verdict = "error"
            self.reason = str(e)
            self.state = HandlerState.ERROR
        
        return self.get_result()
    
    def cleanup(self) -> bool:
        """Clean up v3 test execution"""
        self.log_message("Cleaning up v3 test")
        
        try:
            # Clean up test instance
            if self.test_instance and hasattr(self.test_instance, 'cleanup'):
                self.test_instance.cleanup()
            
            # Remove from module cache
            if "ats_module" in sys.modules:
                del sys.modules["ats_module"]
            
            self.test_instance = None
            self.test_class = None
            self.ats_module = None
            
            return True
            
        except Exception as e:
            self.log_message(f"Cleanup error: {e}", "ERROR")
            return False


# ============================================================================
# ttcn3 Handler: Pure TTCN3
# ============================================================================

class ttcn3Handler(TEHandler):
    """
    Handler for ttcn3 version (pure TTCN3 syntax).
    
    Parses and executes pure TTCN3 code. This is a future handler;
    detailed implementation in Phase 4 Sprint 3.
    """
    
    def __init__(self, test_id: str = "", timeout: float = 60.0, **config):
        super().__init__("ttcn3", test_id, timeout, **config)
        self.ttcn3_module = None
        self.test_function = None
    
    def prepare(self, ats_path: str, test_class_name: str) -> bool:
        """
        Prepare ttcn3 test for execution.
        
        Parses TTCN3 syntax and prepares for execution.
        """
        self.state = HandlerState.PREPARING
        self.log_message(f"Preparing ttcn3 test: {test_class_name} from {ats_path}")
        
        try:
            # Read TTCN3 file
            with open(ats_path, 'r') as f:
                ttcn3_content = f.read()
            
            # TODO: Parse TTCN3 content
            # This will be implemented in Phase 4 Sprint 3
            # For now, just validate it's valid TTCN3
            
            if not self._validate_ttcn3_syntax(ttcn3_content):
                self.log_message("Invalid TTCN3 syntax", "ERROR")
                return False
            
            self.log_message(f"Loaded TTCN3 module: {ats_path}")
            
            # TODO: Find and prepare test function
            
            self.state = HandlerState.IDLE
            return True
            
        except Exception as e:
            self.log_message(f"Preparation failed: {e}", "ERROR")
            self.state = HandlerState.ERROR
            return False
    
    def execute(self) -> ExecutionResult:
        """
        Execute ttcn3 test.
        
        Interpretation/compilation and execution.
        """
        if self.test_function is None:
            return ExecutionResult(
                test_id=self.test_id,
                version=self.version,
                verdict="error",
                reason="Test not prepared (ttcn3 handler under development)",
            )
        
        self.state = HandlerState.RUNNING
        self.start_time = time.time()
        self.log_message("Starting ttcn3 test execution (under development)")
        
        # TODO: Execute TTCN3 code
        # Detailed implementation in Phase 4 Sprint 3
        
        self.verdict = "inconc"
        self.reason = "ttcn3 handler not yet implemented"
        self.state = HandlerState.COMPLETED
        
        return self.get_result()
    
    def cleanup(self) -> bool:
        """Clean up ttcn3 test execution"""
        self.log_message("Cleaning up ttcn3 test")
        self.test_function = None
        self.ttcn3_module = None
        return True
    
    def _validate_ttcn3_syntax(self, content: str) -> bool:
        """Basic TTCN3 syntax validation"""
        # TODO: Implement proper TTCN3 syntax validation
        # For now, just check for basic structure
        return "module" in content or "testcase" in content


# ============================================================================
# Legacy Handler (Deprecated)
# ============================================================================

class legacyHandler(TEHandler):
    """
    Handler for legacy version (deprecated).
    
    Attempts to execute very old Testerman ATS format.
    Not recommended for new tests.
    """
    
    def __init__(self, test_id: str = "", timeout: float = 60.0, **config):
        super().__init__("legacy", test_id, timeout, **config)
    
    def prepare(self, ats_path: str, test_class_name: str) -> bool:
        """Prepare legacy test"""
        self.state = HandlerState.PREPARING
        self.log_message(
            "WARNING: Legacy handler is deprecated. Please migrate to v3.",
            "WARNING"
        )
        self.log_message(f"Preparing legacy test: {test_class_name}")
        
        # TODO: Implement legacy handler if needed
        # For now, just mark as unsupported
        self.state = HandlerState.ERROR
        self.reason = "Legacy handler not supported"
        return False
    
    def execute(self) -> ExecutionResult:
        """Execute legacy test (not supported)"""
        return ExecutionResult(
            test_id=self.test_id,
            version=self.version,
            verdict="error",
            reason="Legacy handler not supported. Please migrate to v3.",
        )
    
    def cleanup(self) -> bool:
        """Clean up"""
        return True


# ============================================================================
# Handler Factory
# ============================================================================

class HandlerFactory:
    """Factory for creating appropriate handlers by version"""
    
    _handlers = {
        "v3": v3Handler,
        "ttcn3": ttcn3Handler,
        "legacy": legacyHandler,
    }
    
    @classmethod
    def register_handler(cls, version: str, handler_class: type):
        """Register a handler for a version"""
        cls._handlers[version] = handler_class
    
    @classmethod
    def create_handler(
        cls,
        version: str,
        test_id: str = "",
        timeout: float = 60.0,
        **config
    ) -> Optional[TEHandler]:
        """Create handler instance for version"""
        if version not in cls._handlers:
            return None
        
        handler_class = cls._handlers[version]
        return handler_class(test_id=test_id, timeout=timeout, **config)
    
    @classmethod
    def get_supported_versions(cls) -> List[str]:
        """Get list of supported versions"""
        return list(cls._handlers.keys())


# ============================================================================
# Module Export
# ============================================================================

__all__ = [
    'HandlerState',
    'ExecutionResult',
    'TEHandler',
    'v3Handler',
    'ttcn3Handler',
    'legacyHandler',
    'HandlerFactory',
]
