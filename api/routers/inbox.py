from typing import Optional, List
from pathlib import Path, PureWindowsPath
from uuid import uuid4
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.inbox_service import list_inbox_items, create_inbox_item, triage_inbox_item
from my_notebook.config import UPLOADS_FOLDER

router = APIRouter()


def _safe_upload_path(filename: str) -> Path:
    candidate = Path(filename)
    windows_candidate = PureWindowsPath(filename)
    if (
        candidate.is_absolute()
        or windows_candidate.is_absolute()
        or candidate.name != filename
        or "\\" in filename
        or filename in {"", ".", ".."}
    ):
        raise ValueError("Invalid uploaded file name.")

    safe_name = "".join(
        char if char.isalnum() or char in {".", "_", "-"} else "_"
        for char in filename
    ).strip("._")
    if not safe_name:
        raise ValueError("Invalid uploaded file name.")

    uploads_dir = Path(UPLOADS_FOLDER).resolve()
    upload_path = (uploads_dir / f"{uuid4().hex}_{safe_name}").resolve()
    if upload_path.parent != uploads_dir:
        raise ValueError("Invalid uploaded file name.")
    return upload_path

class TriageRequest(BaseModel):
    status: Optional[str] = None
    tags: Optional[List[str]] = None
    notebook_ids: Optional[List[str]] = None

@router.get("/items")
async def get_inbox_items(status: Optional[str] = None):
    try:
        items = await list_inbox_items(status=status)
        return {"items": [item.model_dump() for item in items]}
    except Exception as e:
        raise_internal_server_error(e, "Failed to list inbox items")

@router.post("/items")
async def create_item(request: Request):
    content_type = request.headers.get("content-type", "")
    title = None
    url = None
    text = None
    notebook_id = None
    file_path = None

    if "application/json" in content_type:
        try:
            body = await request.json()
            title = body.get("title")
            url = body.get("url")
            text = body.get("text")
            notebook_id = body.get("notebook_id")
        except Exception as e:
            raise HTTPException(status_code=400, detail="Invalid JSON payload.") from e
    elif "multipart/form-data" in content_type:
        try:
            form = await request.form()
            title = form.get("title")
            url = form.get("url")
            text = form.get("text")
            notebook_id = form.get("notebook_id")
            
            uploaded_file = form.get("file")
            # In python-multipart, UploadFile will be returned
            if uploaded_file and hasattr(uploaded_file, "filename") and uploaded_file.filename:
                file_path_obj = _safe_upload_path(uploaded_file.filename)
                file_path_obj.parent.mkdir(parents=True, exist_ok=True)
                content = await uploaded_file.read()
                with open(file_path_obj, "wb") as f:
                    f.write(content)
                file_path = str(file_path_obj)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except Exception as e:
            raise HTTPException(status_code=400, detail="Invalid form data.") from e
    else:
        raise HTTPException(status_code=400, detail="Unsupported Content-Type. Use application/json or multipart/form-data")

    try:
        source = await create_inbox_item(
            title=title,
            url=url,
            text=text,
            file_path=file_path,
            notebook_id=notebook_id
        )
        return source.model_dump()
    except Exception as e:
        raise_internal_server_error(e, "Failed to create inbox item")

@router.patch("/items/{id}")
async def patch_item(id: str, payload: TriageRequest):
    try:
        source = await triage_inbox_item(
            source_id=id,
            status=payload.status,
            tags=payload.tags,
            notebook_ids=payload.notebook_ids
        )
        return source.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise_internal_server_error(e, "Failed to triage inbox item")
