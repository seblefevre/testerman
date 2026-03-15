"""
Tl (Test Logging) Interface - Test Case Logging

This module provides standardized test logging interface for TTCN3 test cases.

The Tl interface allows tests to emit structured log messages that are:
- Captured and displayed in test output
- Published as events via EventManager
- Streamed in real-time to clients via WebSocket
- Stored in job logs
- Filtered by log level

Log Levels (TTCN3 standard):
- DEBUG: Detailed debugging information
- INFO: General informational messages
- WARNING: Warning messages for potential issues
- ERROR: Error messages for failures
- FATAL: Fatal errors that may stop test execution

Usage in TTCN3 tests:
    test MyTest() {
        Tl.info("Test started");
        var int x := 5;
        Tl.debug("Variable x = " + x);
        if (x < 0) {
            Tl.warning("x is negative");
        }
        Tl.info("Test completed");
        setverdict(pass);
    }
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import asyncio
import time


# ============================================================================
# Log Level
# ============================================================================

class TlLogLevel(Enum):
    """TTCN3 Tl log levels"""
    DEBUG = 1
    INFO = 2
    WARNING = 3
    ERROR = 4
    FATAL = 5
    
    def __str__(self) -> str:
        return self.name


# ============================================================================
# Log Entry
# ============================================================================

@dataclass
class LogEntry:
    """Single log entry from Tl logging"""
    timestamp: float = field(default_factory=time.time)
    level: TlLogLevel = TlLogLevel.INFO
    message: str = ""
    test_case: Optional[str] = None
    test_step: int = 0
    context_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'timestamp': self.timestamp,
            'level': self.level.name,
            'message': self.message,
            'test_case': self.test_case,
            'test_step': self.test_step,
            'context_data': self.context_data,
        }
    
    def __str__(self) -> str:
        """Format for display"""
        timestamp_str = datetime.fromtimestamp(self.timestamp).isoformat()
        return f"[{timestamp_str}] [{self.level.name}] {self.message}"


# ============================================================================
# Tl Context
# ============================================================================

@dataclass
class TlContext:
    """Execution context for logging"""
    job_id: str
    test_case: str
    test_step: int = 0
    test_module: Optional[str] = None
    custom_data: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Tl Logger
# ============================================================================

class TlLogger:
    """
    Test Logging interface for TTCN3 tests
    
    Provides methods for structured logging that integrates with
    EventManager for real-time streaming and job tracking.
    """
    
    def __init__(self, context: TlContext, event_manager: Optional['EventManager'] = None):
        """
        Initialize Tl logger
        
        Args:
            context: TlContext with job and test information
            event_manager: EventManager for publishing log events
        """
        self.context = context
        self.event_manager = event_manager
        self.logs: List[LogEntry] = []
        self._lock = asyncio.Lock()
    
    async def log(
        self,
        message: str,
        level: TlLogLevel = TlLogLevel.INFO,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Log a message
        
        Args:
            message: Log message
            level: Log level (default INFO)
            context_data: Optional context-specific data
        """
        entry = LogEntry(
            timestamp=time.time(),
            level=level,
            message=message,
            test_case=self.context.test_case,
            test_step=self.context.test_step,
            context_data=context_data or self.context.custom_data,
        )
        
        async with self._lock:
            self.logs.append(entry)
        
        # Publish event if EventManager available
        if self.event_manager:
            event_type = f"tl.{level.name.lower()}"
            await self._publish_event(event_type, entry)
    
    async def debug(self, message: str, **context_data) -> None:
        """Log debug message"""
        await self.log(message, TlLogLevel.DEBUG, context_data)
    
    async def info(self, message: str, **context_data) -> None:
        """Log info message"""
        await self.log(message, TlLogLevel.INFO, context_data)
    
    async def warning(self, message: str, **context_data) -> None:
        """Log warning message"""
        await self.log(message, TlLogLevel.WARNING, context_data)
    
    async def error(self, message: str, **context_data) -> None:
        """Log error message"""
        await self.log(message, TlLogLevel.ERROR, context_data)
    
    async def fatal(self, message: str, **context_data) -> None:
        """Log fatal message"""
        await self.log(message, TlLogLevel.FATAL, context_data)
    
    async def _publish_event(self, event_type: str, entry: LogEntry) -> None:
        """Publish log event to EventManager"""
        if not self.event_manager:
            return
        
        try:
            await self.event_manager.publish(
                event_type=event_type,
                data={
                    'job_id': self.context.job_id,
                    'test_case': self.context.test_case,
                    'message': entry.message,
                    'timestamp': entry.timestamp,
                    'context_data': entry.context_data,
                }
            )
        except Exception as e:
            # Log internally if event publishing fails
            pass
    
    def get_logs(self, level_min: TlLogLevel = TlLogLevel.DEBUG) -> List[LogEntry]:
        """
        Get filtered logs
        
        Args:
            level_min: Minimum log level to return
        
        Returns:
            List of log entries at or above level
        """
        return [log for log in self.logs if log.level.value >= level_min.value]
    
    def get_logs_by_level(self, level: TlLogLevel) -> List[LogEntry]:
        """Get logs at specific level"""
        return [log for log in self.logs if log.level == level]
    
    def clear_logs(self) -> None:
        """Clear all logs"""
        self.logs.clear()
    
    def log_count(self) -> int:
        """Get total number of logs"""
        return len(self.logs)


# ============================================================================
# Tl Singleton Interface (for use in tests)
# ============================================================================

class Tl:
    """
    Singleton interface for test logging
    
    Used directly in TTCN3 tests:
        Tl.info("message")
        Tl.debug("message")
        Tl.warning("message")
        Tl.error("message")
        Tl.fatal("message")
    """
    
    _current_logger: Optional[TlLogger] = None
    
    @classmethod
    def set_current(cls, logger: Optional[TlLogger]) -> None:
        """Set current logger instance"""
        cls._current_logger = logger
    
    @classmethod
    def _get_logger(cls) -> TlLogger:
        """Get current logger or raise error"""
        if cls._current_logger is None:
            raise RuntimeError("No Tl logger configured")
        return cls._current_logger
    
    @classmethod
    async def debug(cls, message: str) -> None:
        """Log debug message"""
        logger = cls._get_logger()
        await logger.debug(message)
    
    @classmethod
    async def info(cls, message: str) -> None:
        """Log info message"""
        logger = cls._get_logger()
        await logger.info(message)
    
    @classmethod
    async def warning(cls, message: str) -> None:
        """Log warning message"""
        logger = cls._get_logger()
        await logger.warning(message)
    
    @classmethod
    async def error(cls, message: str) -> None:
        """Log error message"""
        logger = cls._get_logger()
        await logger.error(message)
    
    @classmethod
    async def fatal(cls, message: str) -> None:
        """Log fatal message"""
        logger = cls._get_logger()
        await logger.fatal(message)
