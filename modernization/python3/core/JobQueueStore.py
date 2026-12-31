# -*- coding: utf-8 -*-
"""SQLite persistence for the submitted Testerman job queue."""

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.JobMetadata import normalize_job_record


class JobQueueStore:
    """Persist job records in a SQLite database.

    Each job is stored as JSON so the existing job metadata remains intact.
    A connection is opened per operation, which keeps the store safe to use
    from the server's worker threads.
    """

    def __init__(self, database_path: str):
        self.database_path = str(Path(database_path))
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._lock, self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_timestamp REAL NOT NULL,
                    updated_timestamp REAL NOT NULL,
                    metadata TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_created_timestamp "
                "ON jobs(created_timestamp)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    @contextmanager
    def _connection(self):
        """Commit successful transactions and always close the connection."""
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _decode(row: sqlite3.Row) -> Dict[str, Any]:
        metadata = json.loads(row["metadata"])
        metadata["job_id"] = row["job_id"]
        metadata["state"] = row["status"]
        metadata["created_timestamp"] = row["created_timestamp"]
        metadata["updated_timestamp"] = row["updated_timestamp"]
        return normalize_job_record(metadata)

    def load_all(self) -> Dict[str, Dict[str, Any]]:
        """Return all persisted jobs keyed by job ID."""
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs ORDER BY created_timestamp, job_id"
            ).fetchall()
        return {row["job_id"]: self._decode(row) for row in rows}

    def save(self, job_id: str, metadata: Dict[str, Any], now: Optional[float] = None) -> None:
        """Insert or replace a job record."""
        now = time.time() if now is None else now
        record = normalize_job_record(metadata)
        record.pop("job_id", None)
        state = record.get("state") or "queued"
        record["state"] = str(getattr(state, "value", state))
        record["created_timestamp"] = float(record.get("created_timestamp", now))
        record["updated_timestamp"] = float(now)
        encoded = json.dumps(record, ensure_ascii=False, sort_keys=True)
        with self._lock, self._connection() as connection:
            connection.execute(
                """
                INSERT INTO jobs (
                    job_id, status, created_timestamp, updated_timestamp, metadata
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    status = excluded.status,
                    created_timestamp = excluded.created_timestamp,
                    updated_timestamp = excluded.updated_timestamp,
                    metadata = excluded.metadata
                """,
                (
                    job_id, record["state"], record["created_timestamp"],
                    now, encoded,
                ),
            )

    def delete(self, job_id: str) -> bool:
        """Delete a job record and return whether it existed."""
        with self._lock, self._connection() as connection:
            cursor = connection.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))
            return cursor.rowcount > 0

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Return one persisted job, if present."""
        with self._lock, self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
        return self._decode(row) if row is not None else None

    def list(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        state: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """List persisted jobs, optionally filtered by state.

        ``status`` remains accepted as a compatibility alias for older callers.
        """
        query = "SELECT * FROM jobs"
        parameters: List[Any] = []
        requested_state = state or status
        if requested_state is not None:
            query += " WHERE status = ?"
            parameters.append(requested_state)
        query += " ORDER BY created_timestamp DESC, job_id DESC LIMIT ?"
        parameters.append(limit)
        with self._lock, self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._decode(row) for row in rows]
