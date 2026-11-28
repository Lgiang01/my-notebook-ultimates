import tomllib
from pathlib import Path

from my_notebook.config import (
    Settings,
    is_placeholder_secret,
    parse_cors_origins,
)


def test_parse_cors_origins_defaults_to_local_frontend() -> None:
    assert parse_cors_origins(None) == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_parse_cors_origins_splits_comma_separated_values() -> None:
    assert parse_cors_origins("http://localhost:3000, https://example.test") == [
        "http://localhost:3000",
        "https://example.test",
    ]


def test_placeholder_secret_detection() -> None:
    assert is_placeholder_secret("change-this-to-a-long-random-secret")
    assert is_placeholder_secret("")
    assert not is_placeholder_secret("local-dev-secret-with-enough-entropy")


def test_settings_from_env_uses_my_notebook_defaults() -> None:
    settings = Settings.from_env(
        {
            "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        }
    )

    assert settings.surreal_namespace == "my_notebook"
    assert settings.surreal_database == "my_notebook"
    assert settings.provider_mode == "local"
    assert settings.api_host == "127.0.0.1"


def test_public_config_never_exposes_secrets() -> None:
    settings = Settings.from_env(
        {
            "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
            "MY_NOTEBOOK_PASSWORD": "do-not-leak",
            "SURREAL_PASSWORD": "root-secret",
            "ALLOW_EXTERNAL_PROVIDERS": "true",
            "OLLAMA_BASE_URL": "http://127.0.0.1:11435",
        }
    )

    public_config = settings.public_config()

    assert "do-not-leak" not in str(public_config)
    assert "root-secret" not in str(public_config)
    assert public_config["provider_mode"] == "local"
    assert public_config["allow_external_providers"] is True
    assert public_config["ollama_base_url"] == "http://127.0.0.1:11435"


def test_exposed_host_requires_password() -> None:
    settings = Settings.from_env(
        {
            "API_HOST": "0.0.0.0",
            "MY_NOTEBOOK_ENCRYPTION_KEY": "local-dev-secret-with-enough-entropy",
        }
    )

    assert settings.security_errors() == [
        "MY_NOTEBOOK_PASSWORD is required when API_HOST is not localhost."
    ]


def test_packaging_includes_ai_subpackage() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert "my_notebook.ai" in pyproject["tool"]["setuptools"]["packages"]
    assert Path("my_notebook/ai/__init__.py").exists()
