import os
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings
from my_notebook.domain.notebook import Source

def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)

app = create_app(settings=make_settings())
client = TestClient(app)


# 1. Test GET /api/sources
@patch("api.routers.sources.repo_query", new_callable=AsyncMock)
def test_get_sources(mock_query):
    mock_query.return_value = [
        {
            "id": "source:123",
            "title": "Test Title",
            "topics": ["topic1"],
            "asset": {"file_path": "data/uploads/file.txt", "url": None},
            "embedded": True,
            "insights_count": 2,
            "created": "2026-06-19T10:00:00Z",
            "updated": "2026-06-19T11:00:00Z",
            "command": {
                "id": "command:abc",
                "status": "completed",
                "result": {"execution_metadata": {"started_at": "2026-06-19T10:01:00Z", "completed_at": "2026-06-19T10:02:00Z"}},
                "error_message": None
            }
        }
    ]

    response = client.get("/api/sources")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == "source:123"
    assert data[0]["status"] == "completed"
    assert data[0]["insights_count"] == 2


async def mock_save_assign_id(self, *args, **kwargs):
    self.id = "source:123"

# 2. Test POST /api/sources (JSON path)
@patch("api.routers.sources.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.sources.CommandService.submit_command_job", new_callable=AsyncMock)
@patch("api.routers.sources.Source.add_to_notebook", new_callable=AsyncMock)
@patch("api.routers.sources.Source.save", mock_save_assign_id)
def test_create_source_json_async(mock_add_to_notebook, mock_submit, mock_notebook_get):
    mock_notebook_get.return_value = MagicMock()
    mock_submit.return_value = "command:job123"

    payload = {
        "type": "text",
        "content": "This is raw text content to be processed.",
        "title": "Async Test",
        "notebooks": ["notebook:123"],
        "embed": True,
        "async_processing": True
    }

    response = client.post("/api/sources/json", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["command_id"] == "command:job123"
    assert data["status"] == "new"


# 3. Test POST /api/sources (Multipart file upload path)
@patch("api.routers.sources.save_uploaded_file", new_callable=AsyncMock)
@patch("api.routers.sources.execute_command_sync")
@patch("api.routers.sources.Source.get", new_callable=AsyncMock)
@patch("api.routers.sources.Source.add_to_notebook", new_callable=AsyncMock)
@patch("api.routers.sources.Source.save", mock_save_assign_id)
def test_create_source_upload_sync(mock_add_to_notebook, mock_get, mock_exec, mock_save_file):
    mock_save_file.return_value = "data/uploads/test.pdf"
    
    mock_result = MagicMock()
    mock_result.is_success.return_value = True
    mock_exec.return_value = mock_result

    class MockProcessedSource:
        id = "source:123"
        title = "Uploaded Source"
        topics = ["pdf"]
        asset = MagicMock(file_path="data/uploads/test.pdf", url=None)
        full_text = "Extracted PDF content"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T10:05:00Z"
        async def get_embedded_chunks(self):
            return 5

    mock_get.return_value = MockProcessedSource()

    files = {"file": ("test.pdf", b"pdfcontent...", "application/pdf")}
    data = {
        "type": "upload",
        "title": "Uploaded Source",
        "async_processing": "false",
        "embed": "true"
    }

    response = client.post("/api/sources", data=data, files=files)
    assert response.status_code == 200
    res_json = response.json()
    assert res_json["id"] == "source:123"
    assert res_json["embedded"] is True
    assert res_json["embedded_chunks"] == 5


# 4. Test GET /api/sources/{source_id}
@patch("api.routers.sources.repo_query", new_callable=AsyncMock)
@patch("api.routers.sources.Source.get", new_callable=AsyncMock)
def test_get_source_detail(mock_get, mock_query):
    class MockSource:
        id = "source:123"
        title = "Detailed Source"
        topics = []
        asset = None
        full_text = "Detailed text"
        command = "command:job123"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T10:05:00Z"
        async def get_status(self):
            return "completed"
        async def get_processing_progress(self):
            return {"progress": 100}
        async def get_embedded_chunks(self):
            return 0

    mock_get.return_value = MockSource()
    mock_query.return_value = ["notebook:123"]

    response = client.get("/api/sources/source:123")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "source:123"
    assert data["status"] == "completed"
    assert data["notebooks"] == ["notebook:123"]


# 5. Test Path Traversal Protection on Download
@patch("api.routers.sources.Source.get", new_callable=AsyncMock)
def test_download_path_traversal_rejection(mock_get):
    class MockSource:
        id = "source:123"
        asset = MagicMock(file_path="/etc/passwd")

    mock_get.return_value = MockSource()

    response = client.get("/api/sources/source:123/download")
    assert response.status_code == 403
    assert response.json()["detail"] == "Access to file denied"


# 6. Test retry endpoint
@patch("api.routers.sources.repo_query", new_callable=AsyncMock)
@patch("api.routers.sources.CommandService.submit_command_job", new_callable=AsyncMock)
@patch("api.routers.sources.Source.get", new_callable=AsyncMock)
def test_retry_source(mock_get, mock_submit, mock_query):
    class MockSource:
        id = "source:123"
        title = "Failed Source"
        topics = []
        asset = MagicMock(file_path="data/uploads/file.txt", url=None)
        full_text = "Some text"
        command = "command:old"
        created = "2026-06-19T10:00:00Z"
        updated = "2026-06-19T10:05:00Z"
        async def get_status(self):
            return "failed"
        async def get_embedded_chunks(self):
            return 0
        async def save(self):
            pass

    mock_get.return_value = MockSource()
    mock_query.return_value = [{"out": "notebook:123"}]
    mock_submit.return_value = "command:new"

    response = client.post("/api/sources/source:123/retry")
    assert response.status_code == 200
    data = response.json()
    assert data["command_id"] == "command:new"
    assert data["status"] == "queued"
