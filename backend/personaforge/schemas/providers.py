from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ProviderType = Literal["local", "cloud"]


class ProviderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_type: ProviderType
    base_url: str
    api_key: str | None = None
    chat_model: str
    embedding_provider_type: ProviderType = "local"
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None
    embedding_model: str
    timeout_seconds: int = Field(default=30, gt=0)
    cloud_privacy_confirmed: bool = False

    @model_validator(mode="after")
    def validate_cloud_requirements(self) -> "ProviderConfig":
        if self.provider_type == "cloud":
            if not self.api_key:
                raise ValueError("cloud provider requires api_key")
            if not self.cloud_privacy_confirmed:
                raise ValueError("cloud provider requires privacy confirmation")
        if self.embedding_provider_type == "cloud":
            if not self.embedding_base_url:
                raise ValueError("cloud embedding provider requires embedding_base_url")
            if not self.embedding_api_key:
                raise ValueError("cloud embedding provider requires embedding_api_key")
            if not self.cloud_privacy_confirmed:
                raise ValueError("cloud embedding provider requires privacy confirmation")
        return self


class ProviderConfigView(BaseModel):
    provider_id: str
    provider_type: ProviderType
    base_url: str
    api_key: Literal["********"] | None = None
    chat_model: str
    embedding_provider_type: ProviderType
    embedding_base_url: str | None = None
    embedding_api_key: Literal["********"] | None = None
    embedding_model: str
    timeout_seconds: int
    cloud_privacy_confirmed: bool
    is_active: bool


class ProviderSecret(BaseModel):
    provider_id: str
    provider_type: ProviderType
    base_url: str
    api_key: str | None = None
    chat_model: str
    embedding_provider_type: ProviderType
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None
    embedding_model: str
    timeout_seconds: int
