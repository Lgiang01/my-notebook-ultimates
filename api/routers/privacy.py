from typing import List, Optional, Literal
from fastapi import APIRouter
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.privacy_service import check_privacy_gate

router = APIRouter()

class PrivacyCheckRequest(BaseModel):
    provider_mode: Literal["local", "private-lan", "external"]
    text: str
    allowed_provider_modes: Optional[List[str]] = None
    destination: Optional[str] = None
    context_items: Optional[List[str]] = None

@router.post("/check")
async def check_privacy(payload: PrivacyCheckRequest):
    try:
        result = await check_privacy_gate(
            provider_mode=payload.provider_mode,
            text=payload.text,
            allowed_provider_modes=payload.allowed_provider_modes,
            destination=payload.destination,
            context_items=payload.context_items
        )
        return result
    except Exception as e:
        raise_internal_server_error(e, "Failed to check privacy")

@router.get("/status")
async def privacy_status():
    return {"status": "ok"}
