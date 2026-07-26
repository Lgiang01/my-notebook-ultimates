from typing import Any, Dict, List, Optional
import commands  # Ensure surreal_commands are registered
from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig
from typing_extensions import TypedDict

from my_notebook.domain.notebook import Note, Source
from my_notebook.domain.transformation import Transformation
from my_notebook.domain.context_pack import ContextPack
from my_notebook.domain.recipe_run import RecipeRun
from my_notebook.database.repository import repo_query
from my_notebook.ai.models import model_manager, Model
from my_notebook.graphs.transformation import graph as transform_graph
from my_notebook.utils.context_builder import build_mixed_context
from my_notebook.utils.privacy_scan import scan_text_for_privacy
from my_notebook.exceptions import SecurityError, ConfigurationError, OpenNotebookError
from my_notebook.utils.error_classifier import classify_error


class RecipeCoordinatorState(TypedDict):
    recipe_id: str
    context_pack_id: str
    notebook_id: str  # Notebook to save the output note
    model_id: Optional[str]
    
    # Internal states
    context_pack: Optional[ContextPack]
    context_text: Optional[str]
    privacy_safe: Optional[bool]
    privacy_warnings: Optional[List[str]]
    output_text: Optional[str]
    output_note_id: Optional[str]
    recipe_run_id: Optional[str]


async def load_configuration(state: RecipeCoordinatorState) -> dict:
    recipe_id = state["recipe_id"]
    context_pack_id = state["context_pack_id"]
    
    # Fetch ContextPack
    context_pack = await ContextPack.get(context_pack_id)
    if not context_pack:
        raise ConfigurationError(f"Không tìm thấy gói ngữ cảnh (Context Pack) với ID {context_pack_id}")
        
    return {
        "context_pack": context_pack
    }


async def build_context_and_verify(state: RecipeCoordinatorState, config: RunnableConfig) -> dict:
    context_pack: ContextPack = state["context_pack"]  # type: ignore
    
    # Build context from sources and notes
    context_data = await build_mixed_context(
        source_ids=context_pack.selected_sources,
        note_ids=context_pack.selected_notes,
        notebook_id=state["notebook_id"],
        max_tokens=context_pack.max_tokens,
        source_inclusion_level="full content and insights",
    )
    
    # Format context to plain text
    context_parts = []
    if context_data.get("sources"):
        for src in context_data["sources"]:
            if isinstance(src, dict):
                context_parts.append(f"Tài liệu: {src.get('title', '')}\nNội dung:\n{src.get('full_text', '')}")
    if context_data.get("notes"):
        for note in context_data["notes"]:
            if isinstance(note, dict):
                context_parts.append(f"Ghi chú: {note.get('title', '')}\nNội dung:\n{note.get('content', '')}")
                
    context_text = "\n\n---\n\n".join(context_parts)
    
    # Scan for privacy issues
    scan_report = scan_text_for_privacy(context_text)
    
    # Verify trust boundaries
    model_id = state.get("model_id")
    # Resolve actual model and its provider mode
    provider_mode = "local"
    if model_id:
        try:
            model_obj = await Model.get(model_id)
            if model_obj:
                provider_lower = model_obj.provider.lower().replace("-", "_")
                if provider_lower not in ("ollama", "openai_compatible"):
                    raise SecurityError("Cloud AI providers are disabled by local privacy policy.")
                provider_mode = "local"
        except SecurityError:
            raise
        except Exception:
            pass
            
    # Check if the provider mode of the model is allowed by the ContextPack config
    allowed_modes = context_pack.provider_allowed_modes or ["local"]
    if provider_mode not in allowed_modes:
        raise SecurityError(
            f"Chế độ bảo mật của mô hình ({provider_mode}) không được cho phép "
            f"bởi cấu hình gói ngữ cảnh (cho phép: {allowed_modes}). Chặn cuộc gọi AI để bảo vệ dữ liệu."
        )
        
    # If the text is unsafe (contains raw credentials) and the mode is external, block it!
    if not scan_report["safe"] and provider_mode == "external":
        raise SecurityError(
            "Phát hiện thông tin nhạy cảm (API Keys/Credentials) trong dữ liệu ngữ cảnh "
            "chuẩn bị gửi lên Cloud AI. Chốt chặn bảo mật (Privacy Gate) đã từ chối request này."
        )

    return {
        "context_text": context_text,
        "privacy_safe": scan_report["safe"],
        "privacy_warnings": scan_report["warnings"]
    }


DEFAULT_RECIPES = {
    "summarize": Transformation(
        name="summarize",
        title="Tóm tắt tài liệu nguồn",
        description="Tóm tắt nội dung tài liệu nguồn",
        prompt="Hãy tóm tắt đầy đủ và chi tiết các nội dung chính của tài liệu nguồn bằng tiếng Việt. Yêu cầu: 1) Viết theo dạng văn bản tự nhiên, mạch lạc, trực quan. 2) Bắt đầu ngay vào nội dung tóm tắt; tuyệt đối KHÔNG chèn các câu mở đầu thủ tục (như 'Dưới đây là...'), KHÔNG chèn các đường kẻ ngang '---' và KHÔNG sử dụng các tiêu đề khung như '# I. NỘI DUNG TỪ TÀI LIỆU NGUỒN' hay '# II. GỢI Ý BỔ SUNG TỪ AI'. 3) Đính kèm trích dẫn nguồn [Trích từ: Tên_tài_liệu] sau các thông tin trích xuất.",
        apply_default=True,
    ),
    "key-takeaways": Transformation(
        name="key-takeaways",
        title="Trích xuất ý chính",
        description="Rút ra các điểm cốt lõi",
        prompt="Hãy trích xuất danh sách các ý chính và kết luận cốt lõi từ tài liệu nguồn dưới dạng các gạch đầu dòng văn bản tự nhiên rõ ràng. Yêu cầu: 1) Bắt đầu ngay vào danh sách ý chính, không dùng câu mở đầu hay các tiêu đề khung hành chính. 2) Đính kèm nhãn nguồn [Trích từ: Tên_tài_liệu] cho mỗi ý chính.",
        apply_default=True,
    ),
    "study-guide": Transformation(
        name="study-guide",
        title="Tạo hướng dẫn học tập",
        description="Hướng dẫn ôn tập và câu hỏi",
        prompt="Dựa vào tài liệu nguồn, hãy soạn bộ hướng dẫn học tập (Study Guide) trình bày bằng văn bản tự nhiên gồm: 1) Lý thuyết chính kèm trích dẫn [Trích từ: Tên_tài_liệu], 2) Thuật ngữ quan trọng, 3) Các câu hỏi ôn tập chuyên môn. Bắt đầu trực tiếp vào các phần nội dung, không chèn các dòng phân cách '---' hay tiêu đề khung dạng '# I...', '# II...'.",
        apply_default=True,
    ),
    "faq": Transformation(
        name="faq",
        title="Tạo câu hỏi FAQ",
        description="Tạo các câu hỏi và trả lời thường gặp",
        prompt="Hãy lập danh sách các câu hỏi thường gặp (FAQ) và câu trả lời chi tiết dựa trên thông tin trong tài liệu nguồn. Yêu cầu: Trình bày dạng văn bản tự nhiên tự nhiên. Mỗi câu trả lời kèm dẫn chứng [Nguồn: Tên_tài_liệu]. Không dùng các câu mở đầu thủ tục hay tiêu đề khung.",
        apply_default=True,
    ),
    "podcast": Transformation(
        name="podcast",
        title="Kịch bản Podcast",
        description="Soạn thảo kịch bản podcast âm thanh",
        prompt="Hãy viết kịch bản hội thoại Podcast sinh động giữa 2 MC trao đổi và thảo luận sâu về kiến thức trong tài liệu nguồn này. Trình bày dạng lời thoại tự nhiên.",
        apply_default=True,
    ),
}

async def run_recipe(state: RecipeCoordinatorState, config: RunnableConfig) -> dict:
    recipe_id = state["recipe_id"]
    context_text = state["context_text"]
    model_id = state.get("model_id")
    
    transformation = None
    trans_id = recipe_id if ":" in recipe_id else f"transformation:{recipe_id}"
    results = await repo_query("SELECT * FROM transformation WHERE id = $id LIMIT 1;", {"id": trans_id})
    if results:
        transformation = Transformation(**results[0])

    if not transformation:
        slug = recipe_id.split(":")[-1].lower()
        transformation = DEFAULT_RECIPES.get(slug)

    if not transformation:
        results = await repo_query("SELECT * FROM transformation WHERE name = $id OR title = $id LIMIT 1;", {"id": recipe_id})
        if results:
            transformation = Transformation(**results[0])

    if not transformation:
        transformation = Transformation(
            name=recipe_id,
            title=recipe_id,
            description="Công thức AI tùy chỉnh",
            prompt=f"Hãy phân tích và xử lý tài liệu nguồn theo yêu cầu: {recipe_id}",
            apply_default=False,
        )
        
    # Set model_id in LangChain config if specified
    run_config = config.copy()
    if model_id:
        if "configurable" not in run_config:
            run_config["configurable"] = {}
        run_config["configurable"]["model_id"] = model_id
        
    try:
        # Invoke single transformation graph
        result = await transform_graph.ainvoke(
            {"input_text": context_text, "transformation": transformation},
            run_config
        )
        return {
            "output_text": result["output"]
        }
    except OpenNotebookError:
        raise
    except Exception as e:
        error_class, user_message = classify_error(e)
        raise error_class(user_message) from e


async def save_output_and_trace(state: RecipeCoordinatorState) -> dict:
    output_text = state["output_text"]
    recipe_id = state["recipe_id"]
    notebook_id = state["notebook_id"]
    context_pack: ContextPack = state["context_pack"]  # type: ignore
    
    transformation = None
    trans_id = recipe_id if ":" in recipe_id else f"transformation:{recipe_id}"
    results = await repo_query("SELECT * FROM transformation WHERE id = $id LIMIT 1;", {"id": trans_id})
    if results:
        transformation = Transformation(**results[0])

    if not transformation:
        slug = recipe_id.split(":")[-1].lower()
        transformation = DEFAULT_RECIPES.get(slug)

    title = f"{transformation.title if transformation else 'AI Recipe'} - Kết quả"
    
    # Save output as a new Note
    note = Note(
        title=title,
        content=output_text or "",
        created_by_model=state.get("model_id") or "default-model",
        privacy_mode="local" if state["privacy_safe"] else "warning"
    )
    await note.save()
    if notebook_id:
        await note.add_to_notebook(notebook_id)
    
    # Track the RecipeRun record
    input_ids = []
    if context_pack:
        input_ids.extend(context_pack.selected_sources)
        input_ids.extend(context_pack.selected_notes)
        
    recipe_run = RecipeRun(
        recipe_id=recipe_id,
        input_ids=input_ids,
        model_id=state.get("model_id") or "default-model",
        provider_mode="local" if state["privacy_safe"] else "warning",
        prompt_version="v1",
        output_note_id=note.id
    )
    await recipe_run.save()
    
    return {
        "output_note_id": note.id,
        "recipe_run_id": recipe_run.id
    }


# Compile workflow graph
workflow = StateGraph(RecipeCoordinatorState)

workflow.add_node("load_configuration", load_configuration)
workflow.add_node("build_context_and_verify", build_context_and_verify)
workflow.add_node("run_recipe", run_recipe)
workflow.add_node("save_output_and_trace", save_output_and_trace)

workflow.add_edge(START, "load_configuration")
workflow.add_edge("load_configuration", "build_context_and_verify")
workflow.add_edge("build_context_and_verify", "run_recipe")
workflow.add_edge("run_recipe", "save_output_and_trace")
workflow.add_edge("save_output_and_trace", END)

personal_agent_graph = workflow.compile()
