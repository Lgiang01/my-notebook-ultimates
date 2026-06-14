from fastapi import APIRouter, HTTPException
from api.errors import raise_internal_server_error
from api.digest_service import (
    generate_daily_digest,
    get_latest_digest,
    format_digest_response,
    get_daily_summary,
)
from my_notebook.exceptions import SecurityError, ConfigurationError

router = APIRouter()

@router.post("/generate")
async def generate_digest():
    try:
        note = await generate_daily_digest()
        formatted = await format_digest_response(note)
        return formatted
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except SecurityError as e:
        raise HTTPException(status_code=403, detail=str(e)) from e
    except ConfigurationError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:
        raise_internal_server_error(e, "Failed to generate digest")

@router.get("/latest")
async def get_latest():
    try:
        note = await get_latest_digest()
        if not note:
            return None
        formatted = await format_digest_response(note)
        return formatted
    except Exception as e:
        raise_internal_server_error(e, "Failed to get latest digest")

@router.get("/summary")
async def get_summary():
    try:
        summary = await get_daily_summary()
        return summary
    except Exception as e:
        raise_internal_server_error(e, "Failed to get daily summary")
