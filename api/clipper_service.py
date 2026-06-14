from typing import Optional
from api.inbox_service import create_inbox_item
from my_notebook.domain.notebook import Source
from loguru import logger

async def ingest_clipped_page(
    url: str,
    title: str,
    text: Optional[str] = None,
    html: Optional[str] = None,
) -> Source:
    """Ingest a web-clipped page into the inbox and tag it with 'web-clipper'."""
    logger.info(f"Ingesting clipped page: {title} ({url})")
    
    # We prioritize text if provided, otherwise we can let the ingestion pipeline fetch the url
    # If bookmarklet extracts the text, we pass it to avoid re-fetching
    source = await create_inbox_item(
        title=title,
        url=url,
        text=text,
    )
    
    # Add web-clipper tag to the source
    source.tags = list(set(source.tags + ["web-clipper"]))
    await source.save()
    
    logger.info(f"Successfully tagged clipped source {source.id} with 'web-clipper'")
    return source
