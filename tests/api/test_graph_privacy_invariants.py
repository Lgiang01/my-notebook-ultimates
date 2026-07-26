from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import HumanMessage

from my_notebook.exceptions import SecurityError


@pytest.mark.asyncio
async def test_chat_does_not_provision_model_when_privacy_gate_blocks(monkeypatch) -> None:
    from my_notebook.graphs import chat

    gate = AsyncMock(side_effect=SecurityError("Privacy Gate blocked external send"))
    provision = AsyncMock()
    monkeypatch.setattr(chat, "enforce_model_call_policy", gate)
    monkeypatch.setattr(chat, "provision_langchain_model", provision)

    with pytest.raises(SecurityError, match="Privacy Gate blocked"):
        await chat.call_model_with_messages(
            {
                "messages": [HumanMessage(content="secret")],
                "notebook": None,
                "context": "private context",
                "context_config": {},
                "model_override": "model:external",
            },
            {"configurable": {"model_id": "model:external"}},
        )

    provision.assert_not_awaited()


@pytest.mark.asyncio
async def test_transformation_enforces_gate_before_model_call(monkeypatch) -> None:
    from my_notebook.graphs import transformation

    gate = AsyncMock(return_value=MagicMock(provider_mode="local"))
    model = MagicMock()
    model.ainvoke = AsyncMock(return_value=MagicMock(content="Result"))
    provision = AsyncMock(return_value=model)
    monkeypatch.setattr(transformation, "enforce_model_call_policy", gate)
    monkeypatch.setattr(transformation, "provision_langchain_model", provision)

    transform = MagicMock(prompt="Summarize", title="Summary")
    await transformation.run_transformation(
        {"input_text": "private input", "source": None, "transformation": transform},
        {"configurable": {"model_id": "model:local"}},
    )

    gate.assert_awaited_once()
    assert gate.await_args.kwargs["text"]
    provision.assert_awaited_once()


@pytest.mark.asyncio
async def test_prompt_graph_enforces_gate_before_model_call(monkeypatch) -> None:
    from my_notebook.graphs import prompt

    gate = AsyncMock(return_value=MagicMock(provider_mode="local"))
    model = MagicMock()
    model.ainvoke = AsyncMock(return_value=MagicMock(content="Title"))
    provision = AsyncMock(return_value=model)
    monkeypatch.setattr(prompt, "enforce_model_call_policy", gate)
    monkeypatch.setattr(prompt, "provision_langchain_model", provision)

    await prompt.call_model(
        {"input_text": "private note", "prompt": "Create title", "parser": None},
        {"configurable": {"model_id": "model:local"}},
    )

    gate.assert_awaited_once()
    provision.assert_awaited_once()
