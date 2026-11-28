from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock
from api.main import create_app
from my_notebook.config import Settings
from my_notebook.database.repository import ensure_record_id

def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)

app = create_app(settings=make_settings())
client = TestClient(app)

@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
def test_get_notebooks(mock_repo_query):
    mock_repo_query.return_value = [
        {
            "id": "notebook:123",
            "name": "Sổ tay kiểm thử",
            "description": "Mô tả sổ tay",
            "archived": False,
            "created": "2026-06-13T10:00:00Z",
            "updated": "2026-06-13T11:00:00Z",
            "source_count": 2,
            "note_count": 3
        }
    ]
    
    response = client.get("/api/notebooks")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "notebook:123"
    assert data[0]["name"] == "Sổ tay kiểm thử"
    assert data[0]["source_count"] == 2
    assert data[0]["note_count"] == 3
    mock_repo_query.assert_called_once()

@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
def test_get_notebook_detail_success(mock_repo_query):
    mock_repo_query.return_value = [
        {
            "id": "notebook:123",
            "name": "Sổ tay kiểm thử",
            "description": "Mô tả sổ tay",
            "archived": False,
            "created": "2026-06-13T10:00:00Z",
            "updated": "2026-06-13T11:00:00Z",
            "source_count": 2,
            "note_count": 3
        }
    ]
    
    response = client.get("/api/notebooks/notebook:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "notebook:123"
    assert data["name"] == "Sổ tay kiểm thử"
    mock_repo_query.assert_called_once()

@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
def test_get_notebook_detail_not_found(mock_repo_query):
    mock_repo_query.return_value = []
    
    response = client.get("/api/notebooks/notebook:nonexistent")
    assert response.status_code == 404
    assert response.json()["detail"] == "Notebook not found"

@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_sources(mock_notebook_get):
    class MockSource:
        def __init__(self, id, title, source_type, status, created, updated):
            self.id = id
            self.title = title
            self.source_type = source_type
            self.status = status
            self.created = created
            self.updated = updated

    class MockNotebook:
        async def get_sources(self):
            return [
                MockSource("source:1", "Tài liệu 1", "file", "processed", "2026-06-13T10:00:00Z", "2026-06-13T10:30:00Z"),
                MockSource("source:2", "Tài liệu 2", "web", "unprocessed", "2026-06-13T11:00:00Z", "2026-06-13T11:00:00Z")
            ]

    mock_notebook_get.return_value = MockNotebook()
    
    response = client.get("/api/notebooks/notebook:123/sources")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["id"] == "source:1"
    assert data[0]["title"] == "Tài liệu 1"
    assert data[1]["id"] == "source:2"
    assert data[1]["title"] == "Tài liệu 2"
    mock_notebook_get.assert_called_once_with("notebook:123")

@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_notes(mock_notebook_get):
    class MockNote:
        def __init__(self, id, title, note_type, created, updated, content=""):
            self.id = id
            self.title = title
            self.note_type = note_type
            self.created = created
            self.updated = updated
            self.content = content

    class MockNotebook:
        async def get_notes(self):
            return [
                MockNote("note:1", "Ghi chú 1", "user", "2026-06-13T10:00:00Z", "2026-06-13T10:30:00Z"),
                MockNote("note:2", "Ghi chú 2", "insight", "2026-06-13T11:00:00Z", "2026-06-13T11:00:00Z")
            ]

    mock_notebook_get.return_value = MockNotebook()
    
    response = client.get("/api/notebooks/notebook:123/notes")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["id"] == "note:1"
    assert data[0]["title"] == "Ghi chú 1"
    assert data[1]["id"] == "note:2"
    assert data[1]["title"] == "Ghi chú 2"
    mock_notebook_get.assert_called_once_with("notebook:123")

@patch("api.routers.notebooks.Source.get", new_callable=AsyncMock)
def test_get_source_detail_success(mock_source_get):
    class MockSource:
        id = "source:123"
        title = "Tài liệu chi tiết"
        source_type = "file"
        status = "processed"
        full_text = "Nội dung văn bản đầy đủ ở đây..."
        created = "2026-06-13T10:00:00Z"
        updated = "2026-06-13T10:30:00Z"

    mock_source_get.return_value = MockSource()
    
    response = client.get("/api/notebooks/sources/source:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "source:123"
    assert data["title"] == "Tài liệu chi tiết"
    assert data["full_text"] == "Nội dung văn bản đầy đủ ở đây..."
    mock_source_get.assert_called_once_with("source:123")

@patch("api.routers.notebooks.Note.get", new_callable=AsyncMock)
def test_get_note_detail_success(mock_note_get):
    class MockNote:
        id = "note:123"
        title = "Ghi chú chi tiết"
        note_type = "user"
        content = "Nội dung ghi chú cá nhân ở đây..."
        created = "2026-06-13T10:00:00Z"
        updated = "2026-06-13T10:30:00Z"

    mock_note_get.return_value = MockNote()
    
    response = client.get("/api/notebooks/notes/note:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "note:123"
    assert data["title"] == "Ghi chú chi tiết"
    assert data["content"] == "Nội dung ghi chú cá nhân ở đây..."
    mock_note_get.assert_called_once_with("note:123")

@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.Note")
def test_create_note_success(mock_note_cls, mock_notebook_get):
    class MockNotebook:
        pass
        
    mock_notebook_get.return_value = MockNotebook()
    
    mock_note_instance = AsyncMock()
    mock_note_instance.id = "note:456"
    mock_note_instance.title = "Draft Note"
    mock_note_instance.note_type = "human"
    mock_note_instance.content = "Draft Content"
    mock_note_instance.created = "2026-06-13T10:00:00Z"
    mock_note_instance.updated = "2026-06-13T10:00:00Z"
    mock_note_instance.save = AsyncMock()
    mock_note_instance.add_to_notebook = AsyncMock()
    
    mock_note_cls.return_value = mock_note_instance
    
    payload = {
        "title": "Draft Note",
        "content": "Draft Content",
        "note_type": "human",
        "notebook_id": "notebook:123"
    }
    
    response = client.post("/api/notebooks/notes", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "note:456"
    assert data["title"] == "Draft Note"
    assert data["content"] == "Draft Content"
    
    mock_notebook_get.assert_called_once_with("notebook:123")
    mock_note_cls.assert_called_once_with(
        title="Draft Note",
        content="Draft Content",
        note_type="human",
        origin="manual",
        privacy_mode="local"
    )
    mock_note_instance.save.assert_called_once()
    mock_note_instance.add_to_notebook.assert_called_once_with("notebook:123")


@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.Note")
def test_create_notebook_note_success(mock_note_cls, mock_notebook_get):
    class MockNotebook:
        pass
        
    mock_notebook_get.return_value = MockNotebook()
    
    mock_note_instance = AsyncMock()
    mock_note_instance.id = "note:456"
    mock_note_instance.title = "Notebook Note"
    mock_note_instance.note_type = "human"
    mock_note_instance.content = "Notebook Note Content"
    mock_note_instance.created = "2026-06-13T10:00:00Z"
    mock_note_instance.updated = "2026-06-13T10:00:00Z"
    mock_note_instance.save = AsyncMock()
    mock_note_instance.add_to_notebook = AsyncMock()
    
    mock_note_cls.return_value = mock_note_instance
    
    payload = {
        "title": "Notebook Note",
        "content": "Notebook Note Content",
        "note_type": "human"
    }
    
    response = client.post("/api/notebooks/notebook:123/notes", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "note:456"
    assert data["title"] == "Notebook Note"
    assert data["content"] == "Notebook Note Content"
    
    mock_notebook_get.assert_called_once_with("notebook:123")
    mock_note_cls.assert_called_once_with(
        title="Notebook Note",
        content="Notebook Note Content",
        note_type="human",
        origin="manual",
        privacy_mode="local"
    )
    mock_note_instance.save.assert_called_once()
    mock_note_instance.add_to_notebook.assert_called_once_with("notebook:123")


@patch("api.routers.notebooks.Note.get", new_callable=AsyncMock)
def test_update_note_success(mock_note_get):
    mock_note_instance = AsyncMock()
    mock_note_instance.id = "note:123"
    mock_note_instance.title = "Old Title"
    mock_note_instance.content = "Old Content"
    mock_note_instance.note_type = "human"
    mock_note_instance.created = "2026-06-13T10:00:00Z"
    mock_note_instance.updated = "2026-06-13T10:00:00Z"
    mock_note_instance.save = AsyncMock()
    
    mock_note_get.return_value = mock_note_instance
    
    payload = {
        "title": "New Title",
        "content": "New Content"
    }
    
    response = client.put("/api/notebooks/notes/note:123", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "New Title"
    assert data["content"] == "New Content"
    
    assert mock_note_instance.title == "New Title"
    assert mock_note_instance.content == "New Content"
    mock_note_instance.save.assert_called_once()


@patch("api.routers.notebooks.Note.get", new_callable=AsyncMock)
def test_delete_note_success(mock_note_get):
    mock_note_instance = AsyncMock()
    mock_note_instance.delete = AsyncMock()
    mock_note_get.return_value = mock_note_instance
    
    response = client.delete("/api/notebooks/notes/note:123")
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    mock_note_instance.delete.assert_called_once()


from my_notebook.exceptions import NotFoundError

@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_sources_not_found(mock_notebook_get):
    mock_notebook_get.side_effect = NotFoundError("Notebook not found")
    
    response = client.get("/api/notebooks/notebook:nonexistent/sources")
    assert response.status_code == 404
    assert response.json()["detail"] == "Notebook not found"


@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_notes_not_found(mock_notebook_get):
    mock_notebook_get.side_effect = NotFoundError("Notebook not found")
    
    response = client.get("/api/notebooks/notebook:nonexistent/notes")
    assert response.status_code == 404
    assert response.json()["detail"] == "Notebook not found"


@patch("api.routers.notebooks.Source.get", new_callable=AsyncMock)
def test_get_source_detail_not_found(mock_source_get):
    mock_source_get.side_effect = NotFoundError("Source not found")
    
    response = client.get("/api/notebooks/sources/source:nonexistent")
    assert response.status_code == 404
    assert response.json()["detail"] == "Source not found"


@patch("api.routers.notebooks.Note.get", new_callable=AsyncMock)
def test_get_note_detail_not_found(mock_note_get):
    mock_note_get.side_effect = NotFoundError("Note not found")
    
    response = client.get("/api/notebooks/notes/note:nonexistent")
    assert response.status_code == 404
    assert response.json()["detail"] == "Note not found"


@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.Source.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.Note.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.chat_graph.ainvoke", new_callable=AsyncMock)
def test_chat_notebook_success(mock_chat_invoke, mock_note_get, mock_source_get, mock_notebook_get):
    class MockNotebook:
        id = "notebook:123"
        name = "Test Notebook"
        description = "Test Description"
        
    class MockSource:
        id = "source:456"
        title = "Test Source"
        full_text = "Source content for chat"
        
    class MockNote:
        id = "note:789"
        title = "Test Note"
        content = "Note content for chat"
        
    mock_notebook_get.return_value = MockNotebook()
    mock_source_get.return_value = MockSource()
    mock_note_get.return_value = MockNote()
    
    class MockAIMessage:
        content = "This is a response. [source:456] and [note:789]"
        
    mock_chat_invoke.return_value = {
        "messages": [MockAIMessage()]
    }
    
    payload = {
        "message": "Hello chat",
        "selected_source_ids": ["source:456"],
        "selected_note_ids": ["note:789"],
        "session_id": "session-123"
    }
    
    response = client.post("/api/notebooks/notebook:123/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "This is a response. [source:456] and [note:789]"
    assert "source:456" in data["citations"]
    assert "note:789" in data["citations"]
    assert data["session_id"] == "session-123"


# --- New Notebook CRUD Tests ---

async def mock_notebook_save(self, *args, **kwargs):
    self.id = "notebook:123"
    self.created = "2026-06-19T10:00:00Z"
    self.updated = "2026-06-19T10:00:00Z"

@patch("api.routers.notebooks.Notebook.save", mock_notebook_save)
def test_create_notebook():
    payload = {
        "name": "New Notebook",
        "description": "New Description"
    }
    response = client.post("/api/notebooks", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "notebook:123"
    assert data["name"] == "New Notebook"


@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_delete_preview(mock_get):
    class MockNotebook:
        id = "notebook:123"
        name = "Preview Notebook"
        async def get_delete_preview(self):
            return {
                "note_count": 5,
                "exclusive_source_count": 2,
                "shared_source_count": 1
            }
    mock_get.return_value = MockNotebook()
    
    response = client.get("/api/notebooks/notebook:123/delete-preview")
    assert response.status_code == 200
    data = response.json()
    assert data["notebook_id"] == "notebook:123"
    assert data["notebook_name"] == "Preview Notebook"
    assert data["note_count"] == 5
    assert data["exclusive_source_count"] == 2
    assert data["shared_source_count"] == 1


@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_update_notebook(mock_get, mock_repo_query):
    class MockNotebook:
        id = "notebook:123"
        name = "Old Name"
        description = "Old Desc"
        archived = False
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T10:00:00Z"
        async def save(self):
            pass
    mock_get.return_value = MockNotebook()
    mock_repo_query.return_value = [
        {
            "id": "notebook:123",
            "name": "Updated Name",
            "description": "Updated Desc",
            "archived": True,
            "created": "2026-06-19T10:00:00Z",
            "updated": "2026-06-19T10:05:00Z",
            "source_count": 0,
            "note_count": 0
        }
    ]
    
    payload = {
        "name": "Updated Name",
        "description": "Updated Desc",
        "archived": True
    }
    response = client.put("/api/notebooks/notebook:123", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["archived"] is True


@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
@patch("api.routers.notebooks.Source.get", new_callable=AsyncMock)
@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_add_source_to_notebook(mock_notebook_get, mock_source_get, mock_repo_query):
    mock_notebook_get.return_value = MagicMock()
    mock_source_get.return_value = MagicMock()
    mock_repo_query.return_value = []
    
    response = client.post("/api/notebooks/notebook:123/sources/source:456")
    assert response.status_code == 200
    assert response.json()["message"] == "Source linked to notebook successfully"


@patch("api.routers.notebooks.repo_query", new_callable=AsyncMock)
@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_remove_source_from_notebook(mock_notebook_get, mock_repo_query):
    mock_notebook_get.return_value = MagicMock()
    mock_repo_query.return_value = []
    
    response = client.delete("/api/notebooks/notebook:123/sources/source:456")
    assert response.status_code == 200
    assert response.json()["message"] == "Source removed from notebook successfully"


@patch("api.routers.notebooks.Notebook.get", new_callable=AsyncMock)
def test_delete_notebook(mock_get):
    class MockNotebook:
        id = "notebook:123"
        async def delete(self, delete_exclusive_sources=False):
            return {
                "deleted_notes": 4,
                "deleted_sources": 1,
                "unlinked_sources": 2
            }
    mock_get.return_value = MockNotebook()
    
    response = client.delete("/api/notebooks/notebook:123?delete_exclusive_sources=true")
    assert response.status_code == 200
    data = response.json()
    assert data["deleted_notes"] == 4
    assert data["deleted_sources"] == 1
    assert data["unlinked_sources"] == 2
