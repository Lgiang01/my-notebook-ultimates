from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy-and-strength",
        **overrides,
    }
    return Settings.from_env(env)


app = create_app(settings=make_settings())
client = TestClient(app)


def make_insight():
    insight = MagicMock()
    insight.id = "source_insight:123"
    insight.insight_type = "summary"
    insight.content = "Insight body"
    insight.created = "2026-06-19T10:00:00Z"
    insight.updated = "2026-06-19T10:30:00Z"
    insight.delete = AsyncMock()
    insight.get_source = AsyncMock()
    insight.save_as_note = AsyncMock()
    return insight


def make_source():
    source = MagicMock()
    source.id = "source:123"
    source.title = "Source title"
    return source


def make_note():
    note = MagicMock()
    note.id = "note:123"
    note.title = "summary from source Source title"
    note.content = "Insight body"
    note.note_type = "human"
    note.created = "2026-06-19T10:00:00Z"
    note.updated = "2026-06-19T10:30:00Z"
    return note


@patch("api.routers.insights.SourceInsight.get", new_callable=AsyncMock)
def test_get_insight(mock_get):
    insight = make_insight()
    insight.get_source.return_value = make_source()
    mock_get.return_value = insight

    response = client.get("/api/insights/source_insight:123")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "source_insight:123"
    assert data["source_id"] == "source:123"
    assert data["insight_type"] == "summary"
    insight.get_source.assert_awaited_once()


@patch("api.routers.insights.SourceInsight.get", new_callable=AsyncMock)
def test_get_insight_not_found(mock_get):
    mock_get.return_value = None

    response = client.get("/api/insights/source_insight:missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Insight not found"


@patch("api.routers.insights.SourceInsight.get", new_callable=AsyncMock)
def test_delete_insight(mock_get):
    insight = make_insight()
    mock_get.return_value = insight

    response = client.delete("/api/insights/source_insight:123")

    assert response.status_code == 200
    assert response.json()["message"] == "Insight deleted successfully"
    insight.delete.assert_awaited_once()


@patch("api.routers.insights.SourceInsight.get", new_callable=AsyncMock)
def test_save_insight_as_note(mock_get):
    insight = make_insight()
    note = make_note()
    insight.save_as_note.return_value = note
    mock_get.return_value = insight

    response = client.post(
        "/api/insights/source_insight:123/save-as-note",
        json={"notebook_id": "notebook:123"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "note:123"
    assert data["content"] == "Insight body"
    insight.save_as_note.assert_awaited_once_with("notebook:123")
