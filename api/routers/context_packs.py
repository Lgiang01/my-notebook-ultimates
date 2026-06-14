from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.context_pack_service import create_context_pack, get_context_pack_detail

router = APIRouter()

class ContextPackCreateRequest(BaseModel):
    name: str
    source_ids: List[str]
    note_ids: List[str]
    allowed_provider_modes: Optional[List[str]] = None
    max_tokens: Optional[int] = None

@router.post("")
async def create_pack(payload: ContextPackCreateRequest):
    try:
        result = await create_context_pack(
            name=payload.name,
            source_ids=payload.source_ids,
            note_ids=payload.note_ids,
            allowed_provider_modes=payload.allowed_provider_modes,
            max_tokens=payload.max_tokens
        )
        return result
    except Exception as e:
        raise_internal_server_error(e, "Failed to create context pack")

@router.get("/{context_pack_id}")
async def get_pack(context_pack_id: str):
    try:
        result = await get_context_pack_detail(context_pack_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise_internal_server_error(e, "Failed to get context pack")
