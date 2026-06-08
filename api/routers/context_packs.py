from fastapi import APIRouter

router = APIRouter()


@router.get("/{context_pack_id}")
async def get_context_pack(context_pack_id: str) -> dict[str, str]:
    return {"context_pack_id": context_pack_id}
