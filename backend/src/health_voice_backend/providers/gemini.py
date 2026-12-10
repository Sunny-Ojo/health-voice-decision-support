"""Google Gemini adapters (Adapter Pattern).

Translates our domain provider interfaces into `google-genai` SDK calls and
normalizes responses and errors so the rest of the app stays vendor-agnostic.
"""

import asyncio
import re
from typing import Any

from google import genai
from google.genai import types

from health_voice_backend.core.exceptions import ProviderExecutionError
from health_voice_backend.providers.base import EmbeddingProvider, LLMProvider, LLMResponse

_RETRY_DELAY_RE = re.compile(r"retry in\s+(\d+(?:\.\d+)?)s", re.I)


class GeminiLLMProvider(LLMProvider):
    """Gemini adapter implementing LLMProvider with transient 503/429 retry & fallback."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
        fallback_model: str | None = None,
        max_transient_retries: int = 2,
    ) -> None:
        self._model = model
        self._fallback_model = fallback_model if fallback_model != model else None
        self._client = client or genai.Client(api_key=api_key)
        self._max_retries = max_transient_retries

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def _call_model(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
    ) -> LLMResponse:
        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=temperature,
                    ),
                )
                text = (response.text or "").strip()
                return LLMResponse(text=text, model=model, provider=self.provider_name)
            except Exception as exc:
                msg = str(exc)
                is_transient = "503" in msg or "UNAVAILABLE" in msg or "429" in msg
                if is_transient and attempt < self._max_retries:
                    await asyncio.sleep(float(attempt + 1))
                    continue
                raise
        raise ProviderExecutionError("Gemini LLM generation failed after retries.")

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> LLMResponse:
        try:
            return await self._call_model(
                model=self._model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
            )
        except Exception as primary_exc:
            if self._fallback_model:
                try:
                    return await self._call_model(
                        model=self._fallback_model,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        temperature=temperature,
                    )
                except Exception as fallback_exc:
                    raise ProviderExecutionError(
                        f"Gemini LLM generation failed on {self._model} and fallback "
                        f"{self._fallback_model}: {fallback_exc}"
                    ) from fallback_exc
            raise ProviderExecutionError(
                f"Gemini LLM generation failed: {primary_exc}"
            ) from primary_exc


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Gemini adapter implementing EmbeddingProvider with 100-item batching & 429 retry."""

    MAX_BATCH_SIZE = 100

    def __init__(
        self,
        api_key: str,
        model: str,
        client: Any | None = None,
        batch_size: int = MAX_BATCH_SIZE,
        max_rate_limit_retries: int = 3,
    ) -> None:
        self._model = model
        self._client = client or genai.Client(api_key=api_key)
        self._batch_size = min(max(batch_size, 1), self.MAX_BATCH_SIZE)
        self._max_retries = max_rate_limit_retries

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def _embed_batch_with_retry(self, batch: list[str]) -> list[list[float]]:
        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.aio.models.embed_content(
                    model=self._model,
                    contents=batch,
                )
                return [list(emb.values) for emb in response.embeddings]
            except Exception as exc:
                msg = str(exc)
                is_rate_limited = "429" in msg or "RESOURCE_EXHAUSTED" in msg
                if is_rate_limited and attempt < self._max_retries:
                    match = _RETRY_DELAY_RE.search(msg)
                    delay = float(match.group(1)) + 1.0 if match else 60.0
                    await asyncio.sleep(min(delay, 65.0))
                    continue
                raise ProviderExecutionError(f"Gemini embedding failed: {exc}") from exc
        raise ProviderExecutionError("Gemini embedding failed after rate-limit retries.")

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(await self._embed_batch_with_retry(batch))
        return vectors
