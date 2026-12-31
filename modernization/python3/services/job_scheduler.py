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
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import asyncio
import os
import pickle
import signal
import sys
import time
import uuid
import shlex

from services.testerman_events import (
    EventManager,
    EventType,
    Event,
    publish_job_event,
)
from services.job_logs import execution_log_path
from core.JobMetadata import normalize_job_record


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


TE_RETURN_CODE_OK = 0
TE_RETURN_CODE_CANCELLED = 1
TE_RETURN_CODE_OK_WITH_FAILED_TC = 4


@dataclass
class JobInfo:
    """Job state and the result of its TE process."""
    job_id: str
    source: str  # ATS source code or campaign name
    username: str
    state: JobStatus = JobStatus.QUEUED
    created_timestamp: float = field(default_factory=lambda: datetime.now().timestamp())
    started_at: Optional[float] = None
    stopped_at: Optional[float] = None
    run_duration: Optional[float] = None
    te_file: Optional[str] = None
    te_command_line: Optional[str] = None
    te_log_url: Optional[str] = None
    log_filename: Optional[str] = None
    job_directory: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    groups: List[str] = field(default_factory=list)
    retcode: Optional[int] = None
    error_message: Optional[str] = None
    scheduled_timestamp: Optional[float] = None
    te_profile: Optional[str] = None
    ats_profile: Optional[str] = None

    def __post_init__(self) -> None:
        """Keep the TE and ATS profile names aligned for the 1:1 mapping."""
        if self.te_profile is None:
            self.te_profile = self.ats_profile
        if self.ats_profile is None:
            self.ats_profile = self.te_profile

    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dictionary with numeric persistence timestamps."""
        return {
            "job_id": self.job_id,
            "source": self.source,
            "username": self.username,
            "state": getattr(self.state, "value", self.state),
            "created_timestamp": self.created_timestamp,
            "started_at": self.started_at,
            "stopped_at": self.stopped_at,
            "run_duration": self.run_duration,
            "te_file": self.te_file,
            "te_command_line": self.te_command_line,
            "te_profile": self.te_profile,
            "ats_profile": self.ats_profile,
            "te_log_url": self.te_log_url,
            "log_filename": self.log_filename,
            "directory": self.job_directory,
            "parameters": self.parameters,
            "groups": self.groups,
            "retcode": self.retcode,
            "error_message": self.error_message,
        }

    def to_record(self) -> Dict[str, Any]:
        """Return all fields needed to restore this job after a restart."""
        record = self.to_dict()
        # Optional metadata must not erase values already stored by the job
        # manager when a scheduler-only job does not know them yet.
        for name in (
            "te_file", "te_command_line", "te_profile", "ats_profile",
            "te_log_url", "log_filename", "directory",
        ):
            if record.get(name) is None:
                record.pop(name, None)
        record["scheduled_timestamp"] = self.scheduled_timestamp
        return record

    @classmethod
    def from_record(cls, record: Dict[str, Any]) -> 'JobInfo':
        """Restore a job from its persisted dictionary representation."""
        record = normalize_job_record(record)
        state = record.get("state") or JobStatus.QUEUED.value
        if not isinstance(state, JobStatus):
            state = JobStatus(state)
        started_at = record.get("started_at", record.get("started_timestamp"))
        stopped_at = record.get("stopped_at", record.get("completed_timestamp"))
        run_duration = record.get("run_duration")
        if run_duration is None and started_at is not None and stopped_at is not None:
            run_duration = float(stopped_at - started_at)
        elif run_duration is not None:
            run_duration = float(run_duration)
        return cls(
            job_id=record["job_id"],
            source=record.get("source", record.get("ats_source", "")),
            username=record.get("username", "api"),
            state=state,
            created_timestamp=record.get(
                "created_timestamp", datetime.now().timestamp()
            ),
            started_at=started_at,
            stopped_at=stopped_at,
            run_duration=run_duration,
            te_file=record.get("te_file"),
            te_command_line=record.get("te_command_line"),
            te_profile=record.get("te_profile"),
            ats_profile=record.get("ats_profile"),
            te_log_url=record.get("te_log_url"),
            log_filename=record.get("log_filename"),
            job_directory=record.get("directory") or record.get("job_directory"),
            parameters=dict(record.get("parameters", {}) or {}),
            groups=list(record.get("groups", []) or []),
            retcode=record.get("retcode"),
            error_message=record.get("error_message"),
            scheduled_timestamp=record.get("scheduled_timestamp"),
        )


# ============================================================================
# Job Scheduler (Singleton)
# ============================================================================

class JobScheduler:
    """Singleton managing job scheduling and execution"""
    
    _instance: Optional['JobScheduler'] = None
    _lock = asyncio.Lock()
    
    def __new__(cls, queue_store=None, on_change=None, max_concurrent_jobs=None):
        # A configured scheduler belongs to one job manager. Keep the
        # no-argument constructor as the singleton used by standalone users.
        if (
            queue_store is not None
            or on_change is not None
            or max_concurrent_jobs is not None
        ):
            instance = super().__new__(cls)
            instance._initialized = False
            return instance
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(
        self, queue_store=None, on_change=None, max_concurrent_jobs=None
    ):
        if self._initialized:
            if queue_store is not None:
                self.configure_queue_store(queue_store, on_change)
            if max_concurrent_jobs is not None:
                self.max_concurrent_jobs = max(1, int(max_concurrent_jobs))
            return
        
        self._initialized = True
        self.jobs: Dict[str, JobInfo] = {}  # job_id -> JobInfo
        self.job_queue: asyncio.Queue = asyncio.Queue()
        self.running = True
        self._execution_task: Optional[asyncio.Task] = None
        self._execution_tasks: List[asyncio.Task] = []
        self.max_concurrent_jobs = max(
            1, int(max_concurrent_jobs if max_concurrent_jobs is not None else 10)
        )
        self.event_manager = EventManager.instance()
        self.queue_store = queue_store
        self.on_change = on_change
        self._processes: Dict[str, asyncio.subprocess.Process] = {}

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
            if self.jobs[job_id].state == JobStatus.QUEUED:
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
        te_file: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        groups: Optional[List[str]] = None,
        te_log_url: Optional[str] = None,
        log_filename: Optional[str] = None,
        job_directory: Optional[str] = None,
        te_profile: Optional[str] = None,
        ats_profile: Optional[str] = None,
    ) -> JobInfo:
        """Register a job and optionally add it to the execution queue."""
        existing = normalize_job_record(
            self.queue_store.get(job_id) if self.queue_store else None
        )
        profile = (
            te_profile or ats_profile
            or existing.get("te_profile") or existing.get("ats_profile")
        )
        job = JobInfo(
            job_id=job_id,
            source=source,
            username=username,
            created_timestamp=(
                existing.get("created_timestamp", datetime.now().timestamp())
            ),
            scheduled_timestamp=(
                start_at
                if start_at is not None
                else datetime.now().timestamp()
            ),
            te_file=te_file or existing.get("te_file"),
            te_profile=profile,
            ats_profile=profile,
            te_command_line=existing.get("te_command_line"),
            te_log_url=te_log_url or existing.get("te_log_url"),
            log_filename=log_filename or existing.get("log_filename"),
            job_directory=job_directory or existing.get("directory"),
            parameters=parameters if parameters is not None else existing.get("parameters", {}),
            groups=groups if groups is not None else existing.get("groups", []),
        )
        self.jobs[job_id] = job
        self._persist_job(job)
        if enqueue:
            self.job_queue.put_nowait(job_id)
        return job

    def sync_job(self, job_id: str, record: Dict[str, Any]) -> None:
        """Mirror and persist a manager-side state change."""
        record = normalize_job_record(record)
        job = self.jobs.get(job_id)
        scheduler_record = job.to_record() if job is not None else {}
        current = {}
        if self.queue_store is not None:
            current.update(self.queue_store.get(job_id) or {})
        current.update(scheduler_record)
        optional_metadata = {
            "te_file", "te_command_line", "te_profile", "ats_profile",
            "te_log_url", "log_filename", "directory",
        }
        # Manager-owned metadata is merged after the scheduler record so a
        # scheduler-only job cannot erase values it does not know about.
        for name, value in record.items():
            if name in optional_metadata and value is None and current.get(name) is not None:
                continue
            current[name] = value
        current["job_id"] = job_id
        if "ats_source" in record and "source" not in record:
            current["source"] = record["ats_source"]
        updated = JobInfo.from_record(current)
        if job is None:
            job = updated
            self.jobs[job_id] = job
        else:
            for name in (
                "source", "username", "state", "created_timestamp",
                "started_at", "stopped_at", "run_duration", "te_file",
                "te_command_line", "te_profile", "ats_profile", "te_log_url",
                "log_filename", "job_directory", "parameters", "groups",
                "retcode", "error_message", "scheduled_timestamp",
            ):
                setattr(job, name, getattr(updated, name))
        self._persist_job(job)
        if job.state in (
            JobStatus.STOPPED, JobStatus.COMPLETED, JobStatus.FAILED,
        ):
            self._remove_from_queue(job_id)

    def enqueue_job(self, job_id: str) -> None:
        """Add a queued job to the in-memory execution queue."""
        job = self._get_job(job_id)
        if job is not None and job.state == JobStatus.QUEUED:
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
            job_id=job_id,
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
        """Pause a running TE process, if the platform supports it."""
        job = self._get_job(job_id)
        process = self._processes.get(job_id)
        if not job or job.state != JobStatus.RUNNING or process is None:
            return False
        if process.returncode is not None:
            return False
        process.send_signal(signal.SIGSTOP)
        job.state = JobStatus.PAUSED
        self._persist_job(job)
        await publish_job_event(
            EventType.JOB_PAUSED, job_id=job_id, data={"job_id": job_id}
        )
        logger.info(f"Job '{job_id}' paused")
        return True
    
    async def resume_job(self, job_id: str) -> bool:
        """Resume a paused TE process."""
        job = self._get_job(job_id)
        process = self._processes.get(job_id)
        if not job or job.state != JobStatus.PAUSED or process is None:
            return False
        if process.returncode is not None:
            return False
        process.send_signal(signal.SIGCONT)
        job.state = JobStatus.RUNNING
        self._persist_job(job)
        await publish_job_event(
            EventType.JOB_RESUMED, job_id=job_id, data={"job_id": job_id}
        )
        logger.info(f"Job '{job_id}' resumed")
        return True
    
    async def stop_job(self, job_id: str) -> bool:
        """Stop a queued job or terminate its running TE process."""
        job = self._get_job(job_id)
        if not job or job.state not in (
            JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.PAUSED
        ):
            return False
        self._remove_from_queue(job_id)
        process = self._processes.get(job_id)
        if process is not None and process.returncode is None:
            if job.state == JobStatus.PAUSED:
                process.send_signal(signal.SIGCONT)
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        job.state = JobStatus.STOPPED
        job.retcode = process.returncode if process is not None else job.retcode
        self._finish_te(job)
        self._persist_job(job)
        await publish_job_event(
            EventType.JOB_STOPPED,
            job_id=job_id,
            data={"job_id": job_id, "username": job.username, "retcode": job.retcode},
        )
        logger.info(f"Job '{job_id}' stopped")
        return True

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a queued job or request cancellation of its TE process."""
        job = self._get_job(job_id)
        if not job or job.state not in (
            JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.PAUSED
        ):
            return False
        self._remove_from_queue(job_id)
        process = self._processes.get(job_id)
        if process is not None and process.returncode is None:
            if job.state == JobStatus.PAUSED:
                process.send_signal(signal.SIGCONT)
            process.send_signal(signal.SIGINT)
        job.state = JobStatus.STOPPED
        self._persist_job(job)
        await publish_job_event(
            EventType.JOB_STOPPED,
            job_id=job_id,
            data={"job_id": job_id, "username": job.username, "retcode": job.retcode},
        )
        return True
    
    async def list_jobs(
        self,
        status: Optional[JobStatus] = None,
        username: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        state: Optional[JobStatus] = None,
    ) -> tuple[List[JobInfo], int]:
        """
        List jobs with optional filtering.
        
        Args:
            state: Filter by state
            status: Deprecated alias for state
            username: Filter by username
            limit: Maximum number of jobs to return
            offset: Pagination offset
        
        Returns:
            Tuple of (jobs list, total count)
        """
        jobs = list(self.jobs.values())
        
        # Apply filters
        requested_state = state or status
        if requested_state:
            jobs = [j for j in jobs if j.state == requested_state]
        if username:
            jobs = [j for j in jobs if j.username == username]
        
        # Sort by creation time (newest first)
        jobs.sort(key=lambda j: j.created_timestamp, reverse=True)
        
        total = len(jobs)
        return jobs[offset:offset+limit], total
    
    async def start_execution_loop(self) -> None:
        """Start a worker pool that executes queued jobs concurrently."""
        if self._execution_task is not None and not self._execution_task.done():
            return

        self.running = True
        self._execution_tasks = [
            asyncio.create_task(self._execution_loop())
            for _ in range(self.max_concurrent_jobs)
        ]
        self._execution_task = self._execution_tasks[0]
        logger.info(
            "Job execution loop started with %d workers",
            self.max_concurrent_jobs,
        )
    
    async def stop_execution_loop(self) -> None:
        """Stop all scheduler workers and wait for them to finish."""
        self.running = False
        tasks = self._execution_tasks
        if not tasks and self._execution_task is not None:
            tasks = [self._execution_task]
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._execution_tasks = []
        self._execution_task = None
        logger.info("Job execution loop stopped")
    
    async def _execution_loop(self) -> None:
        """Consume and execute queued jobs until the scheduler is stopped."""
        while self.running:
            try:
                job_id = await self.job_queue.get()
                if not self.running:
                    break
                await self._execute_job(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.exception(f"Error in job execution loop: {e}")
    
    @staticmethod
    def _finish_te(job: JobInfo) -> None:
        """Record when the TE ended and its total execution duration."""
        if job.started_at is None or job.stopped_at is not None:
            return
        job.stopped_at = time.time()
        job.run_duration = job.stopped_at - job.started_at

    def _te_command(self, job: JobInfo) -> List[str]:
        """Build the command used to execute the generated TE artifact."""
        if not job.te_file:
            raise ValueError(f"Job '{job.job_id}' has no TE file")
        command = [sys.executable, job.te_file]
        input_file = os.path.join(
            os.path.dirname(os.path.abspath(job.te_file)), 'input.session'
        )
        output_file = os.path.join(
            os.path.dirname(os.path.abspath(job.te_file)), 'output.session'
        )
        with open(input_file, 'wb') as stream:
            pickle.dump(job.parameters, stream)
        if not job.log_filename:
            job.log_filename = execution_log_path(
                job.job_directory or os.path.dirname(os.path.abspath(job.te_file))
            )
        if job.te_log_url:
            command.extend([
                '--server-controlled',
                '--job-id', job.job_id,
                '--te-log-url', job.te_log_url,
            ])
        command.extend([
            '--input-session-filename', input_file,
            '--output-session-filename', output_file,
        ])
        if job.groups:
            command.extend(['--groups', ','.join(job.groups)])
        job.te_command_line = shlex.join(command)
        return command

    async def _execute_job(self, job_id: str) -> None:
        """Run one TE process and derive the job state from its retcode."""
        job = self._get_job(job_id)
        if not job:
            logger.warning(f"Job '{job_id}' not found")
            return
        try:
            if job.scheduled_timestamp:
                delay = job.scheduled_timestamp - datetime.now().timestamp()
                if delay > 0:
                    await asyncio.sleep(delay)
            if not self.running or job.state == JobStatus.STOPPED:
                return

            job.state = JobStatus.RUNNING
            job.started_at = None
            job.stopped_at = None
            job.run_duration = None
            self._persist_job(job)
            await publish_job_event(
                EventType.JOB_RUNNING,
                job_id=job_id,
                data={"job_id": job_id, "username": job.username},
            )
            logger.info(f"Job '{job_id}' execution started")

            command = self._te_command(job)
            self._persist_job(job)
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._processes[job_id] = process
            job.started_at = time.time()
            self._persist_job(job)
            stdout, stderr = await process.communicate()
            job.retcode = process.returncode
            if stdout:
                logger.info("Job '%s' TE output:\n%s", job_id, stdout.decode(errors='replace'))
            if stderr:
                logger.error("Job '%s' TE errors:\n%s", job_id, stderr.decode(errors='replace'))

            if job.state == JobStatus.STOPPED:
                self._finish_te(job)
                self._persist_job(job)
                return
            if job.retcode in (TE_RETURN_CODE_OK, TE_RETURN_CODE_OK_WITH_FAILED_TC):
                job.state = JobStatus.COMPLETED
                event_type = EventType.JOB_COMPLETED
            elif job.retcode == TE_RETURN_CODE_CANCELLED:
                job.state = JobStatus.STOPPED
                event_type = EventType.JOB_STOPPED
            else:
                job.state = JobStatus.FAILED
                job.error_message = f"TE exited with retcode {job.retcode}"
                event_type = EventType.JOB_FAILED
            self._finish_te(job)
            self._persist_job(job)
            await publish_job_event(
                event_type,
                job_id=job_id,
                data={
                    "job_id": job_id,
                    "username": job.username,
                    "retcode": job.retcode,
                    "error_message": job.error_message,
                },
            )
            logger.info(
                "Job '%s' execution finished with retcode %s",
                job_id, job.retcode,
            )
        except asyncio.CancelledError:
            process = self._processes.get(job_id)
            if process is not None and process.returncode is None:
                process.terminate()
                await process.wait()
            job.retcode = process.returncode if process is not None else job.retcode
            job.state = JobStatus.STOPPED
            self._finish_te(job)
            self._persist_job(job)
            raise
        except Exception as e:
            logger.exception(f"Error executing job '{job_id}': {e}")
            job.state = JobStatus.FAILED
            job.error_message = str(e)
            self._finish_te(job)
            self._persist_job(job)
            await publish_job_event(
                EventType.JOB_FAILED,
                job_id=job_id,
                data={
                    "job_id": job_id,
                    "username": job.username,
                    "error_message": job.error_message,
                },
            )
        finally:
            self._processes.pop(job_id, None)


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
