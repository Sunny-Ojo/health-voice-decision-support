"""ProviderFactory (Factory Pattern + Open/Closed Principle).

Centralizes provider instantiation from Settings so swapping vendors via `.env`
requires zero changes to routes or business services.
"""

from health_voice_backend.core.config import Settings
from health_voice_backend.core.exceptions import ProviderConfigError
from health_voice_backend.providers.base import (
    ASRProvider,
    EmbeddingProvider,
    LLMProvider,
    TTSProvider,
)
from health_voice_backend.providers.browser import BrowserASRProvider, BrowserTTSProvider
from health_voice_backend.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from health_voice_backend.providers.openai_adapters import (
    OpenAIEmbeddingProvider,
    OpenAILLMProvider,
    OpenAITTSProvider,
    OpenAIWhisperASRProvider,
)


class ProviderFactory:
    """Constructs concrete provider adapters based on typed Settings."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def create_llm_provider(self) -> LLMProvider:
        if self._settings.llm_provider == "gemini":
            return GeminiLLMProvider(
                api_key=self._settings.require_gemini_api_key(),
                model=self._settings.gemini_llm_model,
                fallback_model=self._settings.gemini_fallback_llm_model,
            )
        if self._settings.llm_provider == "openai":
            return OpenAILLMProvider(
                api_key=self._settings.require_openai_api_key(),
                model=self._settings.openai_llm_model,
            )
        raise ProviderConfigError(f"Unsupported LLM_PROVIDER: {self._settings.llm_provider}")

    def create_embedding_provider(self) -> EmbeddingProvider:
        if self._settings.embedding_provider == "gemini":
            return GeminiEmbeddingProvider(
                api_key=self._settings.require_gemini_api_key(),
                model=self._settings.gemini_embedding_model,
            )
        if self._settings.embedding_provider == "openai":
            return OpenAIEmbeddingProvider(
                api_key=self._settings.require_openai_api_key(),
                model=self._settings.openai_embedding_model,
            )
        raise ProviderConfigError(
            f"Unsupported EMBEDDING_PROVIDER: {self._settings.embedding_provider}"
        )

    def create_asr_provider(self) -> ASRProvider:
        if self._settings.asr_provider == "browser":
            return BrowserASRProvider()
        if self._settings.asr_provider == "openai":
            return OpenAIWhisperASRProvider(
                api_key=self._settings.require_openai_api_key(),
                model=self._settings.openai_asr_model,
            )
        raise ProviderConfigError(f"Unsupported ASR_PROVIDER: {self._settings.asr_provider}")

    def create_tts_provider(self) -> TTSProvider:
        if self._settings.tts_provider == "browser":
            return BrowserTTSProvider()
        if self._settings.tts_provider == "openai":
            return OpenAITTSProvider(
                api_key=self._settings.require_openai_api_key(),
                model=self._settings.openai_tts_model,
                voice=self._settings.openai_tts_voice,
            )
        raise ProviderConfigError(f"Unsupported TTS_PROVIDER: {self._settings.tts_provider}")
