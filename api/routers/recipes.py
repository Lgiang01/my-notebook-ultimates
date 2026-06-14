from typing import Optional, Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.errors import raise_internal_server_error
from api.recipe_service import execute_recipe, get_recipe_run_by_id

router = APIRouter()

class RecipeRunOutputConfig(BaseModel):
    save_as_note: bool = True
    notebook_id: Optional[str] = None

class RecipeRunRequest(BaseModel):
    context_pack_id: str
    model_id: Optional[str] = None
    provider_mode: Optional[Literal["local", "private-lan", "external"]] = "local"
    output: Optional[RecipeRunOutputConfig] = None

@router.post("/{recipe_id}/runs")
async def run_recipe(recipe_id: str, payload: RecipeRunRequest):
    notebook_id = payload.output.notebook_id if payload.output else None
    try:
        result = await execute_recipe(
            recipe_id=recipe_id,
            context_pack_id=payload.context_pack_id,
            model_id=payload.model_id,
            provider_mode=payload.provider_mode,
            notebook_id=notebook_id
        )
        return result
    except Exception as e:
        raise_internal_server_error(e, "Failed to run recipe")

@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    try:
        result = await get_recipe_run_by_id(run_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise_internal_server_error(e, "Failed to get recipe run")

@router.get("/notes/{note_id}")
async def get_note(note_id: str):
    from my_notebook.domain.notebook import Note
    try:
        note = await Note.get(note_id)
        return {
            "id": note.id,
            "title": note.title,
            "content": note.content
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Note not found: {str(e)}")
