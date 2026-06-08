from fastapi import APIRouter

router = APIRouter()


@router.get("/runs/{run_id}")
async def get_recipe_run(run_id: str) -> dict[str, str]:
    return {"run_id": run_id}
