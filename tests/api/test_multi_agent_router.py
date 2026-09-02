from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings() -> Settings:
    return Settings.from_env({
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy"
    })


app = create_app(settings=make_settings())


@patch("api.routers.agent_workflows.execute_multi_agent_workflow", new_callable=AsyncMock)
def test_create_multi_agent_run(mock_execute) -> None:
    mock_execute.return_value = {
        "id": "agent_workflow_run:1",
        "status": "completed",
        "citations": ["source:1"],
    }

    response = TestClient(app).post(
        "/api/agent-workflows/runs",
        json={
            "objective": "Write a cited brief",
            "context_pack_id": "context_pack:1",
            "model_id": "model:local",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


@patch("api.routers.agent_workflows.get_multi_agent_workflow", new_callable=AsyncMock)
def test_get_multi_agent_run(mock_get) -> None:
    mock_get.return_value = {
        "id": "agent_workflow_run:1",
        "status": "completed",
    }

    response = TestClient(app).get(
        "/api/agent-workflows/runs/agent_workflow_run:1"
    )

    assert response.status_code == 200
