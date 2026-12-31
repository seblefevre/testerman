# -*- coding: utf-8 -*-
"""TE-LOG WebSocket ingestion for Test Executable log events."""

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from services.testerman_events import Event, EventManager, EventType
from services.job_logs import EXECUTION_LOG_FILENAME


logger = logging.getLogger(__name__)
_log_write_lock = threading.Lock()
router = APIRouter()


def _job_log_path(manager: Any, job_id: str) -> Optional[Path]:
    """Return the server-assigned log path for a registered job."""
    if not job_id or Path(job_id).name != job_id or job_id in (".", ".."):
        return None
    jobs = getattr(manager, "jobs", None)
    if not isinstance(jobs, dict):
        return None
    record = jobs.get(job_id)
    if not isinstance(record, dict):
        return None

    directory = record.get("directory")
    if not directory:
        document_root = getattr(manager, "document_root", None)
        if document_root:
            directory = os.path.join(document_root, job_id)
    if not directory:
        return None

    job_directory = Path(directory).resolve()
    configured_path = record.get("log_filename")
    if configured_path:
        log_path = Path(configured_path)
        if not log_path.is_absolute():
            log_path = job_directory / log_path
    else:
        log_path = job_directory / EXECUTION_LOG_FILENAME
    log_path = log_path.resolve()

    # The server owns this filename. Do not allow persisted metadata to redirect
    # ingestion outside the job's data directory.
    if log_path.parent != job_directory or log_path.name != EXECUTION_LOG_FILENAME:
        return None
    return log_path


def _decode_event(message: str) -> tuple[Dict[str, Any], str]:
    """Decode one JSON object without accepting non-standard NaN values."""
    def reject_constant(value: str) -> None:
        raise ValueError(f"Invalid JSON constant: {value}")

    try:
        event = json.loads(message, parse_constant=reject_constant)
        if not isinstance(event, dict):
            raise ValueError("TE-LOG messages must be JSON objects")
        encoded = json.dumps(
            event, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        encoded.encode("utf-8")
    except (json.JSONDecodeError, TypeError, ValueError, UnicodeError) as error:
        raise ValueError(f"Invalid TE-LOG event: {error}") from error
    return event, encoded


def _append_event(log_path: Path, encoded: str) -> None:
    """Append one event to the job JSONL log before publishing it."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with _log_write_lock:
        with log_path.open("a", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
            stream.flush()


@router.websocket("/te/log/v1")
async def te_log_endpoint(
    websocket: WebSocket,
    job_id: str = Query(..., description="Registered Testerman job ID"),
) -> None:
    """Receive TE events, persist them, then forward them to subscribers."""
    manager = getattr(websocket.app.state, "job_manager", None)
    log_path = _job_log_path(manager, job_id) if manager is not None else None
    if log_path is None:
        await websocket.close(code=1008, reason="Unknown job or invalid log path")
        return
    await websocket.accept()

    try:
        while True:
            message = await websocket.receive_text()
            try:
                event, encoded = _decode_event(message)
            except ValueError as error:
                await websocket.send_json({"type": "error", "error": str(error)})
                continue

            try:
                _append_event(log_path, encoded)
            except (OSError, UnicodeError):
                logger.exception("Unable to persist TE-LOG event for job '%s'", job_id)
                await websocket.close(code=1011, reason="Unable to persist log event")
                return

            # Persistence is deliberately completed before client forwarding.
            try:
                await EventManager.instance().publish_event(
                    Event(
                        type=EventType.LOG_MESSAGE,
                        timestamp=time.time(),
                        job_id=job_id,
                        data=event,
                    )
                )
            except Exception:
                logger.exception("Unable to forward TE-LOG event for job '%s'", job_id)
    except WebSocketDisconnect:
        return
