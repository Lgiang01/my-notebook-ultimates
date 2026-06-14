from typing import List, Optional, Dict, Any
from my_notebook.domain.context_pack import ContextPack
from my_notebook.domain.notebook import Source, Note
from my_notebook.utils.token_utils import token_count
from loguru import logger

async def create_context_pack(
    name: str,
    source_ids: List[str],
    note_ids: List[str],
    allowed_provider_modes: Optional[List[str]] = None,
    max_tokens: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a new context pack in the database and calculate token statistics."""
    context_pack = ContextPack(
        name=name,
        selected_sources=source_ids,
        selected_notes=note_ids,
        max_tokens=max_tokens if max_tokens is not None else 12000,
        provider_allowed_modes=allowed_provider_modes if allowed_provider_modes is not None else ["local", "private-lan"]
    )
    await context_pack.save()

    estimated_tokens = await calculate_context_pack_tokens(source_ids, note_ids)

    return {
        "id": context_pack.id,
        "name": context_pack.name,
        "selected_sources": context_pack.selected_sources,
        "selected_notes": context_pack.selected_notes,
        "max_tokens": context_pack.max_tokens,
        "provider_allowed_modes": context_pack.provider_allowed_modes,
        "status": "ready",
        "estimated_tokens": estimated_tokens,
        "privacy_status": "PASS"
    }

async def get_context_pack_detail(context_pack_id: str) -> Dict[str, Any]:
    """Retrieve details of a context pack, including calculated tokens."""
    context_pack = await ContextPack.get(context_pack_id)
    if not context_pack:
        raise ValueError(f"Context pack {context_pack_id} not found")

    estimated_tokens = await calculate_context_pack_tokens(
        context_pack.selected_sources, context_pack.selected_notes
    )

    return {
        "id": context_pack.id,
        "name": context_pack.name,
        "selected_sources": context_pack.selected_sources,
        "selected_notes": context_pack.selected_notes,
        "max_tokens": context_pack.max_tokens,
        "provider_allowed_modes": context_pack.provider_allowed_modes,
        "status": "ready",
        "estimated_tokens": estimated_tokens,
        "privacy_status": "PASS"
    }

async def calculate_context_pack_tokens(source_ids: List[str], note_ids: List[str]) -> int:
    """Calculate the sum of tokens in the specified sources and notes."""
    total_text = ""
    for src_id in source_ids:
        try:
            source = await Source.get(src_id)
            if source and source.full_text:
                total_text += source.full_text + "\n"
        except Exception as e:
            logger.exception(f"Failed to fetch source {src_id} for context pack tokens: {e}")
            raise

    for note_id in note_ids:
        try:
            note = await Note.get(note_id)
            if note and note.content:
                total_text += note.content + "\n"
        except Exception as e:
            logger.exception(f"Failed to fetch note {note_id} for context pack tokens: {e}")
            raise

    return token_count(total_text)
