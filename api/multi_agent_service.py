from __future__ import annotations

from typing import Any, Optional

from my_notebook.ai.safety import enforce_model_call_policy
from my_notebook.domain.agent_workflow_run import AgentWorkflowRun
from my_notebook.domain.context_pack import ContextPack
from my_notebook.domain.notebook import Note
from my_notebook.domain.privacy_report import PrivacyReport
from my_notebook.graphs.multi_agent import multi_agent_graph
from my_notebook.utils.context_builder import build_mixed_context


def _format_context(context_data: dict[str, Any]) -> str:
    sections: list[str] = []
    for item in context_data.get("sources", []):
        sections.append(
            f"Document ID: {item.get('id', '')}\nTitle: {item.get('title', '')}"
            f"\nContent:\n{item.get('full_text', '')}"
        )
    for item in context_data.get("notes", []):
        sections.append(
            f"Document ID: {item.get('id', '')}\nTitle: {item.get('title', '')}"
            f"\nContent:\n{item.get('content', '')}"
        )
    return "\n\n---\n\n".join(section for section in sections if section.strip())


async def _complete_privacy_report(
    report_id: Optional[str], run_id: Optional[str], citation_status: str
) -> None:
    if not report_id:
        raise RuntimeError("AI workflow has no persisted privacy report")
    report = await PrivacyReport.get(report_id)
    await report.model_copy(
        update={"action_id": run_id, "citation_status": citation_status}
    ).save()


async def execute_multi_agent_workflow(
    *,
    objective: str,
    context_pack_id: str,
    model_id: Optional[str] = None,
    notebook_id: Optional[str] = None,
) -> dict[str, Any]:
    context_pack = await ContextPack.get(context_pack_id)
    context_ids = list(
        dict.fromkeys(
            list(context_pack.selected_sources) + list(context_pack.selected_notes)
        )
    )
    context_data = await build_mixed_context(
        source_ids=context_pack.selected_sources,
        note_ids=context_pack.selected_notes,
        max_tokens=context_pack.max_tokens,
    )
    context_text = _format_context(context_data)
    if not context_text.strip():
        raise ValueError("Context pack contains no usable content")

    decision = await enforce_model_call_policy(
        text=f"{objective}\n\n{context_text}",
        model_id=model_id,
        allowed_provider_modes=context_pack.provider_allowed_modes,
        destination="multi-agent:workflow",
        context_items=context_ids,
        default_type="tools",
        persist_report=True,
    )
    run = AgentWorkflowRun(
        objective=objective,
        context_pack_id=context_pack_id,
        context_ids=context_ids,
        model_id=model_id or "default-model",
        provider_mode=decision.provider_mode,
        privacy_report_id=decision.privacy_report_id,
        warnings=list(decision.warnings),
    )
    await run.save()

    try:
        result = await multi_agent_graph.ainvoke(
            {
                "objective": objective,
                "context_text": context_text,
                "context_ids": context_ids,
                "model_id": model_id,
                "allowed_provider_modes": list(context_pack.provider_allowed_modes),
                "research": "",
                "critique": "",
                "final_output": "",
                "citations": [],
                "citation_status": "PENDING",
                "warnings": [],
            },
            config={"configurable": {"model_id": model_id}},
        )
        note = Note(
            title=f"Agent workflow: {objective[:80]}",
            content=result["final_output"],
            note_type="ai",
            origin="multi_agent",
            linked_source_ids=list(context_pack.selected_sources),
            created_by_model=model_id or "default-model",
            privacy_mode=decision.provider_mode,
        )
        await note.save()
        if notebook_id:
            await note.add_to_notebook(notebook_id)

        completed = run.model_copy(
            update={
                "status": "completed",
                "researcher_output": result["research"],
                "critic_output": result["critique"],
                "output_note_id": note.id,
                "citations": list(result["citations"]),
                "citation_status": result["citation_status"],
                "warnings": list(dict.fromkeys([*run.warnings, *result["warnings"]])),
            }
        )
        await completed.save()
        await _complete_privacy_report(
            completed.privacy_report_id, completed.id, completed.citation_status
        )
        return completed.model_dump()
    except Exception as exc:
        await run.model_copy(
            update={"status": "failed", "error_type": type(exc).__name__}
        ).save()
        raise


async def get_multi_agent_workflow(run_id: str) -> dict[str, Any]:
    return (await AgentWorkflowRun.get(run_id)).model_dump()
