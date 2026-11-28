from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from my_notebook.domain.notebook import Source
from my_notebook.graphs.tools import get_current_timestamp
from my_notebook.graphs.prompt import PatternChainState, graph as prompt_graph
from my_notebook.graphs.transformation import (
    TransformationState,
    run_transformation,
    graph as transformation_graph,
)
from my_notebook.graphs.ask import graph as ask_graph
from my_notebook.graphs.chat import graph as chat_graph
from my_notebook.graphs.source_chat import source_chat_graph


class TestGraphTools:
    def test_get_current_timestamp_format(self):
        """Test timestamp tool returns correct format."""
        timestamp = get_current_timestamp.func()
        assert isinstance(timestamp, str)
        assert len(timestamp) == 14
        assert timestamp.isdigit()

    def test_get_current_timestamp_is_tool(self):
        """Test that function is properly decorated as a tool."""
        assert hasattr(get_current_timestamp, "name")
        assert hasattr(get_current_timestamp, "description")


class TestPromptGraph:
    def test_pattern_chain_state_structure(self):
        """Test PatternChainState structure and fields."""
        state = PatternChainState(
            prompt="Test prompt", parser=None, input_text="Test input", output=""
        )
        assert state["prompt"] == "Test prompt"
        assert state["parser"] is None
        assert state["input_text"] == "Test input"
        assert state["output"] == ""

    def test_prompt_graph_compilation(self):
        """Test that prompt graph compiles correctly."""
        assert prompt_graph is not None
        assert hasattr(prompt_graph, "ainvoke")


class TestTransformationGraph:
    def test_transformation_state_structure(self):
        from my_notebook.domain.transformation import Transformation

        mock_source = MagicMock(spec=Source)
        mock_transformation = MagicMock(spec=Transformation)

        state = TransformationState(
            input_text="Test text",
            source=mock_source,
            transformation=mock_transformation,
            output="",
        )
        assert state["input_text"] == "Test text"
        assert state["source"] == mock_source
        assert state["transformation"] == mock_transformation
        assert state["output"] == ""

    @pytest.mark.asyncio
    async def test_run_transformation_assertion_no_content(self):
        from my_notebook.domain.transformation import Transformation

        mock_transformation = MagicMock(spec=Transformation)
        state = {
            "input_text": None,
            "transformation": mock_transformation,
            "source": None,
        }
        config = {"configurable": {"model_id": None}}

        with pytest.raises(AssertionError, match="No content to transform"):
            await run_transformation(state, config)

    def test_transformation_graph_compilation(self):
        """Test that transformation graph compiles correctly."""
        assert transformation_graph is not None
        assert hasattr(transformation_graph, "ainvoke")


class TestSaveSourceTitlePreservation:
    @pytest.mark.asyncio
    @patch("my_notebook.graphs.source.Source.get")
    async def test_custom_title_preserved(self, mock_get):
        """User-set title is NOT overwritten by content_state.title."""
        from my_notebook.graphs.source import save_source

        mock_source = MagicMock(spec=Source)
        mock_source.title = "My Custom Research Title"
        mock_source.save = AsyncMock()
        mock_get.return_value = mock_source

        content_state = MagicMock()
        content_state.title = "video.mp4"
        content_state.url = "https://example.com"
        content_state.file_path = None
        content_state.content = "Some content"

        state = {
            "source_id": "source:123",
            "content_state": content_state,
            "embed": False,
            "apply_transformations": [],
        }

        await save_source(state)
        assert mock_source.title == "My Custom Research Title"
        mock_source.save.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("my_notebook.graphs.source.Source.get")
    async def test_placeholder_title_replaced(self, mock_get):
        """Placeholder 'Processing...' title IS replaced by extracted title."""
        from my_notebook.graphs.source import save_source

        mock_source = MagicMock(spec=Source)
        mock_source.title = "Processing..."
        mock_source.save = AsyncMock()
        mock_get.return_value = mock_source

        content_state = MagicMock()
        content_state.title = "Extracted Article Title"
        content_state.url = "https://example.com"
        content_state.file_path = None
        content_state.content = "Some content"

        state = {
            "source_id": "source:123",
            "content_state": content_state,
            "embed": False,
            "apply_transformations": [],
        }

        await save_source(state)
        assert mock_source.title == "Extracted Article Title"
        mock_source.save.assert_awaited_once()


class TestGraphCompilation:
    def test_graphs_compile(self):
        assert ask_graph is not None
        assert chat_graph is not None
        assert source_chat_graph is not None


class TestGraphMockExecution:
    @pytest.mark.asyncio
    @patch("my_notebook.database.checkpoint.repo_query", new_callable=AsyncMock)
    @patch("my_notebook.graphs.chat.provision_langchain_model", new_callable=AsyncMock)
    @patch("my_notebook.ai.models.Model.get", new_callable=AsyncMock)
    async def test_chat_graph_mock_run(self, mock_model_get, mock_provision, mock_repo_query):
        # Mock Model.get to return a mock Model
        mock_model_obj = MagicMock()
        mock_model_obj.provider = "ollama"
        mock_model_obj.name = "llama3"
        mock_model_get.return_value = mock_model_obj

        # Mock model response
        mock_model = MagicMock()
        mock_model.ainvoke = AsyncMock(return_value=AIMessage(content="Hello! This is a mock chat response."))
        mock_provision.return_value = mock_model

        # Mock database query results for the checkpointer
        mock_repo_query.return_value = []

        import uuid
        session_id = f"session-{uuid.uuid4()}"
        input_state = {
            "messages": [HumanMessage(content="Hello AI")],
            "notebook": None,
            "context": "",
            "context_config": {},
            "model_override": "model:local",
        }
        config = {
            "configurable": {
                "thread_id": session_id,
                "model_id": "model:local",
            }
        }

        res = await chat_graph.ainvoke(input_state, config)
            
        assert len(res["messages"]) == 2
        assert res["messages"][-1].content == "Hello! This is a mock chat response."


class TestPromptRendering:
    def test_ask_entry_rendering(self):
        from ai_prompter import Prompter
        prompter = Prompter(prompt_template="ask/entry")
        res = prompter.render(data={"question": "Test question", "format_instructions": "JSON format"})
        assert "Test question" in res

    def test_ask_query_process_rendering(self):
        from ai_prompter import Prompter
        prompter = Prompter(prompt_template="ask/query_process")
        res = prompter.render(data={
            "question": "Test question",
            "term": "deep learning",
            "instructions": "Describe it",
            "results": "mock results",
            "ids": ["source:123"]
        })
        assert "Test question" in res
        assert "deep learning" in res

    def test_ask_final_answer_rendering(self):
        from ai_prompter import Prompter
        prompter = Prompter(prompt_template="ask/final_answer")
        res = prompter.render(data={
            "question": "Test question",
            "strategy": "mock strategy",
            "answers": ["Answer 1"]
        })
        assert "Test question" in res

    def test_chat_system_rendering(self):
        from ai_prompter import Prompter
        prompter = Prompter(prompt_template="chat/system")
        res = prompter.render(data={
            "notebook": MagicMock(name="Test Notebook", description="Desc"),
            "context": "Test context"
        })
        assert "Test Notebook" in res
        assert "Test context" in res

    def test_source_chat_system_rendering(self):
        from ai_prompter import Prompter
        prompter = Prompter(prompt_template="source_chat/system")
        res = prompter.render(data={
            "source": MagicMock(id="source:123", title="Test Title", topics=["A", "B"]),
            "context": "Test context"
        })
        assert "source:123" in res
        assert "Test Title" in res

