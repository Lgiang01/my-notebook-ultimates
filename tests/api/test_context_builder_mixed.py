from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_build_mixed_context_loads_selected_ids_without_notebook(monkeypatch) -> None:
    from my_notebook.domain.notebook import Note, Source
    from my_notebook.utils.context_builder import build_mixed_context

    source = MagicMock(id="source:1")
    source.get_context = AsyncMock(
        return_value={"id": "source:1", "title": "Source", "full_text": "Evidence"}
    )
    source.get_insights = AsyncMock(return_value=[])
    note = MagicMock(id="note:2")
    note.get_context.return_value = {
        "id": "note:2",
        "title": "Note",
        "content": "Observation",
    }
    monkeypatch.setattr(Source, "get", AsyncMock(return_value=source))
    monkeypatch.setattr(Note, "get", AsyncMock(return_value=note))

    result = await build_mixed_context(
        source_ids=["source:1"],
        note_ids=["note:2"],
        max_tokens=1000,
        source_inclusion_level="full content and insights",
    )

    assert [item["id"] for item in result["sources"]] == ["source:1"]
    assert [item["id"] for item in result["notes"]] == ["note:2"]


@pytest.mark.asyncio
async def test_build_mixed_context_keeps_insights_only_default_for_shared_callers(monkeypatch) -> None:
    from my_notebook.domain.notebook import Source
    from my_notebook.utils.context_builder import build_mixed_context

    source = MagicMock(id="source:1")
    source.get_context = AsyncMock(
        return_value={"id": "source:1", "title": "Source", "insights": []}
    )
    source.get_insights = AsyncMock(return_value=[])
    monkeypatch.setattr(Source, "get", AsyncMock(return_value=source))

    await build_mixed_context(source_ids=["source:1"], max_tokens=1_000)

    source.get_context.assert_awaited_once_with(context_size="short")


def test_context_builder_truncates_a_long_source_without_dropping_all_context() -> None:
    from my_notebook.utils.context_builder import ContextBuilder, ContextItem

    builder = ContextBuilder()
    builder.add_item(
        ContextItem(
            id="source:long",
            type="source",
            content={
                "id": "source:long",
                "title": "Long source",
                "full_text": "evidence " * 1_000,
            },
            priority=100,
        )
    )
    builder.add_item(
        ContextItem(
            id="note:secondary",
            type="note",
            content={"id": "note:secondary", "title": "Note", "content": "secondary"},
            priority=50,
        )
    )

    builder.truncate_to_fit(80)

    assert len(builder.items) == 1
    assert builder.items[0].id == "source:long"
    assert builder.items[0].content["title"] == "Long source"
    assert builder.items[0].content["full_text"].strip()
    assert (builder.items[0].token_count or 0) <= 80
