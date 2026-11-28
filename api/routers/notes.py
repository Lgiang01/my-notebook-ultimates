from typing import List, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger

from api.models import NoteCreate, NoteResponse, NoteUpdate
from my_notebook.domain.notebook import Note, Notebook
from my_notebook.exceptions import ConfigurationError, InvalidInputError, SecurityError
from my_notebook.graphs.prompt import graph as prompt_graph

router = APIRouter()

SAFE_ERROR_DETAIL = "The requested operation could not be completed."


def _normalize_note_type(note_type: Optional[str]) -> Optional[Literal["human", "ai"]]:
    if note_type is None:
        return None
    if note_type in ("human", "ai"):
        return note_type  # type: ignore[return-value]
    raise HTTPException(status_code=400, detail="note_type must be 'human' or 'ai'")


def _note_response(note: Note, command_id: Optional[str] = None) -> NoteResponse:
    return NoteResponse(
        id=note.id or "",
        title=note.title,
        content=note.content,
        note_type=note.note_type,
        created=str(note.created),
        updated=str(note.updated),
        command_id=command_id,
    )


@router.get("/notes", response_model=List[NoteResponse])
async def get_notes(
    notebook_id: Optional[str] = Query(None, description="Filter by notebook ID"),
):
    """Get all notes with optional notebook filtering."""
    try:
        if notebook_id:
            notebook = await Notebook.get(notebook_id)
            if not notebook:
                raise HTTPException(status_code=404, detail="Notebook not found")
            notes = await notebook.get_notes()
        else:
            notes = await Note.get_all(order_by="updated desc")

        return [_note_response(note) for note in notes]
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching notes: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.post("/notes", response_model=NoteResponse)
async def create_note(note_data: NoteCreate):
    """Create a new note."""
    try:
        title = note_data.title
        if not title and note_data.note_type == "ai" and note_data.content:
            prompt = (
                "Based on the Note below, please provide a Title for this content, "
                "with max 15 words"
            )
            result = await prompt_graph.ainvoke(
                {
                    "input_text": note_data.content,
                    "prompt": prompt,
                }
            )
            title = result.get("output", "Untitled Note")

        new_note = Note(
            title=title,
            content=note_data.content,
            note_type=_normalize_note_type(note_data.note_type),
        )
        command_id = await new_note.save()

        if note_data.notebook_id:
            notebook = await Notebook.get(note_data.notebook_id)
            if not notebook:
                raise HTTPException(status_code=404, detail="Notebook not found")
            await new_note.add_to_notebook(note_data.notebook_id)

        return _note_response(new_note, str(command_id) if command_id else None)
    except HTTPException:
        raise
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ConfigurationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except SecurityError:
        raise HTTPException(
            status_code=403,
            detail="The requested operation was blocked by privacy policy.",
        )
    except Exception as e:
        logger.error(f"Error creating note: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.get("/notes/{note_id}", response_model=NoteResponse)
async def get_note(note_id: str):
    """Get a specific note by ID."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise HTTPException(status_code=404, detail="Note not found")

        return _note_response(note)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching note {note_id}: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.put("/notes/{note_id}", response_model=NoteResponse)
async def update_note(note_id: str, note_update: NoteUpdate):
    """Update a note."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise HTTPException(status_code=404, detail="Note not found")

        if note_update.title is not None:
            note.title = note_update.title
        if note_update.content is not None:
            note.content = note_update.content
        if note_update.note_type is not None:
            note.note_type = _normalize_note_type(note_update.note_type)

        command_id = await note.save()

        return _note_response(note, str(command_id) if command_id else None)
    except HTTPException:
        raise
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating note {note_id}: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)


@router.delete("/notes/{note_id}")
async def delete_note(note_id: str):
    """Delete a note."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise HTTPException(status_code=404, detail="Note not found")

        await note.delete()
        return {"message": "Note deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting note {note_id}: {e}")
        raise HTTPException(status_code=500, detail=SAFE_ERROR_DETAIL)
