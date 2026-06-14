from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.export_service import perform_export

router = APIRouter()

class ExportTarget(BaseModel):
    type: str
    id: str

class ExportRequest(BaseModel):
    target: ExportTarget
    format: str = "markdown"
    include_sources: bool = False
    include_ai_trace: bool = True
    scan_before_export: bool = True

@router.post("")
async def create_export(payload: ExportRequest):
    try:
        result = await perform_export(
            target_type=payload.target.type,
            target_id=payload.target.id,
            format=payload.format,
            include_sources=payload.include_sources,
            include_ai_trace=payload.include_ai_trace,
            scan_before_export=payload.scan_before_export
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise_internal_server_error(e, "Failed to create export")
