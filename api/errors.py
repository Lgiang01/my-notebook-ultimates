from typing import NoReturn

from fastapi import HTTPException
from loguru import logger

INTERNAL_ERROR_DETAIL = "The requested operation could not be completed."


def raise_internal_server_error(exc: Exception, context: str) -> NoReturn:
    logger.error(f"{context}: {type(exc).__name__}")
    raise HTTPException(status_code=500, detail=INTERNAL_ERROR_DETAIL) from exc
