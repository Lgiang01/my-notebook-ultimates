"""
my_notebook/graphs/source.py
-----------------------------
Luồng LangGraph xử lý Ingest tài liệu (Source Ingestion Pipeline):
1. content_process: Trích xuất nội dung từ URL, PDF, TXT, YouTube (STT/subtitles).
2. save_source: Lưu dữ liệu vào SurrealDB và tự động vectorize (embedding) nếu bật.
3. trigger_transformations: Kích hoạt các công thức biến đổi (AI Transformation) song song.
4. transform_content: Thực thi biến đổi tạo insights tóm tắt/tri thức bổ sung cho tài liệu.
"""

import operator
from typing import Any, Dict, List, Optional

from content_core import extract_content
from content_core.common import ProcessSourceState
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from loguru import logger
from typing_extensions import Annotated, TypedDict

from my_notebook.ai.models import Model, ModelManager
from my_notebook.domain.content_settings import ContentSettings
from my_notebook.domain.notebook import Asset, Source
from my_notebook.domain.transformation import Transformation
from my_notebook.graphs.transformation import graph as transform_graph


class SourceState(TypedDict):
    """Trạng thái luồng xử lý tài liệu nguồn trong LangGraph."""
    content_state: ProcessSourceState
    apply_transformations: List[Transformation]
    source_id: str
    notebook_ids: List[str]
    source: Source
    transformation: Annotated[list, operator.add]
    embed: bool


class TransformationState(TypedDict):
    """Trạng thái thực thi một phép biến đổi (Transformation) cụ thể trên tài liệu."""
    source: Source
    transformation: Transformation


async def content_process(state: SourceState) -> dict:
    """Node 1: Trích xuất nội dung thô và transcript âm thanh/video từ tài liệu nguồn.
    
    Cơ chế thực thi (Mechanisms):
    - [L48-L64]: Cấu hình ContentSettings mặc định (document_engine="auto", url_engine="auto", output_format="markdown").
    - [L80-L98]: Nạp mô hình Speech-to-Text (STT) mặc định để xử lý tập tin âm thanh hoặc YouTube video.
    - [L100]: Gọi extract_content() trích xuất văn bản thô từ URL / File PDF / STT.
    - [L102-L115]: Kiểm tra văn bản rỗng & đưa ra cảnh báo cụ thể với video YouTube không có phụ đề.
    """
    content_settings = ContentSettings(
        default_content_processing_engine_doc="auto",
        default_content_processing_engine_url="auto",
        default_embedding_option="ask",
        auto_delete_files="yes",
        youtube_preferred_languages=[
            "en",
            "pt",
            "es",
            "de",
            "nl",
            "en-GB",
            "fr",
            "hi",
            "ja",
        ],
    )
    content_state = state["content_state"]

    if isinstance(content_state, dict):
        content_state["url_engine"] = (
            content_settings.default_content_processing_engine_url or "auto"
        )
        content_state["document_engine"] = (
            content_settings.default_content_processing_engine_doc or "auto"
        )
        content_state["output_format"] = "markdown"
    else:
        setattr(content_state, "url_engine", content_settings.default_content_processing_engine_url or "auto")
        setattr(content_state, "document_engine", content_settings.default_content_processing_engine_doc or "auto")
        setattr(content_state, "output_format", "markdown")

    # Add speech-to-text model configuration from Default Models
    try:
        model_manager = ModelManager()
        defaults = await model_manager.get_defaults()
        if defaults.default_speech_to_text_model:
            stt_model = await Model.get(defaults.default_speech_to_text_model)
            if stt_model:
                if isinstance(content_state, dict):
                    content_state["audio_provider"] = stt_model.provider
                    content_state["audio_model"] = stt_model.name
                else:
                    setattr(content_state, "audio_provider", stt_model.provider)
                    setattr(content_state, "audio_model", stt_model.name)
                logger.debug(
                    f"Using speech-to-text model: {stt_model.provider}/{stt_model.name}"
                )
    except Exception as e:
        logger.warning(f"Failed to retrieve speech-to-text model configuration: {e}")
        # Continue without custom audio model (content-core will use its default)

    processed_state = await extract_content(content_state)

    if not processed_state.content or not processed_state.content.strip():
        url = processed_state.url or ""
        if url and ("youtube.com" in url or "youtu.be" in url):
            raise ValueError(
                "Could not extract content from this YouTube video. "
                "No transcript or subtitles are available. "
                "Try configuring a Speech-to-Text model in Settings "
                "to transcribe the audio instead."
            )
        raise ValueError(
            "Could not extract any text content from this source. "
            "The content may be empty, inaccessible, or in an unsupported format."
        )

    return {"content_state": processed_state}


async def save_source(state: SourceState) -> dict:
    """Node 2: Cập nhật thông tin tài liệu vào SurrealDB và tự động thực hiện Vectorize (Embedding).
    
    Cơ chế thực thi (Mechanisms):
    - [L124-L126]: Đọc đối tượng Source từ CSDL SurrealDB qua source_id.
    - [L128-L136]: Cập nhật Asset URL/filepath, full_text và lưu vào SurrealDB.
    - [L138-L145]: Nếu state["embed"]=True và văn bản không rỗng -> Gọi source.vectorize() thực hiện chunking & HNSW embedding.
    """
    content_state = state["content_state"]

    # Get existing source using the provided source_id
    source = await Source.get(state["source_id"])
    if not source:
        raise ValueError(f"Source with ID {state['source_id']} not found")

    # Update the source with processed content
    source.asset = Asset(url=content_state.url, file_path=content_state.file_path)
    source.full_text = content_state.content

    # Preserve user-set title; only overwrite placeholder or empty titles
    if content_state.title and (not source.title or source.title == "Processing..."):
        source.title = content_state.title

    await source.save()

    if state["embed"]:
        if source.full_text and source.full_text.strip():
            logger.debug("Embedding content for vector search")
            await source.vectorize()
        else:
            logger.warning(
                f"Source {source.id} has no text content to embed, skipping vectorization"
            )

    return {"source": source}


def trigger_transformations(state: SourceState, config: RunnableConfig) -> List[Send]:
    """Conditional Edge: Điều phối phân tán (Map/Send) các công thức biến đổi (Transformations) chạy song song.
    
    Cơ chế thực thi (Mechanisms):
    - [L152-L153]: Nếu danh sách apply_transformations rỗng -> Trả về array rỗng để kết thúc graph.
    - [L158-L168]: Trả về danh sách đối tượng Send("transform_content", TransformationState) để LangGraph tự động Map-Reduce chạy song song các phép biến đổi.
    """
    if len(state["apply_transformations"]) == 0:
        return []

    to_apply = state["apply_transformations"]
    logger.debug(f"Applying transformations {to_apply}")

    return [
        Send(
            "transform_content",
            {
                "source": state["source"],
                "transformation": t,
            },
        )
        for t in to_apply
    ]


async def transform_content(state: TransformationState) -> Optional[dict]:
    """Node 3: Thực thi subgraph biến đổi AI (tóm tắt/rút trích insight) và lưu kết quả vào source."""
    source = state["source"]
    content = source.full_text
    if not content:
        return None
    transformation: Transformation = state["transformation"]

    logger.debug(f"Applying transformation {transformation.name}")
    result = await transform_graph.ainvoke(
        dict(input_text=content, transformation=transformation)  # type: ignore[arg-type]
    )
    await source.add_insight(transformation.title, result["output"])
    return {
        "transformation": [
            {
                "output": result["output"],
                "transformation_name": transformation.name,
            }
        ]
    }


# Khởi tạo và bien dịch LangGraph Workflow cho Ingestion Pipeline
workflow = StateGraph(SourceState)

# Thêm các nodes xử lý
workflow.add_node("content_process", content_process)
workflow.add_node("save_source", save_source)
workflow.add_node("transform_content", transform_content)

# ĐỊnh nghĩa luồng điều khiển (Edges)
workflow.add_edge(START, "content_process")
workflow.add_edge("content_process", "save_source")
workflow.add_conditional_edges(
    "save_source", trigger_transformations, ["transform_content"]
)
workflow.add_edge("transform_content", END)

# Compile graph để sẵn sàng thực thi
source_graph = workflow.compile()
