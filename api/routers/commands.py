from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from pydantic import BaseModel, Field
from surreal_commands import registry

from api.command_service import CommandService

router = APIRouter()

SAFE_ERROR_DETAIL = "The requested operation could not be completed."


class CommandExecutionRequest(BaseModel):
    command: str = Field(
        ..., description="Command function name (e.g., 'process_source')"
    )
    app: str = Field(..., description="Application name (e.g., 'my_notebook')")
    input: Dict[str, Any] = Field(..., description="Arguments to pass to the command")


class CommandJobResponse(BaseModel):
    job_id: str
    status: str
    message: str


class CommandJobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created: Optional[str] = None
    updated: Optional[str] = None
    progress: Optional[Dict[str, Any]] = None


@router.post("/commands/jobs", response_model=CommandJobResponse)
async def execute_command(request: CommandExecutionRequest):
    """Submit a command for background processing."""
    try:
        job_id = await CommandService.submit_command_job(
            module_name=request.app,
            command_name=request.command,
            command_args=request.input,
        )

        return CommandJobResponse(
            job_id=job_id,
            status="submitted",
            message=f"Command '{request.command}' submitted successfully",
        )
    except Exception as e:
        logger.error(f"Error submitting command: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.get("/commands/jobs/{job_id}", response_model=CommandJobStatusResponse)
async def get_command_job_status(job_id: str):
    """Get the status of a specific command job."""
    try:
        status_data = await CommandService.get_command_status(job_id)
        return CommandJobStatusResponse(**status_data)
    except Exception as e:
        logger.error(f"Error fetching job status: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.get("/commands/jobs", response_model=List[Dict[str, Any]])
async def list_command_jobs(
    command_filter: Optional[str] = Query(None, description="Filter by command name"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, description="Maximum number of jobs to return"),
):
    """List command jobs with optional filtering."""
    try:
        return await CommandService.list_command_jobs(
            command_filter=command_filter,
            status_filter=status_filter,
            limit=limit,
        )
    except Exception as e:
        logger.error(f"Error listing command jobs: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.delete("/commands/jobs/{job_id}")
async def cancel_command_job(job_id: str):
    """Cancel a running command job."""
    try:
        success = await CommandService.cancel_command_job(job_id)
        return {"job_id": job_id, "cancelled": success}
    except Exception as e:
        logger.error(f"Error cancelling command job: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.get("/commands/registry/debug")
async def debug_registry():
    """Return registered command metadata for local debugging."""
    try:
        all_items = registry.get_all_commands()

        command_items = []
        for item in all_items:
            try:
                command_items.append(
                    {
                        "app_id": item.app_id,
                        "name": item.name,
                        "full_id": f"{item.app_id}.{item.name}",
                    }
                )
            except Exception as item_error:
                logger.error(f"Error processing command registry item: {item_error}")

        commands_by_app: dict[str, list[str]] = {}
        for item in all_items:
            commands_by_app.setdefault(item.app_id, []).append(item.name)

        return {
            "total_commands": len(all_items),
            "commands_by_app": commands_by_app,
            "command_items": command_items,
        }
    except Exception as e:
        logger.error(f"Error debugging registry: {e}")
        return {
            "error": SAFE_ERROR_DETAIL,
            "total_commands": 0,
            "commands_by_app": {},
            "command_items": [],
        }
