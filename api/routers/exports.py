from fastapi import APIRouter

router = APIRouter()


@router.post("")
async def create_export() -> dict[str, str]:
    return {"status": "queued"}
