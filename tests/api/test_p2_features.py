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

# 1. Test Clipper Ingest Endpoints
@patch("api.routers.clipper.ingest_clipped_page", new_callable=AsyncMock)
def test_clipper_ingest(mock_ingest):
    class MockSource:
        id = "source:clipper_123"
        title = "Test Article Title"
        status = "unprocessed"
        tags = ["web-clipper"]
    
    mock_ingest.return_value = MockSource()
    
    payload = {
        "url": "https://example.com/article",
        "title": "Test Article Title",
        "text": "This is raw text content from clipper.",
        "html": "<html><body>This is raw text content from clipper.</body></html>"
    }
    
    response = client.post("/api/clipper/ingest", json=payload)
    
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["source_id"] == "source:clipper_123"
    assert response.json()["title"] == "Test Article Title"
    
    mock_ingest.assert_called_once_with(
        url="https://example.com/article",
        title="Test Article Title",
        text="This is raw text content from clipper.",
        html="<html><body>This is raw text content from clipper.</body></html>"
    )

# 2. Test Digest Generation & Retrieve Endpoints
@patch("api.routers.digest.format_digest_response", new_callable=AsyncMock)
@patch("api.routers.digest.generate_daily_digest", new_callable=AsyncMock)
def test_generate_digest(mock_generate, mock_format):
    class MockNote:
        id = "note:digest_123"
        title = "Daily Digest - 12/06/2026"
        content = "Mocked digest contents"
        
    mock_generate.return_value = MockNote()
    
    mock_format.return_value = {
        "id": "note:digest_123",
        "title": "Daily Digest - 12/06/2026",
        "date": "2026-06-12",
        "content": "Mocked digest contents",
        "sourcesInDigest": [],
        "notesInDigest": [],
        "openQuestions": ["How to optimize local AI?"],
        "todoNext": ["Read more documentations"],
        "createdAt": "2026-06-12T15:30:00Z"
    }
    
    response = client.post("/api/digest/generate")
    
    assert response.status_code == 200
    assert response.json()["id"] == "note:digest_123"
    assert "openQuestions" in response.json()
    assert response.json()["openQuestions"] == ["How to optimize local AI?"]
    
    mock_generate.assert_called_once()
    mock_format.assert_called_once()

@patch("api.routers.digest.format_digest_response", new_callable=AsyncMock)
@patch("api.routers.digest.get_latest_digest", new_callable=AsyncMock)
def test_get_latest_digest(mock_get_latest, mock_format):
    class MockNote:
        id = "note:digest_123"
        
    mock_get_latest.return_value = MockNote()
    
    mock_format.return_value = {
        "id": "note:digest_123",
        "title": "Daily Digest - 12/06/2026",
        "date": "2026-06-12",
        "content": "Mocked digest contents",
        "sourcesInDigest": [],
        "notesInDigest": [],
        "openQuestions": ["How to optimize local AI?"],
        "todoNext": ["Read more documentations"],
        "createdAt": "2026-06-12T15:30:00Z"
    }
    
    response = client.get("/api/digest/latest")
    
    assert response.status_code == 200
    assert response.json()["id"] == "note:digest_123"
    mock_get_latest.assert_called_once()
    mock_format.assert_called_once()

@patch("api.routers.digest.get_latest_digest", new_callable=AsyncMock)
def test_get_latest_digest_none(mock_get_latest):
    mock_get_latest.return_value = None
    response = client.get("/api/digest/latest")
    assert response.status_code == 200
    assert response.json() is None

from my_notebook.exceptions import SecurityError, ConfigurationError

@patch("api.routers.digest.generate_daily_digest", new_callable=AsyncMock)
def test_generate_digest_security_error(mock_generate):
    mock_generate.side_effect = SecurityError("Blocked by privacy scan")
    response = client.post("/api/digest/generate")
    assert response.status_code == 403
    assert "Blocked by privacy scan" in response.json()["detail"]

@patch("api.routers.digest.generate_daily_digest", new_callable=AsyncMock)
def test_generate_digest_configuration_error(mock_generate):
    mock_generate.side_effect = ConfigurationError("Model not found")
    response = client.post("/api/digest/generate")
    assert response.status_code == 422
    assert "Model not found" in response.json()["detail"]

@patch("api.routers.digest.get_daily_summary", new_callable=AsyncMock)
def test_get_daily_summary(mock_summary):
    mock_summary.return_value = {
        "sourcesCount": 2,
        "notesCount": 1,
        "recentSources": [{"id": "src:1", "title": "Test Source", "time": "14:20"}],
        "recentNotes": []
    }
    response = client.get("/api/digest/summary")
    assert response.status_code == 200
    assert response.json()["sourcesCount"] == 2
    assert response.json()["recentSources"][0]["title"] == "Test Source"


# 3. Test Clipper Token Auth
@patch("api.routers.clipper.ingest_clipped_page", new_callable=AsyncMock)
def test_clipper_auth_workflow(mock_ingest):
    # Setup settings with a password
    auth_settings = make_settings(
        MY_NOTEBOOK_PASSWORD="securepassword",
        MY_NOTEBOOK_CLIPPER_TOKEN="my-clipper-token"
    )
    auth_app = create_app(settings=auth_settings)
    auth_client = TestClient(auth_app)
    
    # Check GET /api/clipper/token requires password authentication
    # Missing auth header -> 401
    resp = auth_client.get("/api/clipper/token")
    assert resp.status_code == 401
    
    # Invalid password -> 401
    resp = auth_client.get(
        "/api/clipper/token",
        headers={"Authorization": "Bearer wrongpassword"}
    )
    assert resp.status_code == 401
    
    # Correct password -> 200, returns token
    resp = auth_client.get(
        "/api/clipper/token",
        headers={"Authorization": "Bearer securepassword"}
    )
    assert resp.status_code == 200
    assert resp.json() == {"token": "my-clipper-token"}
    
    # Check POST /api/clipper/ingest
    payload = {
        "url": "https://example.com/article",
        "title": "Test Article Title",
    }
    
    class MockSource:
        id = "source:clipper_123"
        title = "Test Article Title"
        status = "unprocessed"
        tags = ["web-clipper"]
    mock_ingest.return_value = MockSource()
    
    # Missing auth header -> 401 (since /api/clipper/ingest is no longer public)
    resp = auth_client.post("/api/clipper/ingest", json=payload)
    assert resp.status_code == 401
    
    # Invalid token -> 401
    resp = auth_client.post(
        "/api/clipper/ingest",
        json=payload,
        headers={"Authorization": "Bearer wrong-token"}
    )
    assert resp.status_code == 401
    
    # Valid clipper token -> 200
    resp = auth_client.post(
        "/api/clipper/ingest",
        json=payload,
        headers={"Authorization": "Bearer my-clipper-token"}
    )
    assert resp.status_code == 200
    
    # Valid password should also be accepted -> 200
    resp = auth_client.post(
        "/api/clipper/ingest",
        json=payload,
        headers={"Authorization": "Bearer securepassword"}
    )
    assert resp.status_code == 200

