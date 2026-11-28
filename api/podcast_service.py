"""
api/podcast_service.py
-----------------------
Dịch vụ tạo Podcast và tổng hợp âm thanh đa người đọc (TTS):
1. create_podcast_episode: Khởi tạo bản ghi Episode podcast và phát tiến trình tạo nội dung chạy nền.
2. generate_podcast_content_task (Background Task): Quét bảo mật Privacy Gate -> Sinh Outline JSON -> Sinh Kịch bản thoại Multi-speaker Transcript JSON.
3. generate_episode_audio: Gọi Gemini Text-To-Speech (Google TTS preview model) tổng hợp kịch bản thoại thành tệp âm thanh WAV đa giọng đọc (Kore, Puck, Fenrir...).
4. get_episode_audio_file: Trả về tệp âm thanh WAV dạng FileResponse cho client.
"""

import os
import re
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from esperanto import AIFactory
from loguru import logger
from fastapi.responses import FileResponse

from my_notebook.database.repository import repo_query, ensure_record_id
from my_notebook.domain.notebook import Notebook, Note, Source
from my_notebook.domain.podcast import SpeakerProfile, EpisodeProfile, Episode
from my_notebook.ai.models import model_manager
from my_notebook.ai.provision import provision_langchain_model
from my_notebook.ai.key_provider import provision_provider_keys
from my_notebook.exceptions import ConfigurationError, SecurityError
from ai_prompter import Prompter
from my_notebook.utils.text_utils import clean_thinking_content, extract_text_content
from my_notebook.utils.privacy_scan import redact_text_for_privacy, scan_text_for_privacy
from api.context_pack_service import get_context_pack_detail

DATA_FOLDER = "./data"
PODCASTS_FOLDER = f"{DATA_FOLDER}/podcasts"
os.makedirs(PODCASTS_FOLDER, exist_ok=True)
GOOGLE_TTS_MODEL = os.getenv(
    "MY_NOTEBOOK_GOOGLE_TTS_MODEL", "gemini-3.1-flash-tts-preview"
)
_DEFAULT_GOOGLE_VOICES = ("Kore", "Puck")
_OUTLINE_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "segments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "size": {"type": "string"},
                },
                "required": ["name", "description"],
            },
        }
    },
    "required": ["segments"],
}
_TRANSCRIPT_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "transcript": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "speaker": {"type": "string"},
                    "dialogue": {"type": "string"},
                },
                "required": ["speaker", "dialogue"],
            },
        }
    },
    "required": ["transcript"],
}

_PODCAST_FAILURE_MESSAGES = {
    "load_episode": "Không thể tải tập podcast. Hãy tạo lại tập mới.",
    "build_context": "Không thể tải ngữ cảnh cho podcast. Hãy kiểm tra notebook đã chọn.",
    "load_outline_model": "Không thể tải mô hình AI để sinh outline. Hãy kiểm tra cấu hình mô hình.",
    "generate_outline": "Mô hình AI không thể sinh outline. Hãy thử lại hoặc chọn mô hình khác.",
    "parse_outline": "Outline AI không đúng định dạng JSON. Hãy thử lại hoặc chọn mô hình khác.",
    "load_transcript_model": "Không thể tải mô hình AI để sinh kịch bản. Hãy kiểm tra cấu hình mô hình.",
    "generate_transcript": "Mô hình AI không thể sinh kịch bản thoại. Hãy thử lại hoặc chọn mô hình khác.",
    "parse_transcript": "Kịch bản AI không đúng định dạng JSON. Hãy thử lại hoặc chọn mô hình khác.",
    "save": "Không thể lưu kịch bản podcast. Hãy thử lại.",
}


class PodcastJsonParseError(ValueError):
    """The provider answered, but its payload did not satisfy the JSON contract."""


def _podcast_failure_message(stage: str) -> str:
    """Return a stable UI error without exposing model output or provider details."""
    return "Lỗi sinh nội dung: " + _PODCAST_FAILURE_MESSAGES.get(
        stage, "Tiến trình podcast gặp lỗi không xác định. Hãy thử lại."
    )


def _google_json_response_options(
    chat_model: Any, response_schema: dict[str, Any]
) -> dict[str, Any]:
    """Use Google structured output without changing local-model invocation."""
    if type(chat_model).__module__.startswith("langchain_google_genai"):
        return {
            "response_mime_type": "application/json",
            "response_schema": response_schema,
        }
    return {}


def _podcast_structured_chat_model(
    chat_model: Any, response_schema: dict[str, Any]
) -> tuple[Any, dict[str, Any]]:
    with_structured_output = getattr(chat_model, "with_structured_output", None)
    if callable(with_structured_output):
        try:
            return with_structured_output(response_schema, method="json_schema"), {}
        except (TypeError, ValueError):
            pass
    return chat_model, _google_json_response_options(chat_model, response_schema)

def repair_truncated_json(text: str) -> str:
    """Tự động sửa lỗi chuỗi JSON bị ngắt hoặc thiếu dấu ngoặc đóng do chạm giới hạn token của LLM.
    
    Cơ chế thực thi (Mechanisms):
    - [L129-L133]: Thử parse JSON gốc qua json.loads(); nếu hợp lệ thì trả về ngay.
    - [L135-L148]: Duyệt ký tự đóng dấu ngoặc kép '"' nếu chuỗi đang bị dở dở trong string.
    - [L149-L171]: Sử dụng ngăn xếp (Stack) cân bằng các dấu ngoặc '{', '[' chưa đóng và bổ sung dấu '}', ']' ở cuối chuỗi.
    """
    text = text.strip()
    if not text:
        return text
    try:
        json.loads(text)
        return text
    except json.JSONDecodeError:
        pass

    in_string = False
    escape = False
    for char in text:
        if escape:
            escape = False
        elif char == "\\":
            escape = True
        elif char == "\"":
            in_string = not in_string

    repaired = text
    if in_string:
        repaired += "\""

    stack = []
    in_str = False
    esc = False
    for char in repaired:
        if esc:
            esc = False
        elif char == "\\":
            esc = True
        elif char == "\"":
            in_str = not in_str
        elif not in_str:
            if char in "{[":
                stack.append(char)
            elif char in "}]":
                if stack:
                    stack.pop()

    for bracket in reversed(stack):
        if bracket == "{":
            repaired += "}"
        elif bracket == "[":
            repaired += "]"

    return repaired


def parse_llm_json(content: Any) -> Any:
    """Tự động bóc tách và trích xuất khối JSON từ phản hồi AI (kể cả khi bị lẫn thẻ markdown hoặc thẻ suy luận <think>).
    
    Cơ chế thực thi (Mechanisms):
    - [L189-L191]: Sử dụng clean_thinking_content() lọc bỏ thẻ suy luận `<think>` của DeepSeek/Qwen.
    - [L190-L198]: Tìm kiếm các khối mã ```json ... ``` bằng Regex và thử decode JSON.
    - [L200-L216]: Nếu thất bại, sử dụng JSONDecoder.raw_decode() để quét từ vị trí ngoặc '{' hoặc '[' đầu tiên.
    """
    if isinstance(content, dict):
        return content

    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            for key in ("json", "input", "data"):
                native_value = part.get(key)
                if isinstance(native_value, dict):
                    return native_value

    text_clean = clean_thinking_content(extract_text_content(content)).strip()
    fenced_blocks = re.findall(r"```(?:json)?\s*(.*?)\s*```", text_clean, re.DOTALL)
    candidates = [*fenced_blocks, text_clean]
    decoder = json.JSONDecoder()

    for candidate in candidates:
        candidate = candidate.strip()
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

        repaired_cand = repair_truncated_json(candidate)
        try:
            return json.loads(repaired_cand)
        except json.JSONDecodeError:
            pass

        for index, character in enumerate(candidate):
            if character not in "{[":
                continue
            try:
                value, _end = decoder.raw_decode(candidate[index:])
                return value
            except json.JSONDecodeError:
                continue

    logger.error("Podcast model returned invalid JSON response")
    raise ValueError("Mô hình AI không trả về JSON hợp lệ.")


def _normalize_podcast_json_payload(
    parsed: Any, expected_key: str
) -> dict[str, list[Any]] | None:
    if isinstance(parsed, dict) and isinstance(parsed.get(expected_key), list):
        return {expected_key: parsed[expected_key]}

    if isinstance(parsed, list):
        return {expected_key: parsed}

    if not isinstance(parsed, dict):
        return None

    nested_candidates: list[Any] = []
    for key in ("outline", "transcript", "result", "response", "data"):
        if key in parsed:
            nested_candidates.append(parsed.get(key))
    nested_candidates.extend(parsed.values())

    for candidate in nested_candidates:
        if isinstance(candidate, dict) and isinstance(candidate.get(expected_key), list):
            return {expected_key: candidate[expected_key]}

    return None


def _to_langchain_chat_model(model: Any) -> Any:
    """Adapt the Esperanto language-model wrapper to LangChain's chat interface."""
    if callable(getattr(model, "ainvoke", None)):
        return model

    convert = getattr(model, "to_langchain", None)
    if not callable(convert):
        raise ConfigurationError("Mô hình podcast không tương thích với LangChain.")

    langchain_model = convert()
    if not callable(getattr(langchain_model, "ainvoke", None)):
        raise ConfigurationError("Mô hình podcast không hỗ trợ lời gọi bất đồng bộ.")
    return langchain_model


def _podcast_json_object(content: Any, expected_key: str) -> dict[str, Any]:
    parsed = parse_llm_json(content)
    normalized = _normalize_podcast_json_payload(parsed, expected_key)
    if normalized is None:
        raise ValueError(f"JSON podcast thiếu trường '{expected_key}' hợp lệ.")

    required_fields = (
        ("name", "description") if expected_key == "segments" else ("speaker", "dialogue")
    )
    for index, item in enumerate(normalized[expected_key]):
        if not isinstance(item, dict):
            raise ValueError(f"JSON podcast có mục {expected_key}[{index}] không hợp lệ.")
        for field in required_fields:
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"JSON podcast thiếu trường '{field}' hợp lệ tại {expected_key}[{index}]."
                )
    return normalized


async def _invoke_podcast_json(
    chat_model: Any,
    messages: list[Any],
    response_schema: dict[str, Any],
    expected_key: str,
) -> dict[str, Any]:
    from langchain_core.messages import HumanMessage

    invoke_model, invoke_kwargs = _podcast_structured_chat_model(
        chat_model, response_schema
    )
    current_messages = list(messages)
    for attempt in range(2):
        response = await invoke_model.ainvoke(current_messages, **invoke_kwargs)
        response_content = response.content if hasattr(response, "content") else response
        try:
            return _podcast_json_object(response_content, expected_key)
        except ValueError as error:
            if attempt == 1:
                raise PodcastJsonParseError(
                    f"Podcast response is not valid JSON for '{expected_key}'."
                ) from error

            logger.warning(
                "Podcast JSON response did not match schema; retrying once "
                "for key {} (model_type={}, response_type={})",
                expected_key,
                type(chat_model).__name__,
                type(response_content).__name__,
            )

            current_messages = [
                *current_messages,
                HumanMessage(
                    content=(
                        "Phản hồi ngay trước chưa đúng JSON hợp lệ. "
                        f"Hãy trả về lại duy nhất một object JSON hợp lệ với khóa gốc '{expected_key}'. "
                        "Không markdown, không giải thích, không <think>.\n\n"
                        "JSON schema bắt buộc:\n"
                        f"{json.dumps(response_schema, ensure_ascii=False)}"
                    )
                ),
            ]


def _format_transcript_for_tts(dialogues: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for entry in dialogues:
        speaker = str(entry.get("speaker") or "Người dẫn").strip()
        dialogue = str(entry.get("dialogue") or "").strip()
        if dialogue:
            lines.append(f"{speaker}: {dialogue}")
    if not lines:
        raise ValueError("Kịch bản thoại không có lời thoại hợp lệ.")
    return (
        "TTS the following podcast transcript exactly. Do not read this instruction aloud.\n\n"
        "### TRANSCRIPT\n"
        + "\n".join(lines)
    )


_VALID_GOOGLE_VOICES = {"Puck", "Charon", "Kore", "Fenrir", "Aoede"}

def _normalize_dialogues_and_speaker_configs(
    dialogues: list[dict[str, Any]], speaker_profile: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    profile_speakers = [
        str(speaker.get("name")).strip()
        for speaker in speaker_profile.get("speakers", [])
        if speaker.get("name")
    ]
    
    speaker_voices = {
        str(speaker.get("name")).strip(): str(speaker.get("voice_id") or "")
        for speaker in speaker_profile.get("speakers", [])
        if speaker.get("name")
    }

    raw_names = list(
        dict.fromkeys(
            str(entry.get("speaker") or "Người dẫn").strip()
            for entry in dialogues
            if str(entry.get("dialogue") or "").strip()
        )
    )

    primary_names: list[str] = []
    for p_name in profile_speakers:
        if p_name not in primary_names:
            primary_names.append(p_name)
        if len(primary_names) == 2:
            break

    for r_name in raw_names:
        if r_name not in primary_names:
            primary_names.append(r_name)
        if len(primary_names) == 2:
            break

    if not primary_names:
        primary_names = ["Người dẫn 1", "Người dẫn 2"]

    speaker_map: dict[str, str] = {}
    for idx, r_name in enumerate(raw_names):
        if r_name in primary_names:
            speaker_map[r_name] = r_name
        else:
            speaker_map[r_name] = primary_names[idx % len(primary_names)]

    normalized_dialogues = []
    for entry in dialogues:
        orig_speaker = str(entry.get("speaker") or "Người dẫn").strip()
        mapped_speaker = speaker_map.get(orig_speaker, primary_names[0])
        dialogue_text = str(entry.get("dialogue") or "").strip()
        if dialogue_text:
            normalized_dialogues.append({
                "speaker": mapped_speaker,
                "dialogue": dialogue_text
            })

    speaker_configs = []
    used_primary = list(dict.fromkeys(entry["speaker"] for entry in normalized_dialogues))[:2]
    
    for index, name in enumerate(used_primary):
        voice = speaker_voices.get(name)
        if not voice or voice not in _VALID_GOOGLE_VOICES:
            voice = _DEFAULT_GOOGLE_VOICES[index % len(_DEFAULT_GOOGLE_VOICES)]
        speaker_configs.append({"speaker": name, "voice": voice})

    return normalized_dialogues, speaker_configs


async def _build_podcast_context(
    context_pack_id: Optional[str], notebook_id: Optional[str]
) -> str:
    """Load full source and note contents from an explicit context pack or notebook."""
    source_ids: list[str] = []
    note_ids: list[str] = []

    if context_pack_id:
        pack_detail = await get_context_pack_detail(context_pack_id)
        source_ids.extend(pack_detail.get("selected_sources", []))
        note_ids.extend(pack_detail.get("selected_notes", []))

    if notebook_id:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise ValueError("Notebook được chọn không tồn tại.")
        source_ids.extend(str(source.id) for source in await notebook.get_sources())
        note_ids.extend(str(note.id) for note in await notebook.get_notes())

    texts: list[str] = []
    for source_id in dict.fromkeys(source_ids):
        source = await Source.get(source_id)
        if source and source.full_text:
            texts.append(source.full_text)
    for note_id in dict.fromkeys(note_ids):
        note = await Note.get(note_id)
        if note and note.content:
            texts.append(note.content)

    return "\n\n".join(texts) or "Không có tài liệu ngữ cảnh."

async def get_podcast_profiles() -> Dict[str, List[Dict[str, Any]]]:
    """Retrieve all speaker profiles and episode profiles from database."""
    ep_profiles = await repo_query("SELECT * FROM episode_profile;")
    sp_profiles = await repo_query("SELECT * FROM speaker_profile;")
    
    # If DB is empty, migrate profiles from migration 008 manually as fallback
    if not ep_profiles or not sp_profiles:
        logger.warning("Podcast profiles are empty. Please check if migrations ran successfully.")
        
    return {
        "episode_profiles": ep_profiles or [],
        "speaker_profiles": sp_profiles or []
    }

async def list_episodes() -> List[Dict[str, Any]]:
    """List all podcast episodes created in the database."""
    episodes = await repo_query("SELECT * FROM episode ORDER BY updated DESC;")
    return episodes or []

async def get_episode_detail(episode_id: str) -> Dict[str, Any]:
    """Get detailed information of a single episode."""
    # Ensure ID is record ID format
    record_id = ensure_record_id(episode_id)
    result = await repo_query("SELECT * FROM $id;", {"id": record_id})
    if not result:
        raise ValueError(f"Episode with ID {episode_id} not found.")
    return result[0]

async def create_podcast_episode(
    profile_id: str,
    briefing: Optional[str] = None,
    context_pack_id: Optional[str] = None,
    notebook_id: Optional[str] = None,
) -> Episode:
    """
    Create a new Episode record in the database,
    and launch a background task to generate outline & transcript via LLM.
    """
    logger.info(f"Creating podcast episode with profile {profile_id}")
    
    # 1. Fetch EpisodeProfile and SpeakerProfile from DB
    ep_profile_record = ensure_record_id(profile_id)
    ep_profile_res = await repo_query("SELECT * FROM $id;", {"id": ep_profile_record})
    if not ep_profile_res:
        raise ValueError(f"Episode profile {profile_id} not found")
    ep_profile = ep_profile_res[0]
    
    sp_config_name = ep_profile.get("speaker_config")
    sp_profile_res = await repo_query(
        "SELECT * FROM speaker_profile WHERE name = $name LIMIT 1;",
        {"name": sp_config_name}
    )
    if not sp_profile_res:
        raise ValueError(f"Speaker profile '{sp_config_name}' configured in episode profile not found")
    sp_profile = sp_profile_res[0]
    
    # 2. Prepare briefing
    final_briefing = briefing or ep_profile.get("default_briefing") or "Discuss the provided context."
    
    # 3. Create Episode record
    today_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    episode = Episode(
        name=f"Podcast - {ep_profile.get('name')} - {today_str}",
        briefing=final_briefing,
        episode_profile=ep_profile,
        speaker_profile=sp_profile,
        command=None,
        content="Đang khởi tạo...",
        audio_file=None
    )
    await episode.save()
    
    # 4. Launch background task for LLM outline & transcript generation
    # We pass the ID string to avoid passing thread-unsafe database objects
    asyncio.create_task(
        generate_podcast_content_task(episode.id, context_pack_id, notebook_id)
    )
    
    return episode

async def generate_podcast_content_task(
    episode_id: str,
    context_pack_id: Optional[str],
    notebook_id: Optional[str] = None,
) -> None:
    """Background task to generate outline & transcript for the episode."""
    logger.info(f"Starting background generation task for episode {episode_id}...")

    record_id = None
    stage = "load_episode"
    try:
        # 1. Load Episode
        record_id = ensure_record_id(episode_id)
        episode_res = await repo_query("SELECT * FROM $id;", {"id": record_id})
        if not episode_res:
            logger.error(f"Background task failed: Episode {episode_id} not found")
            return
        ep_data = episode_res[0]
        
        ep_profile = ep_data.get("episode_profile", {})
        sp_profile = ep_data.get("speaker_profile", {})
        briefing = ep_data.get("briefing", "")
        
        # 2. Build context pack text
        context_text = "Không có tài liệu ngữ cảnh."
        if context_pack_id or notebook_id:
            stage = "build_context"
            context_text = await _build_podcast_context(context_pack_id, notebook_id)
                
        # 3. Privacy Gate: scan & redact context and briefing
        context_text_clean = redact_text_for_privacy(context_text)
        briefing_clean = redact_text_for_privacy(briefing)
        
        # 4. Get AI model for outline
        # We check outline_llm from profile first, then fallback to default chat model
        model_id = ep_profile.get("outline_llm")
        stage = "load_outline_model"
        outline_chat_model = await provision_langchain_model(
            content=context_text_clean,
            model_id=str(model_id) if model_id else None,
            default_type="chat",
            max_tokens=8192
        )
            
        # 5. Generate Outline
        num_segments = ep_profile.get("num_segments", 5)
        speakers_list = sp_profile.get("speakers", [])
        
        outline_prompter = Prompter(prompt_template="podcast/outline")
        outline_prompt = outline_prompter.render(data={
            "briefing": briefing_clean,
            "context": context_text_clean,
            "speakers": speakers_list,
            "num_segments": num_segments,
            "format_instructions": "" # handled by template or parser
        })
        
        logger.info(f"Generating outline for episode {episode_id}...")
        from langchain_core.messages import SystemMessage, HumanMessage
        
        # We separate prompt into System & Human messages
        # Outline template is system instructions. We will wrap it.
        stage = "generate_outline"
        try:
            outline_json = await _invoke_podcast_json(
                outline_chat_model,
                [
                    SystemMessage(content=outline_prompt),
                    HumanMessage(
                        content="Tạo outline podcast ngay bây giờ. Chỉ trả về JSON theo schema đã yêu cầu."
                    ),
                ],
                _OUTLINE_RESPONSE_SCHEMA,
                "segments",
            )
        except PodcastJsonParseError:
            stage = "parse_outline"
            raise
        segments = outline_json["segments"]
        if not segments or not all(isinstance(segment, dict) for segment in segments):
            raise ValueError("Outline podcast không có phân đoạn.")
        logger.info(f"Successfully generated outline with {len(segments)} segments.")
        
        # Save outline to DB
        await repo_query(
            "UPDATE $id SET outline = $outline, content = 'Đang sinh kịch bản thoại...';",
            {"id": record_id, "outline": outline_json}
        )
        
        # 6. Generate Transcript for each segment
        stage = "load_transcript_model"
        transcript_model_id = ep_profile.get("transcript_llm")
        transcript_chat_model = await provision_langchain_model(
            content=context_text_clean,
            model_id=str(transcript_model_id) if transcript_model_id else None,
            default_type="chat",
            max_tokens=8192
        )
        full_transcript = []
        speaker_names = [sp.get("name") for sp in speakers_list]
        
        for idx, segment in enumerate(segments):
            logger.info(f"Generating transcript segment {idx+1}/{len(segments)}: {segment.get('name')}...")
            
            # Update episode status
            stage = "save"
            await repo_query(
                "UPDATE $id SET content = $progress;",
                {"id": record_id, "progress": f"Đang sinh phân đoạn {idx+1}/{len(segments)}: {segment.get('name')}..."}
            )
            
            transcript_prompter = Prompter(prompt_template="podcast/transcript")
            transcript_prompt = transcript_prompter.render(data={
                "briefing": briefing_clean,
                "context": context_text_clean,
                "speakers": speakers_list,
                "outline": json.dumps(outline_json, ensure_ascii=False),
                "transcript": json.dumps({"transcript": full_transcript}, ensure_ascii=False) if full_transcript else None,
                "is_final": (idx == len(segments) - 1),
                "segment": json.dumps(segment, ensure_ascii=False),
                "speaker_names": speaker_names,
                "turns": 4,
                "format_instructions": ""
            })
            
            stage = "generate_transcript"
            try:
                segment_data = await _invoke_podcast_json(
                    transcript_chat_model,
                    [
                        SystemMessage(content=transcript_prompt),
                        HumanMessage(
                            content="Tạo kịch bản cho phân đoạn này ngay bây giờ. Chỉ trả về JSON theo schema đã yêu cầu."
                        ),
                    ],
                    _TRANSCRIPT_RESPONSE_SCHEMA,
                    "transcript",
                )
            except PodcastJsonParseError:
                stage = "parse_transcript"
                raise
            segment_dialogues = segment_data["transcript"]
            if not all(isinstance(entry, dict) for entry in segment_dialogues):
                raise ValueError("Kịch bản podcast có lời thoại không hợp lệ.")
            full_transcript.extend(segment_dialogues)
            
            # Save partial transcript
            stage = "save"
            await repo_query(
                "UPDATE $id SET transcript = $transcript;",
                {"id": record_id, "transcript": {"transcript": full_transcript}}
            )
            
        # 7. Merge transcript into final markdown content
        markdown_content = ""
        for entry in full_transcript:
            speaker = entry.get("speaker") or "Người dẫn"
            dialogue = entry.get("dialogue") or ""
            markdown_content += f"**{speaker}**: {dialogue}\n\n"
            
        # Update episode complete
        stage = "save"
        await repo_query(
            "UPDATE $id SET content = $content, updated = time::now();",
            {"id": record_id, "content": markdown_content.strip()}
        )
        logger.info(f"Background generation completed for episode {episode_id}!")
        
    except Exception as error:
        logger.error(
            "Podcast content generation failed for episode {} at stage {}: {}",
            episode_id,
            stage,
            type(error).__name__,
        )
        if record_id is not None:
            try:
                failure_message = _podcast_failure_message(stage)
                await repo_query(
                    "UPDATE $id SET content = $error, updated = time::now();",
                    {"id": record_id, "error": failure_message},
                )
            except Exception as persistence_error:
                logger.error(
                    "Podcast failure status could not be saved for episode {}: {}",
                    episode_id,
                    type(persistence_error).__name__,
                )

async def generate_episode_audio(episode_id: str) -> Dict[str, Any]:
    """Generate a WAV podcast audio file with Gemini TTS."""
    record_id = ensure_record_id(episode_id)
    episode_res = await repo_query("SELECT * FROM $id;", {"id": record_id})
    if not episode_res:
        raise ValueError(f"Episode {episode_id} not found")
    ep_data = episode_res[0]
    
    transcript_obj = ep_data.get("transcript")
    if not transcript_obj or not transcript_obj.get("transcript"):
        raise ValueError("Chưa có kịch bản thoại để sinh âm thanh. Vui lòng đợi tiến trình AI hoàn tất.")
    dialogues = transcript_obj["transcript"]
    if not isinstance(dialogues, list):
        raise ValueError("Kịch bản thoại không hợp lệ.")

    normalized_dialogues, speaker_configs = _normalize_dialogues_and_speaker_configs(
        dialogues, ep_data.get("speaker_profile") or {}
    )
    if not speaker_configs:
        raise ValueError("Kịch bản thoại không có người nói hợp lệ.")

    script = _format_transcript_for_tts(normalized_dialogues)
    privacy_scan = scan_text_for_privacy(script)
    if not privacy_scan["safe"]:
        raise SecurityError("Privacy Gate chặn gửi kịch bản có thông tin nhạy cảm tới Gemini TTS.")

    await provision_provider_keys("google")
    filename = f"{episode_id.replace(':', '_')}.wav"
    audio_path = Path(PODCASTS_FOLDER) / filename

    logger.info("Generating Gemini TTS audio for episode {}", episode_id)
    try:
        tts_model = AIFactory.create_text_to_speech(
            provider="google",
            model_name=GOOGLE_TTS_MODEL,
            config={},
        )
        if len(speaker_configs) == 1:
            await tts_model.agenerate_speech(
                script, speaker_configs[0]["voice"], output_file=audio_path
            )
        else:
            generate_multi_speaker = getattr(tts_model, "agenerate_multi_speaker_speech", None)
            if not callable(generate_multi_speaker):
                raise ConfigurationError("Google TTS đa người nói không khả dụng.")
            await generate_multi_speaker(
                script, speaker_configs=speaker_configs, output_file=audio_path
            )

        if not audio_path.is_file() or audio_path.stat().st_size == 0:
            raise RuntimeError("Gemini TTS không tạo tệp âm thanh.")
        await repo_query(
            "UPDATE $id SET audio_file = $audio_file;",
            {"id": record_id, "audio_file": filename}
        )
        logger.info("Gemini TTS audio completed for episode {}", episode_id)
        return {"status": "success", "audio_file": filename}
    except (ConfigurationError, SecurityError, ValueError):
        raise
    except Exception as error:
        logger.error("Gemini TTS failed for episode {}: {}", episode_id, type(error).__name__)
        raise RuntimeError("Không thể sinh âm thanh bằng Gemini TTS.") from error

def get_episode_audio_file(episode_id: str) -> FileResponse:
    """Return a FileResponse for the generated audio of the episode."""
    filename = f"{episode_id.replace(':', '_')}.wav"
    audio_path = os.path.join(PODCASTS_FOLDER, filename)
    if not os.path.exists(audio_path):
        raise ValueError("Chưa có tệp âm thanh cho tập podcast này.")
    return FileResponse(
        path=audio_path,
        media_type="audio/wav",
        filename=f"podcast_{episode_id.split(':')[-1]}.wav"
    )
