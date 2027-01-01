# -*- coding: utf-8 -*-
"""TESTERMAN-EVENTS WebSocket event streaming."""

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import json
import logging
import asyncio
from enum import Enum


logger = logging.getLogger(__name__)


# ============================================================================
# Event Models
# ============================================================================

class EventType(str, Enum):
    """Types of events that can be streamed"""
    # Job events
    JOB_QUEUED = "job.queued"
    JOB_RUNNING = "job.running"
    JOB_PAUSED = "job.paused"
    JOB_RESUMED = "job.resumed"
    JOB_COMPLETED = "job.completed"
    JOB_FAILED = "job.failed"
    JOB_STOPPED = "job.stopped"
    
    # Execution events
    TEST_CASE_STARTED = "test.case_started"
    TEST_CASE_COMPLETED = "test.case_completed"
    TEST_VERDICT_PASSED = "test.verdict_passed"
    TEST_VERDICT_FAILED = "test.verdict_failed"
    TEST_VERDICT_ERROR = "test.verdict_error"
    TEST_VERDICT_INCONC = "test.verdict_inconc"
    
    # Log events
    LOG_MESSAGE = "log.message"
    LOG_DEBUG = "log.debug"
    LOG_ERROR = "log.error"
    LOG_WARNING = "log.warning"
    
    # Agent events
    AGENT_CONNECTED = "agent.connected"
    AGENT_DISCONNECTED = "agent.disconnected"
    AGENT_UPDATED = "agent.updated"
    
    # System events
    SYSTEM_ALERT = "system.alert"
    SYSTEM_ERROR = "system.error"
    SYSTEM_PROBE_REGISTERED = "system.probe_registered"
    SYSTEM_PROBE_UNREGISTERED = "system.probe_unregistered"


@dataclass
class Event:
    """Base event class"""
    type: EventType
    timestamp: float
    job_id: Optional[str] = None
    agent_name: Optional[str] = None
    data: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.data is None:
            self.data = {}
    
    def to_dict(self) -> Dict:
        """Convert event to dictionary for JSON serialization"""
        return {
            "type": self.type.value,
            "timestamp": self.timestamp,
            "job_id": self.job_id,
            "agent_name": self.agent_name,
            "data": self.data,
        }
    
    def to_json(self) -> str:
        """Convert event to JSON string"""
        return json.dumps(self.to_dict())


class EventSubscription:
    """Manages event subscriptions and filtering"""
    
    def __init__(
        self,
        job_ids: Optional[List[str]] = None,
        agent_names: Optional[List[str]] = None,
        event_types: Optional[List[EventType]] = None,
    ):
        """
        Create event subscription with optional filters.
        
        Args:
            job_ids: Only receive events for these job IDs (None = all jobs)
            agent_names: Only receive events from these agents (None = all agents)
            event_types: Only receive these event types (None = all types)
        """
        self.job_ids = set(job_ids) if job_ids else None
        self.agent_names = set(agent_names) if agent_names else None
        self.event_types = set(event_types) if event_types else None
    
    def matches(self, event: Event) -> bool:
        """Check if event matches subscription filters"""
        if self.job_ids and event.job_id not in self.job_ids:
            return False
        if self.agent_names and event.agent_name not in self.agent_names:
            return False
        if self.event_types and event.type not in self.event_types:
            return False
        return True


# ============================================================================
# Event Manager (Singleton)
# ============================================================================

class EventManager:
    """Singleton managing all WebSocket connections and event distribution"""
    
    _instance: Optional['EventManager'] = None
    _lock = asyncio.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.connections: Dict[str, WebSocket] = {}  # client_id -> WebSocket
        self.subscriptions: Dict[str, EventSubscription] = {}  # client_id -> EventSubscription
        self.event_queue: asyncio.Queue = asyncio.Queue()
        self.event_history: List[Event] = []
        self.max_history = 1000
        self.running = True
    
    async def register_client(
        self,
        client_id: str,
        websocket: WebSocket,
        subscription: EventSubscription = None
    ) -> None:
        """
        Register a new WebSocket client.
        
        Args:
            client_id: Unique client identifier
            websocket: WebSocket connection
            subscription: Event subscription filter (None = receive all events)
        """
        await websocket.accept()
        self.connections[client_id] = websocket
        self.subscriptions[client_id] = subscription or EventSubscription()
        logger.info(f"Client '{client_id}' registered")
    
    async def unregister_client(self, client_id: str) -> None:
        """Unregister a WebSocket client"""
        if client_id in self.connections:
            del self.connections[client_id]
        if client_id in self.subscriptions:
            del self.subscriptions[client_id]
        logger.info(f"Client '{client_id}' unregistered")
    
    async def publish_event(self, event: Event) -> None:
        """
        Publish an event to all interested subscribers.
        
        Args:
            event: Event to publish
        """
        # Store in history
        self.event_history.append(event)
        if len(self.event_history) > self.max_history:
            self.event_history.pop(0)
        
        # Send to all matching subscribers
        disconnected_clients = []
        for client_id, websocket in list(self.connections.items()):
            subscription = self.subscriptions.get(client_id)
            
            if subscription and subscription.matches(event):
                try:
                    await websocket.send_text(event.to_json())
                except Exception as e:
                    logger.warning(f"Error sending event to client '{client_id}': {e}")
                    disconnected_clients.append(client_id)
        
        # Clean up disconnected clients
        for client_id in disconnected_clients:
            await self.unregister_client(client_id)
    
    async def broadcast_event(self, event: Event) -> None:
        """
        Broadcast an event to all connected clients.
        
        Args:
            event: Event to broadcast
        """
        await self.publish_event(event)
    
    def get_history(
        self,
        limit: int = 100,
        offset: int = 0,
        event_type: Optional[EventType] = None,
        job_id: Optional[str] = None,
    ) -> tuple[List[Event], int]:
        """
        Get historical events with optional filtering and pagination.
        
        Args:
            limit: Maximum number of events to return
            offset: Pagination offset
            event_type: Filter by event type
            job_id: Filter by job ID
        
        Returns:
            Tuple of (list of events, total count)
        """
        events = list(reversed(self.event_history))
        
        if event_type:
            events = [e for e in events if e.type == event_type]
        if job_id:
            events = [e for e in events if e.job_id == job_id]
        
        total = len(events)
        return events[offset:offset+limit], total
    
    @classmethod
    def instance(cls) -> 'EventManager':
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance


# ============================================================================
# WebSocket Endpoint
# ============================================================================

async def handle_websocket_connection(
    websocket: WebSocket,
    client_id: str,
    job_ids: Optional[str] = None,  # Comma-separated
    agent_names: Optional[str] = None,  # Comma-separated
    event_types: Optional[str] = None,  # Comma-separated
    history: int = 10,  # Number of recent events to send on connect
) -> None:
    """
    Handle WebSocket connection with event streaming.
    
    Args:
        websocket: WebSocket connection
        client_id: Unique client identifier
        job_ids: Comma-separated job IDs to filter (optional)
        agent_names: Comma-separated agent names to filter (optional)
        event_types: Comma-separated event types to filter (optional)
        history: Number of recent events to replay on connect
    """
    # Parse filters
    job_id_list = [x.strip() for x in job_ids.split(',') if x.strip()] if job_ids else None
    agent_name_list = [x.strip() for x in agent_names.split(',') if x.strip()] if agent_names else None
    event_type_list = None
    if event_types:
        event_type_list = [EventType(x.strip()) for x in event_types.split(',') if x.strip()]
    
    subscription = EventSubscription(
        job_ids=job_id_list,
        agent_names=agent_name_list,
        event_types=event_type_list,
    )
    
    # Register client
    manager = EventManager.instance()
    await manager.register_client(client_id, websocket, subscription)
    
    # Send recent history with pagination
    if history > 0:
        history_events, _ = manager.get_history(limit=history)
        for event in history_events:
            if subscription.matches(event):
                try:
                    await websocket.send_text(event.to_json())
                except Exception as e:
                    logger.warning(f"Error sending history to client '{client_id}': {e}")
    
    # Keep connection alive and listen for client messages
    try:
        while True:
            # Receive ping/pong or subscription updates from client
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                
                # Handle subscription update
                if message.get("action") == "subscribe":
                    new_filters = message.get("filters", {})
                    subscription.job_ids = set(new_filters.get("job_ids", [])) if new_filters.get("job_ids") else None
                    subscription.agent_names = set(new_filters.get("agent_names", [])) if new_filters.get("agent_names") else None
                    
                    # Acknowledge update
                    await websocket.send_json({
                        "type": "subscribed",
                        "filters": {
                            "job_ids": list(subscription.job_ids) if subscription.job_ids else None,
                            "agent_names": list(subscription.agent_names) if subscription.agent_names else None,
                        }
                    })
            except json.JSONDecodeError:
                # Ignore invalid JSON (likely ping/pong)
                pass
    
    except WebSocketDisconnect:
        logger.info(f"Client '{client_id}' disconnected")
        await manager.unregister_client(client_id)
    except Exception as e:
        logger.exception(f"Error in WebSocket connection for client '{client_id}': {e}")
        await manager.unregister_client(client_id)


router = APIRouter()


@router.websocket("/testerman/events/v1")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: str = Query(..., description="Unique client identifier"),
    job_ids: Optional[str] = Query(None, description="Comma-separated job IDs to subscribe to"),
    agent_names: Optional[str] = Query(None, description="Comma-separated agent names to subscribe to"),
    event_types: Optional[str] = Query(None, description="Comma-separated event types to subscribe to"),
    history: int = Query(10, ge=0, le=1000, description="Number of historical events to receive"),
) -> None:
    """Stream TESTERMAN-EVENTS notifications to a subscribed client."""
    await handle_websocket_connection(
        websocket=websocket,
        client_id=client_id,
        job_ids=job_ids,
        agent_names=agent_names,
        event_types=event_types,
        history=history,
    )


# ============================================================================
# Helper Functions for Event Publishing
# ============================================================================

async def publish_job_event(
    event_type: EventType,
    job_id: str,
    **data
) -> None:
    """
    Publish a job-related event.
    
    Args:
        event_type: Type of job event
        job_id: Job ID
        **data: Additional event data
    """
    event = Event(
        type=event_type,
        timestamp=datetime.now().timestamp(),
        job_id=job_id,
        data=data
    )
    manager = EventManager.instance()
    await manager.publish_event(event)


async def publish_agent_event(
    event_type: EventType,
    agent_name: str,
    **data
) -> None:
    """
    Publish an agent-related event.
    
    Args:
        event_type: Type of agent event
        agent_name: Agent name
        **data: Additional event data
    """
    event = Event(
        type=event_type,
        timestamp=datetime.now().timestamp(),
        agent_name=agent_name,
        data=data
    )
    manager = EventManager.instance()
    await manager.publish_event(event)


async def publish_test_event(
    event_type: EventType,
    job_id: str,
    test_case_name: str,
    verdict: Optional[str] = None,
    **data
) -> None:
    """
    Publish a test execution event.
    
    Args:
        event_type: Type of test event
        job_id: Job ID
        test_case_name: Name of the test case
        verdict: Test verdict (PASS, FAIL, ERROR, INCONC)
        **data: Additional event data
    """
    data['test_case'] = test_case_name
    if verdict:
        data['verdict'] = verdict
    
    event = Event(
        type=event_type,
        timestamp=datetime.now().timestamp(),
        job_id=job_id,
        data=data
    )
    manager = EventManager.instance()
    await manager.publish_event(event)


# ============================================================================
# Main Entry for Integration with FastAPI
# ============================================================================

def get_event_manager() -> EventManager:
    """Get the EventManager singleton"""
    return EventManager.instance()
