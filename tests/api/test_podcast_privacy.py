import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from api.podcast_service import generate_podcast_content_task

@pytest.mark.asyncio
async def test_podcast_privacy_gate_redaction(monkeypatch):
    # 1. Thiết lập các thông tin nhạy cảm (secrets) cần che
    secret_briefing = "Hãy bàn luận về dự án có api_key = 'sk-123456789012345678901234567890123456789012345678' này nhé."
    secret_context = "Thông tin cấu hình database: db_password = 'mySuperSecretPassword123' và api-key: sk-ant-12345678901234567890123456789012345678901234567890123456789012345678901234567890"
    
    # 2. Mock repo_query
    mock_episode = {
        "id": "episode:1",
        "episode_profile": {
            "name": "Tech Talk",
            "outline_llm": None,
            "transcript_llm": None,
            "num_segments": 2
        },
        "speaker_profile": {
            "speakers": [
                {"name": "Speaker A", "backstory": "Expert", "personality": "Funny"},
                {"name": "Speaker B", "backstory": "Journalist", "personality": "Curious"}
            ]
        },
        "briefing": secret_briefing
    }
    
    async def mock_repo_query(query, params=None):
        if "SELECT * FROM $id" in query:
            return [mock_episode]
        return [] # Cho các lệnh UPDATE
        
    monkeypatch.setattr("api.podcast_service.repo_query", mock_repo_query)
    
    # 3. Mock get_context_pack_detail và Source/Note fetch
    async def mock_get_context_pack_detail(pack_id):
        return {
            "selected_sources": ["source:1"],
            "selected_notes": ["note:1"]
        }
    monkeypatch.setattr("api.podcast_service.get_context_pack_detail", mock_get_context_pack_detail)
    
    class MockSource:
        def __init__(self):
            self.full_text = secret_context
            
        @classmethod
        async def get(cls, id):
            return cls()
            
    class MockNote:
        def __init__(self):
            self.content = "Ghi chú thường chứa password='another_secret_password'"
            
        @classmethod
        async def get(cls, id):
            return cls()
            
    monkeypatch.setattr("api.podcast_service.Source", MockSource)
    monkeypatch.setattr("api.podcast_service.Note", MockNote)
    
    # 4. Mock AI model
    recorded_prompts = []
    
    class MockAIModel:
        async def ainvoke(self, messages, **_kwargs):
            # Ghi lại prompt nhận được
            for msg in messages:
                recorded_prompts.append(msg.content)
            
            # Trả về kết quả giả lập
            # Nếu là sinh outline:
            if "segments" in messages[0].content or "podcast/outline" in messages[0].content:
                return MagicMock(content=json.dumps({
                    "segments": [
                        {"name": "Intro", "description": "Introduction to tech", "size": "short"},
                        {"name": "Discussion", "description": "Discussing tech", "size": "medium"}
                    ]
                }))
            # Nếu là sinh transcript:
            return MagicMock(content=json.dumps({
                "transcript": [
                    {"speaker": "Speaker A", "dialogue": "Hello and welcome!"},
                    {"speaker": "Speaker B", "dialogue": "Hi Speaker A!"}
                ]
            }))
            
    monkeypatch.setattr(
        "api.podcast_service.provision_langchain_model",
        AsyncMock(side_effect=[MockAIModel(), MockAIModel()]),
    )
    
    # 5. Thực thi task
    await generate_podcast_content_task("episode:1", "context_pack:1")
    
    # 6. Kiểm tra các assert
    assert len(recorded_prompts) > 0
    
    # Đảm bảo không có bất kỳ secret nào rò rỉ trong các prompts gửi đi cho LLM
    for prompt in recorded_prompts:
        assert "sk-12345678" not in prompt
        assert "sk-ant-" not in prompt
        assert "mySuperSecretPassword123" not in prompt
        assert "another_secret_password" not in prompt
        
    # Nội dung prompt chính phải mang dấu redaction; HumanMessage điều khiển tĩnh
    # không chứa dữ liệu nguồn nên không cần mang nhãn secret.
    assert any("[REDACTED_OPENAI_API_KEY]" in prompt or "[REDACTED_CREDENTIAL]" in prompt for prompt in recorded_prompts)
    assert any("[REDACTED_CREDENTIAL]" in prompt for prompt in recorded_prompts)
    assert any("[REDACTED_ANTHROPIC_API_KEY]" in prompt for prompt in recorded_prompts)
