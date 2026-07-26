from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from api import export_service


@pytest.mark.asyncio
async def test_notebook_export_hydrates_note_content_and_deduplicates(tmp_path, monkeypatch):
    notebook = SimpleNamespace(name="Demo", get_notes=AsyncMock(), get_sources=AsyncMock())
    summary = SimpleNamespace(id="note:1")
    notebook.get_notes.return_value = [summary, summary]
    full_note = SimpleNamespace(
        id="note:1",
        title="Kết quả AI",
        content="Nội dung tổng hợp cần lưu qua các phiên.",
        note_type="ai",
        created=None,
        updated=None,
        created_by_model="gemini",
        privacy_mode="external",
        linked_recipe_run_id="recipe_run:1",
        linked_source_ids=["source:1"],
    )

    monkeypatch.setenv("MY_NOTEBOOK_EXPORT_DIR", str(tmp_path))
    monkeypatch.setattr(export_service.Notebook, "get", AsyncMock(return_value=notebook))
    monkeypatch.setattr(export_service.Note, "get", AsyncMock(return_value=full_note))

    result = await export_service.perform_export("notebook", "notebook:1")
    output = Path(result["artifact_path"]).read_text(encoding="utf-8")

    assert output.count("Nội dung tổng hợp cần lưu qua các phiên.") == 1
    assert result["summary"] == {
        "notes_exported": 1,
        "sources_exported": 0,
        "duplicates_skipped": 1,
        "empty_items_skipped": 0,
        "unavailable_items_skipped": 0,
    }


@pytest.mark.asyncio
async def test_notebook_export_hydrates_source_content_when_requested(tmp_path, monkeypatch):
    notebook = SimpleNamespace(name="Demo", get_notes=AsyncMock(), get_sources=AsyncMock())
    notebook.get_notes.return_value = []
    notebook.get_sources.return_value = [SimpleNamespace(id="source:1")]
    full_source = SimpleNamespace(
        id="source:1",
        title="Tài liệu gốc",
        full_text="Nội dung tài liệu gốc.",
        source_type="text",
        tags=["research"],
        created=None,
        updated=None,
    )

    monkeypatch.setenv("MY_NOTEBOOK_EXPORT_DIR", str(tmp_path))
    monkeypatch.setattr(export_service.Notebook, "get", AsyncMock(return_value=notebook))
    monkeypatch.setattr(export_service.Source, "get", AsyncMock(return_value=full_source))

    result = await export_service.perform_export(
        "notebook", "notebook:1", include_sources=True
    )
    output = Path(result["artifact_path"]).read_text(encoding="utf-8")

    assert "Nội dung tài liệu gốc." in output
    assert result["summary"]["sources_exported"] == 1


@pytest.mark.asyncio
async def test_export_download_rejects_a_sibling_path_with_a_shared_prefix(tmp_path, monkeypatch):
    from api.routers import exports

    export_dir = tmp_path / "exports"
    export_dir.mkdir()
    sibling_file = tmp_path / "exports-private" / "secret.md"
    sibling_file.parent.mkdir()
    sibling_file.write_text("private", encoding="utf-8")
    monkeypatch.setattr(exports, "get_export_dir", lambda: export_dir)

    with pytest.raises(HTTPException) as exc_info:
        await exports.get_export_file(str(sibling_file))

    assert exc_info.value.status_code == 404
