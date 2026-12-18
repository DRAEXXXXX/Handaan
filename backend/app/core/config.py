from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings separated by environment."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Handaan Marketplace API"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    server_host: str = "0.0.0.0"
    server_port: int = Field(default=8000, ge=1, le=65535)
    cors_allowed_origins: str = "https://handaan.linkpc.net"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # PostgreSQL is the primary target dialect (e.g. postgresql+psycopg://user:pass@host:5432/handaan).
    # Defaults to a local SQLite dev database when DATABASE_URL is not configured.
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'handaan_dev.db').as_posix()}"
    sql_echo: bool = False

    # Firebase configuration
    firebase_credentials_path: str = str(
        BACKEND_ROOT / "handaan-ba515-firebase-adminsdk-fbsvc-56ee6ddd57.json"
    )
    firebase_auth_emulator_host: str | None = None
    firebase_web_api_key: str | None = None

    # Optional SMTP relay for password-reset email delivery (never hardcode or expose credentials)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True
    password_reset_timeout_seconds: float = Field(default=10.0, gt=0.0, le=60.0)

    # Seeder safety & dev password overrides (never hardcoded for production)
    seed_allow_non_dev: bool = False
    seed_sync_firebase: bool = True
    seed_default_password: str | None = None

    # Xendit sandbox / payment gateway configuration (server-side only; never expose to Flutter)
    xendit_secret_key: str | None = None
    xendit_webhook_token: str | None = None
    xendit_success_redirect_url: str = "http://localhost:3000/payment-success"
    xendit_failure_redirect_url: str = "http://localhost:3000/payment-failure"
    xendit_api_base_url: str = "https://api.xendit.co"

    # Open-source SLM / NLP Service Discovery configuration (Milestone 6; server-side only)
    slm_provider: Literal["disabled", "ollama", "openai_compatible", "rule_hybrid"] = (
        "rule_hybrid"
    )
    slm_base_url: str | None = None
    slm_model_name: str | None = None
    slm_api_key: str | None = None
    slm_timeout_seconds: float = Field(default=15.0, gt=0.0, le=120.0)
    slm_max_response_bytes: int = Field(default=65536, ge=1024, le=1048576)
    slm_strict_mode: bool = False

    @field_validator(
        "firebase_auth_emulator_host",
        "firebase_web_api_key",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "smtp_from_email",
        "slm_base_url",
        "slm_model_name",
        "slm_api_key",
        mode="before",
    )
    @classmethod
    def _empty_string_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = str(value).strip()
        return stripped or None

    @model_validator(mode="after")
    def _validate_mail_configuration(self) -> "Settings":
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise ValueError(
                "SMTP_USERNAME and SMTP_PASSWORD must either both be set or both be omitted."
            )
        if self.smtp_from_email is not None and "@" not in self.smtp_from_email:
            raise ValueError("SMTP_FROM_EMAIL must be a valid email address.")
        return self

    @model_validator(mode="after")
    def _validate_slm_configuration(self) -> "Settings":
        if self.slm_base_url is not None:
            parsed = urlparse(self.slm_base_url)
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
                raise ValueError(
                    "SLM_BASE_URL must be a valid http:// or https:// endpoint URL."
                )
            self.slm_base_url = self.slm_base_url.rstrip("/")
        if self.slm_strict_mode and self.slm_provider in {
            "ollama",
            "openai_compatible",
        }:
            if not self.slm_base_url or not self.slm_model_name:
                raise ValueError(
                    "SLM_BASE_URL and SLM_MODEL_NAME are required when SLM_STRICT_MODE is enabled."
                )
        return self

    @property
    def has_slm_config(self) -> bool:
        return bool(
            self.slm_provider != "disabled"
            and self.slm_base_url
            and self.slm_model_name
        )

    @property
    def has_smtp_config(self) -> bool:
        return bool(self.smtp_host and self.smtp_from_email)

    @property
    def has_firebase_rest_config(self) -> bool:
        return bool(self.firebase_auth_emulator_host or self.firebase_web_api_key)

    @property
    def is_development(self) -> bool:
        return self.app_env in {"development", "test"}

    @property
    def cors_origin_list(self) -> list[str]:
        origins: list[str] = []
        for raw in self.cors_allowed_origins.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned and cleaned != "*":
                origins.append(cleaned)
        return origins

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
