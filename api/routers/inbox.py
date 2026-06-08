from fastapi import APIRouter

router = APIRouter()


@router.get("/items")
async def list_inbox_items() -> dict[str, list[dict[str, str]]]:
    return {"items": []}
