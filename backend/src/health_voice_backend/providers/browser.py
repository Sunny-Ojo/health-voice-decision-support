"""Browser Web Speech API adapters (Null-Object / Client-Side Adapter).

When ASR_PROVIDER=browser or TTS_PROVIDER=browser, speech runs directly in the
client browser using Web Speech API (zero backend cost). Explicit adapter
classes preserve Liskov Substitution and avoid scattered None checks.
"""

from health_voice_backend.core.exceptions import ClientSideProviderError
from health_voice_backend.providers.base import (
    ASRProvider,
    SynthesisResult,
    TranscriptionResult,
    TTSProvider,
)


class BrowserASRProvider(ASRProvider):
    """Represents browser-side Web Speech API recognition."""

    @property
    def provider_name(self) -> str:
        return "browser"

    @property
    def is_client_side(self) -> bool:
        return True

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
    ) -> TranscriptionResult:
        raise ClientSideProviderError(
            "ASR_PROVIDER is set to 'browser'; transcription runs client-side via Web Speech API."
        )


class BrowserTTSProvider(TTSProvider):
    """Represents browser-side Web Speech API synthesis."""

    @property
    def provider_name(self) -> str:
        return "browser"

    @property
    def is_client_side(self) -> bool:
        return True

    async def synthesize(self, text: str) -> SynthesisResult:
        raise ClientSideProviderError(
            "TTS_PROVIDER is set to 'browser'; synthesis runs client-side via Web Speech API."
        )
