import pytest
from unittest.mock import AsyncMock, MagicMock
from my_notebook.exceptions import SecurityError
from my_notebook.config import Settings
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

@pytest.mark.asyncio
async def test_execute_recipe_external_provider_blocked(monkeypatch) -> None:
    # Set settings.allow_external_providers to False
    def mock_settings():
        return Settings(
            display_name="My Notebook",
            slug="my-notebook",
            api_host="127.0.0.1",
            api_port=5055,
            api_reload=False,
            cors_origins=[],
            encryption_key="key",
            password=None,
            provider_mode="local",
            allow_external_providers=False,
            surreal_url="",
            surreal_user="",
            surreal_password="",
            surreal_namespace="",
            surreal_database="",
            ollama_base_url="",
            colab_ngrok_url="",
        )

    monkeypatch.setattr("api.recipe_service.get_settings", mock_settings)

    with pytest.raises(SecurityError) as exc_info:
        await recipe_service.execute_recipe(
            recipe_id="writing-brief",
            context_pack_id="context_pack:1",
            provider_mode="external",
            notebook_id="notebook:1",
        )
    assert "vô hiệu hóa" in str(exc_info.value) or "disabled" in str(exc_info.value)


@pytest.mark.asyncio
async def test_execute_recipe_privacy_gate_blocked(monkeypatch) -> None:
    # Set settings.allow_external_providers to False
    def mock_settings():
        return Settings(
            display_name="My Notebook",
            slug="my-notebook",
            api_host="127.0.0.1",
            api_port=5055,
            api_reload=False,
            cors_origins=[],
            encryption_key="key",
            password=None,
            provider_mode="local",
            allow_external_providers=False,
            surreal_url="",
            surreal_user="",
            surreal_password="",
            surreal_namespace="",
            surreal_database="",
            ollama_base_url="",
            colab_ngrok_url="",
        )

    monkeypatch.setattr("api.recipe_service.get_settings", mock_settings)
    monkeypatch.setattr(recipe_service.ContextPack, "get", AsyncMock(return_value=FakeContextPack()))
    monkeypatch.setattr(recipe_service.Note, "get", AsyncMock(return_value=FakeNote()))
    monkeypatch.setattr(recipe_service.Source, "get", AsyncMock(return_value=FakeSource()))

    # Mock check_privacy_gate to return REJECT_REVIEW_REQUIRED
    mock_privacy_gate = AsyncMock(
        return_value={
            "status": "REJECT_REVIEW_REQUIRED",
            "privacy_report_id": "privacy_report:1",
            "warnings": ["Detected sensitive info"],
            "suggestion": "Review config"
        }
    )
    monkeypatch.setattr(recipe_service, "check_privacy_gate", mock_privacy_gate)

    with pytest.raises(SecurityError) as exc_info:
        await recipe_service.execute_recipe(
            recipe_id="writing-brief",
            context_pack_id="context_pack:1",
            provider_mode="local",
            notebook_id="notebook:1",
        )
    assert "từ chối" in str(exc_info.value) or "rejected" in str(exc_info.value)


@pytest.mark.asyncio
async def test_execute_recipe_success(monkeypatch) -> None:
    # Set settings.allow_external_providers to False
    def mock_settings():
        return Settings(
            display_name="My Notebook",
            slug="my-notebook",
            api_host="127.0.0.1",
            api_port=5055,
            api_reload=False,
            cors_origins=[],
            encryption_key="key",
            password=None,
            provider_mode="local",
            allow_external_providers=False,
            surreal_url="",
            surreal_user="",
            surreal_password="",
            surreal_namespace="",
            surreal_database="",
            ollama_base_url="",
            colab_ngrok_url="",
        )

    monkeypatch.setattr("api.recipe_service.get_settings", mock_settings)
    monkeypatch.setattr(recipe_service.ContextPack, "get", AsyncMock(return_value=FakeContextPack()))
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

    res = await recipe_service.execute_recipe(
        recipe_id="writing-brief",
        context_pack_id="context_pack:1",
        provider_mode="local",
        notebook_id="notebook:1",
    )

    assert res["run_id"] == "recipe_run:1"
    assert res["output_note_id"] == "note:out"
    assert res["status"] == "PASS"
