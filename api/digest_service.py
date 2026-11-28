import os
import re
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from loguru import logger

from my_notebook.database.repository import repo_query
from my_notebook.domain.notebook import Note
from my_notebook.ai.models import model_manager
from my_notebook.ai.provision import provision_langchain_model
from my_notebook.exceptions import ConfigurationError, SecurityError
from my_notebook.config import get_settings
from api.privacy_service import check_privacy_gate
from my_notebook.utils.privacy_scan import redact_text_for_privacy
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content

DIGEST_ORIGIN = "daily_digest"

# Try importing tiktoken wrapper if available
try:
    from my_notebook.utils.token_utils import count_tokens
except ImportError:
    def count_tokens(text: str) -> int:
        return len(text) // 4

def _model_identifier(model: Any) -> str:
    """Best-effort model label for trace metadata without depending on one SDK shape."""
    for attr in ("model", "model_name", "model_id", "deployment_name"):
        value = getattr(model, attr, None)
        if value:
            return str(value)
    return model.__class__.__name__

def _safe_error_message(error: Exception) -> str:
    redacted = redact_text_for_privacy(str(error))
    return redacted[:500]

async def _record_digest_log(
    *,
    status: str,
    tokens_used: int,
    note_id: Optional[str] = None,
    provider_mode: Optional[str] = None,
    error: Optional[Exception] = None,
) -> None:
    try:
        await repo_query(
            """
            CREATE digest_log SET
                note_id = $note_id,
                tokens_used = $tokens,
                status = $status,
                error_type = $error_type,
                error_message = $error_message,
                provider_mode = $provider_mode,
                created = time::now();
            """,
            {
                "note_id": note_id,
                "tokens": tokens_used,
                "status": status,
                "error_type": type(error).__name__ if error else None,
                "error_message": _safe_error_message(error) if error else None,
                "provider_mode": provider_mode,
            }
        )
    except Exception as log_error:
        logger.warning(f"Failed to save digest log: {log_error}")

async def _fetch_digest_inputs() -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    time_limit = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    sources = await repo_query(
        "SELECT * FROM source WHERE updated >= $time_limit AND status != 'archived';",
        {"time_limit": time_limit}
    )
    notes = await repo_query(
        "SELECT * FROM note WHERE updated >= $time_limit AND note_type != 'insight';",
        {"time_limit": time_limit}
    )

    if sources or notes:
        return sources, notes

    logger.info("No new items in past 24 hours. Falling back to the latest 5 items.")
    sources = await repo_query(
        "SELECT * FROM source WHERE status != 'archived' ORDER BY updated DESC LIMIT 5;"
    )
    notes = await repo_query(
        "SELECT * FROM note WHERE note_type != 'insight' ORDER BY updated DESC LIMIT 5;"
    )

    if not sources and not notes:
        raise ValueError(
            "Không có tài liệu hoặc ghi chú nào trong hệ thống để tổng hợp Daily Digest. "
            "Vui lòng thêm dữ liệu trước."
        )

    return sources, notes

def _build_prompt_contexts(
    sources: List[Dict[str, Any]],
    notes: List[Dict[str, Any]],
) -> tuple[str, str, List[str]]:
    sources_context = ""
    linked_ids = []
    if sources:
        for idx, src in enumerate(sources):
            title = src.get("title") or "Tài liệu không tên"
            full_text = src.get("full_text") or ""
            snippet = full_text[:1000] if full_text else "Không có nội dung"
            sources_context += f"- **[{idx+1}] {title}**:\n{snippet}\n\n"
            if src.get("id"):
                linked_ids.append(str(src.get("id")))
    else:
        sources_context = "(Không có tài liệu mới nào)\n"

    notes_context = ""
    if notes:
        for idx, nt in enumerate(notes):
            title = nt.get("title") or "Ghi chú không tên"
            content = nt.get("content") or ""
            snippet = content[:1000] if content else "Không có nội dung"
            notes_context += f"- **[{idx+1}] {title}**:\n{snippet}\n\n"
    else:
        notes_context = "(Không có ghi chú mới nào)\n"

    return sources_context, notes_context, linked_ids

def _load_prompt_templates() -> tuple[str, str]:
    system_path = "prompts/digest/system.txt"
    human_path = "prompts/digest/human.txt"

    if os.path.exists(system_path):
        with open(system_path, "r", encoding="utf-8") as f:
            system_prompt = f.read()
    else:
        system_prompt = "Bạn là biên tập viên tri thức, hãy tổng hợp các tài liệu sau thành Daily Digest."

    if os.path.exists(human_path):
        with open(human_path, "r", encoding="utf-8") as f:
            human_template = f.read()
    else:
        human_template = "Sources:\n{sources_context}\nNotes:\n{notes_context}"

    return system_prompt, human_template

async def _check_digest_privacy_gate(
    *,
    provider_mode: str,
    sources_context: str,
    notes_context: str,
    linked_ids: List[str],
) -> None:
    context_text = sources_context + "\n\n" + notes_context
    privacy_gate_result = await check_privacy_gate(
        provider_mode=provider_mode,
        text=context_text,
        allowed_provider_modes=["local", "private-lan"],
        destination=DIGEST_ORIGIN,
        context_items=linked_ids
    )

    if privacy_gate_result.get("status") == "REJECT_REVIEW_REQUIRED":
        raise SecurityError(
            "Phát hiện thông tin nhạy cảm (API Keys/Credentials) trong dữ liệu ngữ cảnh "
            "chuẩn bị tạo Daily Digest. Chốt chặn bảo mật (Privacy Gate) đã từ chối request này."
        )

def _to_langchain_chat_model(model: Any) -> Any:
    """Adapt the Esperanto language-model wrapper to LangChain's chat interface."""
    if callable(getattr(model, "ainvoke", None)) and not hasattr(model, "to_langchain"):
        return model

    convert = getattr(model, "to_langchain", None)
    if callable(convert):
        langchain_model = convert()
        if callable(getattr(langchain_model, "ainvoke", None)):
            return langchain_model
        inner_model = getattr(langchain_model, "model", None) or getattr(langchain_model, "lc_model", None)
        if inner_model and callable(getattr(inner_model, "ainvoke", None)):
            return inner_model

    if callable(getattr(model, "ainvoke", None)):
        return model

    raise ConfigurationError("Mô hình Daily Digest đã cấu hình không hỗ trợ gọi bất đồng bộ ainvoke.")


async def _get_digest_model(content: str = "") -> Any:
    """Get the provisioned LangChain Chat model for Daily Digest generation."""
    model = await model_manager.get_default_model("chat")
    if not model:
        model = await model_manager.get_default_model("transformation")
    if not model:
        raise ConfigurationError(
            "Không tìm thấy mô hình AI mặc định được cấu hình. "
            "Vui lòng thiết lập mô hình mặc định trong Cài đặt."
        )
    return _to_langchain_chat_model(model)

async def _generate_digest_content(
    *,
    model: Any,
    system_prompt: str,
    human_prompt: str,
) -> str:
    from langchain_core.messages import SystemMessage, HumanMessage
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=human_prompt)
    ]

    try:
        response = await model.ainvoke(messages)
        raw_content = extract_text_content(response.content)
        digest_content = clean_thinking_content(raw_content)

        return digest_content
    except Exception as e:
        logger.error(f"AI generation failed: {e}")
        raise RuntimeError(f"Lỗi khi gọi mô hình AI để tạo Daily Digest: {str(e)}") from e

async def generate_daily_digest() -> Note:
    """
    Retrieve new Sources and Notes from the past 24 hours,
    summarize them using the configured AI Chat model,
    save the summary as a new Note, and log the execution.
    """
    logger.info("Starting Daily Digest generation...")
    tokens_used = 0
    provider_mode: Optional[str] = None
    
    try:
        sources, notes = await _fetch_digest_inputs()
        sources_context, notes_context, linked_ids = _build_prompt_contexts(sources, notes)
        system_prompt, human_template = _load_prompt_templates()

        settings = get_settings()
        provider_mode = settings.provider_mode or "local"
        
        if provider_mode == "external" and not settings.allow_external_providers:
            raise SecurityError(
                "Nhà cung cấp đám mây (external provider) đã bị vô hiệu hóa hoàn toàn bởi chính sách bảo mật cục bộ."
            )

        await _check_digest_privacy_gate(
            provider_mode=provider_mode,
            sources_context=sources_context,
            notes_context=notes_context,
            linked_ids=linked_ids,
        )

        sources_context_clean = redact_text_for_privacy(sources_context)
        notes_context_clean = redact_text_for_privacy(notes_context)
        
        human_prompt = human_template.format(
            sources_context=sources_context_clean,
            notes_context=notes_context_clean
        )
        
        model = await _get_digest_model(human_prompt)
        tokens_used = count_tokens(system_prompt + human_prompt)
        logger.info(f"Sending request to AI model (approx. {tokens_used} tokens)...")

        digest_content = await _generate_digest_content(
            model=model,
            system_prompt=system_prompt,
            human_prompt=human_prompt,
        )

        today_str = datetime.now().strftime("%d/%m/%Y")
        digest_note = Note(
            title=f"Daily Digest - {today_str}",
            content=digest_content,
            note_type="insight",
            origin=DIGEST_ORIGIN,
            privacy_mode="local",
            linked_source_ids=linked_ids,
            created_by_model=_model_identifier(model),
        )
        await digest_note.save() # This triggers vector embedding generation in background
        
        # 8. Log the digest generation
        await _record_digest_log(
            status="success",
            note_id=digest_note.id,
            tokens_used=tokens_used,
            provider_mode=provider_mode,
        )
            
        logger.info(f"Successfully generated Daily Digest note: {digest_note.id}")
        return digest_note
    except Exception as e:
        await _record_digest_log(
            status="failed",
            tokens_used=tokens_used,
            provider_mode=provider_mode,
            error=e,
        )
        raise

async def get_latest_digest() -> Optional[Note]:
    """Retrieve the latest Daily Digest note."""
    try:
        result = await repo_query(
            "SELECT * FROM note WHERE note_type = 'insight' AND origin = 'daily_digest' ORDER BY updated DESC LIMIT 1;"
        )
        if result:
            return Note(**result[0])
    except Exception as e:
        logger.error(f"Failed to fetch latest digest: {e}")
    return None

async def format_digest_response(note: Note) -> Dict[str, Any]:
    """Format a Note object to the structured JSON response expected by the frontend."""
    content = note.content or ""
    open_questions = []
    todo_next = []
    
    lines = content.split("\n")
    current_section = ""
    for line in lines:
        trimmed = line.strip()
        if trimmed.startswith("###") or trimmed.startswith("##") or trimmed.startswith("#"):
            lower = trimmed.lower()
            if "câu hỏi" in lower or "question" in lower:
                current_section = "questions"
            elif "hành động" in lower or "todo" in lower or "việc cần" in lower or "tiếp theo" in lower:
                current_section = "todos"
            else:
                current_section = ""
            continue
        
        if current_section == "questions" and (trimmed.startswith("-") or trimmed.startswith("*") or re.match(r"^\d+\.", trimmed)):
            clean_line = re.sub(r"^[-*]\s*", "", trimmed)
            clean_line = re.sub(r"^\d+\.\s*", "", clean_line)
            if clean_line:
                open_questions.append(clean_line)
        elif current_section == "todos" and (trimmed.startswith("-") or trimmed.startswith("*") or re.match(r"^\d+\.", trimmed)):
            clean_line = re.sub(r"^[-*]\s*", "", trimmed)
            clean_line = re.sub(r"^\d+\.\s*", "", clean_line)
            if clean_line:
                todo_next.append(clean_line)
                
    # Fallbacks to keep UI neat
    if not open_questions:
        open_questions = ["Làm thế nào để áp dụng tốt nhất các kiến thức đã học hôm nay?"]
    if not todo_next:
        todo_next = ["Đọc lại các tài liệu được tổng hợp và ghi chép sâu hơn."]
        
    # Fetch details of linked sources
    sources_in_digest = []
    if note.linked_source_ids:
        for src_id in note.linked_source_ids:
            try:
                from my_notebook.domain.notebook import Source
                src = await Source.get(src_id)
                if src:
                    sources_in_digest.append({
                        "id": src.id,
                        "title": src.title or "Tài liệu không tên",
                        "type": src.source_type or "text"
                    })
            except Exception:
                pass
                
    return {
        "id": note.id,
        "title": note.title or "Daily Digest",
        "date": note.created.isoformat().split("T")[0] if note.created else datetime.now().isoformat().split("T")[0],
        "content": content,
        "sourcesInDigest": sources_in_digest,
        "notesInDigest": [],
        "openQuestions": open_questions,
        "todoNext": todo_next,
        "createdAt": note.created.isoformat() if note.created else datetime.now().isoformat()
    }

async def get_daily_summary() -> Dict[str, Any]:
    """Retrieve daily ingest activity summary from the past 24 hours."""
    time_limit = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    
    sources = await repo_query(
        "SELECT id, title, updated, source_type FROM source WHERE updated >= $time_limit AND status != 'archived' ORDER BY updated DESC;",
        {"time_limit": time_limit}
    )
    notes = await repo_query(
        "SELECT id, title, updated FROM note WHERE updated >= $time_limit AND note_type != 'insight' ORDER BY updated DESC;",
        {"time_limit": time_limit}
    )
    
    recent_sources = []
    for s in sources[:3]:
        time_str = "00:00"
        try:
            dt = datetime.fromisoformat(s["updated"].replace("Z", "+00:00"))
            time_str = dt.strftime("%H:%M")
        except Exception:
            pass
        recent_sources.append({
            "id": s["id"],
            "title": s.get("title") or "Tài liệu không tên",
            "time": time_str
        })
        
    recent_notes = []
    for n in notes[:3]:
        time_str = "00:00"
        try:
            dt = datetime.fromisoformat(n["updated"].replace("Z", "+00:00"))
            time_str = dt.strftime("%H:%M")
        except Exception:
            pass
        recent_notes.append({
            "id": n["id"],
            "title": n.get("title") or "Ghi chú không tên",
            "time": time_str
        })
        
    return {
        "sourcesCount": len(sources),
        "notesCount": len(notes),
        "recentSources": recent_sources,
        "recentNotes": recent_notes
    }
