from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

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


@patch("api.routers.commands.CommandService.submit_command_job", new_callable=AsyncMock)
def test_submit_command_job(mock_submit):
    mock_submit.return_value = "command:job123"

    response = client.post(
        "/api/commands/jobs",
        json={
            "app": "my_notebook",
            "command": "process_source",
            "input": {"source_id": "source:123"},
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "command:job123"
    assert data["status"] == "submitted"
    mock_submit.assert_awaited_once_with(
        module_name="my_notebook",
        command_name="process_source",
        command_args={"source_id": "source:123"},
    )


@patch("api.routers.commands.CommandService.get_command_status", new_callable=AsyncMock)
def test_get_command_status(mock_status):
    mock_status.return_value = {
        "job_id": "command:job123",
        "status": "completed",
        "result": {"ok": True},
        "error_message": None,
        "created": "2026-06-19T10:00:00Z",
        "updated": "2026-06-19T10:01:00Z",
        "progress": {"processed": 1},
    }

    response = client.get("/api/commands/jobs/command:job123")

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    mock_status.assert_awaited_once_with("command:job123")


@patch("api.routers.commands.CommandService.list_command_jobs", new_callable=AsyncMock)
def test_list_command_jobs(mock_list):
    mock_list.return_value = [{"id": "command:job123", "status": "running"}]

    response = client.get(
        "/api/commands/jobs?command_filter=process_source&status_filter=running&limit=5"
    )

    assert response.status_code == 200
    assert response.json()[0]["id"] == "command:job123"
    mock_list.assert_awaited_once_with(
        command_filter="process_source",
        status_filter="running",
        limit=5,
    )


@patch("api.routers.commands.CommandService.cancel_command_job", new_callable=AsyncMock)
def test_cancel_command_job(mock_cancel):
    mock_cancel.return_value = True

    response = client.delete("/api/commands/jobs/command:job123")

    assert response.status_code == 200
    assert response.json() == {"job_id": "command:job123", "cancelled": True}
    mock_cancel.assert_awaited_once_with("command:job123")


@patch("api.routers.commands.registry.get_all_commands")
def test_registry_debug(mock_get_all):
    mock_get_all.return_value = [
        SimpleNamespace(app_id="my_notebook", name="process_source"),
        SimpleNamespace(app_id="my_notebook", name="embed_note"),
    ]

    response = client.get("/api/commands/registry/debug")

    assert response.status_code == 200
    data = response.json()
    assert data["total_commands"] == 2
    assert data["commands_by_app"]["my_notebook"] == [
        "process_source",
        "embed_note",
    ]
    assert data["command_items"][0]["full_id"] == "my_notebook.process_source"
