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
    cors_origins: str = "*"
    # Shared secret (header X-API-Key). Empty = auth disabled (local dev).
    api_key: str = ""

    # Login (email + password, Google). JWT_SECRET must be a long random string in production:
    #   python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60 * 24 * 7
    google_client_id: str = ""  # OAuth "Web application" client id; empty => Google sign-in disabled
    allow_signup: bool = True
    # True => every data route needs a login token (the shared API_KEY alone no longer opens the API).
    require_login: bool = False

    # Azure OpenAI — used for complex sentences. Empty key => rules-only parser.
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2025-01-01-preview"
    azure_openai_timeout_seconds: int = 30
    # Azure deployment of a speech-to-text model (whisper / gpt-4o-transcribe) for WhatsApp voice notes.
    azure_openai_transcribe_deployment: str = ""
    # Azure deployment of a text-to-speech model (gpt-4o-mini-tts / tts) for natural spoken replies.
    # Empty => the web app uses the browser voice and WhatsApp replies are text only.
    azure_openai_tts_deployment: str = ""
    azure_openai_tts_voice: str = "coral"

    # WhatsApp Cloud API (Meta). Empty access token => WhatsApp integration disabled.
    whatsapp_verify_token: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_app_secret: str = ""  # verifies X-Hub-Signature-256 on incoming webhooks
    whatsapp_allowed_numbers: str = ""  # comma-separated digits (e.g. 919876543210); empty = anyone
    whatsapp_graph_version: str = "v21.0"
    # Vercel sets VERCEL=1. Serverless may stop work scheduled after the response, so the webhook works inline there.
    vercel: bool = False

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
        "api_key", "jwt_secret", "google_client_id", "azure_openai_api_key", "azure_openai_deployment", "azure_openai_api_version", "azure_openai_tts_deployment", mode="before"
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
    def tts_configured(self) -> bool:
        return bool(self.azure_openai_api_key and self.azure_openai_endpoint and self.azure_openai_tts_deployment)

    @property
    def whatsapp_configured(self) -> bool:
        return bool(self.whatsapp_access_token and self.whatsapp_phone_number_id)

    @property
    def whatsapp_allowed_list(self) -> set[str]:
        return {"".join(c for c in n if c.isdigit()) for n in self.whatsapp_allowed_numbers.split(",") if n.strip()}

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
