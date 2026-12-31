from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DSA VIRTUAL LAB"
    app_env: str = "development"
    app_debug: bool = True
    app_version: str = "0.1.0"

    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    database_url: str = (
        "postgresql+psycopg://dsa_dev:dev_only_local_password@127.0.0.1:5432/dsa_virtual_lab"
    )
    redis_url: str = "redis://127.0.0.1:6379/0"
    readiness_timeout_seconds: float = 2.0


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
