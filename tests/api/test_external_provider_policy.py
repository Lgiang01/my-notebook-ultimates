from unittest.mock import AsyncMock, MagicMock

import pytest

from my_notebook.config import Settings
from my_notebook.exceptions import ConfigurationError, SecurityError


def test_external_provider_opt_in_is_parsed_explicitly() -> None:
    settings = Settings.from_env(
        {
            "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
            "ALLOW_EXTERNAL_PROVIDERS": "true",
        }
    )

    assert settings.allow_external_providers is True


@pytest.mark.asyncio
async def test_external_provider_requires_global_opt_in(monkeypatch) -> None:
    from my_notebook.ai import safety

    monkeypatch.setattr(
        safety,
        "resolve_model_provider_mode",
        AsyncMock(return_value="external"),
    )
    monkeypatch.setattr(
        safety,
        "get_settings",
        lambda: MagicMock(allow_external_providers=False),
    )

    with pytest.raises(SecurityError, match="disabled"):
        await safety.enforce_model_call_policy(
            text="safe public text",
            model_id="model:cloud",
            allowed_provider_modes=["external"],
            destination="test:opt-in",
            persist_report=False,
        )


@pytest.mark.asyncio
async def test_google_discovery_requires_global_opt_in(monkeypatch) -> None:
    from my_notebook.ai.model_discovery import discover_provider_models

    monkeypatch.setattr(
        "my_notebook.config.get_settings",
        lambda: MagicMock(allow_external_providers=False),
    )

    with pytest.raises(ConfigurationError, match="ALLOW_EXTERNAL_PROVIDERS=true"):
        await discover_provider_models("google")


@pytest.mark.asyncio
async def test_google_key_uses_gemini_alias_when_opted_in(monkeypatch) -> None:
    from my_notebook.ai import key_provider

    monkeypatch.setattr(
        "my_notebook.config.get_settings",
        lambda: MagicMock(allow_external_providers=True),
    )
    monkeypatch.setattr(key_provider, "_get_default_credential", AsyncMock(return_value=None))
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-alias-key")

    assert await key_provider.get_api_key("google") == "gemini-alias-key"


@pytest.mark.asyncio
async def test_ollama_discovery_uses_canonical_base_url(monkeypatch) -> None:
    from my_notebook.ai import model_discovery

    requested_urls: list[str] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, list[dict[str, str]]]:
            return {"models": []}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url: str, **_kwargs) -> FakeResponse:
            requested_urls.append(url)
            return FakeResponse()

    monkeypatch.delenv("OLLAMA_API_BASE", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435")
    monkeypatch.setattr(model_discovery.httpx, "AsyncClient", FakeClient)

    await model_discovery.discover_ollama_models()

    assert requested_urls == ["http://127.0.0.1:11435/api/tags"]


def test_openai_compatible_models_url_is_not_duplicated() -> None:
    from my_notebook.ai.model_discovery import openai_compatible_models_url

    assert openai_compatible_models_url("https://llm.example/v1/models/") == (
        "https://llm.example/v1/models"
    )


def test_ollama_credential_migration_uses_canonical_base_url(monkeypatch) -> None:
    from api.credentials_service import check_env_configured, create_credential_from_env

    monkeypatch.delenv("OLLAMA_API_BASE", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435")

    assert check_env_configured("ollama") is True
    assert create_credential_from_env("ollama").base_url == "http://127.0.0.1:11435"
