from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.errors import raise_internal_server_error
from api.multi_agent_service import execute_multi_agent_workflow, get_multi_agent_workflow
from my_notebook.exceptions import SecurityError

router = APIRouter()


class AgentWorkflowRequest(BaseModel):
    objective: str = Field(min_length=1, max_length=2000)
    context_pack_id: str = Field(min_length=1, max_length=200)
    model_id: Optional[str] = Field(default=None, max_length=200)
    notebook_id: Optional[str] = Field(default=None, max_length=200)


@router.post("/runs")
async def create_run(payload: AgentWorkflowRequest):
    try:
        return await execute_multi_agent_workflow(**payload.model_dump())
    except SecurityError as exc:
        raise HTTPException(
            status_code=403, detail="The workflow was blocked by privacy policy."
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise_internal_server_error(exc, "Failed to run agent workflow")


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    try:
        return await get_multi_agent_workflow(run_id)
    except Exception as exc:
        raise_internal_server_error(exc, "Failed to get agent workflow")
