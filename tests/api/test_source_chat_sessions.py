from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)


app = create_app(settings=make_settings())
client = TestClient(app)


async def mock_session_save(self, *args, **kwargs):
    self.id = "chat_session:123"
    self.created = "2026-06-19T10:00:00Z"
    self.updated = "2026-06-19T10:00:00Z"


# 1. Test POST /api/sources/{source_id}/chat/sessions
@patch("api.routers.source_chat.ChatSession.relate", new_callable=AsyncMock)
@patch("api.routers.source_chat.ChatSession.save", mock_session_save)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_create_source_chat_session(mock_source_get, mock_relate):
    mock_source_get.return_value = MagicMock()

    payload = {
        "source_id": "source:123",
        "title": "Source Thread",
        "model_override": "gpt-5"
    }

    response = client.post("/api/sources/source:123/chat/sessions", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "chat_session:123"
    assert data["title"] == "Source Thread"
    assert data["model_override"] == "gpt-5"


# 2. Test GET /api/sources/{source_id}/chat/sessions
@patch("api.routers.source_chat.get_session_message_count", new_callable=AsyncMock)
@patch("api.routers.source_chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_get_source_chat_sessions(mock_source_get, mock_query, mock_msg_count):
    mock_source_get.return_value = MagicMock()
    mock_query.side_effect = [
        [{"in": "chat_session:123"}],  # refers_to relation
        [{
            "id": "chat_session:123",
            "title": "Thread 1",
            "model_override": "gpt-5",
            "created": "2026-06-19T10:00:00Z",
            "updated": "2026-06-19T11:00:00Z"
        }]  # session query
    ]
    mock_msg_count.return_value = 3

    response = client.get("/api/sources/source:123/chat/sessions")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "chat_session:123"
    assert data[0]["message_count"] == 3


# 3. Test GET /api/sources/{source_id}/chat/sessions/{session_id}
@patch("api.routers.source_chat.source_chat_graph.aget_state", new_callable=AsyncMock)
@patch("api.routers.source_chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.source_chat.ChatSession.get", new_callable=AsyncMock)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_get_source_chat_session_detail(mock_source_get, mock_session_get, mock_query, mock_get_state):
    mock_source_get.return_value = MagicMock()
    
    class MockSession:
        id = "chat_session:123"
        title = "Thread 1"
        model_override = "gpt-5"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T11:00:00Z"

    mock_session_get.return_value = MockSession()
    mock_query.return_value = [{"in": "chat_session:123", "out": "source:123"}]

    class MockMessage:
        id = "msg1"
        type = "human"
        content = "hello source"

    mock_state = MagicMock()
    mock_state.values = {
        "messages": [MockMessage()],
        "context_indicators": {"sources": ["source:123"], "insights": [], "notes": []}
    }
    mock_get_state.return_value = mock_state

    response = client.get("/api/sources/source:123/chat/sessions/chat_session:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "chat_session:123"
    assert len(data["messages"]) == 1
    assert data["messages"][0]["content"] == "hello source"
    assert data["context_indicators"]["sources"] == ["source:123"]


# 4. Test PUT /api/sources/{source_id}/chat/sessions/{session_id}
@patch("api.routers.source_chat.get_session_message_count", new_callable=AsyncMock)
@patch("api.routers.source_chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.source_chat.ChatSession.get", new_callable=AsyncMock)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_update_source_chat_session(mock_source_get, mock_session_get, mock_query, mock_msg_count):
    mock_source_get.return_value = MagicMock()

    class MockSession:
        id = "chat_session:123"
        title = "Old Title"
        model_override = "old-model"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T11:00:00Z"
        async def save(self):
            pass

    mock_session_get.return_value = MockSession()
    mock_query.return_value = [{"in": "chat_session:123", "out": "source:123"}]
    mock_msg_count.return_value = 0

    payload = {
        "title": "New Title",
        "model_override": "gpt-5"
    }

    response = client.put("/api/sources/source:123/chat/sessions/chat_session:123", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "New Title"
    assert data["model_override"] == "gpt-5"


# 5. Test DELETE /api/sources/{source_id}/chat/sessions/{session_id}
@patch("api.routers.source_chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.source_chat.ChatSession.get", new_callable=AsyncMock)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_delete_source_chat_session(mock_source_get, mock_session_get, mock_query):
    mock_source_get.return_value = MagicMock()
    
    mock_session = AsyncMock()
    mock_session.delete = AsyncMock()
    mock_session_get.return_value = mock_session
    
    mock_query.return_value = [{"in": "chat_session:123", "out": "source:123"}]

    response = client.delete("/api/sources/source:123/chat/sessions/chat_session:123")
    assert response.status_code == 200
    assert response.json()["success"] is True
    mock_session.delete.assert_called_once()


# 6. Test POST /api/sources/{source_id}/chat/sessions/{session_id}/messages (Streaming)
@patch("api.routers.source_chat.source_chat_graph.ainvoke", new_callable=AsyncMock)
@patch("api.routers.source_chat.source_chat_graph.aget_state", new_callable=AsyncMock)
@patch("api.routers.source_chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.source_chat.ChatSession.get", new_callable=AsyncMock)
@patch("api.routers.source_chat.Source.get", new_callable=AsyncMock)
def test_send_message_source_chat(mock_source_get, mock_session_get, mock_query, mock_get_state, mock_invoke):
    mock_source_get.return_value = MagicMock()
    
    class MockSession:
        id = "chat_session:123"
        model_override = "gpt-5"
        async def save(self):
            pass
            
    mock_session_get.return_value = MockSession()
    mock_query.return_value = [{"in": "chat_session:123", "out": "source:123"}]
    mock_get_state.return_value = MagicMock(values={"messages": []})
    
    class MockAIMessage:
        type = "ai"
        content = "Streaming chunk response"
        
    mock_invoke.return_value = {
        "messages": [MockAIMessage()],
        "context_indicators": {"sources": ["source:123"], "insights": [], "notes": []}
    }
    
    payload = {
        "message": "Who are you?",
        "model_override": "gpt-5"
    }
    
    response = client.post("/api/sources/source:123/chat/sessions/chat_session:123/messages", json=payload)
    assert response.status_code == 200
    # Since it's StreamingResponse, we read the response text
    content = response.text
    assert "Streaming chunk response" in content
    assert "context_indicators" in content
    assert "complete" in content
