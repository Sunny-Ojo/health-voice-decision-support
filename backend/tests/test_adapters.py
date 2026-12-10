"""Unit tests for Gemini, OpenAI, and Browser provider adapters using fake SDK clients."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from health_voice_backend.core.exceptions import ClientSideProviderError, ProviderExecutionError
from health_voice_backend.providers.browser import BrowserASRProvider, BrowserTTSProvider
from health_voice_backend.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from health_voice_backend.providers.openai_adapters import (
    OpenAIEmbeddingProvider,
    OpenAILLMProvider,
    OpenAITTSProvider,
    OpenAIWhisperASRProvider,
)


async def test_gemini_llm_adapter_normalizes_response() -> None:
    fake_models = SimpleNamespace(
        generate_content=AsyncMock(return_value=SimpleNamespace(text="  Give ORS [WHO, p. 12]  "))
    )
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiLLMProvider(api_key="fake", model="gemini-3.8-flash", client=fake_client)

    result = await adapter.generate(system_prompt="Be concise", user_prompt="Diarrhea treatment?")
    assert result.text == "Give ORS [WHO, p. 12]"
    assert result.provider == "gemini"
    assert result.model == "gemini-3.8-flash"


async def test_gemini_llm_adapter_wraps_sdk_errors() -> None:
    fake_models = SimpleNamespace(generate_content=AsyncMock(side_effect=RuntimeError("quota")))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiLLMProvider(api_key="fake", model="gemini-3.8-flash", client=fake_client)

    with pytest.raises(ProviderExecutionError, match="Gemini LLM generation failed"):
        await adapter.generate(system_prompt="sys", user_prompt="hi")


async def test_gemini_llm_adapter_falls_back_on_503_spike(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("health_voice_backend.providers.gemini.asyncio.sleep", AsyncMock())

    async def _flaky_generate(*, model: str, **_: object) -> SimpleNamespace:
        if model == "gemini-4-hydrogen":
            raise RuntimeError("503 UNAVAILABLE: high demand")
        return SimpleNamespace(text="Give ORS [WHO, p. 4]")

    fake_models = SimpleNamespace(generate_content=AsyncMock(side_effect=_flaky_generate))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiLLMProvider(
        api_key="fake",
        model="gemini-4-hydrogen",
        fallback_model="gemini-3.8-flash",
        client=fake_client,
    )

    result = await adapter.generate(system_prompt="sys", user_prompt="ORS dose?")
    assert result.text == "Give ORS [WHO, p. 4]"
    assert result.model == "gemini-3.8-flash"


async def test_gemini_embedding_adapter_and_dry_embed_query() -> None:
    fake_models = SimpleNamespace(
        embed_content=AsyncMock(
            return_value=SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2, 0.3])])
        )
    )
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiEmbeddingProvider(
        api_key="fake",
        model="gemini-embedding-001",
        client=fake_client,
    )

    assert await adapter.embed_texts([]) == []
    vector = await adapter.embed_query("fever in infant")
    assert vector == [0.1, 0.2, 0.3]


async def test_gemini_embedding_adapter_batches_large_inputs_to_100() -> None:
    async def _fake_embed(*, model: str, contents: list[str]) -> SimpleNamespace:
        assert len(contents) <= 100
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=[float(len(c))]) for c in contents]
        )

    fake_models = SimpleNamespace(embed_content=AsyncMock(side_effect=_fake_embed))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiEmbeddingProvider(
        api_key="fake",
        model="gemini-embedding-001",
        client=fake_client,
    )

    texts = [f"chunk {i}" for i in range(250)]
    vectors = await adapter.embed_texts(texts)

    assert len(vectors) == 250
    assert fake_models.embed_content.await_count == 3


async def test_gemini_embedding_adapter_retries_on_429_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleep_calls: list[float] = []

    async def _fake_sleep(seconds: float) -> None:
        sleep_calls.append(seconds)

    monkeypatch.setattr("health_voice_backend.providers.gemini.asyncio.sleep", _fake_sleep)

    calls = 0

    async def _flaky_embed(*, model: str, contents: list[str]) -> SimpleNamespace:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 2.5s.")
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.9]) for _ in contents])

    fake_models = SimpleNamespace(embed_content=AsyncMock(side_effect=_flaky_embed))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=fake_models))
    adapter = GeminiEmbeddingProvider(
        api_key="fake",
        model="gemini-embedding-001",
        client=fake_client,
    )

    vectors = await adapter.embed_texts(["chunk a"])
    assert vectors == [[0.9]]
    assert sleep_calls == [3.5]


async def test_openai_llm_adapter_normalizes_response() -> None:
    fake_completions = SimpleNamespace(
        create=AsyncMock(
            return_value=SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=" Refer immediately "))]
            )
        )
    )
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=fake_completions))
    adapter = OpenAILLMProvider(api_key="fake", model="gpt-4o-mini", client=fake_client)

    result = await adapter.generate(system_prompt="sys", user_prompt="chest indrawing")
    assert result.text == "Refer immediately"
    assert result.provider == "openai"
    assert result.model == "gpt-4o-mini"


async def test_openai_embedding_whisper_and_tts_adapters() -> None:
    fake_client = SimpleNamespace(
        embeddings=SimpleNamespace(
            create=AsyncMock(
                return_value=SimpleNamespace(data=[SimpleNamespace(embedding=[0.4, 0.5])])
            )
        ),
        audio=SimpleNamespace(
            transcriptions=SimpleNamespace(
                create=AsyncMock(
                    return_value=SimpleNamespace(text=" child has high fever ", language="en")
                )
            ),
            speech=SimpleNamespace(
                create=AsyncMock(return_value=SimpleNamespace(content=b"fake-mp3-bytes"))
            ),
        ),
    )

    emb = OpenAIEmbeddingProvider(
        api_key="fake",
        model="text-embedding-3-small",
        client=fake_client,
    )
    assert await emb.embed_query("fever") == [0.4, 0.5]

    asr = OpenAIWhisperASRProvider(api_key="fake", model="whisper-1", client=fake_client)
    transcript = await asr.transcribe(b"raw-audio", filename="clinic.webm")
    assert transcript.text == "child has high fever"
    assert transcript.provider == "openai"
    assert transcript.language == "en"

    tts = OpenAITTSProvider(api_key="fake", model="tts-1", voice="alloy", client=fake_client)
    audio = await tts.synthesize("Escalate to clinician")
    assert audio.audio_bytes == b"fake-mp3-bytes"
    assert audio.content_type == "audio/mpeg"
    assert audio.provider == "openai"


async def test_browser_adapters_mark_client_side_and_reject_server_calls() -> None:
    asr = BrowserASRProvider()
    tts = BrowserTTSProvider()

    assert asr.is_client_side is True
    assert tts.is_client_side is True

    with pytest.raises(ClientSideProviderError):
        await asr.transcribe(b"audio")

    with pytest.raises(ClientSideProviderError):
        await tts.synthesize("hello")
