import os
import zipfile
import json
import uuid
import anyio
import hashlib
from typing import Dict, Any, List, Optional
from pathlib import Path
from loguru import logger
from my_notebook.domain.notebook import Notebook, Note, Source
from my_notebook.domain.context_pack import ContextPack
from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
from my_notebook.config import DATA_FOLDER
import docx


def get_export_dir() -> Path:
    configured_dir = os.environ.get("MY_NOTEBOOK_EXPORT_DIR")
    if configured_dir:
        return Path(configured_dir).expanduser()
    return Path(DATA_FOLDER) / "exports"


async def _hydrate_records(
    records: List[Any], record_class: Any
) -> tuple[List[Any], int, int]:
    """Load full records and remove duplicate relationship entries by stable ID."""
    hydrated: List[Any] = []
    seen_ids: set[str] = set()
    duplicates_skipped = 0
    unavailable_items_skipped = 0

    for record in records:
        record_id = str(getattr(record, "id", "") or "")
        if not record_id:
            continue
        if record_id in seen_ids:
            duplicates_skipped += 1
            continue
        seen_ids.add(record_id)

        try:
            full_record = await record_class.get(record_id)
        except Exception as error:
            logger.warning(
                "Skipping unavailable export item {}: {}",
                record_id,
                type(error).__name__,
            )
            unavailable_items_skipped += 1
            continue
        if full_record:
            hydrated.append(full_record)

    return hydrated, duplicates_skipped, unavailable_items_skipped


def _deduplicate_export_items(
    items: List[Dict[str, Any]], content_key: str
) -> tuple[List[Dict[str, Any]], int]:
    """Remove semantically identical items created through repeated recipe runs."""
    unique_items: List[Dict[str, Any]] = []
    fingerprints: set[str] = set()
    duplicates_skipped = 0

    for item in items:
        fingerprint_input = "\0".join(
            (
                str(item.get("title") or "").strip().casefold(),
                str(item.get(content_key) or "").strip(),
            )
        )
        fingerprint = hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest()
        if fingerprint in fingerprints:
            duplicates_skipped += 1
            continue
        fingerprints.add(fingerprint)
        unique_items.append(item)

    return unique_items, duplicates_skipped


def _write_export_files(
    format: str,
    export_dir: Path,
    clean_target_name: str,
    export_id: str,
    target_name: str,
    target_type: str,
    target_id: str,
    sanitized_notes: List[Dict[str, Any]],
    sanitized_sources: List[Dict[str, Any]],
    include_sources: bool,
    include_ai_trace: bool,
) -> Path:
    if format == "markdown":
        file_path = export_dir / f"{clean_target_name}_{export_id}.md"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"# Export: {target_name}\n\n")
            f.write(f"Target Type: {target_type} ({target_id})\n\n")
            
            f.write("## Notes\n\n")
            for n in sanitized_notes:
                f.write(f"### {n['title']}\n")
                f.write(f"* Type: {n['note_type']}\n")
                f.write(f"* Created: {n['created']}\n")
                if include_ai_trace:
                    f.write(f"* Model: {n.get('created_by_model')}\n")
                    f.write(f"* Privacy Mode: {n.get('privacy_mode')}\n")
                    if n.get("linked_recipe_run_id"):
                        f.write(f"* Recipe Run: {n['linked_recipe_run_id']}\n")
                    if n.get("linked_source_ids"):
                        f.write(
                            f"* Sources: {', '.join(n['linked_source_ids'])}\n"
                        )
                f.write(f"\n{n['content']}\n\n---\n\n")
                
            if include_sources and sanitized_sources:
                f.write("## Sources\n\n")
                for s in sanitized_sources:
                    f.write(f"### Source: {s['title']}\n")
                    f.write(f"* Type: {s['source_type']}\n")
                    f.write(f"* Created: {s['created']}\n")
                    f.write(f"\n{s['full_text']}\n\n---\n\n")

    elif format == "json":
        file_path = export_dir / f"{clean_target_name}_{export_id}.json"
        data_to_export = {
            "target_name": target_name,
            "target_type": target_type,
            "target_id": target_id,
            "notes": [n for n in sanitized_notes if n.get("note_type") != "system_log"],
            "sources": sanitized_sources
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data_to_export, f, ensure_ascii=False, indent=2)

    elif format == "docx":
        file_path = export_dir / f"{clean_target_name}_{export_id}.docx"
        doc = docx.Document()
        doc.add_heading(f"Export: {target_name}", level=0)
        doc.add_paragraph(f"Loại dữ liệu: {target_type} ({target_id})")

        doc.add_heading("Danh sách Ghi chú & Tóm tắt", level=1)
        for n in sanitized_notes:
            if n.get("note_type") == "system_log":
                continue
            doc.add_heading(n["title"], level=2)
            meta_p = doc.add_paragraph()
            meta_run = meta_p.add_run(f"Phân loại: {n.get('note_type', 'note')} | Ngày tạo: {n.get('created', '')}")
            meta_run.italic = True

            content_text = str(n.get("content") or "").strip()
            for line in content_text.split("\n"):
                stripped = line.strip()
                if not stripped:
                    continue
                if stripped.startswith("# "):
                    doc.add_heading(stripped[2:], level=1)
                elif stripped.startswith("## "):
                    doc.add_heading(stripped[3:], level=2)
                elif stripped.startswith("### "):
                    doc.add_heading(stripped[4:], level=3)
                elif stripped.startswith("* ") or stripped.startswith("- "):
                    doc.add_paragraph(stripped[2:], style="List Bullet")
                else:
                    doc.add_paragraph(stripped)

        if include_sources and sanitized_sources:
            doc.add_heading("Tài liệu Nguồn", level=1)
            for s in sanitized_sources:
                doc.add_heading(f"Nguồn: {s['title']}", level=2)
                meta_p = doc.add_paragraph()
                meta_p.add_run(f"Định dạng: {s.get('source_type', '')} | Ngày tạo: {s.get('created', '')}").italic = True
                full_text = str(s.get("full_text") or "").strip()
                for line in full_text.split("\n"):
                    if line.strip():
                        doc.add_paragraph(line.strip())

        doc.save(file_path)

    elif format == "zip":
        file_path = export_dir / f"{clean_target_name}_{export_id}.zip"
        md_temp_path = export_dir / f"{clean_target_name}_{export_id}_temp.md"
        json_temp_path = export_dir / f"{clean_target_name}_{export_id}_temp.json"

        try:
            # Write temp markdown representation
            with open(md_temp_path, "w", encoding="utf-8") as f:
                f.write(f"# Export: {target_name}\n\n")
                f.write("## Notes\n\n")
                for n in sanitized_notes:
                    f.write(f"### {n['title']}\n\n{n['content']}\n\n---\n\n")

            # Write temp json representation
            with open(json_temp_path, "w", encoding="utf-8") as f:
                json.dump({"notes": sanitized_notes, "sources": sanitized_sources}, f, ensure_ascii=False, indent=2)

            # Archive files
            with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                zip_file.write(md_temp_path, arcname="notes.md")
                zip_file.write(json_temp_path, arcname="data.json")
        finally:
            md_temp_path.unlink(missing_ok=True)
            json_temp_path.unlink(missing_ok=True)
    else:
        raise ValueError(f"Unsupported format: {format}")

    return file_path

async def perform_export(
    target_type: str,
    target_id: str,
    format: str = "markdown",
    include_sources: bool = False,
    include_ai_trace: bool = True,
    scan_before_export: bool = True,
) -> Dict[str, Any]:
    """Export notebook or context pack data after scanning secrets and sanitizing metadata."""
    export_dir = get_export_dir()
    export_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Retrieve the target items
    notes: List[Note] = []
    sources: List[Source] = []
    target_name = ""

    if target_type == "notebook":
        notebook = await Notebook.get(target_id)
        if not notebook:
            raise ValueError(f"Notebook {target_id} not found")
        target_name = notebook.name
        notes = await notebook.get_notes()
        if include_sources:
            sources = await notebook.get_sources()
    elif target_type == "context_pack":
        context_pack = await ContextPack.get(target_id)
        if not context_pack:
            raise ValueError(f"Context pack {target_id} not found")
        target_name = context_pack.name
        for note_id in context_pack.selected_notes:
            try:
                note = await Note.get(note_id)
                if note:
                    notes.append(note)
            except Exception:
                pass
        if include_sources:
            for src_id in context_pack.selected_sources:
                try:
                    src = await Source.get(src_id)
                    if src:
                        sources.append(src)
                except Exception:
                    pass
    else:
        raise ValueError(f"Unsupported target type: {target_type}")

    # Notebook relationship queries intentionally return summaries. Hydrate the
    # records before exporting so durable note/source bodies are not lost.
    notes, duplicated_note_relations, unavailable_notes = await _hydrate_records(notes, Note)
    if include_sources:
        (
            sources,
            duplicated_source_relations,
            unavailable_sources,
        ) = await _hydrate_records(sources, Source)
    else:
        duplicated_source_relations = 0
        unavailable_sources = 0

    # 2. Process and sanitize data
    warnings = []
    sanitized_notes = []
    sanitized_sources = []

    empty_items_skipped = 0
    for note in notes:
        content = note.content or ""
        if not content.strip():
            empty_items_skipped += 1
            continue
        if scan_before_export:
            scan_res = scan_text_for_privacy(content)
            if not scan_res["safe"]:
                warnings.extend(scan_res["warnings"])
                content = redact_text_for_privacy(content)

        note_dict = {
            "id": str(note.id),
            "title": note.title or "Untitled Note",
            "content": content,
            "note_type": note.note_type,
            "created": str(note.created) if note.created else None,
            "updated": str(note.updated) if note.updated else None,
        }
        if include_ai_trace:
            note_dict.update({
                "created_by_model": note.created_by_model,
                "privacy_mode": note.privacy_mode,
                "linked_recipe_run_id": note.linked_recipe_run_id,
                "linked_source_ids": note.linked_source_ids,
            })
        sanitized_notes.append(note_dict)

    for src in sources:
        full_text = src.full_text or ""
        if not full_text.strip():
            empty_items_skipped += 1
            continue
        if scan_before_export:
            scan_res = scan_text_for_privacy(full_text)
            if not scan_res["safe"]:
                warnings.extend(scan_res["warnings"])
                full_text = redact_text_for_privacy(full_text)

        src_dict = {
            "id": str(src.id),
            "title": src.title or "Untitled Source",
            "full_text": full_text,
            "source_type": src.source_type,
            "tags": src.tags,
            "created": str(src.created) if src.created else None,
            "updated": str(src.updated) if src.updated else None,
        }
        sanitized_sources.append(src_dict)

    sanitized_notes, duplicate_note_content = _deduplicate_export_items(
        sanitized_notes, "content"
    )
    sanitized_sources, duplicate_source_content = _deduplicate_export_items(
        sanitized_sources, "full_text"
    )
    duplicates_skipped = (
        duplicated_note_relations
        + duplicated_source_relations
        + duplicate_note_content
        + duplicate_source_content
    )

    # 3. Generate exported file formats
    export_id = f"exp_{uuid.uuid4().hex[:8]}"
    clean_target_name = "".join(c if c.isalnum() else "_" for c in target_name).lower()

    file_path = await anyio.to_thread.run_sync(
        _write_export_files,
        format,
        export_dir,
        clean_target_name,
        export_id,
        target_name,
        target_type,
        target_id,
        sanitized_notes,
        sanitized_sources,
        include_sources,
        include_ai_trace,
    )

    return {
        "export_id": export_id,
        "status": "PASS" if not warnings else "WARNING",
        "artifact_path": str(file_path),
        "warnings": list(dict.fromkeys(warnings)),
        "summary": {
            "notes_exported": len(sanitized_notes),
            "sources_exported": len(sanitized_sources),
            "duplicates_skipped": duplicates_skipped,
            "empty_items_skipped": empty_items_skipped,
            "unavailable_items_skipped": unavailable_notes + unavailable_sources,
        },
    }
