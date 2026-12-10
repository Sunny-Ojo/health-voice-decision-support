"""Pluggable voice API routes (Whisper ASR & OpenAI TTS when server-side is enabled).

When ASR_PROVIDER=browser or TTS_PROVIDER=browser, the browser adapter raises
ClientSideProviderError (mapped to HTTP 400), keeping the contract explicit.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile
from pydantic import BaseModel, Field

from health_voice_backend.api.dependencies import get_asr_provider, get_tts_provider
from health_voice_backend.core.responses import ApiResponse, ok
from health_voice_backend.providers.base import ASRProvider, TTSProvider

router = APIRouter(prefix="/voice", tags=["voice"])


class TranscribeResponse(BaseModel):
    text: str
    provider: str
    language: str | None = None


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/transcribe", response_model=ApiResponse[TranscribeResponse])
async def transcribe_audio(
    asr_provider: Annotated[ASRProvider, Depends(get_asr_provider)],
    file: UploadFile = File(...),  # noqa: B008
) -> ApiResponse[TranscribeResponse]:
    """Transcribe uploaded clinic audio using the configured server-side ASR provider."""
    audio_bytes = await file.read()
    result = await asr_provider.transcribe(audio_bytes, filename=file.filename or "audio.webm")
    return ok(
        data=TranscribeResponse(
            text=result.text,
            provider=result.provider,
            language=result.language,
        ),
        message="Audio transcribed.",
    )


@router.post("/synthesize")
async def synthesize_speech(
    payload: SynthesizeRequest,
    tts_provider: Annotated[TTSProvider, Depends(get_tts_provider)],
) -> Response:
    """Synthesize clinical guidance text into audio bytes via the configured TTS provider."""
    result = await tts_provider.synthesize(payload.text)
    return Response(content=result.audio_bytes, media_type=result.content_type)
