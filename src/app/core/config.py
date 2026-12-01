from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Self

from pydantic import AnyHttpUrl, Field, SecretStr, TypeAdapter, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    keycloak_url: AnyHttpUrl
    realm: str = Field(min_length=1)
    issuer: AnyHttpUrl | None = None
    jwks_url: AnyHttpUrl | None = None
    keycloak_audience: str = Field(min_length=1)
    mongodb_url: str = Field(min_length=1)
    mongodb_db: str = Field(min_length=1)
    storage_root: Path = Path("resumes")
    rapidapi_key: SecretStr = Field(min_length=1)
    langgraph_url: AnyHttpUrl
    langgraph_assistant_id: str = Field(min_length=1)
    min_resume_score: float = Field(default=0.5, ge=0.0, le=1.0)

    @field_validator("issuer", "jwks_url", mode="before")
    @classmethod
    def treat_blank_keycloak_urls_as_derived(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("keycloak_audience")
    @classmethod
    def validate_audience(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("KEYCLOAK_AUDIENCE must not be blank")
        return value

    @model_validator(mode="after")
    def derive_keycloak_urls(self) -> Self:
        realm = self.realm.strip()
        if not realm:
            raise ValueError("REALM must not be blank")

        keycloak_base = str(self.keycloak_url).rstrip("/")
        issuer = str(self.issuer).rstrip("/") if self.issuer else f"{keycloak_base}/realms/{realm}"
        jwks_url = (
            str(self.jwks_url).rstrip("/")
            if self.jwks_url
            else f"{issuer}/protocol/openid-connect/certs"
        )

        self.issuer = TypeAdapter(AnyHttpUrl).validate_python(issuer)
        self.jwks_url = TypeAdapter(AnyHttpUrl).validate_python(jwks_url)
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
