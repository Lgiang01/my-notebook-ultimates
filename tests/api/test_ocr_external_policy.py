from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_colab_ocr_requires_external_provider_opt_in(monkeypatch) -> None:
    from api import ocr_service

    monkeypatch.setattr(
        ocr_service,
        "get_settings",
        lambda: SimpleNamespace(
            colab_ngrok_url="https://example.ngrok-free.app",
            allow_external_providers=False,
        ),
    )

    service = ocr_service.OcrService()

    with pytest.raises(ValueError, match="ALLOW_EXTERNAL_PROVIDERS=true"):
        await service.extract_clean_text(object())
