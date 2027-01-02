from functools import lru_cache
from pathlib import Path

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
    enable_openapi_docs: bool | None = None

    # Authentication & Cryptography (separate keys per purpose)
    session_hmac_secret: str = "dev-only-session-hmac-secret-change-before-prod"
    csrf_hmac_secret: str = "dev-only-csrf-hmac-secret-change-before-prod"
    mfa_encryption_key: str = "ZGV2LW9ubHktbWZhLWZlcm5ldC1rZXktMzItYnl0ZXM="

    session_cookie_name: str = "dsa_session"
    mfa_challenge_cookie_name: str = "dsa_mfa_challenge"
    csrf_cookie_name: str = "dsa_csrf"
    cookie_secure: bool | None = None

    session_idle_timeout_minutes: int = 30
    session_absolute_timeout_hours: int = 12
    session_renew_threshold_minutes: int = 20
    mfa_challenge_ttl_minutes: int = 5
    activation_token_ttl_hours: int = 24
    recovery_token_ttl_minutes: int = 30

    trusted_proxy_ips: list[str] = Field(default_factory=lambda: ["127.0.0.1", "::1"])
    dev_token_delivery_enabled: bool = False
    content_root: str | None = None

    @property
    def resolved_content_root(self) -> Path:
        """Resolve the curriculum content directory across Docker, local dev, and CI."""
        if self.content_root:
            return Path(self.content_root).resolve()
        docker_content = Path("/content")
        if docker_content.exists():
            return docker_content
        return (Path(__file__).resolve().parents[3] / "content").resolve()

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def openapi_enabled(self) -> bool:
        """Enable OpenAPI docs in non-production unless explicitly overridden."""
        if self.enable_openapi_docs is not None:
            return self.enable_openapi_docs
        return not self.is_production

    def validate_production_security(self) -> None:
        """Fail closed at startup if production security configuration is unsafe."""
        if not self.is_production:
            return
        if "dev-only" in self.session_hmac_secret or len(self.session_hmac_secret) < 32:
            raise RuntimeError("Production SESSION_HMAC_SECRET is missing or insecure")
        if "dev-only" in self.csrf_hmac_secret or len(self.csrf_hmac_secret) < 32:
            raise RuntimeError("Production CSRF_HMAC_SECRET is missing or insecure")
        if self.mfa_encryption_key == "ZGV2LW9ubHktbWZhLWZlcm5ldC1rZXktMzItYnl0ZXM=":
            raise RuntimeError("Production MFA_ENCRYPTION_KEY is missing or insecure")
        if not self.effective_cookie_secure:
            raise RuntimeError("Production COOKIE_SECURE must be enabled")
        if not self.allowed_origins or "*" in self.allowed_origins:
            raise RuntimeError("Production ALLOWED_ORIGINS must be explicit without wildcards")
        if self.dev_token_delivery_enabled:
            raise RuntimeError("dev_token_delivery_enabled must be False in production")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
