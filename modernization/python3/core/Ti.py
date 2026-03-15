"""
Ti (Test Information) Interface - Test Execution Information & Control

This module provides access to test execution metadata and control during
test case execution.

The Ti interface allows tests to:
- Query test execution information (name, module, timing, etc.)
- Access execution progress (current step, test count)
- Monitor test execution time
- Request test interruption or pausing
- Check if test has been interrupted

Usage in TTCN3 tests:
    test ProgressTest() {
        Tl.info("Test: " + Ti.getTestInfo().name);
        var int count := Ti.getTestCaseCount();
        for i := 1 to count {
            if (Ti.isInterrupted()) {
                break;
            }
            Tl.debug("Step " + i + " / " + count);
        }
    }
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum
import time


# ============================================================================
# Test Information
# ============================================================================

@dataclass
class TestInfo:
    """Information about current test case"""
    name: str
    module: str
    parent_module: Optional[str] = None
    start_time: float = 0.0
    execution_time: float = 0.0
    
    def __str__(self) -> str:
        return f"{self.module}.{self.name}"


@dataclass
class TestStep:
    """Information about current test execution step"""
    step_number: int
    description: str = ""
    status: str = "RUNNING"  # "RUNNING", "PASSED", "FAILED"
    start_time: float = 0.0
    duration: float = 0.0


# ============================================================================
# Ti Interface
# ============================================================================

class TiInterface:
    """
    Test Information interface for TTCN3 tests
    
    Provides access to test execution metadata and control during
    test case execution.
    """
    
    def __init__(self, test_name: str, module: str = "default"):
        """
        Initialize Ti interface
        
        Args:
            test_name: Name of test case
            module: Module name (default: "default")
        """
        self.test_name = test_name
        self.module = module
        self.start_time = time.time()
        self.current_step = 0
        self.total_steps = 0
        self.interrupted = False
        self.paused = False
        self.pause_event = None
        self.test_component_count = 1
        self.execution_state = {}
        self.event_manager = None
    
    def getTestInfo(self) -> TestInfo:
        """
        Get current test information
        
        Returns:
            TestInfo object with test metadata
        """
        return TestInfo(
            name=self.test_name,
            module=self.module,
            start_time=self.start_time,
            execution_time=self.getExecutionTime(),
        )
    
    def getCurrentStep(self) -> TestStep:
        """
        Get current execution step information
        
        Returns:
            TestStep object describing current step
        """
        return TestStep(
            step_number=self.current_step,
            description=f"Test step {self.current_step}",
            status="RUNNING",
            start_time=self.start_time,
            duration=self.getExecutionTime(),
        )
    
    def getExecutionTime(self) -> float:
        """
        Get elapsed execution time in seconds
        
        Returns:
            Elapsed time since test started
        """
        return time.time() - self.start_time
    
    def getTestCaseCount(self) -> int:
        """
        Get number of test cases in module
        
        For Phase 4, returns 1 (single test execution).
        Phase 4+ will track multiple test cases.
        
        Returns:
            Number of test cases
        """
        return self.total_steps if self.total_steps > 0 else 1
    
    def getTestCaseIndex(self) -> int:
        """
        Get current test case index
        
        Returns:
            Index of currently executing test case
        """
        return self.current_step
    
    def getTestComponentCount(self) -> int:
        """
        Get number of test components
        
        Returns:
            Number of active test components
        """
        return self.test_component_count
    
    def interruptTest(self) -> None:
        """
        Request test interruption
        
        Sets the interruption flag. The test should check
        isInterrupted() periodically and exit gracefully.
        """
        self.interrupted = True
        self._publish_event("ti.interrupt")
    
    def pauseTest(self) -> None:
        """
        Request test pause
        
        Pauses test execution. Test should check isPaused()
        and wait for resumeTest() to be called.
        """
        self.paused = True
        self._publish_event("ti.pause")
    
    def resumeTest(self) -> None:
        """
        Resume paused test
        
        Resumes test execution after pause.
        """
        self.paused = False
        self._publish_event("ti.resume")
    
    def isInterrupted(self) -> bool:
        """
        Check if test has been interrupted
        
        Returns:
            True if test has been interrupted
        """
        return self.interrupted
    
    def isPaused(self) -> bool:
        """
        Check if test is paused
        
        Returns:
            True if test is paused
        """
        return self.paused
    
    def incrementStep(self, description: str = "") -> None:
        """
        Increment current step counter
        
        Args:
            description: Optional description of step
        """
        self.current_step += 1
        if description:
            self._publish_event(
                "ti.step_progress",
                {
                    'step': self.current_step,
                    'description': description,
                }
            )
    
    def setStepCount(self, count: int) -> None:
        """
        Set total number of steps
        
        Args:
            count: Total number of steps
        """
        self.total_steps = count
        self._publish_event(
            "ti.step_count",
            {'count': count}
        )
    
    def setExecutionState(self, key: str, value: Any) -> None:
        """
        Store custom execution state
        
        Args:
            key: State key
            value: State value
        """
        self.execution_state[key] = value
    
    def getExecutionState(self, key: str) -> Optional[Any]:
        """
        Retrieve custom execution state
        
        Args:
            key: State key
        
        Returns:
            State value or None if not found
        """
        return self.execution_state.get(key)
    
    async def waitWhilePaused(self) -> None:
        """
        Wait while test is paused
        
        Blocks until test is resumed or interrupted.
        """
        while self.paused and not self.interrupted:
            await asyncio.sleep(0.1)
    
    def _publish_event(self, event_type: str, data: Optional[Dict[str, Any]] = None) -> None:
        """
        Publish event to EventManager
        
        Args:
            event_type: Type of event
            data: Optional event data
        """
        if not self.event_manager:
            return
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            
            event_data = {
                'test_name': self.test_name,
                'module': self.module,
                'timestamp': time.time(),
            }
            if data:
                event_data.update(data)
            
            # Non-blocking publish attempt
            if loop.is_running():
                loop.create_task(self.event_manager.publish(event_type, event_data))
        except Exception:
            # Silently fail if event publishing not available
            pass


# ============================================================================
# Ti Singleton Interface (for use in tests)
# ============================================================================

class Ti:
    """
    Singleton interface for test information
    
    Used directly in TTCN3 tests:
        var TestInfo info := Ti.getTestInfo();
        if (Ti.isInterrupted()) { ... }
    """
    
    _current_interface: Optional[TiInterface] = None
    
    @classmethod
    def set_current(cls, interface: Optional[TiInterface]) -> None:
        """Set current Ti interface instance"""
        cls._current_interface = interface
    
    @classmethod
    def _get_interface(cls) -> TiInterface:
        """Get current interface or raise error"""
        if cls._current_interface is None:
            raise RuntimeError("No Ti interface configured")
        return cls._current_interface
    
    @classmethod
    def getTestInfo(cls) -> TestInfo:
        """Get test information"""
        return cls._get_interface().getTestInfo()
    
    @classmethod
    def getCurrentStep(cls) -> TestStep:
        """Get current step"""
        return cls._get_interface().getCurrentStep()
    
    @classmethod
    def getExecutionTime(cls) -> float:
        """Get execution time"""
        return cls._get_interface().getExecutionTime()
    
    @classmethod
    def getTestCaseCount(cls) -> int:
        """Get test case count"""
        return cls._get_interface().getTestCaseCount()
    
    @classmethod
    def getTestCaseIndex(cls) -> int:
        """Get current test case index"""
        return cls._get_interface().getTestCaseIndex()
    
    @classmethod
    def getTestComponentCount(cls) -> int:
        """Get test component count"""
        return cls._get_interface().getTestComponentCount()
    
    @classmethod
    def interruptTest(cls) -> None:
        """Interrupt test"""
        cls._get_interface().interruptTest()
    
    @classmethod
    def pauseTest(cls) -> None:
        """Pause test"""
        cls._get_interface().pauseTest()
    
    @classmethod
    def resumeTest(cls) -> None:
        """Resume test"""
        cls._get_interface().resumeTest()
    
    @classmethod
    def isInterrupted(cls) -> bool:
        """Check if interrupted"""
        return cls._get_interface().isInterrupted()
    
    @classmethod
    def isPaused(cls) -> bool:
        """Check if paused"""
        return cls._get_interface().isPaused()


# Required import for waitWhilePaused
import asyncio
