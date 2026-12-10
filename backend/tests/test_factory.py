"""Unit tests for ProviderFactory (Factory + Strategy swapping via Settings)."""

import pytest
from pydantic import SecretStr

from health_voice_backend.core.config import Settings
from health_voice_backend.core.exceptions import ProviderConfigError
from health_voice_backend.providers.browser import BrowserASRProvider, BrowserTTSProvider
from health_voice_backend.providers.factory import ProviderFactory
from health_voice_backend.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from health_voice_backend.providers.openai_adapters import (
    OpenAIEmbeddingProvider,
    OpenAILLMProvider,
    OpenAITTSProvider,
    OpenAIWhisperASRProvider,
)


def test_factory_builds_default_gemini_and_browser_providers() -> None:
    settings = Settings(_env_file=None, gemini_api_key=SecretStr("test-gemini-key"))
    factory = ProviderFactory(settings)

    assert isinstance(factory.create_llm_provider(), GeminiLLMProvider)
    assert isinstance(factory.create_embedding_provider(), GeminiEmbeddingProvider)
    assert isinstance(factory.create_asr_provider(), BrowserASRProvider)
    assert isinstance(factory.create_tts_provider(), BrowserTTSProvider)


def test_factory_swaps_all_providers_to_openai_via_settings_only() -> None:
    settings = Settings(
        _env_file=None,
        llm_provider="openai",
        embedding_provider="openai",
        asr_provider="openai",
        tts_provider="openai",
        openai_api_key=SecretStr("test-openai-key"),
    )
    factory = ProviderFactory(settings)

    assert isinstance(factory.create_llm_provider(), OpenAILLMProvider)
    assert isinstance(factory.create_embedding_provider(), OpenAIEmbeddingProvider)
    assert isinstance(factory.create_asr_provider(), OpenAIWhisperASRProvider)
    assert isinstance(factory.create_tts_provider(), OpenAITTSProvider)


def test_factory_raises_config_error_when_selected_key_missing() -> None:
    settings = Settings(_env_file=None, llm_provider="gemini", gemini_api_key=None)
    factory = ProviderFactory(settings)

    with pytest.raises(ProviderConfigError, match="GEMINI_API_KEY"):
        factory.create_llm_provider()
