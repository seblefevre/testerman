"""
TestermanTTCN3 - Python3 TTCN3-like Library for Testerman

This library provides TTCN3-like APIs for Python-based test cases (ATS).
It wraps the core TTCN3 interfaces (Tl, Ti) and provides familiar TTCN3 
constructs in Python.

Version: v3 (Python3 ported from legacy Python2)

Usage:
    from TestermanTTCN3 import *
    
    class MyTest(TestCase):
        def body(self):
            log("Starting test")
            p1 = self.mtc['port1']
            p1.send(message)
            p1.receive(template)
            setverdict(pass)
"""

from typing import Any, Optional, Dict, List, Callable, Union
from dataclasses import dataclass
from enum import Enum
import time
import asyncio
from abc import ABC, abstractmethod


# ============================================================================
# Core Verdicts & Test Control
# ============================================================================

class Verdict(Enum):
    """TTCN3 verdict values"""
    PASS = "pass"
    FAIL = "fail"
    INCONC = "inconc"
    ERROR = "error"


# Global test context
_current_test_context = None


def setverdict(verdict: Union[str, Verdict], reason: Optional[str] = None) -> None:
    """
    Set test verdict
    
    Usage:
        setverdict(pass)        # Pass
        setverdict("pass")      # Also pass
        setverdict(fail, "Reason for failure")
    """
    if isinstance(verdict, str):
        verdict = Verdict[verdict.upper()]
    
    if _current_test_context:
        _current_test_context.set_verdict(verdict, reason)


def stop() -> None:
    """Stop test execution"""
    if _current_test_context:
        _current_test_context.stop_test()


# ============================================================================
# Logging
# ============================================================================

def log(message: str, level: str = "INFO") -> None:
    """
    Log a message
    
    Usage:
        log("Test started")
        log("Debug info", level="DEBUG")
        log("Warning", level="WARNING")
    """
    if _current_test_context:
        _current_test_context.log_message(message, level)


def action(description: str) -> None:
    """
    Log a test action
    
    Usage:
        action("Sending request")
        action("Waiting for response")
    """
    if _current_test_context:
        _current_test_context.log_action(description)


# ============================================================================
# Templates & Message Handling
# ============================================================================

def any_or_none() -> 'AnyOrNone':
    """Template for 'any value or none'"""
    return AnyOrNone()


def any_() -> 'Any':
    """Template for 'any value'"""
    return Any()


def complement(value: Any) -> 'Complement':
    """Template complement (anything except this value)"""
    return Complement(value)


@dataclass
class AnyOrNone:
    """Matches any value or none"""
    pass


@dataclass
class Any:
    """Matches any value"""
    pass


@dataclass
class Complement:
    """Matches anything except the specified value"""
    value: Any


# ============================================================================
# Timers
# ============================================================================

class Timer:
    """TTCN3-like timer"""
    
    def __init__(self, duration: float, name: str = ""):
        self.duration = duration
        self.name = name
        self.start_time = None
        self.running = False
        self.TIMEOUT = "TIMEOUT"
    
    def start(self):
        """Start timer"""
        self.start_time = time.time()
        self.running = True
    
    def stop(self):
        """Stop timer"""
        self.running = False
    
    def is_running(self) -> bool:
        """Check if timer is running"""
        return self.running and (time.time() - self.start_time) < self.duration
    
    def is_expired(self) -> bool:
        """Check if timer is expired"""
        if not self.running:
            return False
        return (time.time() - self.start_time) >= self.duration
    
    def get_remaining(self) -> float:
        """Get remaining time"""
        if not self.running:
            return 0
        elapsed = time.time() - self.start_time
        return max(0, self.duration - elapsed)


# ============================================================================
# Port Operations
# ============================================================================

def port_map(port: 'Port', system_port: str) -> None:
    """
    Map test port to system port
    
    Usage:
        port_map(p1, system['component1'])
    """
    if hasattr(port, '_map'):
        port._map(system_port)


def port_unmap(port: 'Port') -> None:
    """Unmap test port"""
    if hasattr(port, '_unmap'):
        port._unmap()


def sender(id: str) -> str:
    """Get sender of last received message"""
    if _current_test_context:
        return _current_test_context.last_sender.get(id, "unknown")
    return "unknown"


# ============================================================================
# Port
# ============================================================================

class Port:
    """TTCN3-like port for message exchange"""
    
    def __init__(self, name: str, port_type: str = "message"):
        self.name = name
        self.port_type = port_type
        self.mapped_to = None
        self.sent_messages: List[Any] = []
        self.received_messages: List[Any] = []
    
    def send(self, message: Any, destination: Optional[str] = None) -> None:
        """
        Send message
        
        Usage:
            port.send(template)
            port.send(message, destination="127.0.0.1:5000")
        """
        self.sent_messages.append(message)
        if _current_test_context:
            _current_test_context.log_message(
                f"Port {self.name} sends: {message}", "DEBUG"
            )
    
    def receive(self, template: Any, timeout: float = 10.0, 
                from_: Optional[str] = None, sender: Optional[str] = None) -> Any:
        """
        Receive message matching template
        
        Usage:
            msg = port.receive(expected_template)
            msg = port.receive(template, timeout=5.0)
            msg = port.receive(template, from_="127.0.0.1:5000")
        """
        # In a real implementation, this would wait for a matching message
        # For Phase 4 v3, we simulate message handling
        if _current_test_context:
            _current_test_context.log_message(
                f"Port {self.name} waiting for: {template}", "DEBUG"
            )
        return None
    
    def _map(self, system_port: str):
        """Internal: map port"""
        self.mapped_to = system_port
    
    def _unmap(self):
        """Internal: unmap port"""
        self.mapped_to = None


# ============================================================================
# Test Case Base Class
# ============================================================================

class TestCase:
    """
    Base class for TTCN3-like test cases
    
    Usage:
        class MyTest(TestCase):
            def body(self):
                log("Test started")
                setverdict(pass)
    """
    
    def __init__(self, test_name: str = ""):
        self.test_name = test_name or self.__class__.__name__
        self.verdict = Verdict.PASS
        self.verdict_reason = None
        self.running = True
        self.mtc: Dict[str, Port] = {}  # Main Test Component ports
        self.system: Dict[str, str] = {}  # System interface
        self.test_context = None
        self.logs: List[Dict[str, Any]] = []
        self.start_time = time.time()
    
    def run(self) -> Dict[str, Any]:
        """Execute test case"""
        global _current_test_context
        old_context = _current_test_context
        _current_test_context = self
        
        try:
            self.body()
        except Exception as e:
            self.log_message(f"Test error: {e}", "ERROR")
            self.verdict = Verdict.ERROR
            self.verdict_reason = str(e)
        finally:
            _current_test_context = old_context
        
        return self.get_result()
    
    async def run_async(self) -> Dict[str, Any]:
        """Execute test case asynchronously"""
        global _current_test_context
        old_context = _current_test_context
        _current_test_context = self
        
        try:
            if asyncio.iscoroutinefunction(self.body):
                await self.body()
            else:
                self.body()
        except Exception as e:
            self.log_message(f"Test error: {e}", "ERROR")
            self.verdict = Verdict.ERROR
            self.verdict_reason = str(e)
        finally:
            _current_test_context = old_context
        
        return self.get_result()
    
    @abstractmethod
    def body(self, **kwargs) -> None:
        """Test body - override in subclass"""
        pass
    
    def set_verdict(self, verdict: Verdict, reason: Optional[str] = None):
        """Set test verdict"""
        self.verdict = verdict
        if reason:
            self.verdict_reason = reason
        self.log_message(
            f"Verdict set to {verdict.value}" + 
            (f": {reason}" if reason else ""),
            "INFO"
        )
    
    def stop_test(self):
        """Stop test execution"""
        self.running = False
    
    def log_message(self, message: str, level: str = "INFO"):
        """Log a message"""
        self.logs.append({
            'timestamp': time.time(),
            'level': level,
            'message': message,
        })
    
    def log_action(self, description: str):
        """Log a test action"""
        self.log_message(f">> {description}", "ACTION")
    
    def get_result(self) -> Dict[str, Any]:
        """Get test result"""
        return {
            'test_case': self.test_name,
            'verdict': self.verdict.value,
            'reason': self.verdict_reason,
            'duration': time.time() - self.start_time,
            'logs': self.logs,
            'status': 'completed',
        }


# ============================================================================
# Alternative Syntax Helpers
# ============================================================================

class activate:
    """
    Activate alternative behavior patterns
    
    Usage:
        activate([
            [t.TIMEOUT, lambda: setverdict("fail"), lambda: stop()],
            [port.RECEIVE, lambda msg: process(msg)],
        ])
    """
    
    def __init__(self, alternatives: List[List[Any]]):
        self.alternatives = alternatives
        # In real implementation, this would set up event handlers


# ============================================================================
# Useful Helpers
# ============================================================================

def sleep(duration: float) -> None:
    """Sleep for specified duration"""
    time.sleep(duration)


def get_test_case() -> Optional[TestCase]:
    """Get current test case context"""
    return _current_test_context


# ============================================================================
# System & Component Interfaces
# ============================================================================

class SystemInterface:
    """System interface for test mapping"""
    
    def __init__(self):
        self.components: Dict[str, str] = {}
    
    def __getitem__(self, key: str) -> str:
        return self.components.get(key, f"system:{key}")
    
    def __setitem__(self, key: str, value: str):
        self.components[key] = value


# Convenience exports
__all__ = [
    'setverdict',
    'stop',
    'log',
    'action',
    'any_or_none',
    'any_',
    'complement',
    'Timer',
    'port_map',
    'port_unmap',
    'sender',
    'Port',
    'TestCase',
    'activate',
    'sleep',
    'get_test_case',
    'SystemInterface',
    'Verdict',
    'AnyOrNone',
    'Any',
    'Complement',
]
