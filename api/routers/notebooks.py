import re
import uuid
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from my_notebook.database.repository import ensure_record_id, repo_query
from my_notebook.domain.notebook import Notebook, Source, Note, vector_search
from my_notebook.exceptions import NotFoundError, InvalidInputError
from my_notebook.graphs.chat import graph as chat_graph

router = APIRouter()

from api.models import (
    NotebookCreate,
    NotebookUpdate,
    NotebookResponse,
    NotebookDeletePreview,
    NotebookDeleteResponse,
)

class SourceResponse(BaseModel):
    id: str
    title: Optional[str] = None
    source_type: Optional[str] = None
    status: Optional[str] = None
    created: str
    updated: str

class SourceDetailResponse(BaseModel):
    id: str
    title: Optional[str] = None
    source_type: Optional[str] = None
    status: Optional[str] = None
    full_text: Optional[str] = None
    created: str
    updated: str

class NoteResponse(BaseModel):
    id: str
    title: Optional[str] = None
    content: Optional[str] = None
    note_type: Optional[str] = None
    created: str
    updated: str

class NoteDetailResponse(BaseModel):
    id: str
    title: Optional[str] = None
    note_type: Optional[str] = None
    content: Optional[str] = None
    created: str
    updated: str

class NoteCreateRequest(BaseModel):
    title: str
    content: str
    note_type: Optional[str] = "human"
    notebook_id: Optional[str] = None

class NoteUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None

class ChatRequest(BaseModel):
    message: str
    selected_source_ids: Optional[List[str]] = None
    selected_note_ids: Optional[List[str]] = None
    session_id: Optional[str] = None
    model_id: Optional[str] = None

class ChatResponse(BaseModel):
    message: str
    citations: List[str]
    session_id: str

class AskNotebookRequest(BaseModel):
    message: str
    selected_sources: Optional[List[str]] = None
    selected_notes: Optional[List[str]] = None

class AskNotebookResponse(BaseModel):
    text: str
    citations: List[str]

@router.get("", response_model=List[NotebookResponse])
async def get_notebooks():
    """Get all notebooks with counts of sources and notes."""
    try:
        query = """
            SELECT *,
            count(<-reference.in) as source_count,
            count(<-artifact.in) as note_count
            FROM notebook
            ORDER BY updated DESC
        """
        result = await repo_query(query)
        return [
            NotebookResponse(
                id=str(nb.get("id", "")),
                name=nb.get("name", ""),
                description=nb.get("description", ""),
                archived=nb.get("archived", False) or False,
                created=str(nb.get("created", "")),
                updated=str(nb.get("updated", "")),
                source_count=nb.get("source_count", 0),
                note_count=nb.get("note_count", 0),
            )
            for nb in result
        ]
    except Exception as e:
        logger.error(f"Error fetching notebooks: {e}")
        raise HTTPException(status_code=500, detail="Error fetching notebooks")

@router.get("/{notebook_id}", response_model=NotebookResponse)
async def get_notebook(notebook_id: str):
    """Get detail of a specific notebook."""
    try:
        query = """
            SELECT *,
            count(<-reference.in) as source_count,
            count(<-artifact.in) as note_count
            FROM $notebook_id
        """
        result = await repo_query(query, {"notebook_id": ensure_record_id(notebook_id)})
        if not result:
            raise NotFoundError("Notebook not found")
        nb = result[0]
        return NotebookResponse(
            id=str(nb.get("id", "")),
            name=nb.get("name", ""),
            description=nb.get("description", ""),
            archived=nb.get("archived", False) or False,
            created=str(nb.get("created", "")),
            updated=str(nb.get("updated", "")),
            source_count=nb.get("source_count", 0),
            note_count=nb.get("note_count", 0),
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching notebook {notebook_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching notebook")

@router.get("/{notebook_id}/sources", response_model=List[SourceResponse])
async def get_notebook_sources(notebook_id: str):
    """Get all sources associated with a notebook."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise NotFoundError(f"Notebook with id {notebook_id} not found")
        
        sources = await notebook.get_sources()
        return [
            SourceResponse(
                id=str(src.id),
                title=src.title,
                source_type=src.source_type,
                status=src.status,
                created=str(src.created) if src.created else "",
                updated=str(src.updated) if src.updated else ""
            )
            for src in sources
        ]
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching sources for notebook {notebook_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching sources")

@router.get("/{notebook_id}/notes", response_model=List[NoteResponse])
async def get_notebook_notes(notebook_id: str):
    """Get all notes associated with a notebook."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise NotFoundError(f"Notebook with id {notebook_id} not found")
        
        notes = await notebook.get_notes()
        return [
            NoteResponse(
                id=str(note.id),
                title=note.title,
                content=note.content or "",
                note_type=note.note_type,
                created=str(note.created) if note.created else "",
                updated=str(note.updated) if note.updated else ""
            )
            for note in notes
        ]
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching notes for notebook {notebook_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching notes")

@router.get("/sources/{source_id}", response_model=SourceDetailResponse)
async def get_source_detail(source_id: str):
    """Get full details of a specific source including text content."""
    try:
        source = await Source.get(source_id)
        if not source:
            raise NotFoundError(f"Source with id {source_id} not found")
        return SourceDetailResponse(
            id=str(source.id),
            title=source.title,
            source_type=source.source_type,
            status=source.status,
            full_text=source.full_text,
            created=str(source.created) if source.created else "",
            updated=str(source.updated) if source.updated else ""
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching source detail {source_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching source detail")

@router.get("/notes/{note_id}", response_model=NoteDetailResponse)
async def get_note_detail(note_id: str):
    """Get full details of a specific note including content text."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise NotFoundError(f"Note with id {note_id} not found")
        return NoteDetailResponse(
            id=str(note.id),
            title=note.title,
            note_type=note.note_type,
            content=note.content,
            created=str(note.created) if note.created else "",
            updated=str(note.updated) if note.updated else ""
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching note detail {note_id}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching note detail")

@router.post("/notes", response_model=NoteDetailResponse)
async def create_note(payload: NoteCreateRequest):
    """Create a new note, optionally linked to a notebook."""
    try:
        if payload.notebook_id:
            notebook = await Notebook.get(payload.notebook_id)
            if not notebook:
                raise NotFoundError(f"Notebook with id {payload.notebook_id} not found")
        
        note = Note(
            title=payload.title,
            content=payload.content,
            note_type=payload.note_type or "human",
            origin="manual",
            privacy_mode="local"
        )
        await note.save()
        
        if payload.notebook_id:
            await note.add_to_notebook(payload.notebook_id)
            
        return NoteDetailResponse(
            id=str(note.id),
            title=note.title,
            note_type=note.note_type,
            content=note.content,
            created=str(note.created) if note.created else "",
            updated=str(note.updated) if note.updated else ""
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating note: {e}")
        raise HTTPException(status_code=500, detail="Error creating note")

@router.post("/{notebook_id}/notes", response_model=NoteDetailResponse)
async def create_notebook_note(notebook_id: str, payload: NoteCreateRequest):
    """Create a Note linked to the notebook via 'artifact' relation."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise NotFoundError(f"Notebook {notebook_id} not found")
        
        note = Note(
            title=payload.title,
            content=payload.content,
            note_type=payload.note_type or "human",
            origin="manual",
            privacy_mode="local"
        )
        await note.save()
        
        await note.add_to_notebook(notebook_id)
        
        return NoteDetailResponse(
            id=str(note.id),
            title=note.title,
            note_type=note.note_type,
            content=note.content,
            created=str(note.created) if note.created else "",
            updated=str(note.updated) if note.updated else ""
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating note in notebook {notebook_id}: {e}")
        raise HTTPException(status_code=500, detail="Error creating note")

@router.put("/notes/{note_id}", response_model=NoteDetailResponse)
@router.patch("/notes/{note_id}", response_model=NoteDetailResponse)
async def update_note(note_id: str, payload: NoteUpdateRequest):
    """Update note title and content."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise NotFoundError(f"Note with id {note_id} not found")
        
        if payload.title is not None:
            note.title = payload.title
        if payload.content is not None:
            note.content = payload.content
            
        await note.save()
        return NoteDetailResponse(
            id=str(note.id),
            title=note.title,
            note_type=note.note_type,
            content=note.content,
            created=str(note.created) if note.created else "",
            updated=str(note.updated) if note.updated else ""
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating note {note_id}: {e}")
        raise HTTPException(status_code=500, detail="Error updating note")

@router.delete("/notes/{note_id}")
async def delete_note(note_id: str):
    """Delete the note record."""
    try:
        note = await Note.get(note_id)
        if not note:
            raise NotFoundError(f"Note with id {note_id} not found")
        await note.delete()
        return {"status": "success", "message": f"Note {note_id} deleted successfully"}
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting note {note_id}: {e}")
        raise HTTPException(status_code=500, detail="Error deleting note")

@router.post("/{notebook_id}/chat", response_model=ChatResponse)
async def chat_notebook(notebook_id: str, payload: ChatRequest):
    """Chat with the notebook, combining selected sources/notes as context."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise NotFoundError(f"Notebook with id {notebook_id} not found")
            
        session_id = payload.session_id or str(uuid.uuid4())
        
        # Build context
        context_parts = []
        if payload.selected_source_ids:
            for src_id in payload.selected_source_ids:
                try:
                    full_src_id = src_id if src_id.startswith("source:") else f"source:{src_id}"
                    source = await Source.get(full_src_id)
                    if source:
                        context_parts.append(
                            f"Document ID: {source.id}\n"
                            f"Title: {source.title or 'Untitled'}\n"
                            f"Content:\n{source.full_text or ''}"
                        )
                except Exception as e:
                    logger.warning(f"Error fetching source {src_id} for chat context: {e}")
                    
        if payload.selected_note_ids:
            for note_id in payload.selected_note_ids:
                try:
                    full_note_id = note_id if note_id.startswith("note:") else f"note:{note_id}"
                    note = await Note.get(full_note_id)
                    if note:
                        context_parts.append(
                            f"Document ID: {note.id}\n"
                            f"Title: {note.title or 'Untitled'}\n"
                            f"Content:\n{note.content or ''}"
                        )
                except Exception as e:
                    logger.warning(f"Error fetching note {note_id} for chat context: {e}")
                    
        context_str = "\n\n---\n\n".join(context_parts) if context_parts else ""
        
        # Call chat_graph.ainvoke
        input_state = {
            "messages": [HumanMessage(content=payload.message)],
            "notebook": notebook,
            "context": context_str,
            "model_override": payload.model_id
        }
        
        config = {
            "configurable": {
                "thread_id": session_id,
            }
        }
        if payload.model_id:
            config["configurable"]["model_id"] = payload.model_id
            
        result = await chat_graph.ainvoke(input_state, config)
        
        # Extract the final message
        messages = result.get("messages", [])
        if not messages:
            raise HTTPException(status_code=500, detail="No messages returned from chat graph")
            
        final_message = messages[-1]
        
        # Clean thinking content if any
        from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content
        content = extract_text_content(final_message.content)
        cleaned_text = clean_thinking_content(content)
        
        # Parse citations: format [source:xxx] or [note:xxx]
        citations = re.findall(r"\[((?:source|note|insight):[a-zA-Z0-9_\-:]+)\]", cleaned_text)
        unique_citations = list(dict.fromkeys(citations))
        
        return ChatResponse(
            message=cleaned_text,
            citations=unique_citations,
            session_id=session_id
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in chat_notebook: {e}")
        logger.exception(e)
        raise HTTPException(status_code=500, detail="Error in chat_notebook")

@router.post("/{notebook_id}/ask", response_model=AskNotebookResponse)
async def ask_notebook(notebook_id: str, payload: AskNotebookRequest):
    """Ask a question based on sources/notes in a notebook."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise NotFoundError(f"Notebook with id {notebook_id} not found")
            
        context_parts = []
        context_ids = []
        
        if payload.selected_sources:
            for src_id in payload.selected_sources:
                try:
                    src = await Source.get(src_id)
                    if src:
                        context_parts.append(f"Source ID: {src.id}\nTitle: {src.title or 'Untitled'}\nContent:\n{src.full_text or ''}")
                        context_ids.append(str(src.id))
                except Exception:
                    pass
                    
        if payload.selected_notes:
            for note_id in payload.selected_notes:
                try:
                    n = await Note.get(note_id)
                    if n:
                        context_parts.append(f"Note ID: {n.id}\nTitle: {n.title or 'Untitled'}\nContent:\n{n.content or ''}")
                        context_ids.append(str(n.id))
                except Exception:
                    pass
                    
        if not context_parts:
            try:
                search_results = await vector_search(payload.message, 10, True, True)
                for r in search_results:
                    r_id = r.get("id")
                    if r_id:
                        if r_id.startswith("source:"):
                           src = await Source.get(r_id)
                           if src:
                               context_parts.append(f"Source ID: {src.id}\nTitle: {src.title or 'Untitled'}\nContent:\n{src.full_text or ''}")
                               context_ids.append(str(src.id))
                        elif r_id.startswith("note:"):
                           n = await Note.get(r_id)
                           if n:
                               context_parts.append(f"Note ID: {n.id}\nTitle: {n.title or 'Untitled'}\nContent:\n{n.content or ''}")
                               context_ids.append(str(n.id))
            except Exception as e:
                logger.warning(f"Vector search failed: {e}")
                
        if not context_parts:
            sources = await notebook.get_sources()
            for src in sources:
                try:
                    full_src = await Source.get(src.id)
                    if full_src:
                        context_parts.append(f"Source ID: {full_src.id}\nTitle: {full_src.title or 'Untitled'}\nContent:\n{full_src.full_text or ''}")
                        context_ids.append(str(full_src.id))
                except Exception:
                    pass
            notes = await notebook.get_notes()
            for n in notes:
                try:
                    full_note = await Note.get(n.id)
                    if full_note:
                        context_parts.append(f"Note ID: {full_note.id}\nTitle: {full_note.title or 'Untitled'}\nContent:\n{full_note.content or ''}")
                        context_ids.append(str(full_note.id))
                except Exception:
                    pass

        context_text = "\n\n---\n\n".join(context_parts)
        
        from my_notebook.ai.models import model_manager
        defaults = await model_manager.get_defaults()
        model_id = defaults.default_chat_model
        
        from my_notebook.ai.provision import provision_langchain_model
        
        system_prompt = (
            "You are an AI assistant in a notebook environment. Answer the user's question based on the provided context (sources and notes).\n"
            "Format your response nicely. For each claim or piece of information you take from the context, "
            "cite it by outputting its ID inline in brackets, e.g. [source:xxx] or [note:yyy] at the end of the sentence.\n"
            "For explanations longer than two sentences, use this Markdown hierarchy: `# Title`, a short introduction, "
            "`## I. Nội dung từ tài liệu nguồn`, then `## II. Gợi ý bổ sung từ AI` only for general knowledge beyond context. "
            "Use `###` subsections, `-` bullets or numbered steps, and `---` only between major sections. "
            "Clearly label AI additions as not present in the source. Do not add a separate source list: the application renders citations as source chips.\n"
            "If the context does not contain the answer, you can use your general knowledge but make sure to state that it is not in the context, and do not use citations for general knowledge.\n"
            "Your answer must be in the same language as the user's query.\n\n"
            f"Here is the context:\n{context_text}\n"
        )
        
        model = await provision_langchain_model(
            system_prompt,
            model_id,
            "chat",
            max_tokens=16384,
        )
        
        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=payload.message)
        ]
        
        response = await model.ainvoke(messages)
        
        from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content
        content = extract_text_content(response.content)
        cleaned_text = clean_thinking_content(content)
        
        citations = []
        for cid in context_ids:
            if cid in cleaned_text and cid not in citations:
                citations.append(cid)
                
        return AskNotebookResponse(text=cleaned_text, citations=citations)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in ask_notebook: {e}")
        logger.exception(e)
        raise HTTPException(status_code=500, detail="Error in ask_notebook")


from fastapi import Query

@router.post("", response_model=NotebookResponse)
async def create_notebook(notebook: NotebookCreate):
    """Create a new notebook."""
    try:
        new_notebook = Notebook(
            name=notebook.name,
            description=notebook.description,
        )
        await new_notebook.save()

        return NotebookResponse(
            id=new_notebook.id or "",
            name=new_notebook.name,
            description=new_notebook.description,
            archived=new_notebook.archived or False,
            created=str(new_notebook.created),
            updated=str(new_notebook.updated),
            source_count=0,
            note_count=0,
        )
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating notebook: {str(e)}")
        raise HTTPException(
            status_code=500, detail="The requested operation could not be completed."
        )


@router.get("/{notebook_id}/delete-preview", response_model=NotebookDeletePreview)
async def get_notebook_delete_preview(notebook_id: str):
    """Get a preview of what will be deleted when this notebook is deleted."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        preview = await notebook.get_delete_preview()

        return NotebookDeletePreview(
            notebook_id=str(notebook.id),
            notebook_name=notebook.name,
            note_count=preview["note_count"],
            exclusive_source_count=preview["exclusive_source_count"],
            shared_source_count=preview["shared_source_count"],
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting delete preview for notebook {notebook_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="The requested operation could not be completed.",
        )


@router.put("/{notebook_id}", response_model=NotebookResponse)
async def update_notebook(notebook_id: str, notebook_update: NotebookUpdate):
    """Update a notebook."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        if notebook_update.name is not None:
            notebook.name = notebook_update.name
        if notebook_update.description is not None:
            notebook.description = notebook_update.description
        if notebook_update.archived is not None:
            notebook.archived = notebook_update.archived

        await notebook.save()

        query = """
            SELECT *,
            count(<-reference.in) as source_count,
            count(<-artifact.in) as note_count
            FROM $notebook_id
        """
        result = await repo_query(query, {"notebook_id": ensure_record_id(notebook_id)})

        if result:
            nb = result[0]
            return NotebookResponse(
                id=str(nb.get("id", "")),
                name=nb.get("name", ""),
                description=nb.get("description", ""),
                archived=nb.get("archived", False) or False,
                created=str(nb.get("created", "")),
                updated=str(nb.get("updated", "")),
                source_count=nb.get("source_count", 0),
                note_count=nb.get("note_count", 0),
            )

        return NotebookResponse(
            id=notebook.id or "",
            name=notebook.name,
            description=notebook.description,
            archived=notebook.archived or False,
            created=str(notebook.created),
            updated=str(notebook.updated),
            source_count=0,
            note_count=0,
        )
    except HTTPException:
        raise
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating notebook {notebook_id}: {str(e)}")
        raise HTTPException(
            status_code=500, detail="The requested operation could not be completed."
        )


@router.post("/{notebook_id}/sources/{source_id}")
async def add_source_to_notebook(notebook_id: str, source_id: str):
    """Add an existing source to a notebook (create the reference)."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        source = await Source.get(source_id)
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")

        # Check if reference already exists (idempotency)
        existing_ref = await repo_query(
            "SELECT * FROM reference WHERE out = $notebook_id AND in = $source_id",
            {
                "notebook_id": ensure_record_id(notebook_id),
                "source_id": ensure_record_id(source_id),
            },
        )

        if not existing_ref:
            await repo_query(
                "RELATE $source_id->reference->$notebook_id",
                {
                    "notebook_id": ensure_record_id(notebook_id),
                    "source_id": ensure_record_id(source_id),
                },
            )

        return {"message": "Source linked to notebook successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Error linking source {source_id} to notebook {notebook_id}: {str(e)}"
        )
        raise HTTPException(
            status_code=500, detail="The requested operation could not be completed."
        )


@router.delete("/{notebook_id}/sources/{source_id}")
async def remove_source_from_notebook(notebook_id: str, source_id: str):
    """Remove a source from a notebook (delete the reference)."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        # Delete the reference record linking source to notebook
        await repo_query(
            "DELETE reference WHERE out = $notebook_id AND in = $source_id",
            {
                "notebook_id": ensure_record_id(notebook_id),
                "source_id": ensure_record_id(source_id),
            },
        )

        return {"message": "Source removed from notebook successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Error removing source {source_id} from notebook {notebook_id}: {str(e)}"
        )
        raise HTTPException(
            status_code=500, detail="The requested operation could not be completed."
        )


@router.delete("/{notebook_id}", response_model=NotebookDeleteResponse)
async def delete_notebook(
    notebook_id: str,
    delete_exclusive_sources: bool = Query(
        False,
        description="Whether to delete sources that belong only to this notebook",
    ),
):
    """Delete a notebook with cascade deletion."""
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        result = await notebook.delete(delete_exclusive_sources=delete_exclusive_sources)

        return NotebookDeleteResponse(
            message="Notebook deleted successfully",
            deleted_notes=result["deleted_notes"],
            deleted_sources=result["deleted_sources"],
            unlinked_sources=result["unlinked_sources"],
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting notebook {notebook_id}: {str(e)}")
        raise HTTPException(
            status_code=500, detail="The requested operation could not be completed."
        )
