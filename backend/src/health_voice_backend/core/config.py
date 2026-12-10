"""Typed application configuration powered by pydantic-settings.

Single Responsibility: owns environment parsing, defaults, and validation.
Secrets use SecretStr so API keys are never accidentally printed or logged.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from health_voice_backend.core.exceptions import ProviderConfigError

LLMProviderType = Literal["gemini", "openai"]
EmbeddingProviderType = Literal["gemini", "openai"]
ASRProviderType = Literal["browser", "openai"]
TTSProviderType = Literal["browser", "openai"]
EnvironmentType = Literal["development", "staging", "production", "test"]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Health Worker Voice Decision Support API"
    app_version: str = "0.1.0"
    app_env: EnvironmentType = "development"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Pluggable provider selection (swap via .env with zero code changes)
    llm_provider: LLMProviderType = "gemini"
    embedding_provider: EmbeddingProviderType = "gemini"
    asr_provider: ASRProviderType = "browser"
    tts_provider: TTSProviderType = "browser"

    # Gemini (default for zero-cost local development)
    gemini_api_key: SecretStr | None = None
    gemini_llm_model: str = "gemini-3.8-flash"
    gemini_fallback_llm_model: str | None = "gemini-3.8-flash"
    gemini_embedding_model: str = "gemini-embedding-001"

    # OpenAI (optional pluggable adapters)
    openai_api_key: SecretStr | None = None
    openai_llm_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_asr_model: str = "whisper-1"
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "alloy"

    # Database (PostgreSQL — zero file storage)
    database_url: str = "postgresql+psycopg://healthvoice:healthvoice@localhost:5432/healthvoice"
    max_pdf_upload_mb: int = 25
    rag_chunk_size_words: int = 180
    rag_chunk_overlap_words: int = 35
    rag_top_k: int = 5
    rag_min_dense_score: float = 0.25
    rag_min_bm25_score: float = 0.5
    rag_rrf_k: int = 60

    # Security, Auth & RBAC
    rbac_enforced: bool = True
    admin_api_key: SecretStr | None = None
    auth_secret_key: SecretStr = SecretStr("dev-change-me-in-production-health-voice-secret")
    auth_token_ttl_minutes: int = 480
    default_admin_email: str = "admin@clinic.local"
    default_admin_password: SecretStr = SecretStr("Admin@1234")
    default_staff_email: str = "staff@clinic.local"
    default_staff_password: SecretStr = SecretStr("Staff@1234")

    def require_gemini_api_key(self) -> str:
        """Return raw Gemini API key or fail fast with ProviderConfigError."""
        if not self.gemini_api_key or not self.gemini_api_key.get_secret_value().strip():
            raise ProviderConfigError("GEMINI_API_KEY is required when using a Gemini provider.")
        return self.gemini_api_key.get_secret_value()

    def require_openai_api_key(self) -> str:
        """Return raw OpenAI API key or fail fast with ProviderConfigError."""
        if not self.openai_api_key or not self.openai_api_key.get_secret_value().strip():
            raise ProviderConfigError("OPENAI_API_KEY is required when using an OpenAI provider.")
        return self.openai_api_key.get_secret_value()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance (overridable via FastAPI Depends)."""
    return Settings()
