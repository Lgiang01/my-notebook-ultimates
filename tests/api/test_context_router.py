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


def make_source(source_id: str = "source:123", title: str = "Source"):
    source = MagicMock()
    source.id = source_id
    source.get_context = AsyncMock(return_value={"id": source_id, "title": title})
    return source


def make_note(note_id: str = "note:123", title: str = "Note"):
    note = MagicMock()
    note.id = note_id
    note.get_context = MagicMock(return_value={"id": note_id, "title": title})
    return note


@patch("api.routers.context.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_context_default(mock_notebook_get):
    source = make_source()
    note = make_note()
    notebook = MagicMock()
    notebook.get_sources = AsyncMock(return_value=[source])
    notebook.get_notes = AsyncMock(return_value=[note])
    mock_notebook_get.return_value = notebook

    response = client.post(
        "/api/notebooks/notebook:123/context",
        json={"notebook_id": "notebook:123"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["notebook_id"] == "notebook:123"
    assert data["sources"] == [{"id": "source:123", "title": "Source"}]
    assert data["notes"] == [{"id": "note:123", "title": "Note"}]
    assert data["total_tokens"] >= 0
    source.get_context.assert_awaited_once_with(context_size="short")
    note.get_context.assert_called_once_with(context_size="short")


@patch("api.routers.context.Note.get", new_callable=AsyncMock)
@patch("api.routers.context.Source.get", new_callable=AsyncMock)
@patch("api.routers.context.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_context_with_config(mock_notebook_get, mock_source_get, mock_note_get):
    source = make_source(source_id="source:abc", title="Long Source")
    note = make_note(note_id="note:def", title="Long Note")
    mock_notebook_get.return_value = MagicMock()
    mock_source_get.return_value = source
    mock_note_get.return_value = note

    response = client.post(
        "/api/notebooks/notebook:123/context",
        json={
            "notebook_id": "notebook:123",
            "context_config": {
                "sources": {
                    "abc": "full content",
                    "source:skip": "not in context",
                },
                "notes": {
                    "def": "full content",
                    "note:skip": "not in context",
                },
            },
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["sources"] == [{"id": "source:abc", "title": "Long Source"}]
    assert data["notes"] == [{"id": "note:def", "title": "Long Note"}]
    mock_source_get.assert_awaited_once_with("source:abc")
    mock_note_get.assert_awaited_once_with("note:def")
    source.get_context.assert_awaited_once_with(context_size="long")
    note.get_context.assert_called_once_with(context_size="long")


@patch("api.routers.context.Notebook.get", new_callable=AsyncMock)
def test_get_notebook_context_not_found(mock_notebook_get):
    mock_notebook_get.return_value = None

    response = client.post(
        "/api/notebooks/notebook:missing/context",
        json={"notebook_id": "notebook:missing"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Notebook not found"
