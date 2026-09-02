import json
from unittest.mock import AsyncMock, patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings
from my_notebook.exceptions import NotFoundError, OpenNotebookError


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)


app = create_app(settings=make_settings())
client = TestClient(app)


# ============================================================================
# Transformations Endpoints Tests
# ============================================================================


@patch("api.routers.transformations.Transformation.get_all", new_callable=AsyncMock)
def test_get_transformations(mock_get_all):
    mock_transformation = MagicMock()
    mock_transformation.id = "transformation:123"
    mock_transformation.name = "test_trans"
    mock_transformation.title = "Test Trans"
    mock_transformation.description = "Desc"
    mock_transformation.prompt = "Prompt"
    mock_transformation.apply_default = False
    mock_transformation.created = "2026-06-19T00:00:00"
    mock_transformation.updated = "2026-06-19T00:00:00"

    mock_get_all.return_value = [mock_transformation]

    response = client.get("/api/transformations")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == "transformation:123"
    mock_get_all.assert_called_once_with(order_by="name asc")


@patch("api.routers.transformations.Transformation.save", new_callable=AsyncMock)
def test_create_transformation(mock_save):
    response = client.post(
        "/api/transformations",
        json={
            "name": "test_create",
            "title": "Test Create",
            "description": "Desc",
            "prompt": "Prompt",
            "apply_default": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["name"] == "test_create"
    mock_save.assert_called_once()


@patch("api.routers.transformations.transformation_graph.ainvoke", new_callable=AsyncMock)
@patch("api.routers.transformations.Model.get", new_callable=AsyncMock)
@patch("api.routers.transformations.Transformation.get", new_callable=AsyncMock)
def test_execute_transformation(mock_get_trans, mock_get_model, mock_ainvoke):
    # Mock existence
    mock_get_trans.return_value = MagicMock()
    mock_get_model.return_value = MagicMock()

    mock_ainvoke.return_value = {"output": "Transformed result"}

    response = client.post(
        "/api/transformations/execute",
        json={
            "transformation_id": "transformation:123",
            "input_text": "input content",
            "model_id": "model:local",
        },
    )
    assert response.status_code == 200
    assert response.json()["output"] == "Transformed result"
    mock_ainvoke.assert_called_once()


@patch("api.routers.transformations.Transformation.get", new_callable=AsyncMock)
def test_execute_transformation_not_found(mock_get_trans):
    mock_get_trans.return_value = None

    response = client.post(
        "/api/transformations/execute",
        json={
            "transformation_id": "transformation:missing",
            "input_text": "input content",
            "model_id": "model:local",
        },
    )
    assert response.status_code == 404
    assert "Transformation not found" in response.json()["detail"]


# ============================================================================
# Search Endpoints Tests
# ============================================================================


@patch("api.routers.search.text_search", new_callable=AsyncMock)
def test_text_search(mock_text_search):
    mock_text_search.return_value = [{"id": "source:123", "title": "Matched source"}]

    response = client.post(
        "/api/search",
        json={
            "query": "query string",
            "type": "text",
        },
    )
    assert response.status_code == 200
    assert response.json()["search_type"] == "text"
    assert response.json()["total_count"] == 1
    mock_text_search.assert_called_once_with(
        keyword="query string",
        results=100,
        source=True,
        note=True,
    )


@patch("api.routers.search.model_manager.get_embedding_model", new_callable=AsyncMock)
@patch("api.routers.search.Model.get", new_callable=AsyncMock)
def test_ask_simple_no_embedding_model(mock_get_model, mock_get_emb):
    mock_get_model.return_value = MagicMock(id="model:local")
    mock_get_emb.return_value = None

    response = client.post(
        "/api/search/ask/simple",
        json={
            "question": "what is this?",
            "strategy_model": "model:local",
            "answer_model": "model:local",
            "final_answer_model": "model:local",
        },
    )
    assert response.status_code == 400
    assert "requires an embedding model" in response.json()["detail"]


@patch("api.routers.search.ask_graph.astream")
@patch("api.routers.search.model_manager.get_embedding_model", new_callable=AsyncMock)
@patch("api.routers.search.Model.get", new_callable=AsyncMock)
def test_ask_streaming_success(mock_get_model, mock_get_emb, mock_astream):
    # Mock models exist
    mock_get_model.return_value = MagicMock(id="model:local")
    mock_get_emb.return_value = MagicMock()

    # Mock ask_graph.astream yielding chunks
    async def mock_generator(*args, **kwargs):
        class MockStrategy:
            reasoning = "Test reasoning"
            searches = []

        yield {"agent": {"strategy": MockStrategy()}}
        yield {"provide_answer": {"answers": ["Mock query answer"]}}
        yield {"write_final_answer": {"final_answer": "Final synthesized answer"}}

    mock_astream.side_effect = mock_generator

    response = client.post(
        "/api/search/ask",
        json={
            "question": "how does this work?",
            "strategy_model": "model:local",
            "answer_model": "model:local",
            "final_answer_model": "model:local",
        },
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["connection"] == "keep-alive"

    # Read SSE payload
    lines = response.text.split("\n\n")
    assert any("strategy" in line for line in lines)
    assert any("answer" in line for line in lines)
    assert any("final_answer" in line for line in lines)


@patch("api.routers.search.vector_search", new_callable=AsyncMock)
@patch("api.routers.search.model_manager.get_embedding_model", new_callable=AsyncMock)
def test_vector_search(mock_get_emb, mock_vector_search):
    mock_get_emb.return_value = MagicMock()
    mock_vector_search.return_value = [{"id": "source:123", "title": "Matched source"}]

    response = client.post(
        "/api/search",
        json={
            "query": "query string",
            "type": "vector",
        },
    )
    assert response.status_code == 200
    assert response.json()["search_type"] == "vector"
    assert response.json()["total_count"] == 1


@patch("api.routers.search.ask_graph.astream")
@patch("api.routers.search.model_manager.get_embedding_model", new_callable=AsyncMock)
@patch("api.routers.search.Model.get", new_callable=AsyncMock)
def test_ask_simple_success(mock_get_model, mock_get_emb, mock_astream):
    mock_get_model.return_value = MagicMock(id="model:local")
    mock_get_emb.return_value = MagicMock()

    async def mock_generator(*args, **kwargs):
        yield {"write_final_answer": {"final_answer": "Final synthesized answer"}}

    mock_astream.side_effect = mock_generator

    response = client.post(
        "/api/search/ask/simple",
        json={
            "question": "how does this work?",
            "strategy_model": "model:local",
            "answer_model": "model:local",
            "final_answer_model": "model:local",
        },
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "Final synthesized answer"


# ============================================================================
# Source Chat Endpoints Tests
# ============================================================================


@patch("api.routers.source_chat.source_chat_graph.ainvoke", new_callable=AsyncMock)
def test_source_chat_success(mock_ainvoke):
    from langchain_core.messages import AIMessage
    mock_ainvoke.return_value = {
        "messages": [AIMessage(content="Hello! This is a mock response.")],
        "context_indicators": {"sources": ["source-123"]}
    }

    response = client.post(
        "/api/source-chat/source-123",
        json={"message": "hello model"}
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Hello! This is a mock response."
    assert response.json()["session_id"].startswith("source-chat-")
    assert response.json()["context_indicators"] == {"sources": ["source-123"]}


@patch("api.routers.source_chat.source_chat_graph.ainvoke", new_callable=AsyncMock)
def test_source_chat_with_payload_options(mock_ainvoke):
    from langchain_core.messages import AIMessage
    mock_ainvoke.return_value = {
        "messages": [AIMessage(content="Custom session response.")],
        "context_indicators": None
    }

    response = client.post(
        "/api/source-chat/source-123",
        json={
            "message": "hello custom",
            "session_id": "session-custom-123",
            "model_id": "model:custom"
        }
    )
    assert response.status_code == 200
    assert response.json()["message"] == "Custom session response."
    assert response.json()["session_id"] == "session-custom-123"
    
    # Assert correct parameters were passed to invoke
    mock_ainvoke.assert_called_once()
    args, kwargs = mock_ainvoke.call_args
    assert args[0]["model_override"] == "model:custom"
    assert args[1]["configurable"]["thread_id"] == "session-custom-123"
    assert args[1]["configurable"]["model_id"] == "model:custom"


@patch("api.routers.source_chat.source_chat_graph.ainvoke", new_callable=AsyncMock)
def test_source_chat_missing_messages(mock_ainvoke):
    mock_ainvoke.return_value = {}  # missing messages

    response = client.post(
        "/api/source-chat/source-123",
        json={"message": "hello model"}
    )
    assert response.status_code == 500
    assert response.json()["detail"] == "The requested operation could not be completed."


@patch("api.routers.source_chat.source_chat_graph.ainvoke", new_callable=AsyncMock)
def test_source_chat_exception(mock_ainvoke):
    mock_ainvoke.side_effect = Exception("Internal DB error or LLM failure")

    response = client.post(
        "/api/source-chat/source-123",
        json={"message": "hello model"}
    )
    assert response.status_code == 500
    assert response.json()["detail"] == "The requested operation could not be completed."

