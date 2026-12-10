"""FastAPI application factory and exception handler registration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from health_voice_backend.api.routes.auth import router as auth_router
from health_voice_backend.api.routes.guidelines import router as guidelines_router
from health_voice_backend.api.routes.health import router as health_router
from health_voice_backend.api.routes.voice import router as voice_router
from health_voice_backend.core.config import Settings, get_settings
from health_voice_backend.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ClientSideProviderError,
    GuidelineIngestionError,
    ProviderConfigError,
    ProviderExecutionError,
)
from health_voice_backend.core.responses import error_envelope
from health_voice_backend.db.session import init_database


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if resolved_settings.app_env != "test":
            init_database(resolved_settings)
        yield

    application = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(HTTPException)
    async def handle_http_exception(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=error_envelope(str(exc.detail)))

    @application.exception_handler(ProviderConfigError)
    async def handle_provider_config_error(
        _request: Request,
        exc: ProviderConfigError,
    ) -> JSONResponse:
        return JSONResponse(status_code=503, content=error_envelope(str(exc)))

    @application.exception_handler(ProviderExecutionError)
    async def handle_provider_execution_error(
        _request: Request,
        exc: ProviderExecutionError,
    ) -> JSONResponse:
        return JSONResponse(status_code=502, content=error_envelope(str(exc)))

    @application.exception_handler(ClientSideProviderError)
    async def handle_client_side_provider_error(
        _request: Request,
        exc: ClientSideProviderError,
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content=error_envelope(str(exc)))

    @application.exception_handler(GuidelineIngestionError)
    async def handle_guideline_ingestion_error(
        _request: Request,
        exc: GuidelineIngestionError,
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content=error_envelope(str(exc)))

    @application.exception_handler(AuthenticationError)
    async def handle_authentication_error(
        _request: Request,
        exc: AuthenticationError,
    ) -> JSONResponse:
        return JSONResponse(status_code=401, content=error_envelope(str(exc)))

    @application.exception_handler(AuthorizationError)
    async def handle_authorization_error(
        _request: Request,
        exc: AuthorizationError,
    ) -> JSONResponse:
        return JSONResponse(status_code=403, content=error_envelope(str(exc)))

    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(guidelines_router, prefix="/api/v1")
    application.include_router(voice_router, prefix="/api/v1")
    return application


app = create_app()
