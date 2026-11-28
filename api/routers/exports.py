from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.export_service import perform_export, get_export_dir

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

@router.get("/file")
async def get_export_file(path: str):
    file_path = Path(path).resolve()
    export_dir = get_export_dir().resolve()
    try:
        file_path.relative_to(export_dir)
    except ValueError:
        raise HTTPException(status_code=404, detail="Export file not found")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Export file not found")

    if file_path.suffix.lower() in [".md", ".json", ".txt"]:
        content = file_path.read_text(encoding="utf-8")
        return {"content": content, "filename": file_path.name, "path": str(file_path)}
    return FileResponse(file_path, filename=file_path.name)
