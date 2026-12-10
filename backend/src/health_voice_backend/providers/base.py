"""Abstract provider interfaces (Strategy Pattern + Interface Segregation).

High-level services (RAG, safety, API routes) depend ONLY on these narrow
abstractions, never on concrete vendor SDKs (Dependency Inversion Principle).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMResponse:
    """Normalized LLM generation output across all vendors."""

    text: str
    model: str
    provider: str


@dataclass(frozen=True)
class TranscriptionResult:
    """Normalized speech-to-text output."""

    text: str
    provider: str
    language: str | None = None


@dataclass(frozen=True)
class SynthesisResult:
    """Normalized text-to-speech audio output."""

    audio_bytes: bytes
    content_type: str
    provider: str


class LLMProvider(ABC):
    """Strategy interface for text generation."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier for this provider (e.g., 'gemini', 'openai')."""

    @abstractmethod
    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Generate a grounded completion from system and user prompts."""


class EmbeddingProvider(ABC):
    """Strategy interface for dense text embeddings."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier for this provider."""

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into dense float vectors."""

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query string (DRY helper delegating to embed_texts)."""
        vectors = await self.embed_texts([text])
        return vectors[0]


class ASRProvider(ABC):
    """Strategy interface for Automatic Speech Recognition (speech-to-text)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier for this provider (e.g., 'browser', 'openai')."""

    @property
    def is_client_side(self) -> bool:
        """True when speech recognition executes in the user's browser."""
        return False

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
    ) -> TranscriptionResult:
        """Transcribe raw audio bytes into text."""


class TTSProvider(ABC):
    """Strategy interface for Text-to-Speech synthesis."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier for this provider (e.g., 'browser', 'openai')."""

    @property
    def is_client_side(self) -> bool:
        """True when speech synthesis executes in the user's browser."""
        return False

    @abstractmethod
    async def synthesize(self, text: str) -> SynthesisResult:
        """Convert guidance text into playable audio bytes."""
