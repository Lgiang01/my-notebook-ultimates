from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

from dotenv import load_dotenv

DEFAULT_CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
PLACEHOLDER_SECRETS = {
    "",
    "change-this-to-a-long-random-secret",
    "change-this-if-exposing-beyond-localhost",
    "change-me",
    "change-me-to-a-secret-string",
    "changeme",
}


def parse_cors_origins(raw_value: str | None) -> list[str]:
    if raw_value is None or raw_value.strip() == "":
        return list(DEFAULT_CORS_ORIGINS)

    value = raw_value.strip()
    if value == "*":
        return ["*"]

    return [origin.strip() for origin in value.split(",") if origin.strip()]


def is_placeholder_secret(value: str | None) -> bool:
    if value is None:
        return True
    return value.strip() in PLACEHOLDER_SECRETS


def _env_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    display_name: str
    slug: str
    api_host: str
    api_port: int
    api_reload: bool
    cors_origins: list[str]
    encryption_key: str
    password: str | None
    provider_mode: str
    allow_external_providers: bool
    surreal_url: str
    surreal_user: str
    surreal_password: str
    surreal_namespace: str
    surreal_database: str
    ollama_base_url: str
    colab_ngrok_url: str
    clipper_token: str = ""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        if env is None:
            load_dotenv()
            env = os.environ

        password = env.get("MY_NOTEBOOK_PASSWORD")
        if is_placeholder_secret(password):
            password = None

        import secrets
        clipper_token = env.get("MY_NOTEBOOK_CLIPPER_TOKEN", "").strip()
        if not clipper_token:
            clipper_token = secrets.token_hex(32)

        return cls(
            display_name="My Notebook",
            slug="my-notebook",
            api_host=env.get("API_HOST", "127.0.0.1"),
            api_port=int(env.get("API_PORT", "5055")),
            api_reload=_env_bool(env.get("API_RELOAD"), default=True),
            cors_origins=parse_cors_origins(env.get("CORS_ORIGINS")),
            encryption_key=env.get("MY_NOTEBOOK_ENCRYPTION_KEY", ""),
            password=password,
            provider_mode=env.get("MY_NOTEBOOK_PROVIDER_MODE", "local"),
            allow_external_providers=_env_bool(
                env.get("ALLOW_EXTERNAL_PROVIDERS"), default=False
            ),
            surreal_url=env.get("SURREAL_URL", "ws://localhost:8000/rpc"),

            surreal_user=env.get("SURREAL_USER", "root"),
            surreal_password=env.get("SURREAL_PASSWORD", "root"),
            surreal_namespace=env.get("SURREAL_NAMESPACE", "my_notebook"),
            surreal_database=env.get("SURREAL_DATABASE", "my_notebook"),
            ollama_base_url=env.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            colab_ngrok_url=env.get("COLAB_NGROK_URL", "").strip(),
            clipper_token=clipper_token,
        )

    @property
    def encryption_key_is_placeholder(self) -> bool:
        return is_placeholder_secret(self.encryption_key)

    @property
    def is_local_bind(self) -> bool:
        return self.api_host in LOCAL_HOSTS

    def security_errors(self) -> list[str]:
        errors: list[str] = []
        if not self.is_local_bind and not self.password:
            errors.append("MY_NOTEBOOK_PASSWORD is required when API_HOST is not localhost.")
        return errors

    def public_config(self) -> dict[str, object]:
        return {
            "app_name": self.display_name,
            "slug": self.slug,
            "provider_mode": self.provider_mode,
            "allow_external_providers": self.allow_external_providers,
            "ollama_base_url": self.ollama_base_url,
            "security": {
                "encryption_key_configured": not self.encryption_key_is_placeholder,
                "password_configured": self.password is not None,
            },
        }


def get_settings() -> Settings:
    return Settings.from_env()


# DATA DIRECTORIES
DATA_FOLDER = "./data"

UPLOADS_FOLDER = f"{DATA_FOLDER}/uploads"
os.makedirs(UPLOADS_FOLDER, exist_ok=True)

TIKTOKEN_CACHE_DIR = os.environ.get("TIKTOKEN_CACHE_DIR", "").strip() or f"{DATA_FOLDER}/tiktoken-cache"
os.makedirs(TIKTOKEN_CACHE_DIR, exist_ok=True)
