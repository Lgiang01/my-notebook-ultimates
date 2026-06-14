from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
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

# 1. Test Inbox Endpoints
@patch("api.routers.inbox.list_inbox_items", new_callable=AsyncMock)
def test_list_inbox_items(mock_list):
    mock_list.return_value = []
    response = client.get("/api/inbox/items?status=unprocessed")
    assert response.status_code == 200
    assert response.json() == {"items": []}
    mock_list.assert_called_once_with(status="unprocessed")

@patch("api.routers.inbox.create_inbox_item", new_callable=AsyncMock)
def test_create_inbox_item_json(mock_create):
    class MockSource:
        id = "source:123"
        def model_dump(self):
            return {"id": self.id, "title": "Test JSON Ingest", "status": "unprocessed"}
    
    mock_create.return_value = MockSource()
    
    response = client.post(
        "/api/inbox/items",
        json={"title": "Test JSON Ingest", "url": "http://example.com", "notebook_id": "notebook:1"}
    )
    assert response.status_code == 200
    assert response.json()["id"] == "source:123"
    mock_create.assert_called_once_with(
        title="Test JSON Ingest",
        url="http://example.com",
        text=None,
        file_path=None,
        notebook_id="notebook:1"
    )

@patch("api.routers.inbox.triage_inbox_item", new_callable=AsyncMock)
def test_patch_inbox_item(mock_triage):
    class MockSource:
        id = "source:123"
        def model_dump(self):
            return {"id": self.id, "status": "triaged", "tags": ["test"]}
            
    mock_triage.return_value = MockSource()
    
    response = client.patch(
        "/api/inbox/items/source:123",
        json={"status": "triaged", "tags": ["test"], "notebook_ids": ["notebook:1"]}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "triaged"
    mock_triage.assert_called_once_with(
        source_id="source:123",
        status="triaged",
        tags=["test"],
        notebook_ids=["notebook:1"]
    )

# 2. Test Context Pack Endpoints
@patch("api.routers.context_packs.create_context_pack", new_callable=AsyncMock)
def test_create_context_pack(mock_create):
    mock_create.return_value = {"id": "ctx:123", "status": "ready"}
    response = client.post(
        "/api/context-packs",
        json={
            "name": "Weekly synthesis",
            "source_ids": ["source:1"],
            "note_ids": ["note:2"],
            "max_tokens": 12000
        }
    )
    assert response.status_code == 200
    assert response.json() == {"id": "ctx:123", "status": "ready"}
    mock_create.assert_called_once_with(
        name="Weekly synthesis",
        source_ids=["source:1"],
        note_ids=["note:2"],
        allowed_provider_modes=None,
        max_tokens=12000
    )

@patch("api.routers.context_packs.get_context_pack_detail", new_callable=AsyncMock)
def test_get_context_pack(mock_get):
    mock_get.return_value = {"id": "ctx:123", "status": "ready"}
    response = client.get("/api/context-packs/ctx:123")
    assert response.status_code == 200
    assert response.json() == {"id": "ctx:123", "status": "ready"}
    mock_get.assert_called_once_with("ctx:123")

# 3. Test Recipes Endpoints
@patch("api.routers.recipes.execute_recipe", new_callable=AsyncMock)
def test_run_recipe(mock_execute):
    mock_execute.return_value = {"run_id": "run:123", "status": "PASS"}
    response = client.post(
        "/api/recipes/writing-brief/runs",
        json={
            "context_pack_id": "ctx:123",
            "model_id": "model:local",
            "provider_mode": "local",
            "output": {"save_as_note": True, "notebook_id": "notebook:1"}
        }
    )
    assert response.status_code == 200
    assert response.json() == {"run_id": "run:123", "status": "PASS"}
    mock_execute.assert_called_once_with(
        recipe_id="writing-brief",
        context_pack_id="ctx:123",
        model_id="model:local",
        provider_mode="local",
        notebook_id="notebook:1"
    )

@patch("api.routers.recipes.get_recipe_run_by_id", new_callable=AsyncMock)
def test_get_recipe_run(mock_get):
    mock_get.return_value = {"recipe_id": "writing-brief", "model_id": "model:local"}
    response = client.get("/api/recipes/runs/run:123")
    assert response.status_code == 200
    assert response.json() == {"recipe_id": "writing-brief", "model_id": "model:local"}
    mock_get.assert_called_once_with("run:123")

# 4. Test Privacy Endpoints
@patch("api.routers.privacy.check_privacy_gate", new_callable=AsyncMock)
def test_check_privacy(mock_check):
    mock_check.return_value = {"status": "PASS", "privacy_report_id": "report:123"}
    response = client.post(
        "/api/privacy/check",
        json={
            "provider_mode": "local",
            "text": "clean text",
            "allowed_provider_modes": ["local"],
            "destination": "ollama",
            "context_items": ["source:1"]
        }
    )
    assert response.status_code == 200
    assert response.json() == {"status": "PASS", "privacy_report_id": "report:123"}
    mock_check.assert_called_once_with(
        provider_mode="local",
        text="clean text",
        allowed_provider_modes=["local"],
        destination="ollama",
        context_items=["source:1"]
    )

# 5. Test Exports Endpoints
@patch("api.routers.exports.perform_export", new_callable=AsyncMock)
def test_perform_export(mock_export):
    mock_export.return_value = {"export_id": "exp:123", "status": "PASS"}
    response = client.post(
        "/api/exports",
        json={
            "target": {"type": "notebook", "id": "notebook:1"},
            "format": "markdown",
            "include_sources": False,
            "include_ai_trace": True,
            "scan_before_export": True
        }
    )
    assert response.status_code == 200
    assert response.json() == {"export_id": "exp:123", "status": "PASS"}
    mock_export.assert_called_once_with(
        target_type="notebook",
        target_id="notebook:1",
        format="markdown",
        include_sources=False,
        include_ai_trace=True,
        scan_before_export=True
    )
