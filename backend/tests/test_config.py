"""Unit tests for typed Settings and secret handling."""

import pytest
from pydantic import SecretStr, ValidationError

from health_voice_backend.core.config import Settings
from health_voice_backend.core.exceptions import ProviderConfigError


def test_default_settings_use_zero_cost_local_stack() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_provider == "gemini"
    assert settings.embedding_provider == "gemini"
    assert settings.asr_provider == "browser"
    assert settings.tts_provider == "browser"


def test_invalid_provider_fails_fast() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, llm_provider="unknown_vendor")  # type: ignore[arg-type]


def test_api_keys_are_masked_in_repr() -> None:
    settings = Settings(
        _env_file=None,
        gemini_api_key=SecretStr("super-secret-gemini-key"),
        openai_api_key=SecretStr("super-secret-openai-key"),
    )
    rendered = repr(settings)
    assert "super-secret-gemini-key" not in rendered
    assert "super-secret-openai-key" not in rendered


def test_require_api_keys_raises_when_missing_or_blank() -> None:
    settings = Settings(_env_file=None, gemini_api_key=SecretStr("   "), openai_api_key=None)
    with pytest.raises(ProviderConfigError, match="GEMINI_API_KEY"):
        settings.require_gemini_api_key()
    with pytest.raises(ProviderConfigError, match="OPENAI_API_KEY"):
        settings.require_openai_api_key()


def test_require_api_keys_returns_raw_secret() -> None:
    settings = Settings(
        _env_file=None,
        gemini_api_key=SecretStr("gem-123"),
        openai_api_key=SecretStr("sk-456"),
    )
    assert settings.require_gemini_api_key() == "gem-123"
    assert settings.require_openai_api_key() == "sk-456"
