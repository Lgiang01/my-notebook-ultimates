from typing import Optional
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.clipper_service import ingest_clipped_page
from my_notebook.config import Settings, get_settings

router = APIRouter()

class ClipperIngestRequest(BaseModel):
    url: str
    title: str
    text: Optional[str] = None
    html: Optional[str] = None

def get_app_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()

@router.get("/token")
async def get_clipper_token(settings: Settings = Depends(get_app_settings)):
    return {"token": settings.clipper_token}

@router.post("/ingest")
async def ingest_clipper_item(payload: ClipperIngestRequest):
    try:
        source = await ingest_clipped_page(
            url=payload.url,
            title=payload.title,
            text=payload.text,
            html=payload.html,
        )
        return {"status": "success", "source_id": source.id, "title": source.title}
    except Exception as e:
        raise_internal_server_error(e, "Failed to ingest clipped page")
