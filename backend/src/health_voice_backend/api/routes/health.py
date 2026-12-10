"""Health and provider capability endpoint.

Exposes active provider names and client-side speech flags so the frontend
can adapt automatically without ever exposing secrets.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from health_voice_backend.api.dependencies import SettingsDep
from health_voice_backend.core.responses import ApiResponse, ok

router = APIRouter(tags=["health"])


class ActiveProviders(BaseModel):
    llm: str
    embedding: str
    asr: str
    tts: str
    asr_client_side: bool
    tts_client_side: bool


class HealthData(BaseModel):
    app_name: str
    version: str
    environment: str
    providers: ActiveProviders


@router.get("/health", response_model=ApiResponse[HealthData])
async def health_check(settings: SettingsDep) -> ApiResponse[HealthData]:
    """Return service health and active provider configuration (no secrets)."""
    return ok(
        data=HealthData(
            app_name=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            providers=ActiveProviders(
                llm=settings.llm_provider,
                embedding=settings.embedding_provider,
                asr=settings.asr_provider,
                tts=settings.tts_provider,
                asr_client_side=settings.asr_provider == "browser",
                tts_client_side=settings.tts_provider == "browser",
            ),
        ),
        message="Service is healthy.",
    )
