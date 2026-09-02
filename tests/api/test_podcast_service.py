from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

import pytest

from api.podcast_service import (
    _build_podcast_context,
    _google_json_response_options,
    _invoke_podcast_json,
    _podcast_json_object,
    _to_langchain_chat_model,
    generate_podcast_content_task,
    generate_episode_audio,
    parse_llm_json,
)
from my_notebook.exceptions import ConfigurationError


@pytest.mark.asyncio
async def test_build_podcast_context_from_notebook_loads_full_source_and_note():
    source_summary = MagicMock(id="source:1")
    note_summary = MagicMock(id="note:1")
    notebook = MagicMock()
    notebook.get_sources = AsyncMock(return_value=[source_summary])
    notebook.get_notes = AsyncMock(return_value=[note_summary])

    full_source = MagicMock(title="Nguồn", full_text="Nội dung nguồn")
    full_note = MagicMock(title="Ghi chú", content="Nội dung ghi chú")

    with (
        patch("api.podcast_service.Notebook.get", new_callable=AsyncMock, return_value=notebook),
        patch("api.podcast_service.Source.get", new_callable=AsyncMock, return_value=full_source),
        patch("api.podcast_service.Note.get", new_callable=AsyncMock, return_value=full_note),
    ):
        context = await _build_podcast_context(None, "notebook:1")

    assert "Nội dung nguồn" in context
    assert "Nội dung ghi chú" in context


def test_to_langchain_chat_model_converts_esperanto_language_model():
    langchain_model = MagicMock()
    class EsperantoModel:
        def to_langchain(self):
            return langchain_model

    esperanto_model = EsperantoModel()

    assert _to_langchain_chat_model(esperanto_model) is langchain_model


def test_to_langchain_chat_model_rejects_incompatible_model():
    with pytest.raises(ConfigurationError, match="không tương thích"):
        _to_langchain_chat_model(object())


def test_to_langchain_chat_model_accepts_existing_langchain_model():
    langchain_model = MagicMock()
    langchain_model.ainvoke = AsyncMock()

    assert _to_langchain_chat_model(langchain_model) is langchain_model


def test_parse_llm_json_accepts_structured_model_content():
    parsed = parse_llm_json([
        {"type": "text", "text": "```json\n{\"segments\": []}\n```"},
    ])

    assert parsed == {"segments": []}


def test_podcast_json_object_accepts_a_native_structured_response():
    assert _podcast_json_object(
        {"segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]},
        "segments",
    ) == {"segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]}


def test_podcast_json_object_normalizes_a_wrapped_outline_response():
    assert _podcast_json_object(
        {"outline": {"segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]}},
        "segments",
    ) == {"segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]}


def test_podcast_json_object_accepts_nested_outline_payload():
    assert _podcast_json_object(
        {
            "outline": {
                "segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]
            }
        },
        "segments",
    ) == {"segments": [{"name": "Mở đầu", "description": "Giới thiệu"}]}


def test_podcast_json_object_rejects_outline_segments_missing_required_fields():
    with pytest.raises(ValueError, match="description"):
        _podcast_json_object({"segments": [{"name": "Mở đầu"}]}, "segments")


def test_google_models_receive_json_schema_options_only():
    google_model = type(
        "GoogleModel", (), {"__module__": "langchain_google_genai.chat_models"}
    )()

    options = _google_json_response_options(google_model, {"type": "object"})

    assert options == {
        "response_mime_type": "application/json",
        "response_schema": {"type": "object"},
    }
    assert _google_json_response_options(object(), {"type": "object"}) == {}


@pytest.mark.asyncio
async def test_google_model_uses_native_structured_output_for_podcast_json():
    class GoogleModel:
        __module__ = "langchain_google_genai.chat_models"

        def __init__(self):
            self.schema = None
            self.method = None

        def with_structured_output(self, schema, *, method):
            self.schema = schema
            self.method = method
            return self

        async def ainvoke(self, _messages):
            return {"segments": []}

    model = GoogleModel()
    result = await _invoke_podcast_json(
        model,
        [MagicMock()],
        {"type": "object", "properties": {"segments": {"type": "array"}}},
        "segments",
    )

    assert result == {"segments": []}
    assert model.method == "json_schema"


@pytest.mark.asyncio
async def test_content_generation_retries_once_after_an_invalid_outline(monkeypatch):
    updates = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class RetryModel:
        def __init__(self):
            self.calls = 0

        async def ainvoke(self, _messages):
            self.calls += 1
            if self.calls == 1:
                return MagicMock(content="Tôi sẽ tạo outline cho bạn.")
            if self.calls == 2:
                return MagicMock(content='{"outline":{"segments":[{"name":"Mở đầu","description":"Giới thiệu"}]}}')
            return MagicMock(content='{"transcript":[{"speaker":"Lan","dialogue":"Xin chào."}]}')

    model = RetryModel()
    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(return_value=model),
    )

    await generate_podcast_content_task("episode:1", None)

    assert model.calls == 3
    assert any(update[1].get("content") == "**Lan**: Xin chào." for update in updates)


@pytest.mark.asyncio
async def test_content_generation_accepts_structured_gemini_response(monkeypatch):
    updates = []
    message_batches = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class StructuredModel:
        def __init__(self):
            self.calls = 0

        async def ainvoke(self, _messages, **_kwargs):
            self.calls += 1
            message_batches.append(_messages)
            if self.calls == 1:
                return MagicMock(content=[{"type": "text", "text": '{"segments":[{"name":"Mở đầu","description":"Giới thiệu"}]}' }])
            return MagicMock(content=[{"type": "text", "text": '{"transcript":[{"speaker":"Lan","dialogue":"Xin chào."}]}' }])

    model = StructuredModel()
    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(side_effect=[model, model]),
    )

    await generate_podcast_content_task("episode:1", None)

    assert any(update[1].get("content") == "**Lan**: Xin chào." for update in updates)
    assert all(len(messages) == 2 for messages in message_batches)
    assert all(messages[-1].type == "human" for messages in message_batches)


@pytest.mark.asyncio
async def test_content_generation_marks_outline_json_failure_as_terminal_error(monkeypatch):
    updates = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class InvalidJsonModel:
        async def ainvoke(self, _messages, **_kwargs):
            return MagicMock(content="Đây là outline, không phải JSON.")

    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(side_effect=[InvalidJsonModel()]),
    )

    await generate_podcast_content_task("episode:1", None)

    assert updates[-1][1]["error"].startswith("Lỗi sinh nội dung:")
    assert "outline" in updates[-1][1]["error"].lower()
    assert "Đây là outline" not in updates[-1][1]["error"]


@pytest.mark.asyncio
async def test_content_generation_labels_outline_provider_failure_as_generation_error(monkeypatch):
    updates = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class UnavailableModel:
        async def ainvoke(self, _messages, **_kwargs):
            raise RuntimeError("provider unavailable")

    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(return_value=UnavailableModel()),
    )

    await generate_podcast_content_task("episode:1", None)

    assert updates[-1][1]["error"] == (
        "Lỗi sinh nội dung: Mô hình AI không thể sinh outline. "
        "Hãy thử lại hoặc chọn mô hình khác."
    )


@pytest.mark.asyncio
async def test_content_generation_stops_when_selected_context_cannot_load(monkeypatch):
    updates = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    provision_model = AsyncMock()
    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service._build_podcast_context",
        AsyncMock(side_effect=ValueError("missing notebook")),
    )
    monkeypatch.setattr("api.podcast_service.provision_langchain_model", provision_model)

    await generate_podcast_content_task("episode:1", None, "notebook:missing")

    provision_model.assert_not_awaited()
    assert updates[-1][1]["error"] == (
        "Lỗi sinh nội dung: Không thể tải ngữ cảnh cho podcast. "
        "Hãy kiểm tra notebook đã chọn."
    )


@pytest.mark.asyncio
async def test_content_generation_retries_outline_json_once_before_failing(monkeypatch):
    updates = []
    episode = {
        "episode_profile": {"num_segments": 1},
        "speaker_profile": {"speakers": [{"name": "Lan"}]},
        "briefing": "Tóm tắt ngắn.",
    }

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class OutlineRetryModel:
        def __init__(self):
            self.calls = 0

        async def ainvoke(self, _messages, **_kwargs):
            self.calls += 1
            if self.calls == 1:
                return MagicMock(content="Đây là outline, không phải JSON.")
            return MagicMock(
                content='{"segments":[{"name":"Mở đầu","description":"Giới thiệu"}]}'
            )

    class TranscriptModel:
        async def ainvoke(self, _messages, **_kwargs):
            return MagicMock(
                content='{"transcript":[{"speaker":"Lan","dialogue":"Xin chào."}]}'
            )

    outline_model = OutlineRetryModel()
    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(side_effect=[outline_model, TranscriptModel()]),
    )

    await generate_podcast_content_task("episode:1", None)

    assert outline_model.calls == 2
    assert any(update[1].get("content") == "**Lan**: Xin chào." for update in updates)
    assert not any("error" in (params or {}) for _, params in updates)


@pytest.mark.asyncio
async def test_generate_episode_audio_uses_google_multispeaker_tts(monkeypatch, tmp_path):
    episode = {
        "transcript": {
            "transcript": [
                {"speaker": "Lan", "dialogue": "Xin chào."},
                {"speaker": "Minh", "dialogue": "Chào bạn."},
            ]
        },
        "speaker_profile": {
            "speakers": [
                {"name": "Lan", "voice_id": "Kore"},
                {"name": "Minh", "voice_id": "Puck"},
            ]
        },
    }
    updates = []

    async def fake_repo_query(query, params=None):
        if query.startswith("SELECT"):
            return [episode]
        updates.append((query, params))
        return []

    class FakeTts:
        async def agenerate_multi_speaker_speech(self, text, speaker_configs, output_file):
            assert "Lan: Xin chào." in text
            assert speaker_configs == [
                {"speaker": "Lan", "voice": "Kore"},
                {"speaker": "Minh", "voice": "Puck"},
            ]
            tmp_path.joinpath(Path(output_file).name).write_bytes(b"RIFFtest")

    monkeypatch.setattr("api.podcast_service.repo_query", fake_repo_query)
    monkeypatch.setattr("api.podcast_service.PODCASTS_FOLDER", str(tmp_path))
    monkeypatch.setattr(
        "api.podcast_service.provision_provider_keys", AsyncMock(return_value=True)
    )
    monkeypatch.setattr(
        "api.podcast_service.AIFactory.create_text_to_speech",
        MagicMock(return_value=FakeTts()),
    )

    result = await generate_episode_audio("episode:1")

    assert result == {"status": "success", "audio_file": "episode_1.wav"}
    assert updates[-1][1]["audio_file"] == "episode_1.wav"
