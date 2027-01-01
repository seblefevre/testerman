# -*- coding: utf-8 -*-
"""TESTERMAN-RUN management REST API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Query, File, UploadFile, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.openapi.utils import get_openapi
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.utils import is_body_allowed_for_status_code
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any, Tuple
import json
import base64
import zlib
import logging
import os
from datetime import datetime, timezone
from enum import Enum

from core import Versions, Tools, ConfigManager, CounterManager
from te_profiles.errors import ProfileNotImplementedError
from services.testerman_events import (
    EventManager,
    EventType,
    router as testerman_events_router,
)
from services.te_log_api import router as te_log_router
from services.job_logs import execution_log_path
from services.middleware import RateLimitMiddleware
from services.ats_converter import AtsConversionError, AtsConverter
from core.JobMetadata import normalize_job_record


# ============================================================================
# Configuration & Setup
# ============================================================================

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the job scheduler with the server and stop it on shutdown."""
    job_manager = getattr(app.state, "job_manager", None)
    scheduler = getattr(job_manager, "scheduler", None)
    if scheduler is not None:
        await scheduler.start_execution_loop()
    try:
        yield
    finally:
        if scheduler is not None:
            await scheduler.stop_execution_loop()


def _omit_none(value: Any) -> Any:
    """Recursively remove null values without dropping valid falsy values."""
    if isinstance(value, dict):
        return {
            key: _omit_none(item)
            for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [_omit_none(item) for item in value if item is not None]
    return value


class ApiJSONResponse(JSONResponse):
    """JSON response that omits null values from the complete payload."""

    def render(self, content: Any) -> bytes:
        return super().render(_omit_none(content))


async def _http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> Response:
    """Serialize HTTP errors without null values."""
    headers = getattr(exc, "headers", None)
    if not is_body_allowed_for_status_code(exc.status_code):
        return Response(status_code=exc.status_code, headers=headers)
    return ApiJSONResponse(
        {"detail": exc.detail},
        status_code=exc.status_code,
        headers=headers,
    )


async def _request_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> ApiJSONResponse:
    """Serialize validation errors without null values."""
    return ApiJSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(exc.errors())},
    )


app = FastAPI(
    title="TESTERMAN-RUN",
    version=Versions.getServerVersion(),
    description="Testerman Management API (REST/JSON)",
    docs_url="/testerman/run/v1/docs",
    openapi_url="/testerman/run/v1/openapi.json",
    lifespan=lifespan,
    default_response_class=ApiJSONResponse,
)
app.include_router(testerman_events_router)
app.include_router(te_log_router)
app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
app.add_exception_handler(RequestValidationError, _request_validation_exception_handler)

# Enable CORS for browser-based clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware (Phase 3b)
app.add_middleware(
    RateLimitMiddleware,
    requests_per_second=100,
    burst_capacity=200,
)


# ============================================================================
# Data Models (Pydantic)
# ============================================================================

class ApiResponse(BaseModel):
    """Standard API response wrapper"""
    status: int = Field(..., description="HTTP status code")
    data: Optional[Any] = Field(None, description="Response data")
    message: Optional[str] = Field(None, description="Status message")
    error: Optional[str] = Field(None, description="Error message if present")

    class Config:
        json_schema_extra = {
            "example": {
                "status": 200,
                "data": {"version": "3.0.0"},
                "message": "Success"
            }
        }


class VersionInfo(BaseModel):
    """Server and logical interface versions."""
    server_version: str = Field(..., description="Server implementation version (A.B.C)")
    testerman_run_api_version: str = Field(..., description="TESTERMAN-RUN API version (A.B)")
    testerman_events_api_version: str = Field(..., description="TESTERMAN-EVENTS API version (A.B)")
    te_log_api_version: str = Field(..., description="TE-LOG API version (A.B)")


class SessionVariable(BaseModel):
    """Session variable for test execution"""
    key: str
    value: Any


class JobRequest(BaseModel):
    """Request to schedule an ATS/campaign or build a TE"""
    source: str = Field(..., description="ATS or campaign source code (UTF-8)")
    job_id: str = Field(..., description="Friendly identifier/job label")
    username: str = Field(default="api", description="Username initiating the job")
    start_at: Optional[str] = Field(
        None, description="ISO datetime for start time (None = immediate)"
    )
    session: Optional[List[SessionVariable]] = Field(None, description="Initial session variables")
    groups: Optional[List[str]] = Field(None, description="Test groups to execute")
    ats_profile: Optional[str] = Field(None, description="ATS source profile override")


class AtsInfoRequest(BaseModel):
    """Request to get info about an ATS source"""
    source: str = Field(..., description="ATS source code (UTF-8)")


class AtsConvertRequest(BaseModel):
    """Request to convert a legacy ATS source to the Python 3 profile."""
    source: str = Field(..., description="Legacy ATS source code (UTF-8)")


class JobInfo(BaseModel):
    """Information about a scheduled/running job"""
    job_id: str
    state: str  # "queued", "running", "completed", "failed"
    start_at: Optional[str] = None
    end_at: Optional[str] = None
    started_at: Optional[str] = None
    stopped_at: Optional[str] = None
    run_duration: Optional[float] = None
    retcode: Optional[int] = None
    error_message: Optional[str] = None


class FileUploadResponse(BaseModel):
    """Response for file operations"""
    path: str
    size: int
    created: bool


class CounterValue(BaseModel):
    """Counter value"""
    name: str
    value: int


# ============================================================================
# Helper Functions
# ============================================================================

def get_version_info() -> VersionInfo:
    """Get server and logical interface version information."""
    return VersionInfo(
        server_version=Versions.getServerVersion(),
        testerman_run_api_version=Versions.getTestermanRunApiVersion(),
        testerman_events_api_version=Versions.getTestermanEventsApiVersion(),
        te_log_api_version=Versions.getTeLogApiVersion(),
    )


def _serialize_datetimes(value: Any, field_name: str = None) -> Any:
    """Convert API ``*_at`` fields to UTC ISO strings and omit nulls.

    Fields named ``timestamp`` or ending in ``_timestamp`` are numeric Unix
    timestamps and are deliberately left unchanged. Null dictionary values
    and list items are omitted from REST responses.
    """
    if isinstance(value, dict):
        return {
            key: _serialize_datetimes(item, key)
            for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [
            _serialize_datetimes(item, field_name)
            for item in value
            if item is not None
        ]
    if field_name and field_name.endswith("_at") and value is not None:
        return Tools.formatIsoDatetime(value)
    return value


def create_response(
    status: int,
    data: Any = None,
    message: str = None,
    error: str = None
) -> ApiResponse:
    """Create standard API response"""
    return ApiResponse(
        status=status,
        data=_serialize_datetimes(data),
        message=message or ("Success" if status < 400 else "Error"),
        error=error
    )


def _sort_keys(value: Any) -> Any:
    """Return dictionaries with their keys sorted recursively."""
    if isinstance(value, dict):
        return {key: _sort_keys(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_sort_keys(item) for item in value]
    return value


def decompress_if_needed(content: bytes) -> str:
    """Decompress gzip content if needed"""
    try:
        # Try to decompress as gzip
        return zlib.decompress(content).decode('utf-8')
    except Exception:
        # Not gzip, assume plain
        if isinstance(content, bytes):
            return content.decode('utf-8')
        return content


def compress_content(content: str) -> bytes:
    """Compress content with gzip"""
    return zlib.compress(content.encode('utf-8'))


# ============================================================================
# Health & Status Endpoints
# ============================================================================

@app.get("/testerman/run/v1/health", tags=["Status"], response_model=ApiResponse)
async def health_check() -> ApiResponse:
    """
    Check server health and readiness.
    
    Returns basic server status and version information.
    """
    return create_response(
        status=200,
        data=get_version_info().dict(),
        message="Server is healthy"
    )


@app.get("/testerman/run/v1/version", tags=["Status"], response_model=VersionInfo)
async def get_version() -> VersionInfo:
    """
    Get comprehensive version information.
    
    Returns versions for:
    - Server implementation
    - TESTERMAN-RUN management API
    - TESTERMAN-EVENTS client event API
    - TE-LOG ingestion API
    """
    return get_version_info()


@app.get("/testerman/run/v1/status", tags=["Status"], response_model=ApiResponse)
async def get_status() -> ApiResponse:
    """
    Get server status and statistics.
    
    Returns:
    - Server version
    - Uptime
    - Active jobs
    - System information
    """
    cm = ConfigManager.instance()
    return create_response(
        status=200,
        data={
            "version": Versions.getServerVersion(),
            "testerman_run_api_version": Versions.getTestermanRunApiVersion(),
            "timestamp": datetime.now().timestamp(),
            "uptime_seconds": Tools.formatTimestamp(datetime.now().timestamp()),
            "configuration": {
                "max_jobs": cm.get("server.max_jobs", 100),
            }
        },
        message="Server status"
    )


# ============================================================================
# Configuration Endpoints
# ============================================================================

@app.get("/testerman/run/v1/config", tags=["Configuration"], response_model=ApiResponse)
async def get_all_config() -> ApiResponse:
    """
    Get all server configuration.
    
    Returns all current configuration settings.
    """
    try:
        cm = ConfigManager.instance()
        # Get all registered configuration keys and values
        config_data = {}
        for key in cm._config.keys():
            config_data[key] = cm.get(key)
        
        return create_response(
            status=200,
            data=config_data,
            message="Configuration retrieved"
        )
    except Exception as e:
        logger.error(f"Error retrieving configuration: {e}")
        return create_response(
            status=500,
            error=str(e),
            message="Failed to retrieve configuration"
        )


@app.get("/testerman/run/v1/config/{key}", tags=["Configuration"], response_model=ApiResponse)
async def get_config_key(key: str) -> ApiResponse:
    """
    Get a specific configuration value.
    
    Args:
        key: Configuration key (e.g., 'testerman.server.port')
    
    Returns:
        The configuration value
    """
    try:
        cm = ConfigManager.instance()
        
        # Check if key exists first
        if not cm.exists(key):
            raise HTTPException(
                status_code=404,
                detail=f"Configuration key '{key}' not found"
            )
        
        value = cm.get(key)
        return create_response(
            status=200,
            data=value,
            message=f"Configuration value for '{key}'"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving configuration key '{key}': {e}")
        raise HTTPException(status_code=500, detail=str(e))
        return create_response(
            status=500,
            error=str(e),
            message="Failed to retrieve configuration"
        )


class ConfigSetRequest(BaseModel):
    """Request body for setting configuration"""
    value: Any = Field(..., description="The configuration value to set")


@app.put("/testerman/run/v1/config/{key}", tags=["Configuration"], response_model=ApiResponse)
async def set_config_key(key: str, request: ConfigSetRequest) -> ApiResponse:
    """
    Set a configuration value.
    
    Args:
        key: Configuration key (e.g., 'testerman.server.port')
        request: Request body containing the value to set
    
    Returns:
        Updated configuration value
    """
    try:
        cm = ConfigManager.instance()
        
        # Check if key exists
        if not cm.exists(key):
            raise HTTPException(
                status_code=404,
                detail=f"Configuration key '{key}' does not exist"
            )
        
        # Set the value
        cm.set(key, request.value)
        
        return create_response(
            status=200,
            data=request.value,
            message=f"Configuration '{key}' updated successfully"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting configuration key '{key}': {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/testerman/run/v1/backend-info", tags=["Configuration"], response_model=ApiResponse)
async def get_backend_info() -> ApiResponse:
    """
    Get backend storage information.
    
    Returns details about the configured backend (filesystem, database, etc.)
    """
    return create_response(
        status=200,
        data={
            "type": "filesystem",
            "version": "1.0",
            "description": "Filesystem-based storage backend"
        },
        message="Backend information retrieved"
    )


@app.get("/testerman/run/v1/system-info", tags=["Configuration"], response_model=ApiResponse)
async def get_system_info() -> ApiResponse:
    """
    Get system information.
    
    Returns:
    - OS and platform info
    - Resource limits
    - Python version
    - Installed dependencies
    """
    return create_response(
        status=200,
        data={
            "platform": "linux",
            "python_version": "3.10+",
            "resource_limits": {
                "max_open_files": Tools.getProcLimitNoFile(),
                "max_jobs": 1000,
            }
        },
        message="System information retrieved"
    )


# ============================================================================
# Job Management Endpoints
# ============================================================================

@app.post("/testerman/run/v1/jobs/schedule-ats", tags=["Jobs"], response_model=ApiResponse)
async def schedule_ats(request: JobRequest) -> ApiResponse:
    """
    Schedule an ATS (Automated Test Script) for execution.
    
    Takes ATS source code and schedules it to run immediately or at a specific time.
    
    Args:
        request: Job scheduling request with ATS source, job ID, username, etc.
    
    Returns:
        Job URI, job ID, and execution status
    
    Raises:
        HTTPException: If ATS is invalid or scheduling fails
    """
    try:
        # Validate input
        if not request.source:
            raise ValueError("ATS source cannot be empty")
        if not request.job_id:
            raise ValueError("Job ID is required")
        
        # Get job manager from app state
        if not hasattr(app.state, 'job_manager'):
            raise ValueError("Job manager not initialized")
        
        job_manager = app.state.job_manager
        
        # Submit the job
        start_timestamp = (
            Tools.parseIsoDatetime(request.start_at)
            if request.start_at is not None else None
        )
        parameters = {
            item.key: item.value for item in (request.session or [])
        }
        job_id = job_manager.submit_job(
            name=request.job_id,
            ats_source=request.source,
            parameters=parameters,
            username=request.username,
            ats_profile=request.ats_profile,
            start_at=start_timestamp,
            groups=request.groups or [],
        )
        
        job_uri = f"ats:/{job_id}"
        
        return create_response(
            status=201,
            data={
                "job_uri": job_uri,
                "job_id": job_id,
                "state": "queued",
                "message": "ATS scheduled for execution"
            },
            message="Job scheduled successfully"
        )
    except ProfileNotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error scheduling ATS: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/testerman/run/v1/jobs/schedule-campaign", tags=["Jobs"], response_model=ApiResponse)
async def schedule_campaign(request: JobRequest) -> ApiResponse:
    """
    Schedule a campaign for execution.
    
    Similar to schedule_ats but for campaign scripts.
    """
    try:
        if not request.source:
            raise ValueError("Campaign source cannot be empty")
        if not request.job_id:
            raise ValueError("Job ID is required")
        
        job_uri = f"campaign:/{request.job_id}"
        mock_job_id = 12346
        
        return create_response(
            status=201,
            data={
                "job_uri": job_uri,
                "job_id": mock_job_id,
                "state": "queued",
                "message": "Campaign scheduled for execution"
            },
            message="Campaign scheduled successfully"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error scheduling campaign: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")



@app.post("/testerman/run/v1/ats/convert", tags=["ATS"], response_model=ApiResponse)
async def convert_ats(request: AtsConvertRequest) -> ApiResponse:
    """Convert one legacy ATS source to a Python 3 profile ATS."""
    try:
        converted = AtsConverter().convert(request.source)
        return create_response(
            status=200,
            data={"source": converted, "ats_profile": "python3"},
            message="ATS converted successfully",
        )
    except AtsConversionError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception as error:
        logger.exception(f"Error converting ATS: {error}")
        raise HTTPException(status_code=500, detail="Failed to convert ATS")


@app.post("/testerman/run/v1/jobs/info", tags=["Jobs"], response_model=ApiResponse)
async def ats_info(request: AtsInfoRequest) -> ApiResponse:
    """
    Get information about an ATS file (profile, metadata).
    
    Analyzes the ATS source to extract metadata and determine its ATS profile.
    
    Args:
        request: Job request with ATS source
    
    Returns:
        ATS profile and metadata
    
    Raises:
        HTTPException: If ATS is invalid or its profile cannot be determined
    """
    try:
        logger.info("ATS info request received")
        logger.debug(f"Source size: {len(request.source)} bytes")
        
        # Validate input
        if not request.source:
            raise ValueError("ATS source cannot be empty")
        
        # Get job manager from app state
        if not hasattr(app.state, 'job_manager'):
            raise ValueError("Job manager not initialized")
        
        job_manager = app.state.job_manager
        
        # Validate and extract metadata
        validation = job_manager._validate_ats(request.source)
        
        if not validation['valid']:
            errors = validation.get('errors', ['Unknown error'])
            logger.warning(f"ATS validation failed: {errors}")
            raise ValueError(f"Unsupported ATS file: {', '.join(errors)}")
        
        return create_response(
            status=200,
            data={
                "ats_profile": validation.get('ats_profile'),
                "metadata": _sort_keys(validation.get('metadata', {})),
            },
            message="ATS info retrieved"
        )
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error getting ATS info: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get ATS info: {str(e)}")


@app.post("/testerman/run/v1/jobs/build-te", tags=["Jobs"], response_model=ApiResponse)
async def build_te(request: JobRequest) -> ApiResponse:
    """
    Build a Test Executable (TE) from an ATS source.
    
    Takes ATS source code and builds it into an egg file using the generator
    for the selected ATS source profile. Returns the egg file as binary data.
    
    Args:
        request: Job request with ATS source, name, and optional profile override
    
    Returns:
        Egg file content (base64 encoded) and metadata
    
    Raises:
        HTTPException: If ATS is invalid or building fails
    """
    try:
        logger.info(f"Build-TE request received: job_id={request.job_id}")
        logger.debug(f"Build-TE source size: {len(request.source)} bytes")
        
        # Validate input
        if not request.source:
            raise ValueError("ATS source cannot be empty")
        if not request.job_id:
            raise ValueError("Job name/ID is required")
        
        # Get job manager from app state
        if not hasattr(app.state, 'job_manager'):
            raise ValueError("Job manager not initialized")
        
        job_manager = app.state.job_manager
        logger.debug(f"Job manager initialized: {type(job_manager).__name__}")
        
        # Build the TE using the generator for the selected ATS profile
        try:
            logger.info(f"Starting TE build for: {request.job_id}")
            egg_path = job_manager.build_te(
                ats_source=request.source,
                ats_name=request.job_id,
                job_id=request.job_id,
                ats_profile=request.ats_profile
            )
            
            logger.info(f"TE built successfully: {egg_path}")
            
            # Read the egg file
            with open(egg_path, 'rb') as f:
                egg_data = f.read()
            
            logger.info(f"Egg file size: {len(egg_data)} bytes")
            
            # Base64 encode for JSON transport
            egg_b64 = base64.b64encode(egg_data).decode('utf-8')
            logger.debug(f"Base64 encoded egg size: {len(egg_b64)} bytes")
            
            return create_response(
                status=200,
                data={
                    "egg_file": egg_b64,
                    "egg_size": len(egg_data),
                    "name": request.job_id,
                    "message": "TE built successfully"
                },
                message="Test Executable built successfully"
            )
        
        except ProfileNotImplementedError:
            raise
        except Exception as e:
            logger.exception(f"Error building TE: {e}")
            raise
    
    except ProfileNotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error building TE: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to build TE: {str(e)}")


@app.get("/testerman/run/v1/jobs", tags=["Jobs"], response_model=ApiResponse)
async def list_jobs(
    status: Optional[str] = Query(
        None, description="Deprecated alias for state", include_in_schema=False
    ),
    limit: int = Query(20, description="Maximum number of jobs"),
    state: Optional[str] = Query(None, description="Filter by job state")
) -> ApiResponse:
    """
    List all jobs with optional filtering.
    
    Args:
        state: Filter by state (queued, running, completed, failed)
        status: Deprecated alias for state
        limit: Maximum number of jobs to return
    
    Returns:
        List of job summaries
    """
    try:
        if not hasattr(app.state, 'job_manager'):
            return create_response(
                status=200,
                data={"jobs": []},
                message="No jobs"
            )
        
        job_manager = app.state.job_manager
        jobs = []
        requested_state = state or status
        
        # Get all jobs from job_manager.jobs
        for job_id, job_info in list(job_manager.jobs.items())[:limit]:
            job_info = normalize_job_record(job_info)
            job_state = job_info.get('state', 'unknown')
            
            # Filter by state if requested
            if requested_state and job_state != requested_state:
                continue
            
            jobs.append({
                'job_id': job_id,
                'name': job_info.get('name', job_id),
                'state': job_state,
                'created_at': job_info.get('created_timestamp'),
                'started_at': job_info.get('started_at'),
                'stopped_at': job_info.get('stopped_at'),
                'run_duration': job_info.get('run_duration'),
                'username': job_info.get('username', 'unknown'),
                'te_file': job_info.get('te_file'),
                'te_profile': job_info.get('te_profile'),
                'ats_profile': job_info.get('ats_profile'),
                'te_command_line': job_info.get('te_command_line'),
            })
        
        return create_response(
            status=200,
            data={"jobs": jobs},
            message=f"Retrieved {len(jobs)} jobs"
        )
    except Exception as e:
        logger.exception(f"Error listing jobs: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/testerman/run/v1/jobs/{job_id}", tags=["Jobs"], response_model=ApiResponse)
async def get_job_info(job_id: str) -> ApiResponse:
    """
    Get information about a scheduled/running job.
    
    Args:
        job_id: The job ID
    
    Returns:
        Job status, timing, and other metadata
    """
    try:
        if not hasattr(app.state, 'job_manager'):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        job_manager = app.state.job_manager
        job_id = job_manager.resolve_job_id(job_id)
        if job_id is None or job_id not in job_manager.jobs:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        job_info = normalize_job_record(job_manager.jobs[job_id])
        
        return create_response(
            status=200,
            data={
                "job_id": job_id,
                "name": job_info.get('name', job_id),
                "state": job_info.get('state', 'unknown'),
                "created_at": job_info.get('created_timestamp'),
                "started_at": job_info.get('started_at'),
                "stopped_at": job_info.get('stopped_at'),
                "run_duration": job_info.get('run_duration'),
                "directory": job_info.get('directory'),
                "te_file": job_info.get('te_file'),
                "te_profile": job_info.get('te_profile'),
                "username": job_info.get('username'),
                "ats_profile": job_info.get('ats_profile'),
                "retcode": job_info.get('retcode'),
                "error_message": job_info.get('error_message'),
                "te_command_line": job_info.get('te_command_line'),
            },
            message="Job information retrieved"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error getting job info: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/testerman/run/v1/jobs/{job_id}/cancel", tags=["Jobs"], response_model=ApiResponse)
async def cancel_job(job_id: str) -> ApiResponse:
    """Cancel a queued or running job."""
    try:
        if not hasattr(app.state, 'job_manager'):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        job_manager = app.state.job_manager
        job_id = job_manager.resolve_job_id(job_id)
        if job_id is None or job_id not in job_manager.jobs:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        if not job_manager.cancel_job(job_id):
            raise HTTPException(
                status_code=409,
                detail=f"Job {job_id} cannot be cancelled in its current state",
            )

        return create_response(
            status=200,
            data={
                "job_id": job_id,
                "state": normalize_job_record(
                    job_manager.jobs[job_id]
                ).get('state'),
            },
            message="Job cancelled"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error cancelling job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.delete("/testerman/run/v1/jobs/{job_id}", tags=["Jobs"], response_model=ApiResponse)
async def delete_job(job_id: str) -> ApiResponse:
    """Delete a job and its persistent queue record."""
    try:
        if not hasattr(app.state, 'job_manager'):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        job_manager = app.state.job_manager
        job_id = job_manager.resolve_job_id(job_id)
        if job_id is None or not job_manager.delete_job(job_id):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

        return create_response(
            status=200,
            data={"job_id": job_id, "deleted": True},
            message="Job deleted"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error deleting job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.get("/testerman/run/v1/jobs/{job_id}/log", tags=["Jobs"], response_model=ApiResponse)
async def get_job_log(
    job_id: str,
    compress: bool = Query(False, description="Compress response with gzip")
) -> ApiResponse:
    """
    Get the execution log for a job.
    
    Args:
        job_id: The job ID
        compress: Whether to gzip-compress the log
    
    Returns:
        Job execution log (may be compressed)
    """
    try:
        if not hasattr(app.state, 'job_manager'):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        job_manager = app.state.job_manager
        job_id = job_manager.resolve_job_id(job_id)
        if job_id is None or job_id not in job_manager.jobs:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        job_info = job_manager.jobs[job_id]
        job_dir = job_info.get('directory')
        
        # Try to read log file if it exists
        log_file = job_info.get('log_filename') or (
            execution_log_path(job_dir) if job_dir else None
        )
        if log_file and not os.path.isabs(log_file) and job_dir:
            log_file = os.path.join(job_dir, log_file)
        if log_file and os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                log_content = f.read()
        else:
            # Return ATS source as placeholder log
            log_content = f"Job {job_id} ({job_info.get('name')})\nStatus: {normalize_job_record(job_info).get('state')}\nNo logs yet.\n"
        
        if compress:
            log_data = log_content.encode('utf-8')
            log_data = zlib.compress(log_data)
            log_content = base64.b64encode(log_data).decode('ascii')
        
        return create_response(
            status=200,
            data={
                "job_id": job_id,
                "log": log_content,
                "compressed": compress,
            },
            message="Job log retrieved"
        )
    except Exception as e:
        logger.exception(f"Error retrieving job log: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/testerman/run/v1/jobs/{job_id}/signal", tags=["Jobs"], response_model=ApiResponse)
async def send_job_signal(
    job_id: int,
    signal: str = Query(..., description="Signal to send (pause, resume, stop, kill)")
) -> ApiResponse:
    """
    Send a signal to a running job.
    
    Args:
        job_id: The job ID
        signal: Signal type (pause, resume, stop, kill)
    
    Returns:
        Operation status
    """
    try:
        valid_signals = ["pause", "resume", "stop", "kill"]
        if signal not in valid_signals:
            raise ValueError(f"Invalid signal. Must be one of: {', '.join(valid_signals)}")
        
        # TODO: Implement actual signal sending
        return create_response(
            status=200,
            data={
                "job_id": job_id,
                "signal": signal,
                "sent": True,
            },
            message=f"Signal '{signal}' sent to job {job_id}"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error sending job signal: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/testerman/run/v1/jobs/{job_id}/reschedule", tags=["Jobs"], response_model=ApiResponse)
async def reschedule_job(job_id: int, start_at: str = Query(...)) -> ApiResponse:
    """
    Reschedule a job to run at a different time.
    
    Args:
        job_id: The job ID
        start_at: ISO datetime for the new start time
    
    Returns:
        Updated job status
    """
    try:
        # TODO: Implement actual rescheduling
        start_timestamp = Tools.parseIsoDatetime(start_at)
        return create_response(
            status=200,
            data={
                "job_id": job_id,
                "new_start_at": start_timestamp,
                "rescheduled": True,
            },
            message=f"Job {job_id} rescheduled"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error rescheduling job: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# File Management Endpoints
# ============================================================================

@app.get("/testerman/run/v1/files", tags=["Files"], response_model=ApiResponse)
async def get_directory_listing(
    path: str = Query("/", description="Directory path to list")
) -> ApiResponse:
    """
    Get directory listing.
    
    Args:
        path: Directory path to list
    
    Returns:
        List of files and directories
    """
    try:
        # TODO: Implement actual directory listing
        return create_response(
            status=200,
            data={
                "path": path,
                "items": [
                    {"name": "test.ats", "type": "file", "size": 1024},
                    {"name": "campaign.cmp", "type": "file", "size": 2048},
                    {"name": "subdir", "type": "directory"},
                ]
            },
            message="Directory listing retrieved"
        )
    except Exception as e:
        logger.exception(f"Error listing directory: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/testerman/run/v1/files/info", tags=["Files"], response_model=ApiResponse)
async def get_file_info(path: str = Query(..., description="File path")) -> ApiResponse:
    """
    Get information about a file.
    
    Args:
        path: File path
    
    Returns:
        File metadata (size, creation time, modification time)
    """
    try:
        # TODO: Implement actual file info retrieval
        return create_response(
            status=200,
            data={
                "path": path,
                "size": 1024,
                "created_at": datetime.now(timezone.utc),
                "modified_at": datetime.now(timezone.utc),
            },
            message="File information retrieved"
        )
    except Exception as e:
        logger.exception(f"Error getting file info: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/testerman/run/v1/files/content", tags=["Files"], response_model=ApiResponse)
async def get_file(
    path: str = Query(..., description="File path"),
    compress: bool = Query(False, description="Compress with gzip")
) -> ApiResponse:
    """
    Get file content.
    
    Args:
        path: File path
        compress: Whether to gzip-compress the content
    
    Returns:
        File content (possibly compressed and base64-encoded)
    """
    try:
        # TODO: Implement actual file reading
        mock_content = "# Test script\nprint('Hello')\n"
        
        if compress:
            content_data = compress_content(mock_content)
            content = base64.b64encode(content_data).decode('ascii')
        else:
            content = mock_content
        
        return create_response(
            status=200,
            data={
                "path": path,
                "content": content,
                "compressed": compress,
            },
            message="File content retrieved"
        )
    except Exception as e:
        logger.exception(f"Error reading file: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/testerman/run/v1/files/content", tags=["Files"], response_model=ApiResponse)
async def put_file(
    path: str = Query(..., description="File path"),
    content: str = Query(..., description="File content"),
    compress: bool = Query(False, description="Content is gzip-compressed"),
    username: str = Query("api", description="Username")
) -> ApiResponse:
    """
    Create or update a file.
    
    Args:
        path: File path
        content: File content (base64-encoded if compressed)
        compress: Whether content is gzip-compressed
        username: Username of the author
    
    Returns:
        File creation/update status
    """
    try:
        if compress:
            content_bytes = base64.b64decode(content)
            content = zlib.decompress(content_bytes).decode('utf-8')
        
        # TODO: Implement actual file writing
        return create_response(
            status=201,
            data={
                "path": path,
                "size": len(content),
                "created": True,
                "username": username,
            },
            message="File created/updated successfully"
        )
    except Exception as e:
        logger.exception(f"Error writing file: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/testerman/run/v1/files", tags=["Files"], response_model=ApiResponse)
async def delete_file(path: str = Query(..., description="File path")) -> ApiResponse:
    """
    Delete a file or directory.
    
    Args:
        path: File or directory path
    
    Returns:
        Deletion status
    """
    try:
        # TODO: Implement actual file deletion
        return create_response(
            status=200,
            data={"path": path, "deleted": True},
            message="File/directory deleted successfully"
        )
    except Exception as e:
        logger.exception(f"Error deleting file: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# Counter Endpoints
# ============================================================================

@app.get("/testerman/run/v1/counters/{counter_name}", tags=["Counters"], response_model=ApiResponse)
async def get_counter(counter_name: str) -> ApiResponse:
    """
    Get the value of a specific counter.
    
    Args:
        counter_name: Name of the counter
    
    Returns:
        Counter value
    """
    try:
        cm = CounterManager.CounterManager.instance()
        value = cm.get(counter_name)
        
        return create_response(
            status=200,
            data={"name": counter_name, "value": value},
            message="Counter retrieved"
        )
    except Exception as e:
        logger.exception(f"Error getting counter: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/testerman/run/v1/counters", tags=["Counters"], response_model=ApiResponse)
async def get_counters(
    names: Optional[List[str]] = Query(None, description="Counter names to retrieve (all if omitted)")
) -> ApiResponse:
    """
    Get multiple counter values.
    
    Args:
        names: List of counter names (optional, get all if omitted)
    
    Returns:
        Dictionary of counter names and values
    """
    try:
        cm = CounterManager.CounterManager.instance()
        
        if names:
            counters = {name: cm.get(name) for name in names}
        else:
            counters = cm.get_all()
        
        return create_response(
            status=200,
            data={"counters": counters},
            message="Counters retrieved"
        )
    except Exception as e:
        logger.exception(f"Error getting counters: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# Agent Management Endpoints
# ============================================================================

@app.get("/testerman/run/v1/agents", tags=["Agents"], response_model=ApiResponse)
async def get_registered_agents() -> ApiResponse:
    """
    Get list of registered agents.
    
    Returns:
        List of connected agents and their status
    """
    try:
        # TODO: Implement actual agent listing
        return create_response(
            status=200,
            data={
                "agents": [
                    {"name": "agent-1", "status": "online", "version": "1.0"},
                    {"name": "agent-2", "status": "online", "version": "1.0"},
                ]
            },
            message="Agents retrieved"
        )
    except Exception as e:
        logger.exception(f"Error getting agents: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/testerman/run/v1/probes", tags=["Agents"], response_model=ApiResponse)
async def get_registered_probes() -> ApiResponse:
    """
    Get list of registered probes across all agents.
    
    Returns:
        List of available probes and their types
    """
    try:
        # TODO: Implement actual probe listing
        return create_response(
            status=200,
            data={
                "probes": [
                    {"name": "TcpProbe", "type": "tcp", "version": "1.0"},
                    {"name": "HttpClientProbe", "type": "http", "version": "1.0"},
                ]
            },
            message="Probes retrieved"
        )
    except Exception as e:
        logger.exception(f"Error getting probes: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/testerman/run/v1/agents/{agent_name}/restart", tags=["Agents"], response_model=ApiResponse)
async def restart_agent(agent_name: str) -> ApiResponse:
    """
    Restart a specific agent.
    
    Args:
        agent_name: Name of the agent to restart
    
    Returns:
        Restart operation status
    """
    try:
        # TODO: Implement actual agent restart
        return create_response(
            status=200,
            data={"agent": agent_name, "restarted": True},
            message=f"Agent '{agent_name}' restart initiated"
        )
    except Exception as e:
        logger.exception(f"Error restarting agent: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# Event History
# ============================================================================

@app.get("/testerman/run/v1/events", response_model=ApiResponse)
async def get_events(
    offset: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum events to return"),
    job_id: Optional[str] = Query(None, description="Filter by job ID"),
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    agent_name: Optional[str] = Query(None, description="Filter by agent name"),
):
    """
    Get historical events with pagination and filtering.
    
    Query Parameters:
    - `offset`: Pagination offset (default 0)
    - `limit`: Maximum events to return (1-1000, default 100)
    - `job_id`: Filter by job ID (optional)
    - `event_type`: Filter by event type (optional)
    - `agent_name`: Filter by agent name (optional)
    
    Returns:
    ```json
    {
        "status": 200,
        "data": {
            "events": [...],
            "offset": 0,
            "limit": 100,
            "total": 500,
            "has_more": true
        }
    }
    ```
    """
    try:
        manager = EventManager.instance()
        
        # Convert event_type string to EventType if provided
        event_type_enum = None
        if event_type:
            try:
                event_type_enum = EventType(event_type)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid event type: {event_type}"
                )
        
        # Get events with pagination
        events, total = manager.get_history(
            limit=limit,
            offset=offset,
            event_type=event_type_enum,
            job_id=job_id,
        )
        
        return create_response(
            status=200,
            data={
                "events": [e.to_dict() for e in events],
                "offset": offset,
                "limit": limit,
                "total": total,
                "has_more": offset + limit < total,
            },
            message="Events retrieved successfully"
        )
    
    except Exception as e:
        logger.exception(f"Error retrieving events: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# OpenAPI Customization
# ============================================================================

def custom_openapi():
    """Generate custom OpenAPI schema with better documentation"""
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title="Testerman REST API",
        version=Versions.getServerVersion(),
        description="""
        # Testerman REST API

        Modern replacement for the legacy XML-RPC WebServices interface.

        ## Key Features

        - **REST Endpoints**: Familiar REST patterns for all operations
        - **WebSocket Events**: Real-time event streaming (Phase 3b)
        - **JWT Authentication**: Secure token-based auth (Phase 3)
        - **gRPC Agents**: Modern streaming protocol for agents
        - **Backwards Compatibility**: XML-RPC shim available during migration

        ## API Versioning

        All endpoints use `/testerman/run/v1/` prefix. Breaking changes will increment major version.

        ## Authentication

        Include JWT token in `Authorization: Bearer <token>` header.

        ## Response Format

        All responses use standard wrapper:
        ```json
        {
            "status": 200,
            "data": {...},
            "message": "Success"
        }
        ```

        ## Migration from XML-RPC

        See [Migration Guide](https://testerman.fr/docs/migration/xmlrpc-to-rest) for mapping
        old XML-RPC calls to new REST endpoints.
        """,
        routes=app.routes,
    )

    openapi_schema["info"]["x-logo"] = {
        "url": "https://testerman.fr/logo.png"
    }

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info",
    )
