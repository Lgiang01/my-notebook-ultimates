import hashlib
from typing import Optional, List
import commands  # Ensure surreal_commands are registered
from my_notebook.domain.notebook import Source
from my_notebook.database.repository import repo_query, ensure_record_id
from loguru import logger


def _load_source_processor():
    try:
        from content_core.common import ProcessSourceState
        from my_notebook.graphs.source import source_graph
    except ImportError as exc:
        raise RuntimeError(
            "Source processing dependencies are not installed. "
            "Install content-core to process inbox sources."
        ) from exc
    return ProcessSourceState, source_graph

async def list_inbox_items(status: Optional[str] = None) -> List[Source]:
    """List sources from the database, optionally filtered by status."""
    if status:
        result = await repo_query(
            "SELECT * FROM source WHERE status = $status ORDER BY updated DESC;",
            {"status": status}
        )
    else:
        result = await repo_query("SELECT * FROM source ORDER BY updated DESC;")
    return [Source(**item) for item in result] if result else []

async def create_inbox_item(
    title: Optional[str] = None,
    url: Optional[str] = None,
    text: Optional[str] = None,
    file_path: Optional[str] = None,
    notebook_id: Optional[str] = None,
) -> Source:
    """Ingest a new source into the inbox."""
    # 1. Determine source type and calculate original hash
    source_type = "text"
    hash_input = ""
    if file_path:
        source_type = "file"
        try:
            with open(file_path, "rb") as f:
                hash_input = hashlib.sha256(f.read()).hexdigest()
        except Exception:
            hash_input = hashlib.sha256(file_path.encode()).hexdigest()
    elif url:
        source_type = "url"
        hash_input = hashlib.sha256(url.encode()).hexdigest()
    elif text:
        source_type = "text"
        hash_input = hashlib.sha256(text.encode()).hexdigest()
    else:
        raise ValueError("Must provide at least one of file_path, url, or text")

    # 2. Check if a source with this hash already exists (optional, but good for local-first deduplication)
    # We can fetch by hash. If exists, we can return or reuse. Let's just create new or update status.
    
    # 3. Create the source in the database (status = unprocessed)
    source = Source(
        title=title or "Processing...",
        status="unprocessed",
        source_type=source_type,
        original_hash=hash_input,
        tags=[],
    )
    await source.save()

    # 4. Process the source content using source_graph
    try:
        ProcessSourceState, source_graph = _load_source_processor()
        content_state = {
            "file_path": file_path or "",
            "url": url or "",
            "content": text or "",
            "title": title or "Processing...",
        }
        
        await source_graph.ainvoke({
            "content_state": content_state,
            "apply_transformations": [],
            "source_id": str(source.id),
            "notebook_ids": [notebook_id] if notebook_id else [],
            "source": source,
            "transformation": [],
            "embed": True,
        })
        
        # Reload source to get the updated fields
        processed_source = await Source.get(source.id)
        if not processed_source:
            raise RuntimeError(f"Source {source.id} was not found after processing")
        source = processed_source
    except Exception as e:
        logger.error(f"Failed to process source {source.id}: {e}")
        source.status = "unprocessed"
        source.extraction_report = {"error": str(e)}
        await source.save()
        raise

    # 5. Link to notebook if provided
    if notebook_id:
        await source.add_to_notebook(notebook_id)
        source.status = "triaged"
        await source.save()

    return source

async def triage_inbox_item(
    source_id: str,
    status: Optional[str] = None,
    tags: Optional[List[str]] = None,
    notebook_ids: Optional[List[str]] = None,
) -> Source:
    """Triage a source: update status, tags, and notebook associations."""
    source = await Source.get(source_id)
    if not source:
        raise ValueError(f"Source with ID {source_id} not found")

    if status:
        source.status = status
    if tags is not None:
        source.tags = tags

    await source.save()

    if notebook_ids is not None:
        # Clear existing notebook references
        source_record_id = ensure_record_id(source_id)
        await repo_query("DELETE reference WHERE in = $source_id", {"source_id": source_record_id})
        
        # Re-link notebooks
        for nb_id in notebook_ids:
            await source.add_to_notebook(nb_id)

    # Reload source to reflect relationships (though references are external, it is good to refresh)
    return await Source.get(source_id)
