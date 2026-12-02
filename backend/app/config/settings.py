from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a .env file). No secrets in code."""

    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", BACKEND_DIR / ".env"),  # later file wins
        extra="ignore",
        populate_by_name=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "FlowSaathi API"
    api_v1_prefix: str = "/api/v1"

    # --- Database (PostgreSQL is the primary store; SQLite is only used by the test-suite) ---
    database_url: str = "postgresql+asyncpg://flowsaathi:flowsaathi@localhost:5432/flowsaathi"
    auto_create_database: bool = True  # CREATE DATABASE if the server is reachable and DB is missing
    auto_migrate: bool = True  # run `alembic upgrade head` on start-up

    # --- Authentication ---
    jwt_secret_key: str = Field(
        default="development-only-secret-change-before-production", min_length=32
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=5, le=60)
    refresh_token_expire_days: int = Field(default=30, ge=1, le=90)
    cookie_secure: bool | None = None  # defaults to True in production
    cors_origins: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:8000"
    field_encryption_key: str | None = None  # Fernet key; encrypts messages, notes, titles

    # --- LLM (hosted API; provider is swappable) ---
    llm_provider: Literal["openai", "gemini", "disabled"] = Field(
        default="disabled", validation_alias=AliasChoices("LLM_PROVIDER", "AI_PROVIDER")
    )
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4o-mini"
    openai_base_url: str | None = None  # for Azure / OpenAI-compatible gateways
    gemini_api_key: str | None = None
    gemini_chat_model: str = "gemini-2.5-flash"
    llm_temperature: float = Field(default=0.3, ge=0, le=1.5)
    llm_max_output_tokens: int = Field(default=700, ge=100, le=4000)
    llm_timeout_seconds: float = 60.0

    # --- Retrieval (semantic RAG) ---
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chroma_persist_directory: str = str(BACKEND_DIR / "data" / "chroma")
    knowledge_dir: str = str(BACKEND_DIR / "knowledge")
    knowledge_allowed_statuses: str = "approved,pending_review"
    retrieval_top_k: int = Field(default=4, ge=1, le=10)
    retrieval_min_score: float = Field(default=0.30, ge=0, le=1)
    preload_retriever: bool = True

    # --- Safety copy (region-specific; defaults are for India) ---
    emergency_number: str = "112"
    crisis_helpline: str = "Tele-MANAS on 14416 (India, free, 24x7)"

    # --- Static frontend ---
    frontend_dir: str = str(REPO_DIR / "frontend")

    # --- Optional integrations ---
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip().rstrip("/") for item in self.cors_origins.split(",") if item.strip()]

    @field_validator("openai_api_key", "gemini_api_key", "field_encryption_key", mode="before")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        return value or None

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def secure_cookies(self) -> bool:
        return self.is_production if self.cookie_secure is None else self.cookie_secure

    @property
    def allowed_statuses(self) -> set[str]:
        return {item.strip() for item in self.knowledge_allowed_statuses.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
