from fastapi import APIRouter

router = APIRouter()


@router.post("/check")
async def check_privacy() -> dict[str, str]:
    return {"status": "PASS"}
