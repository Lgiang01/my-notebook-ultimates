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


def make_note(
    note_id: str = "note:123",
    title: str = "Test Note",
    content: str = "Body",
    note_type: str = "human",
):
    note = MagicMock()
    note.id = note_id
    note.title = title
    note.content = content
    note.note_type = note_type
    note.created = "2026-06-19T10:00:00Z"
    note.updated = "2026-06-19T10:30:00Z"
    note.save = AsyncMock(return_value="cmd:embed-note")
    note.delete = AsyncMock()
    note.add_to_notebook = AsyncMock()
    return note


@patch("api.routers.notes.Note.get_all", new_callable=AsyncMock)
def test_list_notes(mock_get_all):
    mock_get_all.return_value = [make_note()]

    response = client.get("/api/notes")

    assert response.status_code == 200
    data = response.json()
    assert data[0]["id"] == "note:123"
    assert data[0]["content"] == "Body"
    mock_get_all.assert_awaited_once_with(order_by="updated desc")


@patch("api.routers.notes.Notebook.get", new_callable=AsyncMock)
def test_list_notes_by_notebook(mock_notebook_get):
    notebook = MagicMock()
    notebook.get_notes = AsyncMock(return_value=[make_note()])
    mock_notebook_get.return_value = notebook

    response = client.get("/api/notes?notebook_id=notebook:123")

    assert response.status_code == 200
    assert response.json()[0]["id"] == "note:123"
    mock_notebook_get.assert_awaited_once_with("notebook:123")
    notebook.get_notes.assert_awaited_once()


@patch("api.routers.notes.Notebook.get", new_callable=AsyncMock)
@patch("api.routers.notes.Note")
def test_create_note_links_notebook(mock_note_cls, mock_notebook_get):
    note = make_note(note_id="note:new", title="New Note")
    mock_note_cls.return_value = note
    mock_notebook_get.return_value = MagicMock()

    response = client.post(
        "/api/notes",
        json={
            "title": "New Note",
            "content": "New Content",
            "note_type": "human",
            "notebook_id": "notebook:123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "note:new"
    assert data["command_id"] == "cmd:embed-note"
    mock_note_cls.assert_called_once_with(
        title="New Note",
        content="New Content",
        note_type="human",
    )
    note.save.assert_awaited_once()
    note.add_to_notebook.assert_awaited_once_with("notebook:123")


@patch("api.routers.notes.prompt_graph.ainvoke", new_callable=AsyncMock)
@patch("api.routers.notes.Note")
def test_create_ai_note_autogenerates_title(mock_note_cls, mock_prompt):
    note = make_note(note_id="note:ai", title="Generated Title", note_type="ai")
    mock_note_cls.return_value = note
    mock_prompt.return_value = {"output": "Generated Title"}

    response = client.post(
        "/api/notes",
        json={"content": "AI generated note body", "note_type": "ai"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Generated Title"
    mock_prompt.assert_awaited_once()
    mock_note_cls.assert_called_once_with(
        title="Generated Title",
        content="AI generated note body",
        note_type="ai",
    )


def test_create_note_rejects_invalid_type():
    response = client.post(
        "/api/notes",
        json={"title": "Bad", "content": "Body", "note_type": "draft"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "note_type must be 'human' or 'ai'"


@patch("api.routers.notes.Note.get", new_callable=AsyncMock)
def test_get_note(mock_get):
    mock_get.return_value = make_note()

    response = client.get("/api/notes/note:123")

    assert response.status_code == 200
    assert response.json()["id"] == "note:123"
    mock_get.assert_awaited_once_with("note:123")


@patch("api.routers.notes.Note.get", new_callable=AsyncMock)
def test_update_note(mock_get):
    note = make_note()
    mock_get.return_value = note

    response = client.put(
        "/api/notes/note:123",
        json={"title": "Updated", "content": "Updated body", "note_type": "ai"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated"
    assert note.title == "Updated"
    assert note.content == "Updated body"
    assert note.note_type == "ai"
    note.save.assert_awaited_once()


@patch("api.routers.notes.Note.get", new_callable=AsyncMock)
def test_delete_note(mock_get):
    note = make_note()
    mock_get.return_value = note

    response = client.delete("/api/notes/note:123")

    assert response.status_code == 200
    assert response.json()["message"] == "Note deleted successfully"
    note.delete.assert_awaited_once()
