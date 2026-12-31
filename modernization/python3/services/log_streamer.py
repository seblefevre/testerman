# -*- coding: utf-8 -*-
"""
Log Streamer for Testerman REST API - Phase 3B

Provides real-time log streaming via WebSocket events.

Publishes events:
- log.message - Generic log message
- log.debug - Debug level log
- log.error - Error level log
- log.warning - Warning level log
"""

from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import asyncio
from collections import deque

from services.testerman_events import (
    EventManager,
    EventType,
    Event,
    publish_job_event,
)


logger = logging.getLogger(__name__)


# ============================================================================
# Log Models
# ============================================================================

class LogLevel(str, Enum):
    """Log level"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass
class LogEntry:
    """Single log entry"""
    job_id: str
    timestamp: float
    level: LogLevel
    message: str
    source: Optional[str] = None  # Component that generated log
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "job_id": self.job_id,
            "timestamp": self.timestamp,
            "level": self.level.value,
            "message": self.message,
            "source": self.source,
        }


@dataclass
class JobLogStream:
    """Manages log stream for a single job"""
    job_id: str
    max_size: int = 1000  # Maximum logs to keep in memory
    logs: deque = field(default_factory=lambda: deque(maxlen=1000))
    
    def add_log(self, entry: LogEntry) -> None:
        """Add log entry"""
        self.logs.append(entry)
    
    def get_logs(
        self,
        level: Optional[LogLevel] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[LogEntry]:
        """Get logs with optional filtering"""
        logs = list(self.logs)
        
        if level:
            logs = [l for l in logs if l.level == level]
        
        return logs[offset:offset+limit]


# ============================================================================
# Log Streamer (Singleton)
# ============================================================================

class LogStreamer:
    """Singleton managing real-time log streaming"""
    
    _instance: Optional['LogStreamer'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.job_streams: Dict[str, JobLogStream] = {}  # job_id -> LogStream
        self.event_manager = EventManager.instance()
        self._subscriptions: Dict[str, Callable] = {}  # For internal subscriptions
    
    @classmethod
    def instance(cls) -> 'LogStreamer':
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    async def log_message(
        self,
        job_id: str,
        message: str,
        level: LogLevel = LogLevel.INFO,
        source: Optional[str] = None,
    ) -> None:
        """
        Log a message.
        
        Args:
            job_id: Job ID
            message: Log message
            level: Log level
            source: Component generating log
        """
        # Get or create job stream
        if job_id not in self.job_streams:
            self.job_streams[job_id] = JobLogStream(job_id)
        
        stream = self.job_streams[job_id]
        
        # Create log entry
        entry = LogEntry(
            job_id=job_id,
            timestamp=datetime.now().timestamp(),
            level=level,
            message=message,
            source=source,
        )
        
        # Store in stream
        stream.add_log(entry)
        
        # Publish event
        event_type_map = {
            LogLevel.DEBUG: EventType.LOG_DEBUG,
            LogLevel.INFO: EventType.LOG_MESSAGE,
            LogLevel.WARNING: EventType.LOG_WARNING,
            LogLevel.ERROR: EventType.LOG_ERROR,
        }
        
        event_type = event_type_map.get(level, EventType.LOG_MESSAGE)
        
        await publish_job_event(
            event_type,
            job_id=job_id,
            data={
                "job_id": job_id,
                "message": message,
                "level": level.value,
                "source": source,
            }
        )
    
    async def log_debug(
        self,
        job_id: str,
        message: str,
        source: Optional[str] = None,
    ) -> None:
        """Log debug message"""
        await self.log_message(job_id, message, LogLevel.DEBUG, source)
    
    async def log_info(
        self,
        job_id: str,
        message: str,
        source: Optional[str] = None,
    ) -> None:
        """Log info message"""
        await self.log_message(job_id, message, LogLevel.INFO, source)
    
    async def log_warning(
        self,
        job_id: str,
        message: str,
        source: Optional[str] = None,
    ) -> None:
        """Log warning message"""
        await self.log_message(job_id, message, LogLevel.WARNING, source)
    
    async def log_error(
        self,
        job_id: str,
        message: str,
        source: Optional[str] = None,
    ) -> None:
        """Log error message"""
        await self.log_message(job_id, message, LogLevel.ERROR, source)
    
    def get_job_logs(
        self,
        job_id: str,
        level: Optional[LogLevel] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Optional[List[LogEntry]]:
        """
        Get logs for a job.
        
        Args:
            job_id: Job ID
            level: Filter by log level
            limit: Maximum logs to return
            offset: Pagination offset
        
        Returns:
            List of log entries or None if job not found
        """
        if job_id not in self.job_streams:
            return None
        
        return self.job_streams[job_id].get_logs(level, limit, offset)
    
    def clear_job_logs(self, job_id: str) -> None:
        """
        Clear logs for a job.
        
        Args:
            job_id: Job ID
        """
        if job_id in self.job_streams:
            self.job_streams[job_id].logs.clear()
    
    def delete_job_logs(self, job_id: str) -> None:
        """
        Delete entire log stream for a job.
        
        Args:
            job_id: Job ID
        """
        if job_id in self.job_streams:
            del self.job_streams[job_id]
    
    async def stream_logs(
        self,
        job_id: str,
        level: Optional[LogLevel] = None,
    ):
        """
        Stream logs for a job (for subscriptions).
        Yields log entries as they arrive.
        
        Args:
            job_id: Job ID
            level: Filter by log level
        
        Yields:
            LogEntry instances
        """
        if job_id not in self.job_streams:
            self.job_streams[job_id] = JobLogStream(job_id)
        
        stream = self.job_streams[job_id]
        
        # Yield existing logs first
        for entry in stream.logs:
            if level is None or entry.level == level:
                yield entry


# ============================================================================
# Helper Functions
# ============================================================================

async def log_job_event(job_id: str, message: str, source: str = "system") -> None:
    """Log a job event message"""
    streamer = LogStreamer.instance()
    await streamer.log_info(job_id, message, source)


async def log_job_error(job_id: str, message: str, source: str = "system") -> None:
    """Log a job error message"""
    streamer = LogStreamer.instance()
    await streamer.log_error(job_id, message, source)


# ============================================================================
# Mock Log Generator (for testing)
# ============================================================================

async def generate_mock_logs(job_id: str, duration: int = 10) -> None:
    """
    Generate mock logs for testing.
    
    Args:
        job_id: Job ID
        duration: How long to generate logs (seconds)
    """
    streamer = LogStreamer.instance()
    
    log_messages = [
        ("Initializing test framework", LogLevel.INFO),
        ("Loading test configuration", LogLevel.DEBUG),
        ("Starting test execution", LogLevel.INFO),
        ("Test case 1 started", LogLevel.INFO),
        ("Assertion passed", LogLevel.DEBUG),
        ("Test case 1 completed", LogLevel.INFO),
        ("Warning: unused variable detected", LogLevel.WARNING),
        ("Test case 2 started", LogLevel.INFO),
        ("Test case 2 failed - timeout", LogLevel.ERROR),
        ("Cleaning up resources", LogLevel.INFO),
        ("All tests completed", LogLevel.INFO),
    ]
    
    start_time = datetime.now().timestamp()
    message_index = 0
    
    while (datetime.now().timestamp() - start_time) < duration:
        message, level = log_messages[message_index % len(log_messages)]
        await streamer.log_message(job_id, message, level)
        message_index += 1
        await asyncio.sleep(1.0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    async def test():
        """Test log streamer"""
        job_id = "test-job-001"
        await generate_mock_logs(job_id, 5)
        
        streamer = LogStreamer.instance()
        logs = streamer.get_job_logs(job_id)
        print(f"Generated {len(logs)} logs")
        for log in logs[:5]:
            print(f"  {log.level}: {log.message}")
    
    asyncio.run(test())
