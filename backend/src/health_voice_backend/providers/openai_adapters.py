"""OpenAI adapters (Adapter Pattern).

Drop-in replacements for LLM, Embeddings, Whisper ASR, and OpenAI TTS.
Swapped purely via environment variables with zero code changes elsewhere.
"""

import io
from typing import Any

from openai import AsyncOpenAI

from health_voice_backend.core.exceptions import ProviderExecutionError
from health_voice_backend.providers.base import (
    ASRProvider,
    EmbeddingProvider,
    LLMProvider,
    LLMResponse,
    SynthesisResult,
    TranscriptionResult,
    TTSProvider,
)


class OpenAILLMProvider(LLMProvider):
    """OpenAI Chat Completions adapter implementing LLMProvider."""

    def __init__(self, api_key: str, model: str, client: Any | None = None) -> None:
        self._model = model
        self._client = client or AsyncOpenAI(api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "openai"

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> LLMResponse:
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            content = response.choices[0].message.content or ""
            return LLMResponse(
                text=content.strip(),
                model=self._model,
                provider=self.provider_name,
            )
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI LLM generation failed: {exc}") from exc


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI Embeddings adapter implementing EmbeddingProvider."""

    def __init__(self, api_key: str, model: str, client: Any | None = None) -> None:
        self._model = model
        self._client = client or AsyncOpenAI(api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "openai"

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            response = await self._client.embeddings.create(
                model=self._model,
                input=texts,
            )
            return [list(item.embedding) for item in response.data]
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI embedding failed: {exc}") from exc


class OpenAIWhisperASRProvider(ASRProvider):
    """OpenAI Whisper adapter implementing ASRProvider."""

    def __init__(self, api_key: str, model: str, client: Any | None = None) -> None:
        self._model = model
        self._client = client or AsyncOpenAI(api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "openai"

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
    ) -> TranscriptionResult:
        try:
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = filename
            response = await self._client.audio.transcriptions.create(
                model=self._model,
                file=audio_file,
            )
            text = (getattr(response, "text", "") or "").strip()
            language = getattr(response, "language", None)
            return TranscriptionResult(
                text=text,
                provider=self.provider_name,
                language=language,
            )
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI Whisper transcription failed: {exc}") from exc


class OpenAITTSProvider(TTSProvider):
    """OpenAI Text-to-Speech adapter implementing TTSProvider."""

    def __init__(
        self,
        api_key: str,
        model: str,
        voice: str = "alloy",
        client: Any | None = None,
    ) -> None:
        self._model = model
        self._voice = voice
        self._client = client or AsyncOpenAI(api_key=api_key)

    @property
    def provider_name(self) -> str:
        return "openai"

    async def synthesize(self, text: str) -> SynthesisResult:
        try:
            response = await self._client.audio.speech.create(
                model=self._model,
                voice=self._voice,
                input=text,
                response_format="mp3",
            )
            return SynthesisResult(
                audio_bytes=response.content,
                content_type="audio/mpeg",
                provider=self.provider_name,
            )
        except Exception as exc:
            raise ProviderExecutionError(f"OpenAI TTS synthesis failed: {exc}") from exc
