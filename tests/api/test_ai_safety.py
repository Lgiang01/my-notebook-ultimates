from unittest.mock import AsyncMock, MagicMock

import pytest

from my_notebook.exceptions import SecurityError


@pytest.mark.asyncio
async def test_external_model_call_with_secret_is_blocked(monkeypatch) -> None:
    from my_notebook.ai import safety

    monkeypatch.setattr(
        safety,
        "resolve_model_provider_mode",
        AsyncMock(return_value="external"),
    )
    monkeypatch.setattr(
        safety,
        "get_settings",
        lambda: MagicMock(allow_external_providers=True),
    )

    with pytest.raises(SecurityError, match="Privacy Gate blocked"):
        await safety.enforce_model_call_policy(
            text="OPENAI_API_KEY=sk-proj-abcdefghijklmnopqrstuvwxyz",
            model_id="model:cloud",
            allowed_provider_modes=["external"],
            destination="test:external",
            context_items=["source:1"],
        )


@pytest.mark.asyncio
async def test_local_model_call_returns_auditable_decision(monkeypatch) -> None:
    from my_notebook.ai import safety

    monkeypatch.setattr(
        safety,
        "resolve_model_provider_mode",
        AsyncMock(return_value="local"),
    )

    decision = await safety.enforce_model_call_policy(
        text="ordinary local context",
        model_id="model:local",
        allowed_provider_modes=["local"],
        destination="test:local",
        context_items=["note:1"],
        persist_report=False,
    )

    assert decision.provider_mode == "local"
    assert decision.status == "PASS"
    assert decision.context_items == ("note:1",)


@pytest.mark.asyncio
async def test_provider_mode_outside_context_policy_is_blocked(monkeypatch) -> None:
    from my_notebook.ai import safety

    monkeypatch.setattr(
        safety,
        "resolve_model_provider_mode",
        AsyncMock(return_value="private-lan"),
    )

    with pytest.raises(SecurityError, match="not allowed"):
        await safety.enforce_model_call_policy(
            text="safe",
            model_id="model:lan",
            allowed_provider_modes=["local"],
            destination="test:policy",
        )
