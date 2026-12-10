"""Integration tests for FastAPI health endpoint and Dependency Injection overrides."""

from fastapi.testclient import TestClient

from health_voice_backend.core.config import Settings, get_settings
from health_voice_backend.main import create_app


def test_health_endpoint_reports_default_providers() -> None:
    app = create_app(Settings(_env_file=None, app_env="test"))
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, app_env="test")

    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["message"] == "Service is healthy."
    assert payload["data"]["environment"] == "test"
    assert payload["data"]["providers"] == {
        "llm": "gemini",
        "embedding": "gemini",
        "asr": "browser",
        "tts": "browser",
        "asr_client_side": True,
        "tts_client_side": True,
    }


def test_health_endpoint_reflects_openai_provider_override() -> None:
    openai_settings = Settings(
        _env_file=None,
        app_env="test",
        llm_provider="openai",
        embedding_provider="openai",
        asr_provider="openai",
        tts_provider="openai",
    )
    app = create_app(openai_settings)
    app.dependency_overrides[get_settings] = lambda: openai_settings

    client = TestClient(app)
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["data"]["providers"] == {
        "llm": "openai",
        "embedding": "openai",
        "asr": "openai",
        "tts": "openai",
        "asr_client_side": False,
        "tts_client_side": False,
    }
