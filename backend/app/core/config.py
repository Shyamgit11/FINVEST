"""Application settings, read from environment variables (see /.env.example)."""

from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-change-me-before-deploying"  # noqa: S105 - rejected in production below


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore", env_ignore_empty=True)

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./finvest.db"
    redis_url: str | None = None

    secret_key: str = DEV_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    cors_origins: str = "http://localhost:5173"
    demo_login_enabled: bool = True

    data_provider: Literal["demo", "alphavantage"] = "demo"
    alpha_vantage_api_key: str | None = None
    alpha_vantage_full_history: bool = False
    demo_as_of: date | None = Field(None, description="Freeze the simulated market at a date (tests).")

    ai_provider: Literal["demo", "anthropic"] = "demo"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-6"
    ai_max_tokens: int = 8000

    embedding_provider: Literal["local", "openai"] = "local"
    openai_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-small"

    max_upload_mb: int = 20
    max_document_pages: int = 400

    @field_validator("database_url")
    @classmethod
    def normalise_postgres_url(cls, value: str) -> str:
        # Managed hosts hand out postgres:// or postgresql://; SQLAlchemy needs the driver named.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @model_validator(mode="after")
    def check_configuration(self) -> "Settings":
        if self.environment == "production" and (self.secret_key == DEV_SECRET or len(self.secret_key) < 32):
            raise ValueError(
                "SECRET_KEY must be set to a random value of at least 32 characters in production"
            )
        required = [
            (self.data_provider == "alphavantage", self.alpha_vantage_api_key, "ALPHA_VANTAGE_API_KEY"),
            (self.ai_provider == "anthropic", self.anthropic_api_key, "ANTHROPIC_API_KEY"),
            (self.embedding_provider == "openai", self.openai_api_key, "OPENAI_API_KEY"),
        ]
        for needed, value, name in required:
            if needed and not value:
                raise ValueError(f"{name} is required by the selected provider")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
