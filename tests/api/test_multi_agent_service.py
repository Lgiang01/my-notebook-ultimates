from unittest.mock import AsyncMock

import pytest

from my_notebook.ai.safety import AISafetyDecision


class FakeContextPack:
    id = "context_pack:1"
    selected_sources = ["source:1"]
    selected_notes = ["note:2"]
    max_tokens = 12000
    provider_allowed_modes = ["local"]


@pytest.mark.asyncio
async def test_service_persists_multi_agent_trace_and_final_note(monkeypatch) -> None:
    from api import multi_agent_service

    monkeypatch.setattr(
        multi_agent_service.ContextPack,
        "get",
        AsyncMock(return_value=FakeContextPack()),
    )
    monkeypatch.setattr(
        multi_agent_service,
        "build_mixed_context",
        AsyncMock(
            return_value={
                "sources": [
                    {"id": "source:1", "title": "Source", "full_text": "Evidence"}
                ],
                "notes": [
                    {"id": "note:2", "title": "Note", "content": "Observation"}
                ],
            }
        ),
    )
    monkeypatch.setattr(
        multi_agent_service,
        "enforce_model_call_policy",
        AsyncMock(
            return_value=AISafetyDecision(
                provider_mode="local",
                status="PASS",
                warnings=(),
                context_items=("source:1", "note:2"),
                privacy_report_id="privacy_report:1",
            )
        ),
    )
    monkeypatch.setattr(
        multi_agent_service.multi_agent_graph,
        "ainvoke",
        AsyncMock(
            return_value={
                "research": "Research [source:1]",
                "critique": "Critique [source:1]",
                "final_output": "Final [source:1] [note:2]",
                "citations": ["source:1", "note:2"],
                "citation_status": "PASS",
                "warnings": [],
            }
        ),
    )

    async def fake_save(record):
        if record.id is None:
            prefix = record.table_name
            object.__setattr__(record, "id", f"{prefix}:1")

    monkeypatch.setattr(multi_agent_service.AgentWorkflowRun, "save", fake_save)
    monkeypatch.setattr(multi_agent_service.Note, "save", fake_save)
    monkeypatch.setattr(
        multi_agent_service.Note, "add_to_notebook", AsyncMock(return_value=None)
    )
    complete_report = AsyncMock(return_value=None)
    monkeypatch.setattr(multi_agent_service, "_complete_privacy_report", complete_report)

    result = await multi_agent_service.execute_multi_agent_workflow(
        objective="Write a cited brief",
        context_pack_id="context_pack:1",
        model_id="model:local",
        notebook_id="notebook:1",
    )

    assert result["status"] == "completed"
    assert result["output_note_id"] == "note:1"
    assert result["citations"] == ["source:1", "note:2"]
    assert result["privacy_report_id"] == "privacy_report:1"


@pytest.mark.asyncio
async def test_service_rejects_empty_context(monkeypatch) -> None:
    from api import multi_agent_service

    monkeypatch.setattr(
        multi_agent_service.ContextPack,
        "get",
        AsyncMock(return_value=FakeContextPack()),
    )
    monkeypatch.setattr(
        multi_agent_service,
        "build_mixed_context",
        AsyncMock(return_value={"sources": [], "notes": []}),
    )

    with pytest.raises(ValueError, match="no usable content"):
        await multi_agent_service.execute_multi_agent_workflow(
            objective="Write a cited brief",
            context_pack_id="context_pack:1",
            model_id="model:local",
        )
