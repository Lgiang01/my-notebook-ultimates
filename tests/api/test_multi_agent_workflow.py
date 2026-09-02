from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_researcher_critic_writer_pipeline_is_ordered_and_grounded(monkeypatch) -> None:
    from my_notebook.graphs import multi_agent

    calls: list[str] = []
    outputs = {
        "researcher": "Evidence summary [source:1]",
        "critic": "Evidence is supported [source:1]",
        "writer": "Final grounded draft [source:1]",
    }

    async def fake_execute_role(*, role: str, **_kwargs):
        calls.append(role)
        return outputs[role]

    monkeypatch.setattr(multi_agent, "execute_role", fake_execute_role)
    monkeypatch.setattr(
        multi_agent,
        "enforce_model_call_policy",
        AsyncMock(return_value=object()),
    )

    result = await multi_agent.multi_agent_graph.ainvoke(
        {
            "objective": "Produce a cited brief",
            "context_text": "Document ID: source:1\nEvidence",
            "context_ids": ["source:1"],
            "model_id": "model:local",
            "allowed_provider_modes": ["local"],
            "research": "",
            "critique": "",
            "final_output": "",
            "citations": [],
            "citation_status": "",
            "warnings": [],
        }
    )

    assert calls == ["researcher", "critic", "writer"]
    assert result["final_output"] == outputs["writer"]
    assert result["citations"] == ["source:1"]
    assert result["citation_status"] == "PASS"


@pytest.mark.asyncio
async def test_writer_output_with_fabricated_citation_fails(monkeypatch) -> None:
    from my_notebook.graphs import multi_agent

    outputs = iter(
        [
            "Research [source:1]",
            "Critique [source:1]",
            "Final draft [source:999]",
        ]
    )
    monkeypatch.setattr(
        multi_agent,
        "execute_role",
        AsyncMock(side_effect=lambda **_kwargs: next(outputs)),
    )
    monkeypatch.setattr(
        multi_agent,
        "enforce_model_call_policy",
        AsyncMock(return_value=object()),
    )

    with pytest.raises(ValueError, match="citation integrity"):
        await multi_agent.multi_agent_graph.ainvoke(
            {
                "objective": "Produce a cited brief",
                "context_text": "Document ID: source:1\nEvidence",
                "context_ids": ["source:1"],
                "model_id": "model:local",
                "allowed_provider_modes": ["local"],
                "research": "",
                "critique": "",
                "final_output": "",
                "citations": [],
                "citation_status": "",
                "warnings": [],
            }
        )
