"""Application settings, loaded from backend/.env (see .env.example)."""

from urllib.parse import urlparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Neon Postgres connection string, e.g.
    # postgresql+psycopg2://user:pass@ep-xxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
    database_url: str = "sqlite:///./voice_invoice_dev.db"
    # Frontend origins allowed to call the API.
    cors_origins: str = "http://localhost:5180,http://127.0.0.1:5180,http://localhost:5173,http://127.0.0.1:5173"
    # Shared secret (header X-API-Key). Empty = auth disabled (local dev).
    api_key: str = ""

    # Azure OpenAI — used for complex sentences. Empty key => rules-only parser.
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2025-01-01-preview"
    azure_openai_timeout_seconds: int = 30

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> str:
        url = str(value or "").strip().strip('"').strip("'")
        # Neon hands out "postgres://" or "postgresql://"; SQLAlchemy needs a driver.
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @field_validator(
        "api_key", "azure_openai_api_key", "azure_openai_deployment", "azure_openai_api_version", mode="before"
    )
    @classmethod
    def normalize_optional_string(cls, value: object) -> str:
        return "" if value is None else str(value).strip().strip('"').strip("'")

    @field_validator("azure_openai_endpoint", mode="before")
    @classmethod
    def normalize_azure_endpoint(cls, value: object) -> str:
        text = "" if value is None else str(value).strip().strip('"').strip("'")
        parsed = urlparse(text)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
        return text.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def azure_openai_configured(self) -> bool:
        return bool(self.azure_openai_api_key and self.azure_openai_endpoint and self.azure_openai_deployment)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
