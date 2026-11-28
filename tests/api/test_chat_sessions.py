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


# 1. Test GET /api/chat/sessions
@patch("api.routers.chat.get_session_message_count", new_callable=AsyncMock)
@patch("api.routers.chat.Notebook.get", new_callable=AsyncMock)
def test_get_chat_sessions(mock_notebook_get, mock_msg_count):
    class MockNotebook:
        async def get_chat_sessions(self):
            session = MagicMock()
            session.id = "chat_session:123"
            session.title = "Test Thread"
            session.created = "2026-06-19T10:00:00Z"
            session.updated = "2026-06-19T11:00:00Z"
            session.model_override = "gpt-5"
            return [session]

    mock_notebook_get.return_value = MockNotebook()
    mock_msg_count.return_value = 5

    response = client.get("/api/chat/sessions?notebook_id=notebook:123")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "chat_session:123"
    assert data[0]["message_count"] == 5
    assert data[0]["model_override"] == "gpt-5"


async def mock_session_save(self, *args, **kwargs):
    self.id = "chat_session:123"
    self.created = "2026-06-19T10:00:00Z"
    self.updated = "2026-06-19T10:00:00Z"

# 2. Test POST /api/chat/sessions
@patch("api.routers.chat.ChatSession.relate_to_notebook", new_callable=AsyncMock)
@patch("api.routers.chat.ChatSession.save", mock_session_save)
@patch("api.routers.chat.Notebook.get", new_callable=AsyncMock)
def test_create_chat_session(mock_notebook_get, mock_relate):
    mock_notebook_get.return_value = MagicMock()

    payload = {
        "notebook_id": "notebook:123",
        "title": "New Chat",
        "model_override": "gpt-5"
    }

    response = client.post("/api/chat/sessions", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "chat_session:123"
    assert data["title"] == "New Chat"
    assert data["model_override"] == "gpt-5"


# 3. Test GET /api/chat/sessions/{session_id}
@patch("api.routers.chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.chat.chat_graph.aget_state", new_callable=AsyncMock)
@patch("api.routers.chat.ChatSession.get", new_callable=AsyncMock)
def test_get_chat_session_detail(mock_session_get, mock_get_state, mock_query):
    class MockSession:
        id = "chat_session:123"
        title = "Test Thread"
        model_override = "gpt-5"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T11:00:00Z"

    mock_session_get.return_value = MockSession()

    class MockMessage:
        id = "msg1"
        type = "human"
        content = "hello"

    mock_state = MagicMock()
    mock_state.values = {"messages": [MockMessage()]}
    mock_get_state.return_value = mock_state

    mock_query.return_value = [{"out": "notebook:123"}]

    response = client.get("/api/chat/sessions/chat_session:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "chat_session:123"
    assert len(data["messages"]) == 1
    assert data["messages"][0]["content"] == "hello"
    assert data["notebook_id"] == "notebook:123"


# 4. Test PUT /api/chat/sessions/{session_id}
@patch("api.routers.chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.chat.get_session_message_count", new_callable=AsyncMock)
@patch("api.routers.chat.ChatSession.get", new_callable=AsyncMock)
def test_update_chat_session(mock_session_get, mock_msg_count, mock_query):
    class MockSession:
        id = "chat_session:123"
        title = "Old Title"
        model_override = "old-model"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T11:00:00Z"
        async def save(self):
            pass

    mock_session_get.return_value = MockSession()
    mock_msg_count.return_value = 2
    mock_query.return_value = [{"out": "notebook:123"}]

    payload = {
        "title": "New Title",
        "model_override": "new-model"
    }

    response = client.put("/api/chat/sessions/chat_session:123", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "New Title"
    assert data["model_override"] == "new-model"


# 5. Test DELETE /api/chat/sessions/{session_id}
@patch("api.routers.chat.ChatSession.get", new_callable=AsyncMock)
def test_delete_chat_session(mock_session_get):
    mock_session = AsyncMock()
    mock_session.delete = AsyncMock()
    mock_session_get.return_value = mock_session

    response = client.delete("/api/chat/sessions/chat_session:123")
    assert response.status_code == 200
    assert response.json()["success"] is True
    mock_session.delete.assert_called_once()


# 6. Test POST /api/chat/execute
@patch("api.routers.chat.chat_graph.ainvoke", new_callable=AsyncMock)
@patch("api.routers.chat.chat_graph.aget_state", new_callable=AsyncMock)
@patch("api.routers.chat.repo_query", new_callable=AsyncMock)
@patch("api.routers.chat.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.chat.ChatSession.get", new_callable=AsyncMock)
def test_execute_chat(mock_session_get, mock_notebook_get, mock_query, mock_get_state, mock_invoke):
    class MockSession:
        id = "chat_session:123"
        model_override = "gpt-5"
        async def save(self):
            pass

    mock_session_get.return_value = MockSession()
    mock_notebook_get.return_value = MagicMock()
    mock_query.return_value = [{"out": "notebook:123"}]

    mock_get_state.return_value = MagicMock(values={"messages": []})

    class MockAIMessage:
        id = "msg2"
        type = "ai"
        content = "AI response"

    mock_invoke.return_value = {"messages": [MockAIMessage()]}

    payload = {
        "session_id": "chat_session:123",
        "message": "User query",
        "context": {"context": "Some context"},
        "model_override": "gpt-5"
    }

    response = client.post("/api/chat/execute", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "chat_session:123"
    assert len(data["messages"]) == 1
    assert data["messages"][0]["content"] == "AI response"


# 7. Test POST /api/chat/context
@patch("api.routers.chat.Source.get", new_callable=AsyncMock)
@patch("api.routers.chat.Notebook.get", new_callable=AsyncMock)
def test_build_context(mock_notebook_get, mock_source_get):
    class MockNotebook:
        async def get_sources(self):
            src = MagicMock()
            src.id = "source:1"
            src.get_context = AsyncMock(return_value={"id": "source:1", "title": "Source 1", "full_text": "Content of source"})
            return [src]
        async def get_notes(self):
            return []

    mock_notebook_get.return_value = MockNotebook()

    class MockSource:
        async def get_context(self, context_size):
            return {"id": "source:1", "title": "Source 1", "full_text": "Content of source"}

    mock_source_get.return_value = MockSource()

    payload = {
        "notebook_id": "notebook:123",
        "context_config": {}
    }

    response = client.post("/api/chat/context", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "sources" in data["context"]
    assert len(data["context"]["sources"]) == 1
    assert data["context"]["sources"][0]["id"] == "source:1"
