from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from loguru import logger

from my_notebook.ai.models import Model, model_manager
from my_notebook.config import get_settings
from my_notebook.domain.privacy_report import PrivacyReport
from my_notebook.exceptions import SecurityError
from my_notebook.utils.privacy_scan import scan_text_for_privacy

_LOCAL_PROVIDERS = frozenset({"ollama", "local"})
_PRIVATE_LAN_PROVIDERS = frozenset({"lm_studio", "openai_compatible"})
# All other providers (google, openai, anthropic, etc.) are classified as
# "external" by classify_provider_mode() and require ALLOW_EXTERNAL_PROVIDERS=true.


@dataclass(frozen=True)
class AISafetyDecision:
    provider_mode: str
    status: str
    warnings: tuple[str, ...]
    context_items: tuple[str, ...]
    privacy_report_id: Optional[str] = None


def classify_provider_mode(provider: str) -> str:
    normalized = provider.strip().lower().replace("-", "_")
    if normalized in _LOCAL_PROVIDERS:
        return "local"
    if normalized in _PRIVATE_LAN_PROVIDERS:
        return "private-lan"
    return "external"


async def resolve_model_provider_mode(
    model_id: Optional[str], default_type: str = "chat"
) -> str:
    resolved_model_id = model_id
    if not resolved_model_id:
        defaults = await model_manager.get_defaults()
        if default_type == "transformation":
            resolved_model_id = (
                defaults.default_transformation_model or defaults.default_chat_model
            )
        elif default_type == "tools":
            resolved_model_id = defaults.default_tools_model or defaults.default_chat_model
        else:
            resolved_model_id = defaults.default_chat_model

    if not resolved_model_id:
        return "local"
    model = await Model.get(resolved_model_id)
    return classify_provider_mode(model.provider)


async def enforce_model_call_policy(
    *,
    text: str,
    model_id: Optional[str],
    allowed_provider_modes: Optional[Iterable[str]] = None,
    destination: str,
    context_items: Optional[Iterable[str]] = None,
    default_type: str = "chat",
    persist_report: bool = True,
) -> AISafetyDecision:
    """Apply provider and secret policy before an LLM receives any content."""
    provider_mode = await resolve_model_provider_mode(model_id, default_type)
    settings = get_settings()
    default_allowed_modes = {"local", "private-lan"}
    if settings.allow_external_providers:
        default_allowed_modes.add("external")
    allowed = (
        frozenset(allowed_provider_modes)
        if allowed_provider_modes is not None
        else frozenset(default_allowed_modes)
    )
    item_ids = tuple(dict.fromkeys(context_items or ()))
    scan = scan_text_for_privacy(text)
    warnings = list(scan["warnings"])

    blocked_reason: Optional[str] = None
    if provider_mode == "external" and not settings.allow_external_providers:
        blocked_reason = "External AI providers are disabled; explicit opt-in is required."
    elif provider_mode not in allowed:
        blocked_reason = f"Provider mode '{provider_mode}' is not allowed for this context."
    elif provider_mode == "external" and not scan["safe"]:
        blocked_reason = "Privacy Gate blocked secrets from being sent to an external provider."

    if blocked_reason:
        warnings.append(blocked_reason)

    status = "REJECT_REVIEW_REQUIRED" if blocked_reason else (
        "PASS" if scan["safe"] else "WARNING"
    )
    report_id: Optional[str] = None
    if persist_report:
        report = PrivacyReport(
            provider_mode=provider_mode,
            destination=destination,
            context_items=list(item_ids),
            secret_scan_status=(
                "FAIL" if blocked_reason else "PASS" if scan["safe"] else "WARNING"
            ),
            citation_status="PENDING",
            export_allowed=blocked_reason is None,
            warnings=warnings,
        )
        try:
            await report.save()
            report_id = report.id
        except Exception:
            if not blocked_reason:
                raise
            logger.error(
                "Could not persist blocked AI privacy decision; model call remains blocked."
            )

    if blocked_reason:
        raise SecurityError(blocked_reason)

    return AISafetyDecision(
        provider_mode=provider_mode,
        status=status,
        warnings=tuple(warnings),
        context_items=item_ids,
        privacy_report_id=report_id,
    )
