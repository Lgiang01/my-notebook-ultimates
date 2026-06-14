import os
import zipfile
import json
import uuid
import anyio
from typing import Dict, Any, List, Optional
from pathlib import Path
from my_notebook.domain.notebook import Notebook, Note, Source
from my_notebook.domain.context_pack import ContextPack
from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
from my_notebook.config import DATA_FOLDER


def get_export_dir() -> Path:
    configured_dir = os.environ.get("MY_NOTEBOOK_EXPORT_DIR")
    if configured_dir:
        return Path(configured_dir).expanduser()
    return Path(DATA_FOLDER) / "exports"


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
            "notes": sanitized_notes,
            "sources": sanitized_sources
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data_to_export, f, ensure_ascii=False, indent=2)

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

    # 2. Process and sanitize data
    warnings = []
    sanitized_notes = []
    sanitized_sources = []

    for note in notes:
        content = note.content or ""
        if scan_before_export:
            scan_res = scan_text_for_privacy(content)
            if not scan_res["safe"]:
                warnings.extend(scan_res["warnings"])
                content = redact_text_for_privacy(content)

        note_dict = {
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
        if scan_before_export:
            scan_res = scan_text_for_privacy(full_text)
            if not scan_res["safe"]:
                warnings.extend(scan_res["warnings"])
                full_text = redact_text_for_privacy(full_text)

        src_dict = {
            "title": src.title or "Untitled Source",
            "full_text": full_text,
            "source_type": src.source_type,
            "tags": src.tags,
            "created": str(src.created) if src.created else None,
            "updated": str(src.updated) if src.updated else None,
        }
        sanitized_sources.append(src_dict)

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
        "warnings": warnings
    }
