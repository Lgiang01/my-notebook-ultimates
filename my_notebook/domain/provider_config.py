"""
Provider Configuration domain model for storing multiple credentials per provider.
"""

from datetime import datetime
from typing import ClassVar, Dict, List, Optional

from pydantic import Field, SecretStr, field_validator

from my_notebook.domain.base import RecordModel
from my_notebook.database.repository import ensure_record_id, repo_query, repo_upsert
from my_notebook.utils.encryption import decrypt_value, encrypt_value


class ProviderCredential:
    """
    A single provider configuration item containing api_key and related settings.
    """

    def __init__(
        self,
        id: str,
        name: str,
        provider: str,
        is_default: bool = False,
        api_key: Optional[SecretStr] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        api_version: Optional[str] = None,
        endpoint: Optional[str] = None,
        endpoint_llm: Optional[str] = None,
        endpoint_embedding: Optional[str] = None,
        endpoint_stt: Optional[str] = None,
        endpoint_tts: Optional[str] = None,
        project: Optional[str] = None,
        location: Optional[str] = None,
        credentials_path: Optional[str] = None,
        created: Optional[str] = None,
        updated: Optional[str] = None,
    ):
        self.id = id
        self.name = name
        self.provider = provider
        self.is_default = is_default
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.api_version = api_version
        self.endpoint = endpoint
        self.endpoint_llm = endpoint_llm
        self.endpoint_embedding = endpoint_embedding
        self.endpoint_stt = endpoint_stt
        self.endpoint_tts = endpoint_tts
        self.project = project
        self.location = location
        self.credentials_path = credentials_path
        self.created = created or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.updated = updated or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def to_dict(self, encrypted: bool = False) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "is_default": self.is_default,
            "base_url": self.base_url,
            "model": self.model,
            "api_version": self.api_version,
            "endpoint": self.endpoint,
            "endpoint_llm": self.endpoint_llm,
            "endpoint_embedding": self.endpoint_embedding,
            "endpoint_stt": self.endpoint_stt,
            "endpoint_tts": self.endpoint_tts,
            "project": self.project,
            "location": self.location,
            "credentials_path": self.credentials_path,
            "created": self.created,
            "updated": self.updated,
        }

        if self.api_key:
            if encrypted:
                data["api_key"] = encrypt_value(self.api_key.get_secret_value())
            else:
                data["api_key"] = self.api_key.get_secret_value()

        return data

    @classmethod
    def from_dict(cls, data: dict, decrypted: bool = False) -> "ProviderCredential":
        api_key = None
        if "api_key" in data and data["api_key"]:
            if isinstance(data["api_key"], SecretStr):
                api_key = data["api_key"]
            elif decrypted:
                api_key = SecretStr(data["api_key"])
            else:
                api_key = SecretStr(data["api_key"])

        return cls(
            id=data["id"],
            name=data["name"],
            provider=data["provider"],
            is_default=data.get("is_default", False),
            api_key=api_key,
            base_url=data.get("base_url"),
            model=data.get("model"),
            api_version=data.get("api_version"),
            endpoint=data.get("endpoint"),
            endpoint_llm=data.get("endpoint_llm"),
            endpoint_embedding=data.get("endpoint_embedding"),
            endpoint_stt=data.get("endpoint_stt"),
            endpoint_tts=data.get("endpoint_tts"),
            project=data.get("project"),
            location=data.get("location"),
            credentials_path=data.get("credentials_path"),
            created=data.get("created"),
            updated=data.get("updated"),
        )


class ProviderConfig(RecordModel):
    """
    Singleton configuration for multiple provider credentials.
    """

    record_id: ClassVar[str] = "my_notebook:provider_configs"

    credentials: Dict[str, List[ProviderCredential]] = Field(
        default_factory=dict,
        description="Provider credentials organized by provider name",
    )

    @classmethod
    async def get_instance(cls) -> "ProviderConfig":
        result = await repo_query(
            "SELECT * FROM ONLY $record_id",
            {"record_id": ensure_record_id(cls.record_id)},
        )

        if result:
            if isinstance(result, list) and len(result) > 0:
                data = result[0]
            elif isinstance(result, dict):
                data = result
            else:
                data = {}
        else:
            data = {}

        credentials: Dict[str, List[ProviderCredential]] = {}
        creds_data = data.get("credentials")
        if creds_data and isinstance(creds_data, dict):
            for provider, provider_creds in creds_data.items():
                if isinstance(provider_creds, list):
                    credentials[provider] = []
                    for cred_data in provider_creds:
                        try:
                            api_key_val = cred_data.get("api_key")
                            if api_key_val and isinstance(api_key_val, str):
                                decrypted = decrypt_value(api_key_val)
                                cred_data["api_key"] = SecretStr(decrypted)
                            else:
                                if api_key_val:
                                    cred_data["api_key"] = SecretStr(api_key_val)
                                else:
                                    cred_data["api_key"] = None

                            credentials[provider].append(
                                ProviderCredential(
                                    id=cred_data.get("id", ""),
                                    name=cred_data.get("name", "Default"),
                                    provider=cred_data.get("provider", provider),
                                    is_default=cred_data.get("is_default", False),
                                    api_key=cred_data.get("api_key"),
                                    base_url=cred_data.get("base_url"),
                                    model=cred_data.get("model"),
                                    api_version=cred_data.get("api_version"),
                                    endpoint=cred_data.get("endpoint"),
                                    endpoint_llm=cred_data.get("endpoint_llm"),
                                    endpoint_embedding=cred_data.get(
                                        "endpoint_embedding"
                                    ),
                                    endpoint_stt=cred_data.get("endpoint_stt"),
                                    endpoint_tts=cred_data.get("endpoint_tts"),
                                    project=cred_data.get("project"),
                                    location=cred_data.get("location"),
                                    credentials_path=cred_data.get("credentials_path"),
                                    created=cred_data.get("created"),
                                    updated=cred_data.get("updated"),
                                )
                            )
                        except Exception:
                            continue

        instance = cls.model_validate({"credentials": credentials})
        object.__setattr__(instance, "_db_loaded", True)
        return instance

    def get_default_config(self, provider: str) -> Optional[ProviderCredential]:
        provider_lower = provider.lower()
        credentials = self.credentials.get(provider_lower, [])

        for cred in credentials:
            if cred.is_default:
                return cred

        if credentials:
            return credentials[0]

        return None

    def get_config(
        self, provider: str, config_id: str
    ) -> Optional[ProviderCredential]:
        provider_lower = provider.lower()
        credentials = self.credentials.get(provider_lower, [])

        for cred in credentials:
            if cred.id == config_id:
                return cred

        return None

    def add_config(self, provider: str, credential: ProviderCredential) -> None:
        provider_lower = provider.lower()
        credential.provider = provider_lower

        if provider_lower not in self.credentials:
            self.credentials[provider_lower] = []

        if self.credentials[provider_lower]:
            for cred in self.credentials[provider_lower]:
                cred.is_default = False
            credential.is_default = True

        if not self.credentials[provider_lower]:
            credential.is_default = True

        self.credentials[provider_lower].append(credential)

    def delete_config(self, provider: str, config_id: str) -> bool:
        provider_lower = provider.lower()
        credentials = self.credentials.get(provider_lower, [])

        for i, cred in enumerate(credentials):
            if cred.id == config_id:
                if cred.is_default and len(credentials) > 1:
                    return False

                del credentials[i]
                return True

        return False

    def set_default_config(self, provider: str, config_id: str) -> bool:
        provider_lower = provider.lower()
        credentials = self.credentials.get(provider_lower, [])

        for cred in credentials:
            if cred.id == config_id:
                for other in credentials:
                    other.is_default = False

                cred.is_default = True
                cred.updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                return True

        return False

    def _prepare_save_data(self) -> dict:
        data = {"credentials": {}}

        for provider, credentials in self.credentials.items():
            data["credentials"][provider] = []
            for cred in credentials:
                cred.updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                data["credentials"][provider].append(cred.to_dict(encrypted=True))

        return data

    async def save(self) -> "ProviderConfig":
        data = self._prepare_save_data()
        await repo_upsert("my_notebook", self.record_id, data)
        return self

    @classmethod
    def _clear_for_test(cls) -> None:
        if cls.record_id in cls._instances:
            del cls._instances[cls.record_id]
