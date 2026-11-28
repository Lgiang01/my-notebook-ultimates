"""
API Key Provider - Database-first with environment fallback.

This module provides a unified interface for retrieving API keys and provider
configuration. It reads from Credential records (individual per-provider
credentials) and falls back to environment variables for backward compatibility.

Usage:
    from my_notebook.ai.key_provider import provision_provider_keys

    # Call before model provisioning to set env vars from DB
    await provision_provider_keys("openai")
"""

import os
from typing import Optional

from loguru import logger

from my_notebook.domain.credential import Credential
from my_notebook.exceptions import ConfigurationError

# =============================================================================
# Provider Configuration Mapping
# =============================================================================
# Maps provider names to their environment variable names.
# This is the single source of truth for provider-to-env-var mapping.

# Providers always allowed without ALLOW_EXTERNAL_PROVIDERS.
_ALWAYS_ALLOWED_PROVIDERS = frozenset({"ollama", "openai_compatible"})
# Providers allowed only when ALLOW_EXTERNAL_PROVIDERS=true.
_EXTERNAL_PROVIDERS = frozenset({"google"})

PROVIDER_CONFIG = {
    # URL-based providers
    "ollama": {
        "env_var": "OLLAMA_BASE_URL",
        "base_url_env": "OLLAMA_BASE_URL",
    },
    "openai_compatible": {
        "env_var": "OPENAI_COMPATIBLE_API_KEY",
    },
    "google": {
        "env_var": "GOOGLE_API_KEY",
        "env_fallbacks": ("GEMINI_API_KEY",),
    },
}


def _get_environment_value(config_info: dict[str, object]) -> tuple[str | None, str | None]:
    """Return first configured provider environment value and its variable name."""
    env_vars = (config_info["env_var"], *config_info.get("env_fallbacks", ()))
    for env_var in env_vars:
        value = os.environ.get(env_var)
        if value:
            return env_var, value
    return None, None


async def _get_default_credential(provider: str) -> Optional[Credential]:
    """Get the first credential for a provider from the database."""
    try:
        credentials = await Credential.get_by_provider(provider)
        if credentials:
            return credentials[0]
    except Exception as e:
        logger.debug(f"Could not load credential from database for {provider}: {e}")
    return None


async def get_api_key(provider: str) -> Optional[str]:
    """
    Get API key for a provider. Checks database first, then env var.

    Args:
        provider: Provider name (openai, anthropic, etc.)

    Returns:
        API key string or None if not configured
    """
    provider_lower = provider.lower().replace("-", "_")
    if provider_lower not in _ALWAYS_ALLOWED_PROVIDERS:
        if provider_lower in _EXTERNAL_PROVIDERS:
            from my_notebook.config import get_settings

            if not get_settings().allow_external_providers:
                raise ConfigurationError(
                    f"Provider '{provider}' requires ALLOW_EXTERNAL_PROVIDERS=true in .env."
                )
        else:
            raise ConfigurationError(
                "Cloud AI providers are disabled by local privacy policy."
            )

    cred = await _get_default_credential(provider_lower)
    if cred and cred.api_key:
        logger.debug(f"Using {provider} API key from Credential")
        return cred.api_key.get_secret_value()

    # Fall back to environment variable
    config_info = PROVIDER_CONFIG.get(provider_lower)
    if config_info:
        _env_var, env_value = _get_environment_value(config_info)
        if env_value:
            logger.debug(f"Using {provider} API key from environment variable")
        return env_value

    return None


async def _provision_simple_provider(provider: str) -> bool:
    """
    Set environment variable for a simple provider from DB config.

    Returns:
        True if key was set from database, False otherwise
    """
    provider_lower = provider.lower()
    config_info = PROVIDER_CONFIG.get(provider_lower)
    if not config_info:
        return False

    env_var = config_info["env_var"]

    cred = await _get_default_credential(provider_lower)
    if not cred:
        source_env, fallback_value = _get_environment_value(config_info)
        if source_env and source_env != env_var:
            os.environ[env_var] = fallback_value
            logger.debug(f"Set {env_var} from compatible environment variable")
            return True
        return False

    # Set API key / primary env var
    if cred.api_key:
        os.environ[env_var] = cred.api_key.get_secret_value()
        logger.debug(f"Set {env_var} from Credential")

    # Set base URL if present
    if cred.base_url:
        base_url_env = config_info.get(
            "base_url_env", f"{provider_lower.upper()}_API_BASE"
        )
        os.environ[base_url_env] = cred.base_url
        logger.debug(f"Set {base_url_env} from Credential")

    return True


async def _provision_vertex() -> bool:
    """
    Set environment variables for Google Vertex AI from DB config.

    Returns:
        True if any keys were set from database
    """
    any_set = False

    cred = await _get_default_credential("vertex")
    if not cred:
        return False

    if cred.project:
        os.environ["VERTEX_PROJECT"] = cred.project
        logger.debug("Set VERTEX_PROJECT from Credential")
        any_set = True
    if cred.location:
        os.environ["VERTEX_LOCATION"] = cred.location
        logger.debug("Set VERTEX_LOCATION from Credential")
        any_set = True
    if cred.credentials_path:
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = cred.credentials_path
        logger.debug("Set GOOGLE_APPLICATION_CREDENTIALS from Credential")
        any_set = True

    return any_set


async def _provision_azure() -> bool:
    """
    Set environment variables for Azure OpenAI from DB config.

    Returns:
        True if any keys were set from database
    """
    any_set = False

    cred = await _get_default_credential("azure")
    if not cred:
        return False

    if cred.api_key:
        os.environ["AZURE_OPENAI_API_KEY"] = cred.api_key.get_secret_value()
        logger.debug("Set AZURE_OPENAI_API_KEY from Credential")
        any_set = True
    if cred.api_version:
        os.environ["AZURE_OPENAI_API_VERSION"] = cred.api_version
        logger.debug("Set AZURE_OPENAI_API_VERSION from Credential")
        any_set = True
    # For Azure, base_url from the UI form maps to endpoint
    azure_endpoint = cred.endpoint or cred.base_url
    if azure_endpoint:
        os.environ["AZURE_OPENAI_ENDPOINT"] = azure_endpoint
        logger.debug("Set AZURE_OPENAI_ENDPOINT from Credential")
        any_set = True
    if cred.endpoint_llm:
        os.environ["AZURE_OPENAI_ENDPOINT_LLM"] = cred.endpoint_llm
        logger.debug("Set AZURE_OPENAI_ENDPOINT_LLM from Credential")
        any_set = True
    if cred.endpoint_embedding:
        os.environ["AZURE_OPENAI_ENDPOINT_EMBEDDING"] = cred.endpoint_embedding
        logger.debug("Set AZURE_OPENAI_ENDPOINT_EMBEDDING from Credential")
        any_set = True
    if cred.endpoint_stt:
        os.environ["AZURE_OPENAI_ENDPOINT_STT"] = cred.endpoint_stt
        logger.debug("Set AZURE_OPENAI_ENDPOINT_STT from Credential")
        any_set = True
    if cred.endpoint_tts:
        os.environ["AZURE_OPENAI_ENDPOINT_TTS"] = cred.endpoint_tts
        logger.debug("Set AZURE_OPENAI_ENDPOINT_TTS from Credential")
        any_set = True

    return any_set


async def _provision_openai_compatible() -> bool:
    """
    Set environment variables for OpenAI-Compatible providers from DB config.

    Returns:
        True if any keys were set from database
    """
    any_set = False

    cred = await _get_default_credential("openai_compatible")
    if not cred:
        return False

    if cred.api_key:
        os.environ["OPENAI_COMPATIBLE_API_KEY"] = cred.api_key.get_secret_value()
        logger.debug("Set OPENAI_COMPATIBLE_API_KEY from Credential")
        any_set = True
    if cred.base_url:
        os.environ["OPENAI_COMPATIBLE_BASE_URL"] = cred.base_url
        logger.debug("Set OPENAI_COMPATIBLE_BASE_URL from Credential")
        any_set = True

    return any_set


async def provision_provider_keys(provider: str) -> bool:
    """
    Provision environment variables from database for a specific provider.

    This function checks if the provider has a Credential record stored in the
    database and sets the corresponding environment variables. If the database
    doesn't have the configuration, existing environment variables remain unchanged.

    This is the main entry point for the DB->Env fallback mechanism.

    Args:
        provider: Provider name (openai, anthropic, azure, vertex,
                  openai-compatible, etc.)

    Returns:
        True if any keys were set from database, False otherwise
    """
    # Normalize provider name
    provider_lower = provider.lower().replace("-", "_")

    if provider_lower not in _ALWAYS_ALLOWED_PROVIDERS:
        if provider_lower in _EXTERNAL_PROVIDERS:
            from my_notebook.config import get_settings

            if not get_settings().allow_external_providers:
                raise ConfigurationError(
                    f"Provider '{provider}' requires ALLOW_EXTERNAL_PROVIDERS=true in .env."
                )
        else:
            raise ConfigurationError(
                "Cloud AI providers are disabled by local privacy policy."
            )

    if provider_lower == "openai_compatible":
        return await _provision_openai_compatible()

    # Handle simple providers (ollama, google, etc.)
    return await _provision_simple_provider(provider_lower)


async def provision_all_keys() -> dict[str, bool]:
    """
    Provision environment variables from database for all providers.

    NOTE: This function is deprecated for request-time use because it can leave
    stale env vars after key deletion. Keys should only be provisioned at startup
    or via provision_provider_keys() for specific providers.

    Useful at application startup to load all DB-stored keys into environment.

    Returns:
        Dict mapping provider names to whether keys were set from DB
    """
    results: dict[str, bool] = {}

    # Simple providers
    for provider in PROVIDER_CONFIG.keys():
        results[provider] = await provision_provider_keys(provider)

    return results
