from typing import Dict, Any, Optional
from my_notebook.graphs.personal_agent import personal_agent_graph
from my_notebook.domain.recipe_run import RecipeRun
from my_notebook.domain.privacy_report import PrivacyReport
from my_notebook.domain.context_pack import ContextPack
from my_notebook.domain.notebook import Note, Source
from my_notebook.exceptions import SecurityError
from my_notebook.config import get_settings
from api.privacy_service import check_privacy_gate
from loguru import logger

async def execute_recipe(
    recipe_id: str,
    context_pack_id: str,
    model_id: Optional[str] = None,
    provider_mode: Optional[str] = "local",
    notebook_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a recipe using the personal agent graph and record the run details."""
    # 1. Load settings và kiểm tra quyền gọi provider
    settings = get_settings()
    if provider_mode == "external" and not settings.allow_external_providers:
        raise SecurityError(
            "Nhà cung cấp đám mây (external provider) đã bị vô hiệu hóa hoàn toàn bởi chính sách bảo mật cục bộ. Đặt ALLOW_EXTERNAL_PROVIDERS=true để bật."
        )

    # 2. Fetch ContextPack
    context_pack = await ContextPack.get(context_pack_id)
    if not context_pack:
        raise ValueError(f"Context Pack {context_pack_id} not found")

    # 3. Dựng dữ liệu ngữ cảnh (context text) từ các selected sources/notes
    context_parts = []
    if context_pack.selected_sources:
        for source_id in context_pack.selected_sources:
            try:
                source = await Source.get(source_id)
                if source:
                    context_parts.append(f"Tài liệu: {source.title or ''}\nNội dung:\n{source.full_text or ''}")
            except Exception as e:
                logger.warning(f"Failed to fetch source {source_id} for privacy gate: {e}")

    if context_pack.selected_notes:
        for note_id in context_pack.selected_notes:
            try:
                note = await Note.get(note_id)
                if note:
                    context_parts.append(f"Ghi chú: {note.title or ''}\nNội dung:\n{note.content or ''}")
            except Exception as e:
                logger.warning(f"Failed to fetch note {note_id} for privacy gate: {e}")

    context_text = "\n\n---\n\n".join(context_parts)

    # 4. Chốt chặn Privacy Gate: quét secrets trong context
    context_items = (context_pack.selected_sources or []) + (context_pack.selected_notes or [])
    privacy_gate_result = await check_privacy_gate(
        provider_mode=provider_mode or "local",
        text=context_text,
        allowed_provider_modes=context_pack.provider_allowed_modes,
        destination=f"recipe:{recipe_id}",
        context_items=context_items,
    )

    if privacy_gate_result.get("status") == "REJECT_REVIEW_REQUIRED":
        raise SecurityError(
            "Phát hiện thông tin nhạy cảm (API Keys/Credentials) trong dữ liệu ngữ cảnh "
            "chuẩn bị gửi lên Cloud AI. Chốt chặn bảo mật (Privacy Gate) đã từ chối request này."
        )

    # 5. Thực thi Graph
    state_input = {
        "recipe_id": recipe_id,
        "context_pack_id": context_pack_id,
        "notebook_id": notebook_id or "",
        "model_id": model_id,
        "context_pack": context_pack,
        "context_text": context_text,
        "privacy_safe": privacy_gate_result.get("status") == "PASS",
        "privacy_warnings": privacy_gate_result.get("warnings") or [],
        "output_text": None,
        "output_note_id": None,
        "recipe_run_id": None,
    }

    result = await personal_agent_graph.ainvoke(state_input)

    recipe_run_id = result.get("recipe_run_id")
    output_note_id = result.get("output_note_id")
    privacy_safe = result.get("privacy_safe")
    privacy_warnings = result.get("privacy_warnings") or []

    # 6. Properly link note to notebook and trace metadata
    if output_note_id and notebook_id:
        try:
            note = await Note.get(output_note_id)
            if note:
                # Link note to the notebook via artifact relationship
                await note.add_to_notebook(notebook_id)
                
                # Fetch sources list from context pack for tracking
                note.linked_source_ids = context_pack.selected_sources
                note.linked_recipe_run_id = recipe_run_id
                await note.save()
        except Exception as e:
            logger.error(f"Failed to link note {output_note_id} to notebook {notebook_id}: {e}")

    # 7. Update or Create the Privacy Report
    privacy_report_id = privacy_gate_result.get("privacy_report_id")
    updated = False
    if privacy_report_id:
        try:
            privacy_report = await PrivacyReport.get(privacy_report_id)
            if privacy_report:
                privacy_report.action_id = recipe_run_id
                privacy_report.secret_scan_status = "PASS" if privacy_safe else "WARNING"
                if privacy_warnings:
                    privacy_report.warnings = privacy_warnings
                await privacy_report.save()
                updated = True
        except Exception as e:
            logger.error(f"Failed to update existing privacy report {privacy_report_id}: {e}")

    if not updated:
        try:
            privacy_report = PrivacyReport(
                action_id=recipe_run_id,
                provider_mode=provider_mode or "local",
                destination=f"recipe:{recipe_id}",
                context_items=context_items,
                secret_scan_status="PASS" if privacy_safe else "WARNING",
                citation_status="PASS",
                export_allowed=True,
                warnings=privacy_warnings
            )
            await privacy_report.save()
            privacy_report_id = privacy_report.id
        except Exception as e:
            logger.error(f"Failed to create fallback privacy report: {e}")

    return {
        "run_id": recipe_run_id,
        "output_note_id": output_note_id,
        "privacy_report_id": privacy_report_id,
        "status": "PASS" if privacy_safe else "WARNING"
    }

async def get_recipe_run_by_id(run_id: str) -> Dict[str, Any]:
    """Fetch details of a recipe run."""
    if run_id.startswith("failed-"):
        return {
            "id": run_id,
            "status": "failed",
            "result": None,
            "error": "Recipe run failed"
        }

    record_id = run_id if ":" in run_id else f"recipe_run:{run_id}"
    try:
        run = await RecipeRun.get(record_id)
        if not run:
            raise ValueError(f"RecipeRun {run_id} not found")
        return {
            "id": run.id,
            "status": "completed" if run.output_note_id else "running",
            "result": run.output_note_id,
            "recipe_id": run.recipe_id,
            "created_at": str(run.created) if hasattr(run, "created") else None
        }
    except Exception as e:
        raise ValueError(f"RecipeRun {run_id} not found: {e}") from e
