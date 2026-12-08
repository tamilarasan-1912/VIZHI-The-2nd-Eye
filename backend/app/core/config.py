from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value comes from `VIZHI_*` env vars or `.env`."""

    model_config = SettingsConfigDict(env_prefix="VIZHI_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "ci", "prod"] = "dev"
    log_level: str = "INFO"

    database_url: str = Field(
        description="SQLAlchemy async URL, e.g. postgresql+asyncpg://user:pass@host/db"
    )
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = "vizhi-backend"
    access_token_ttl_s: int = Field(default=900, ge=60, le=3600)
    refresh_token_ttl_s: int = Field(default=30 * 24 * 3600, ge=3600)

    rate_limit_auth_per_min: int = Field(default=10, ge=1)
    rate_limit_api_per_min: int = Field(default=60, ge=1)

    max_request_body_bytes: int = Field(default=1024 * 1024, ge=1024)

    cors_origins: list[str] = Field(default_factory=list)

    max_emergency_contacts: int = Field(default=5, ge=1, le=20)
    max_alert_batch: int = Field(default=200, ge=1, le=1000)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
