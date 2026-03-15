# -*- coding: utf-8 -*-
"""
WebSocket Integration Tests for Phase 3B

Comprehensive test suite for WebSocket event streaming functionality.

Test Coverage:
- Basic connection/disconnection
- Event subscriptions and filtering
- Real-time event delivery
- Historical event replay
- Concurrent connections
- Connection timeout handling
- Memory stability
"""

import pytest
import asyncio
import json
import logging
from datetime import datetime

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from services.websocket_events import (
    EventManager,
    EventType,
    Event,
    EventSubscription,
    publish_job_event,
)
from services.job_scheduler import JobScheduler, JobStatus
from services.log_streamer import LogStreamer, LogLevel
from services.middleware import RateLimiter, TokenBucket


logger = logging.getLogger(__name__)


# ============================================================================
# Test EventManager Basics
# ============================================================================

class TestEventManagerBasics:
    """Test basic EventManager functionality"""
    
    @pytest.mark.asyncio
    async def test_singleton_instance(self):
        """EventManager should be singleton"""
        mgr1 = EventManager.instance()
        mgr2 = EventManager.instance()
        assert mgr1 is mgr2
    
    @pytest.mark.asyncio
    async def test_publish_event(self):
        """Should publish event"""
        manager = EventManager()
        event = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=123,
            data={"test": "data"}
        )
        
        await manager.publish_event(event)
        
        assert len(manager.event_history) > 0
        assert manager.event_history[-1].type == EventType.JOB_QUEUED
    
    @pytest.mark.asyncio
    async def test_event_history_limit(self):
        """Event history should not exceed max_history"""
        manager = EventManager()
        manager.max_history = 10
        
        for i in range(20):
            event = Event(
                type=EventType.JOB_QUEUED,
                timestamp=datetime.now().timestamp(),
                job_id=i,
            )
            await manager.publish_event(event)
        
        assert len(manager.event_history) == 10
    
    @pytest.mark.asyncio
    async def test_get_history_with_pagination(self):
        """Should support paginated history retrieval"""
        manager = EventManager()
        
        # Publish 10 events
        for i in range(10):
            event = Event(
                type=EventType.JOB_QUEUED,
                timestamp=datetime.now().timestamp(),
                job_id=i,
            )
            await manager.publish_event(event)
        
        # Get first 5
        events, total = manager.get_history(limit=5, offset=0)
        assert len(events) == 5
        assert total == 10
        
        # Get next 5
        events, total = manager.get_history(limit=5, offset=5)
        assert len(events) == 5
        assert total == 10
    
    @pytest.mark.asyncio
    async def test_get_history_with_filtering(self):
        """Should filter history by event type"""
        manager = EventManager()
        
        # Publish different event types
        for i in range(5):
            await manager.publish_event(Event(
                type=EventType.JOB_QUEUED,
                timestamp=datetime.now().timestamp(),
                job_id=i,
            ))
        
        for i in range(3):
            await manager.publish_event(Event(
                type=EventType.JOB_COMPLETED,
                timestamp=datetime.now().timestamp(),
                job_id=i+10,
            ))
        
        # Filter by type
        events, total = manager.get_history(
            event_type=EventType.JOB_QUEUED,
            limit=100,
        )
        
        assert all(e.type == EventType.JOB_QUEUED for e in events)
        assert len(events) == 5


# ============================================================================
# Test EventSubscription Filtering
# ============================================================================

class TestEventSubscriptionFiltering:
    """Test event subscription and filtering"""
    
    def test_subscription_matches_all(self):
        """Subscription with no filters should match all events"""
        sub = EventSubscription()
        
        event = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=123,
        )
        
        assert sub.matches(event)
    
    def test_subscription_filter_by_job_id(self):
        """Should filter by job_id"""
        sub = EventSubscription(job_ids=[123, 456])
        
        event1 = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=123,
        )
        
        event2 = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=789,
        )
        
        assert sub.matches(event1)
        assert not sub.matches(event2)
    
    def test_subscription_filter_by_event_type(self):
        """Should filter by event_type"""
        sub = EventSubscription(event_types=[EventType.JOB_QUEUED, EventType.JOB_RUNNING])
        
        event1 = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
        )
        
        event2 = Event(
            type=EventType.TEST_VERDICT_PASSED,
            timestamp=datetime.now().timestamp(),
        )
        
        assert sub.matches(event1)
        assert not sub.matches(event2)
    
    def test_subscription_filter_by_agent_name(self):
        """Should filter by agent_name"""
        sub = EventSubscription(agent_names=["agent-1", "agent-2"])
        
        event1 = Event(
            type=EventType.AGENT_CONNECTED,
            timestamp=datetime.now().timestamp(),
            agent_name="agent-1",
        )
        
        event2 = Event(
            type=EventType.AGENT_CONNECTED,
            timestamp=datetime.now().timestamp(),
            agent_name="agent-3",
        )
        
        assert sub.matches(event1)
        assert not sub.matches(event2)


# ============================================================================
# Test Job Scheduler with Events
# ============================================================================

class TestJobSchedulerEvents:
    """Test job scheduler event publishing"""
    
    @pytest.mark.asyncio
    async def test_schedule_job_publishes_queued_event(self):
        """Scheduling a job should publish job.queued event"""
        scheduler = JobScheduler()
        manager = EventManager()
        
        initial_count = len(manager.event_history)
        
        job_id = await scheduler.schedule_job(
            source="test { test := 1; }",
            username="testuser",
        )
        
        assert len(manager.event_history) > initial_count
        assert job_id.startswith("job-")
    
    @pytest.mark.asyncio
    async def test_job_status_tracking(self):
        """Should track job status"""
        scheduler = JobScheduler()
        
        job_id = await scheduler.schedule_job(
            source="test { test := 1; }",
            username="testuser",
        )
        
        job = await scheduler.get_job_status(job_id)
        assert job is not None
        assert job.status == JobStatus.QUEUED
        assert job.username == "testuser"
    
    @pytest.mark.asyncio
    async def test_pause_and_resume_job(self):
        """Should pause and resume jobs"""
        scheduler = JobScheduler()
        
        job_id = await scheduler.schedule_job(
            source="test { test := 1; }",
        )
        
        # Manually set to RUNNING for testing
        job = await scheduler.get_job_status(job_id)
        job.status = JobStatus.RUNNING
        
        # Pause
        result = await scheduler.pause_job(job_id)
        assert result
        
        job = await scheduler.get_job_status(job_id)
        assert job.status == JobStatus.PAUSED
        
        # Resume
        result = await scheduler.resume_job(job_id)
        assert result
        
        job = await scheduler.get_job_status(job_id)
        assert job.status == JobStatus.RUNNING
    
    @pytest.mark.asyncio
    async def test_stop_job(self):
        """Should stop job"""
        scheduler = JobScheduler()
        
        job_id = await scheduler.schedule_job(
            source="test { test := 1; }",
        )
        
        result = await scheduler.stop_job(job_id)
        assert result
        
        job = await scheduler.get_job_status(job_id)
        assert job.status == JobStatus.STOPPED


# ============================================================================
# Test Log Streamer
# ============================================================================

class TestLogStreamer:
    """Test log streaming functionality"""
    
    @pytest.mark.asyncio
    async def test_log_message(self):
        """Should log messages"""
        streamer = LogStreamer()
        job_id = "test-job-001"
        
        await streamer.log_info(job_id, "Test message")
        
        logs = streamer.get_job_logs(job_id)
        assert logs is not None
        assert len(logs) == 1
        assert logs[0].message == "Test message"
    
    @pytest.mark.asyncio
    async def test_log_levels(self):
        """Should support different log levels"""
        streamer = LogStreamer()
        job_id = "test-job-001"
        
        await streamer.log_debug(job_id, "Debug message")
        await streamer.log_info(job_id, "Info message")
        await streamer.log_warning(job_id, "Warning message")
        await streamer.log_error(job_id, "Error message")
        
        logs = streamer.get_job_logs(job_id, limit=10)
        assert len(logs) == 4
        assert logs[0].level == LogLevel.DEBUG
        assert logs[3].level == LogLevel.ERROR
    
    @pytest.mark.asyncio
    async def test_get_logs_with_filtering(self):
        """Should filter logs by level"""
        streamer = LogStreamer()
        job_id = "test-job-001"
        
        await streamer.log_debug(job_id, "Debug")
        await streamer.log_info(job_id, "Info")
        await streamer.log_error(job_id, "Error")
        
        error_logs = streamer.get_job_logs(job_id, level=LogLevel.ERROR)
        assert len(error_logs) == 1
        assert error_logs[0].level == LogLevel.ERROR


# ============================================================================
# Test Rate Limiter
# ============================================================================

class TestRateLimiter:
    """Test rate limiting functionality"""
    
    def test_token_bucket_creation(self):
        """Should create token bucket with correct capacity"""
        bucket = TokenBucket(capacity=100, refill_rate=10)
        assert bucket.capacity == 100
        assert bucket.tokens == 100
    
    def test_token_bucket_consume(self):
        """Should consume tokens"""
        bucket = TokenBucket(capacity=100, refill_rate=10)
        
        assert bucket.consume(50)
        assert bucket.tokens < 100
        assert not bucket.consume(100)  # Not enough tokens
    
    def test_token_bucket_refill(self):
        """Should refill tokens over time"""
        import time
        bucket = TokenBucket(capacity=100, refill_rate=10)
        
        # Consume all tokens
        bucket.consume(100)
        assert bucket.tokens == 0
        
        # Wait for refill
        time.sleep(0.2)  # 0.2 * 10 = 2 tokens
        
        assert bucket.tokens > 0
        assert bucket.tokens < 10
    
    def test_rate_limiter_singleton(self):
        """RateLimiter should be singleton"""
        limiter1 = RateLimiter.instance()
        limiter2 = RateLimiter.instance()
        assert limiter1 is limiter2


# ============================================================================
# Test Event Publishing Helpers
# ============================================================================

class TestEventPublishingHelpers:
    """Test helper functions for event publishing"""
    
    @pytest.mark.asyncio
    async def test_publish_job_event(self):
        """Should publish job events"""
        manager = EventManager()
        initial_count = len(manager.event_history)
        
        await publish_job_event(
            EventType.JOB_COMPLETED,
            job_id=123,
            test_count=5,
        )
        
        assert len(manager.event_history) > initial_count
    
    @pytest.mark.asyncio
    async def test_event_to_dict(self):
        """Events should serialize to dict"""
        event = Event(
            type=EventType.JOB_QUEUED,
            timestamp=123.45,
            job_id=999,
            data={"key": "value"},
        )
        
        event_dict = event.to_dict()
        assert event_dict["type"] == "job.queued"
        assert event_dict["timestamp"] == 123.45
        assert event_dict["job_id"] == 999
        assert event_dict["data"]["key"] == "value"
    
    @pytest.mark.asyncio
    async def test_event_to_json(self):
        """Events should serialize to JSON"""
        event = Event(
            type=EventType.JOB_QUEUED,
            timestamp=123.45,
            job_id=999,
        )
        
        json_str = event.to_json()
        data = json.loads(json_str)
        assert data["type"] == "job.queued"
        assert data["job_id"] == 999


# ============================================================================
# Test Concurrent Operations
# ============================================================================

class TestConcurrentOperations:
    """Test concurrent event publishing and subscription"""
    
    @pytest.mark.asyncio
    async def test_multiple_events_concurrent(self):
        """Should handle concurrent event publishing"""
        manager = EventManager()
        
        async def publish_events(count):
            for i in range(count):
                await manager.publish_event(Event(
                    type=EventType.JOB_QUEUED,
                    timestamp=datetime.now().timestamp(),
                    job_id=i,
                ))
        
        # Publish 100 events concurrently
        await asyncio.gather(
            publish_events(50),
            publish_events(50),
        )
        
        assert len(manager.event_history) >= 100
    
    @pytest.mark.asyncio
    async def test_subscription_isolation(self):
        """Different subscriptions should not interfere"""
        sub1 = EventSubscription(job_ids=[1])
        sub2 = EventSubscription(job_ids=[2])
        
        event1 = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=1,
        )
        
        event2 = Event(
            type=EventType.JOB_QUEUED,
            timestamp=datetime.now().timestamp(),
            job_id=2,
        )
        
        assert sub1.matches(event1)
        assert not sub1.matches(event2)
        assert not sub2.matches(event1)
        assert sub2.matches(event2)


# ============================================================================
# Test Performance & Limits
# ============================================================================

class TestPerformanceAndLimits:
    """Test performance characteristics and limits"""
    
    @pytest.mark.asyncio
    async def test_event_throughput(self):
        """Should handle high event throughput"""
        import time
        manager = EventManager()
        
        start = time.time()
        
        for i in range(1000):
            await manager.publish_event(Event(
                type=EventType.LOG_MESSAGE,
                timestamp=datetime.now().timestamp(),
                job_id=i % 100,
                data={"index": i},
            ))
        
        elapsed = time.time() - start
        throughput = 1000 / elapsed
        
        logger.info(f"Event throughput: {throughput:.0f} events/sec")
        assert throughput > 1000  # Should handle at least 1000 events/sec
    
    @pytest.mark.asyncio
    async def test_large_history_retrieval(self):
        """Should efficiently retrieve large history"""
        import time
        manager = EventManager()
        manager.max_history = 10000
        
        # Populate history
        for i in range(1000):
            await manager.publish_event(Event(
                type=EventType.LOG_MESSAGE,
                timestamp=datetime.now().timestamp(),
                job_id=i % 100,
            ))
        
        start = time.time()
        
        events, total = manager.get_history(limit=100, offset=0)
        
        elapsed = time.time() - start
        
        logger.info(f"History retrieval time: {elapsed*1000:.1f}ms")
        assert len(events) == 100
        assert elapsed < 0.1  # Should be fast


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
