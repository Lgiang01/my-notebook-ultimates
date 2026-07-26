from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_get_digest_model_converts_esperanto_model_to_langchain(monkeypatch) -> None:
    """Daily Digest must invoke the LangChain adapter, not Esperanto directly."""
    import api.digest_service as digest_service

    langchain_model = MagicMock()
    esperanto_model = MagicMock()
    esperanto_model.to_langchain.return_value = langchain_model
    get_default_model = AsyncMock(return_value=esperanto_model)
    monkeypatch.setattr(
        digest_service.model_manager,
        "get_default_model",
        get_default_model,
    )

    result = await digest_service._get_digest_model()

    assert result is langchain_model
    esperanto_model.to_langchain.assert_called_once_with()
    get_default_model.assert_awaited_once_with("chat")
