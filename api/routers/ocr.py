# api/routers/ocr.py
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from loguru import logger
from api.ocr_service import OcrService

router = APIRouter(prefix="/ocr", tags=["OCR Processing"])

@router.post("/extract")
async def extract_text_from_image(
    file: UploadFile = File(...),
    ocr_service: OcrService = Depends()
):
    """Endpoint gửi tài liệu ảnh lên hệ thống tăng tốc GPU tầm xa"""
    try:
        result = await ocr_service.extract_clean_text(file)
        return {"status": "success", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as exc:
        logger.error(f"OCR extraction failed: {type(exc).__name__}")
        raise HTTPException(
            status_code=502,
            detail="OCR service could not process the file.",
        ) from exc
