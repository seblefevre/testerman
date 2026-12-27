# -*- coding: utf-8 -*-
"""
Job Scheduler for Testerman REST API - Phase 3B

Manages job scheduling, execution, and lifecycle event publishing.

Publishes events:
- job.queued - Job is scheduled
- job.running - Job execution started
- job.paused - Job is paused
- job.resumed - Job execution resumed
- job.completed - Job execution completed successfully
- job.failed - Job execution failed
- job.stopped - Job was manually stopped
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import logging
import asyncio
import uuid
import json

from services.websocket_events import (
    EventManager,
    EventType,
    Event,
    publish_job_event,
)


logger = logging.getLogger(__name__)


# ============================================================================
# Job Models
# ============================================================================

class JobStatus(str, Enum):
    """Job execution status"""
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class JobInfo:
    """Job information and status with numeric persistence timestamps."""
    job_id: str
    source: str  # ATS source code or campaign name
    username: str
    status: JobStatus = JobStatus.QUEUED
    created_timestamp: float = field(default_factory=lambda: datetime.now().timestamp())
    started_timestamp: Optional[float] = None
    completed_timestamp: Optional[float] = None
    
    # Execution details
    test_cases: List[str] = field(default_factory=list)
    verdicts: Dict[str, str] = field(default_factory=dict)  # test_case -> verdict
    logs: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    
    # Scheduling
    scheduled_timestamp: Optional[float] = None
    start_delay: float = 0.0  # Simulate execution delay
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dictionary with numeric persistence timestamps."""
        return {
            "job_id": self.job_id,
            "source": self.source,
            "username": self.username,
            "status": self.status.value,
            "created_timestamp": self.created_timestamp,
            "started_timestamp": self.started_timestamp,
            "completed_timestamp": self.completed_timestamp,
            "test_cases": self.test_cases,
            "verdicts": self.verdicts,
            "error_message": self.error_message,
            "progress": self._calculate_progress(),
        }

    def to_record(self) -> Dict[str, Any]:
        """Return all fields needed to restore this job after a restart."""
        record = self.to_dict()
        record.update({
            "scheduled_timestamp": self.scheduled_timestamp,
            "logs": self.logs,
            "start_delay": self.start_delay,
        })
        return record

    @classmethod
    def from_record(cls, record: Dict[str, Any]) -> 'JobInfo':
        """Restore a job from its persisted dictionary representation."""
        status = record.get("status", JobStatus.QUEUED.value)
        if not isinstance(status, JobStatus):
            status = JobStatus(status)
        return cls(
            job_id=record["job_id"],
            source=record.get("source", record.get("ats_source", "")),
            username=record.get("username", "api"),
            status=status,
            created_timestamp=record.get(
                "created_timestamp", datetime.now().timestamp()
            ),
            started_timestamp=record.get("started_timestamp"),
            completed_timestamp=record.get("completed_timestamp"),
            test_cases=list(record.get("test_cases", [])),
            verdicts=dict(record.get("verdicts", {})),
            logs=list(record.get("logs", [])),
            error_message=record.get("error_message"),
            scheduled_timestamp=record.get("scheduled_timestamp"),
            start_delay=record.get("start_delay", 0.0),
        )
    
    def _calculate_progress(self) -> int:
        """Calculate job progress percentage"""
        if not self.test_cases:
            return 0
        if self.status == JobStatus.COMPLETED or self.status == JobStatus.FAILED:
            return 100
        if self.status == JobStatus.RUNNING:
            completed = len(self.verdicts)
            total = len(self.test_cases)
            return int((completed / total) * 100) if total > 0 else 0
        return 0


# ============================================================================
# Job Scheduler (Singleton)
# ============================================================================

class JobScheduler:
    """Singleton managing job scheduling and execution"""
    
    _instance: Optional['JobScheduler'] = None
    _lock = asyncio.Lock()
    
    def __new__(cls, queue_store=None, on_change=None):
        # A configured scheduler belongs to one job manager. Keep the
        # no-argument constructor as the singleton used by standalone users.
        if queue_store is not None or on_change is not None:
            instance = super().__new__(cls)
            instance._initialized = False
            return instance
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, queue_store=None, on_change=None):
        if self._initialized:
            if queue_store is not None:
                self.configure_queue_store(queue_store, on_change)
            return
        
        self._initialized = True
        self.jobs: Dict[str, JobInfo] = {}  # job_id -> JobInfo
        self.job_queue: asyncio.Queue = asyncio.Queue()
        self.running = True
        self._execution_task: Optional[asyncio.Task] = None
        self.event_manager = EventManager.instance()
        self.queue_store = queue_store
        self.on_change = on_change
        
        # Mock test cases and verdicts for simulation
        self.mock_test_cases = [
            "test.initialization",
            "test.configuration",
            "test.main_flow",
            "test.error_handling",
            "test.cleanup",
        ]
        self.mock_verdicts = ["PASS", "PASS", "FAIL", "PASS", "PASS"]

        if queue_store is not None:
            self._load_persisted_jobs()
    
    @classmethod
    def instance(cls) -> 'JobScheduler':
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def configure_queue_store(self, queue_store, on_change=None) -> None:
        """Use a shared SQLite store and notify the job manager of changes."""
        self.queue_store = queue_store
        self.on_change = on_change
        self._load_persisted_jobs()

    def _load_persisted_jobs(self) -> None:
        """Reload scheduler jobs and restore jobs waiting to run."""
        self.jobs = {}
        self.job_queue = asyncio.Queue()
        if self.queue_store is None:
            return
        for job_id, record in self.queue_store.load_all().items():
            self.jobs[job_id] = JobInfo.from_record(record)
            if self.jobs[job_id].status == JobStatus.QUEUED:
                self.job_queue.put_nowait(job_id)

    def _get_job(self, job_id: str) -> Optional[JobInfo]:
        """Get a job, loading it from SQLite if necessary."""
        job = self.jobs.get(job_id)
        if job is None and self.queue_store is not None:
            record = self.queue_store.get(job_id)
            if record is not None:
                job = JobInfo.from_record(record)
                self.jobs[job_id] = job
        return job

    def _persist_job(self, job: JobInfo) -> None:
        """Write a scheduler mutation before publishing its event."""
        if self.queue_store is not None and self.jobs.get(job.job_id) is not job:
            # A job deleted while executing must not be recreated by a later
            # status update from its old execution task.
            return
        record = self.queue_store.get(job.job_id) if self.queue_store else {}
        record = dict(record or {})
        record.update(job.to_record())
        record["job_id"] = job.job_id
        if self.queue_store is not None:
            self.queue_store.save(job.job_id, record)
            record = self.queue_store.get(job.job_id)
        if self.on_change is not None:
            self.on_change(job.job_id, record)

    def _remove_from_queue(self, job_id: str) -> None:
        """Remove a job ID from the in-memory execution queue."""
        remaining = []
        while not self.job_queue.empty():
            queued_id = self.job_queue.get_nowait()
            if queued_id != job_id:
                remaining.append(queued_id)
        for queued_id in remaining:
            self.job_queue.put_nowait(queued_id)

    def register_job(
        self,
        job_id: str,
        source: str,
        username: str = "api",
        start_at: Optional[float] = None,
        enqueue: bool = True,
    ) -> JobInfo:
        """Register a job and optionally add it to the execution queue."""
        existing = self.queue_store.get(job_id) if self.queue_store else None
        job = JobInfo(
            job_id=job_id,
            source=source,
            username=username,
            created_timestamp=(
                (existing or {}).get("created_timestamp", datetime.now().timestamp())
            ),
            scheduled_timestamp=(
                start_at
                if start_at is not None
                else datetime.now().timestamp()
            ),
            test_cases=self.mock_test_cases.copy(),
        )
        self.jobs[job_id] = job
        self._persist_job(job)
        if enqueue:
            self.job_queue.put_nowait(job_id)
        return job

    def sync_job(self, job_id: str, record: Dict[str, Any]) -> None:
        """Mirror and persist a manager-side state change."""
        record = dict(record)
        job = self.jobs.get(job_id)
        if job is not None:
            current = job.to_record()
        elif self.queue_store is not None:
            current = self.queue_store.get(job_id) or {}
        else:
            current = {}
        current.update(record)
        current["job_id"] = job_id
        if "ats_source" in record and "source" not in record:
            current["source"] = record["ats_source"]
        updated = JobInfo.from_record(current)
        if job is None:
            job = updated
            self.jobs[job_id] = job
        else:
            for name in (
                "source", "username", "status", "created_timestamp",
                "started_timestamp", "completed_timestamp", "test_cases",
                "verdicts", "logs", "error_message", "scheduled_timestamp",
                "start_delay",
            ):
                setattr(job, name, getattr(updated, name))
        if not job.test_cases:
            job.test_cases = self.mock_test_cases.copy()
        self._persist_job(job)
        if job.status in (
            JobStatus.STOPPED, JobStatus.COMPLETED, JobStatus.FAILED,
        ):
            self._remove_from_queue(job_id)

    def enqueue_job(self, job_id: str) -> None:
        """Add a queued job to the in-memory execution queue."""
        job = self._get_job(job_id)
        if job is not None and job.status == JobStatus.QUEUED:
            self.job_queue.put_nowait(job_id)

    def delete_job(self, job_id: str, persist: bool = True) -> bool:
        """Delete a scheduler job and, by default, its persistent record."""
        existed = self.jobs.pop(job_id, None) is not None
        if self.queue_store is not None and persist:
            existed = self.queue_store.delete(job_id) or existed
        self._remove_from_queue(job_id)
        if self.on_change is not None:
            self.on_change(job_id, None)
        return existed
    
    async def schedule_job(
        self,
        source: str,
        username: str = "api",
        start_at: Optional[float] = None,
    ) -> str:
        """
        Schedule a new job for execution.
        
        Args:
            source: ATS source code or campaign name
            username: User scheduling the job
            start_at: Unix timestamp for scheduled start (None = immediate)
        
        Returns:
            Job ID
        """
        # Generate unique job ID
        job_id = f"job-{uuid.uuid4().hex[:8]}"
        
        # Persist the new job before publishing its queued event.
        self.register_job(
            job_id,
            source,
            username=username,
            start_at=start_at,
            enqueue=False,
        )
        
        # Publish queued event
        await publish_job_event(
            EventType.JOB_QUEUED,
            job_id=0,  # Will be numeric in real implementation
            data={
                "job_id": job_id,
                "username": username,
                "source_preview": source[:100],
            }
        )
        
        # Queue for execution
        await self.job_queue.put(job_id)
        
        logger.info(f"Job '{job_id}' scheduled for execution")
        return job_id
    
    async def get_job_status(self, job_id: str) -> Optional[JobInfo]:
        """
        Get current job status.
        
        Args:
            job_id: Job ID
        
        Returns:
            JobInfo or None if not found
        """
        return self._get_job(job_id)
    
    async def pause_job(self, job_id: str) -> bool:
        """
        Pause a running job.
        
        Args:
            job_id: Job ID
        
        Returns:
            True if paused successfully, False otherwise
        """
        job = self._get_job(job_id)
        if not job or job.status != JobStatus.RUNNING:
            return False
        
        job.status = JobStatus.PAUSED
        self._persist_job(job)
        
        # Publish paused event
        await publish_job_event(
            EventType.JOB_PAUSED,
            job_id=0,
            data={"job_id": job_id, "progress": job._calculate_progress()}
        )
        
        logger.info(f"Job '{job_id}' paused")
        return True
    
    async def resume_job(self, job_id: str) -> bool:
        """
        Resume a paused job.
        
        Args:
            job_id: Job ID
        
        Returns:
            True if resumed successfully, False otherwise
        """
        job = self._get_job(job_id)
        if not job or job.status != JobStatus.PAUSED:
            return False
        
        job.status = JobStatus.RUNNING
        self._persist_job(job)
        
        # Publish resumed event
        await publish_job_event(
            EventType.JOB_RESUMED,
            job_id=0,
            data={"job_id": job_id, "progress": job._calculate_progress()}
        )
        
        logger.info(f"Job '{job_id}' resumed")
        return True
    
    async def stop_job(self, job_id: str) -> bool:
        """
        Stop a running job.
        
        Args:
            job_id: Job ID
        
        Returns:
            True if stopped successfully, False otherwise
        """
        job = self._get_job(job_id)
        if not job or job.status not in (JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.PAUSED):
            return False
        
        job.status = JobStatus.STOPPED
        job.completed_timestamp = datetime.now().timestamp()
        self._persist_job(job)
        self._remove_from_queue(job_id)
        
        # Publish stopped event
        await publish_job_event(
            EventType.JOB_STOPPED,
            job_id=0,
            data={
                "job_id": job_id,
                "username": job.username,
                "reason": "Manual stop",
            }
        )
        
        logger.info(f"Job '{job_id}' stopped")
        return True
    
    async def list_jobs(
        self,
        status: Optional[JobStatus] = None,
        username: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[List[JobInfo], int]:
        """
        List jobs with optional filtering.
        
        Args:
            status: Filter by status
            username: Filter by username
            limit: Maximum number of jobs to return
            offset: Pagination offset
        
        Returns:
            Tuple of (jobs list, total count)
        """
        jobs = list(self.jobs.values())
        
        # Apply filters
        if status:
            jobs = [j for j in jobs if j.status == status]
        if username:
            jobs = [j for j in jobs if j.username == username]
        
        # Sort by creation time (newest first)
        jobs.sort(key=lambda j: j.created_timestamp, reverse=True)
        
        total = len(jobs)
        return jobs[offset:offset+limit], total
    
    async def start_execution_loop(self) -> None:
        """
        Start the background job execution loop.
        Should be called once during startup.
        """
        if self._execution_task:
            return
        
        self._execution_task = asyncio.create_task(self._execution_loop())
        logger.info("Job execution loop started")
    
    async def stop_execution_loop(self) -> None:
        """Stop the background job execution loop."""
        self.running = False
        if self._execution_task:
            await self._execution_task
        logger.info("Job execution loop stopped")
    
    async def _execution_loop(self) -> None:
        """Background loop that processes queued jobs"""
        while self.running:
            try:
                # Wait for job or timeout
                try:
                    job_id = await asyncio.wait_for(self.job_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                
                # Execute job
                await self._execute_job(job_id)
                
            except Exception as e:
                logger.exception(f"Error in job execution loop: {e}")
    
    async def _execute_job(self, job_id: str) -> None:
        """
        Execute a single job.
        
        Args:
            job_id: Job ID to execute
        """
        job = self._get_job(job_id)
        if not job:
            logger.warning(f"Job '{job_id}' not found")
            return
        
        try:
            # Check if scheduled start time has passed
            if job.scheduled_timestamp:
                now = datetime.now().timestamp()
                if now < job.scheduled_timestamp:
                    # Re-queue and wait
                    await asyncio.sleep(1.0)
                    await self.job_queue.put(job_id)
                    return
            
            # Update status to running
            job.status = JobStatus.RUNNING
            job.started_timestamp = datetime.now().timestamp()
            self._persist_job(job)
            
            # Publish running event
            await publish_job_event(
                EventType.JOB_RUNNING,
                job_id=0,
                data={
                    "job_id": job_id,
                    "username": job.username,
                    "test_count": len(job.test_cases),
                }
            )
            
            logger.info(f"Job '{job_id}' execution started")
            
            # Execute test cases
            for i, test_case in enumerate(job.test_cases):
                if job.status != JobStatus.RUNNING:
                    # Job was paused or stopped
                    logger.info(f"Job '{job_id}' execution halted")
                    return
                
                # Simulate test execution with delay
                await asyncio.sleep(0.5)
                
                # Publish test started event
                await publish_job_event(
                    EventType.TEST_CASE_STARTED,
                    job_id=0,
                    data={
                        "job_id": job_id,
                        "test_case": test_case,
                        "test_number": i + 1,
                        "total_tests": len(job.test_cases),
                    }
                )
                
                # Simulate test execution
                await asyncio.sleep(1.0)
                
                # Generate verdict
                verdict = self.mock_verdicts[i % len(self.mock_verdicts)]
                job.verdicts[test_case] = verdict
                self._persist_job(job)
                
                # Publish verdict event
                verdict_event_type = {
                    "PASS": EventType.TEST_VERDICT_PASSED,
                    "FAIL": EventType.TEST_VERDICT_FAILED,
                    "ERROR": EventType.TEST_VERDICT_ERROR,
                    "INCONC": EventType.TEST_VERDICT_INCONC,
                }.get(verdict, EventType.TEST_VERDICT_INCONC)
                
                await publish_job_event(
                    verdict_event_type,
                    job_id=0,
                    data={
                        "job_id": job_id,
                        "test_case": test_case,
                        "verdict": verdict,
                        "progress": job._calculate_progress(),
                    }
                )
                
                # Publish test completed event
                await publish_job_event(
                    EventType.TEST_CASE_COMPLETED,
                    job_id=0,
                    data={
                        "job_id": job_id,
                        "test_case": test_case,
                        "verdict": verdict,
                    }
                )
                
                logger.info(f"Test '{test_case}' completed with verdict: {verdict}")
            
            # Check for failures
            has_failed = any(v != "PASS" for v in job.verdicts.values())
            
            if has_failed:
                job.status = JobStatus.FAILED
                job.error_message = "One or more test cases failed"
                job.completed_timestamp = datetime.now().timestamp()
                self._persist_job(job)
                
                # Publish failed event
                await publish_job_event(
                    EventType.JOB_FAILED,
                    job_id=0,
                    data={
                        "job_id": job_id,
                        "username": job.username,
                        "error_message": job.error_message,
                        "failed_tests": [t for t, v in job.verdicts.items() if v != "PASS"],
                    }
                )
                
                logger.error(f"Job '{job_id}' execution failed")
            else:
                job.status = JobStatus.COMPLETED
                job.completed_timestamp = datetime.now().timestamp()
                self._persist_job(job)
                
                # Publish completed event
                await publish_job_event(
                    EventType.JOB_COMPLETED,
                    job_id=0,
                    data={
                        "job_id": job_id,
                        "username": job.username,
                        "test_count": len(job.test_cases),
                        "passed_count": sum(1 for v in job.verdicts.values() if v == "PASS"),
                    }
                )
                
                logger.info(f"Job '{job_id}' execution completed successfully")
        
        except Exception as e:
            logger.exception(f"Error executing job '{job_id}': {e}")
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            job.completed_timestamp = datetime.now().timestamp()
            self._persist_job(job)
            
            # Publish failed event
            await publish_job_event(
                EventType.JOB_FAILED,
                job_id=0,
                data={
                    "job_id": job_id,
                    "username": job.username,
                    "error_message": job.error_message,
                }
            )


# ============================================================================
# Standalone Scheduler for Testing
# ============================================================================

async def run_scheduler_standalone():
    """Run scheduler standalone for testing"""
    scheduler = JobScheduler.instance()
    await scheduler.start_execution_loop()
    
    try:
        # Keep running
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down scheduler...")
        await scheduler.stop_execution_loop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_scheduler_standalone())
