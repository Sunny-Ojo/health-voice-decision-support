"""Integration tests for pluggable /api/v1/voice/* endpoints."""

from fastapi.testclient import TestClient

from health_voice_backend.api.dependencies import get_asr_provider, get_tts_provider
from health_voice_backend.core.config import Settings
from health_voice_backend.main import create_app
from health_voice_backend.providers.base import (
    ASRProvider,
    SynthesisResult,
    TranscriptionResult,
    TTSProvider,
)


class _FakeServerASR(ASRProvider):
    @property
    def provider_name(self) -> str:
        return "openai"

    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
    ) -> TranscriptionResult:
        return TranscriptionResult(
            text="child has moderate dehydration",
            provider="openai",
            language="en",
        )


class _FakeServerTTS(TTSProvider):
    @property
    def provider_name(self) -> str:
        return "openai"

    async def synthesize(self, text: str) -> SynthesisResult:
        return SynthesisResult(
            audio_bytes=b"ID3-fake-mp3",
            content_type="audio/mpeg",
            provider="openai",
        )


def test_voice_endpoints_return_400_when_configured_for_browser_web_speech() -> None:
    app = create_app(Settings(_env_file=None, app_env="test"))
    client = TestClient(app)

    asr_resp = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("clip.webm", b"audio-bytes", "audio/webm")},
    )
    assert asr_resp.status_code == 400
    assert asr_resp.json()["status"] == "error"
    assert "browser" in asr_resp.json()["message"].lower()

    tts_resp = client.post("/api/v1/voice/synthesize", json={"text": "Give ORS"})
    assert tts_resp.status_code == 400
    assert tts_resp.json()["status"] == "error"
    assert "browser" in tts_resp.json()["message"].lower()


def test_voice_endpoints_succeed_with_server_side_provider_override() -> None:
    app = create_app(Settings(_env_file=None, app_env="test"))
    app.dependency_overrides[get_asr_provider] = lambda: _FakeServerASR()
    app.dependency_overrides[get_tts_provider] = lambda: _FakeServerTTS()
    client = TestClient(app)

    asr_resp = client.post(
        "/api/v1/voice/transcribe",
        files={"file": ("clip.webm", b"audio-bytes", "audio/webm")},
    )
    assert asr_resp.status_code == 200
    assert asr_resp.json() == {
        "status": "success",
        "message": "Audio transcribed.",
        "data": {
            "text": "child has moderate dehydration",
            "provider": "openai",
            "language": "en",
        },
    }

    tts_resp = client.post("/api/v1/voice/synthesize", json={"text": "Give ORS"})
    assert tts_resp.status_code == 200
    assert tts_resp.headers["content-type"] == "audio/mpeg"
    assert tts_resp.content == b"ID3-fake-mp3"
