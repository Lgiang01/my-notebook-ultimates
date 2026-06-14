import re
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from my_notebook.config import Settings


def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        **overrides,
    }
    return Settings.from_env(env)


def test_inbox_upload_rejects_path_traversal(tmp_path, monkeypatch) -> None:
    from api.routers import inbox

    monkeypatch.setattr(inbox, "UPLOADS_FOLDER", str(tmp_path))
    monkeypatch.setattr(inbox, "create_inbox_item", AsyncMock())

    app = create_app(settings=make_settings())
    response = TestClient(app).post(
        "/api/inbox/items",
        data={"title": "bad upload"},
        files={"file": ("../escape.txt", b"owned", "text/plain")},
    )

    assert response.status_code == 400
    assert not (tmp_path.parent / "escape.txt").exists()


def test_router_500_errors_use_generic_detail(monkeypatch) -> None:
    from api.routers import inbox

    monkeypatch.setattr(
        inbox,
        "list_inbox_items",
        AsyncMock(side_effect=RuntimeError("root-secret internal path")),
    )

    app = create_app(settings=make_settings())
    response = TestClient(app).get("/api/inbox/items")

    assert response.status_code == 500
    assert response.json() == {"detail": "The requested operation could not be completed."}
    assert "root-secret" not in response.text


def test_clipper_cors_does_not_wildcard_untrusted_origins() -> None:
    app = create_app(
        settings=make_settings(CORS_ORIGINS="http://localhost:3000"),
    )

    response = TestClient(app).options(
        "/api/clipper/ingest",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.headers.get("access-control-allow-origin") != "*"


def test_export_dir_uses_env_override(tmp_path, monkeypatch) -> None:
    import api.export_service as export_service

    monkeypatch.setenv("MY_NOTEBOOK_EXPORT_DIR", str(tmp_path / "exports"))

    assert export_service.get_export_dir() == tmp_path / "exports"


@pytest.mark.asyncio
async def test_zip_export_cleans_temp_files_on_zip_failure(tmp_path, monkeypatch) -> None:
    import api.export_service as export_service

    class FakeNotebook:
        name = "Target"

        async def get_notes(self):
            class FakeNote:
                title = "Note"
                content = "body"
                note_type = "note"
                created = None
                updated = None
                created_by_model = None
                privacy_mode = "local"
                linked_recipe_run_id = None
                linked_source_ids = []

            return [FakeNote()]

        async def get_sources(self):
            return []

    class ExplodingZipFile:
        def __init__(self, *_args, **_kwargs):
            raise OSError("disk full")

    monkeypatch.setenv("MY_NOTEBOOK_EXPORT_DIR", str(tmp_path))
    monkeypatch.setattr(export_service.Notebook, "get", AsyncMock(return_value=FakeNotebook()))
    monkeypatch.setattr(export_service.zipfile, "ZipFile", ExplodingZipFile)

    with pytest.raises(OSError):
        await export_service.perform_export("notebook", "notebook:1", format="zip")

    assert list(tmp_path.glob("*_temp.*")) == []


@pytest.mark.asyncio
async def test_context_pack_token_calculation_propagates_fetch_errors(monkeypatch) -> None:
    import api.context_pack_service as context_pack_service

    monkeypatch.setattr(
        context_pack_service.Source,
        "get",
        AsyncMock(side_effect=RuntimeError("database unavailable")),
    )

    with pytest.raises(RuntimeError, match="database unavailable"):
        await context_pack_service.calculate_context_pack_tokens(["source:1"], [])


def test_privacy_assignment_scan_and_redact_share_keyword_coverage() -> None:
    from my_notebook.utils.privacy_scan import redact_text_for_privacy, scan_text_for_privacy

    text = "auth_token = 'superSecretToken123'"

    report = scan_text_for_privacy(text)
    redacted = redact_text_for_privacy(text)

    assert report["safe"] is False
    assert any(match["type"] == "Credential Assignment" for match in report["matches"])
    assert "superSecretToken123" not in redacted


@pytest.mark.asyncio
async def test_execute_recipe_fetches_context_pack_once(monkeypatch) -> None:
    import api.recipe_service as recipe_service

    class FakeContextPack:
        selected_sources = ["source:1"]
        selected_notes = ["note:1"]
        provider_allowed_modes = ["local"]
        max_tokens = 1000

    class FakeNote:
        id = "note:1"
        title = "Fake Note"
        content = "Fake Note Content"
        linked_source_ids = []
        linked_recipe_run_id = None

        async def add_to_notebook(self, _notebook_id: str) -> None:
            return None

        async def save(self) -> None:
            return None

    class FakeSource:
        id = "source:1"
        title = "Fake Source"
        full_text = "Fake Source Content"

        async def save(self) -> None:
            return None

    class FakePrivacyReport:
        id = "privacy_report:1"
        action_id = None
        secret_scan_status = None
        warnings = []

        def __init__(self, **_kwargs):
            pass

        async def save(self) -> None:
            return None

        @classmethod
        async def get(cls, _id: str):
            return cls()

    context_pack_get = AsyncMock(return_value=FakeContextPack())
    monkeypatch.setattr(recipe_service.ContextPack, "get", context_pack_get)
    monkeypatch.setattr(recipe_service.Note, "get", AsyncMock(return_value=FakeNote()))
    monkeypatch.setattr(recipe_service.Source, "get", AsyncMock(return_value=FakeSource()))
    monkeypatch.setattr(recipe_service, "PrivacyReport", FakePrivacyReport)
    
    mock_privacy_gate = AsyncMock(
        return_value={
            "status": "PASS",
            "privacy_report_id": "privacy_report:1",
            "warnings": [],
            "suggestion": ""
        }
    )
    monkeypatch.setattr(recipe_service, "check_privacy_gate", mock_privacy_gate)

    monkeypatch.setattr(
        recipe_service.personal_agent_graph,
        "ainvoke",
        AsyncMock(
            return_value={
                "recipe_run_id": "recipe_run:1",
                "output_note_id": "note:out",
                "privacy_safe": True,
                "privacy_warnings": [],
            }
        ),
    )

    await recipe_service.execute_recipe(
        "writing-brief",
        "context_pack:1",
        notebook_id="notebook:1",
    )

    assert context_pack_get.await_count == 1


def test_inbox_service_import_does_not_require_content_core(monkeypatch) -> None:
    import api.inbox_service as inbox_service

    monkeypatch.delattr(inbox_service, "ProcessSourceState", raising=False)

    source = Path(inbox_service.__file__).read_text(encoding="utf-8")

    assert not re.search(r"^from content_core", source, flags=re.MULTILINE)
    assert not re.search(r"^from my_notebook\.graphs\.source import source_graph", source, flags=re.MULTILINE)


@pytest.mark.asyncio
async def test_daily_digest_logs_privacy_gate_failures(monkeypatch) -> None:
    import api.digest_service as digest_service
    from my_notebook.exceptions import SecurityError

    repo_query = AsyncMock(
        side_effect=[
            [
                {
                    "id": "source:1",
                    "title": "Secrets checklist",
                    "full_text": "api_key = 'secret-value'",
                }
            ],
            [],
            [],
        ]
    )
    monkeypatch.setattr(digest_service, "repo_query", repo_query)
    monkeypatch.setattr(
        digest_service,
        "get_settings",
        lambda: make_settings(PROVIDER_MODE="local"),
    )
    monkeypatch.setattr(
        digest_service,
        "check_privacy_gate",
        AsyncMock(return_value={"status": "REJECT_REVIEW_REQUIRED"}),
    )

    with pytest.raises(SecurityError):
        await digest_service.generate_daily_digest()

    log_query, log_params = repo_query.await_args_list[-1].args
    assert "CREATE digest_log" in log_query
    assert log_params["status"] == "failed"
    assert log_params["error_type"] == "SecurityError"
    assert "secret-value" not in str(log_params["error_message"])


@pytest.mark.asyncio
async def test_get_latest_digest_only_reads_daily_digest_notes(monkeypatch) -> None:
    import api.digest_service as digest_service

    repo_query = AsyncMock(return_value=[])
    monkeypatch.setattr(digest_service, "repo_query", repo_query)

    await digest_service.get_latest_digest()

    query = repo_query.await_args.args[0]
    assert "origin = 'daily_digest'" in query
    assert "note_type = 'insight'" in query


@pytest.mark.asyncio
async def test_create_inbox_item_fails_before_notebook_link_when_processed_source_missing(monkeypatch) -> None:
    import api.inbox_service as inbox_service

    class FakeSource:
        id = "source:missing-after-processing"
        status = "unprocessed"
        extraction_report = {}
        add_to_notebook = AsyncMock(side_effect=AssertionError("should not link missing source"))

        def __init__(self, **_kwargs):
            pass

        async def save(self) -> None:
            return None

        @classmethod
        async def get(cls, _source_id: str):
            return None

    class FakeProcessSourceState:
        def __init__(self, **_kwargs):
            pass

    class FakeSourceGraph:
        ainvoke = AsyncMock(return_value={})

    monkeypatch.setattr(inbox_service, "Source", FakeSource)
    monkeypatch.setattr(
        inbox_service,
        "_load_source_processor",
        lambda: (FakeProcessSourceState, FakeSourceGraph()),
    )

    with pytest.raises(RuntimeError, match="was not found after processing"):
        await inbox_service.create_inbox_item(
            text="hello",
            notebook_id="notebook:1",
        )

    FakeSource.add_to_notebook.assert_not_awaited()
