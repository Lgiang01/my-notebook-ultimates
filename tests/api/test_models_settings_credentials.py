from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock
import pytest

from api.main import create_app
from my_notebook.config import Settings
from my_notebook.domain.credential import Credential
from my_notebook.ai.models import DefaultModels, Model
from my_notebook.exceptions import ConfigurationError
from my_notebook.domain.content_settings import ContentSettings

def make_settings(**overrides: str) -> Settings:
    env = {
        "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy-and-strength",
        **overrides,
    }
    return Settings.from_env(env)

app = create_app(settings=make_settings())
client = TestClient(app)

# =============================================================================
# Credentials Router Tests
# =============================================================================

class TestCredentialsAPI:
    @pytest.mark.asyncio
    @patch("api.routers.credentials.Credential.get")
    async def test_cascade_delete_linked_models(self, mock_get):
        mock_model1 = AsyncMock()
        mock_model1.id = "model:1"
        mock_model1.provider = "openai"
        mock_model1.name = "gpt-4"

        mock_model2 = AsyncMock()
        mock_model2.id = "model:2"
        mock_model2.provider = "openai"
        mock_model2.name = "gpt-3.5-turbo"

        mock_cred = AsyncMock()
        mock_cred.id = "cred:123"
        mock_cred.name = "Test OpenAI"
        mock_cred.provider = "openai"
        mock_cred.get_linked_models = AsyncMock(
            return_value=[mock_model1, mock_model2]
        )
        mock_cred.delete = AsyncMock()
        mock_get.return_value = mock_cred

        response = client.delete("/api/credentials/cred:123")

        assert response.status_code == 200
        data = response.json()
        assert data["deleted_models"] == 2
        assert data["message"] == "Credential deleted successfully"

        mock_model1.delete.assert_awaited_once()
        mock_model2.delete.assert_awaited_once()
        mock_cred.delete.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("api.routers.credentials.Credential.get")
    async def test_delete_credential_no_linked_models(self, mock_get):
        mock_cred = AsyncMock()
        mock_cred.id = "cred:123"
        mock_cred.name = "Test OpenAI"
        mock_cred.provider = "openai"
        mock_cred.get_linked_models = AsyncMock(return_value=[])
        mock_cred.delete = AsyncMock()
        mock_get.return_value = mock_cred

        response = client.delete("/api/credentials/cred:123")

        assert response.status_code == 200
        data = response.json()
        assert data["deleted_models"] == 0
        mock_cred.delete.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("api.routers.credentials.Credential.get")
    async def test_migrate_models_instead_of_delete(self, mock_get):
        mock_model = AsyncMock()
        mock_model.id = "model:1"
        mock_model.credential = "cred:123"
        mock_model.save = AsyncMock()

        mock_cred = AsyncMock()
        mock_cred.id = "cred:123"
        mock_cred.name = "Test OpenAI"
        mock_cred.provider = "openai"
        mock_cred.get_linked_models = AsyncMock(return_value=[mock_model])
        mock_cred.delete = AsyncMock()

        mock_target_cred = AsyncMock()
        mock_target_cred.id = "cred:456"

        mock_get.side_effect = [mock_cred, mock_target_cred]

        response = client.delete(
            "/api/credentials/cred:123?migrate_to=cred:456"
        )

        assert response.status_code == 200
        data = response.json()
        assert data["deleted_models"] == 0
        mock_model.save.assert_awaited_once()
        assert mock_model.credential == "cred:456"
        mock_cred.delete.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("api.routers.credentials.get_provider_status")
    async def test_get_status(self, mock_status):
        mock_status.return_value = {
            "configured": {"openai": True, "anthropic": False},
            "source": {"openai": "database", "anthropic": "none"},
            "encryption_configured": True
        }
        response = client.get("/api/credentials/status")
        assert response.status_code == 200
        assert response.json()["encryption_configured"] is True

    @pytest.mark.asyncio
    @patch("api.routers.credentials.Credential.get_all")
    async def test_list_credentials(self, mock_get_all):
        mock_cred = MagicMock()
        mock_cred.id = "cred:123"
        mock_cred.name = "Test OpenAI"
        mock_cred.provider = "openai"
        mock_cred.modalities = ["language"]
        mock_cred.base_url = "http://localhost:1234"
        mock_cred.endpoint = None
        mock_cred.api_version = None
        mock_cred.endpoint_llm = None
        mock_cred.endpoint_embedding = None
        mock_cred.endpoint_stt = None
        mock_cred.endpoint_tts = None
        mock_cred.project = None
        mock_cred.location = None
        mock_cred.credentials_path = None
        mock_cred.num_ctx = None
        mock_cred.api_key = MagicMock()
        mock_cred.created = None
        mock_cred.updated = None
        mock_cred.decryption_error = None
        mock_cred.get_linked_models = AsyncMock(return_value=[])

        mock_get_all.return_value = [mock_cred]

        response = client.get("/api/credentials")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["id"] == "cred:123"
        assert response.json()[0]["has_api_key"] is True


# =============================================================================
# Models Router Tests
# =============================================================================

class TestModelsAPI:
    @patch(
        "api.routers.models.provision_provider_keys",
        new_callable=AsyncMock,
        side_effect=ConfigurationError(
            "Provider 'google' requires ALLOW_EXTERNAL_PROVIDERS=true in .env."
        ),
    )
    def test_google_discovery_returns_configuration_error(self, _mock_provision):
        response = client.get("/api/models/discover/google")

        assert response.status_code == 422
        assert "ALLOW_EXTERNAL_PROVIDERS=true" in response.json()["detail"]

    @pytest.mark.asyncio
    @patch("api.routers.models.Model.get_all")
    async def test_get_models(self, mock_get_all):
        mock_model = MagicMock()
        mock_model.id = "model:1"
        mock_model.name = "gpt-4"
        mock_model.provider = "openai"
        mock_model.type = "language"
        mock_model.credential = "cred:123"
        mock_model.created = "2026-06-19"
        mock_model.updated = "2026-06-19"

        mock_get_all.return_value = [mock_model]

        response = client.get("/api/models")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["id"] == "model:1"
        assert response.json()[0]["name"] == "gpt-4"

    @pytest.mark.asyncio
    @patch("api.routers.models.DefaultModels.get_instance")
    async def test_get_default_models(self, mock_get_instance):
        mock_defaults = MagicMock()
        mock_defaults.default_chat_model = "model:1"
        mock_defaults.default_transformation_model = "model:1"
        mock_defaults.large_context_model = None
        mock_defaults.default_text_to_speech_model = None
        mock_defaults.default_speech_to_text_model = None
        mock_defaults.default_embedding_model = None
        mock_defaults.default_tools_model = None
        mock_get_instance.return_value = mock_defaults

        response = client.get("/api/models/defaults")
        assert response.status_code == 200
        assert response.json()["default_chat_model"] == "model:1"

    @pytest.mark.asyncio
    @patch("api.routers.models.DefaultModels.get_instance")
    async def test_update_default_models(self, mock_get_instance):
        mock_defaults = MagicMock()
        mock_defaults.default_chat_model = "model:1"
        mock_defaults.default_transformation_model = "model:1"
        mock_defaults.large_context_model = None
        mock_defaults.default_text_to_speech_model = None
        mock_defaults.default_speech_to_text_model = None
        mock_defaults.default_embedding_model = None
        mock_defaults.default_tools_model = None
        mock_defaults.update = AsyncMock()
        mock_get_instance.return_value = mock_defaults

        response = client.put("/api/models/defaults", json={
            "default_chat_model": "model:2",
            "default_transformation_model": "model:2"
        })
        assert response.status_code == 200
        assert response.json()["default_chat_model"] == "model:2"
        mock_defaults.update.assert_awaited_once()


# =============================================================================
# Settings Router Tests
# =============================================================================

class TestSettingsAPI:
    @pytest.mark.asyncio
    @patch("api.routers.settings.ContentSettings.get_instance")
    async def test_get_settings(self, mock_get_instance):
        mock_settings = MagicMock()
        mock_settings.default_content_processing_engine_doc = "docling"
        mock_settings.default_content_processing_engine_url = "firecrawl"
        mock_settings.default_embedding_option = "ask"
        mock_settings.auto_delete_files = "no"
        mock_settings.youtube_preferred_languages = ["vi", "en"]
        mock_get_instance.return_value = mock_settings

        response = client.get("/api/settings")
        assert response.status_code == 200
        assert response.json()["default_content_processing_engine_doc"] == "docling"
        assert response.json()["youtube_preferred_languages"] == ["vi", "en"]

    @pytest.mark.asyncio
    @patch("api.routers.settings.ContentSettings.get_instance")
    async def test_update_settings(self, mock_get_instance):
        mock_settings = MagicMock()
        mock_settings.default_content_processing_engine_doc = "docling"
        mock_settings.default_content_processing_engine_url = "firecrawl"
        mock_settings.default_embedding_option = "ask"
        mock_settings.auto_delete_files = "no"
        mock_settings.youtube_preferred_languages = ["vi", "en"]
        mock_settings.update = AsyncMock()
        mock_get_instance.return_value = mock_settings

        response = client.put("/api/settings", json={
            "default_content_processing_engine_doc": "auto",
            "youtube_preferred_languages": ["vi"]
        })
        assert response.status_code == 200
        assert response.json()["default_content_processing_engine_doc"] == "auto"
        assert response.json()["youtube_preferred_languages"] == ["vi"]
        mock_settings.update.assert_awaited_once()
