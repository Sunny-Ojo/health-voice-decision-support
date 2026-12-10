"""Integration tests for Phase 2 guideline ingestion and guidance query API routes."""

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from health_voice_backend.api.dependencies import (
    get_embedding_provider,
    get_guidance_log_repository,
    get_guideline_repository,
    get_llm_provider,
)
from health_voice_backend.core.config import Settings
from health_voice_backend.db.models import Base
from health_voice_backend.db.repositories import (
    PostgresGuidanceLogRepository,
    PostgresGuidelineRepository,
)
from health_voice_backend.db.session import build_engine
from health_voice_backend.main import create_app
from health_voice_backend.providers.base import EmbeddingProvider, LLMProvider, LLMResponse


def _build_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "1.1 Severe Dehydration\nGive ORS 75 ml/kg over 4 hours for moderate dehydration.",
    )
    data = doc.tobytes()
    doc.close()
    return data


class _StubEmbedding(EmbeddingProvider):
    @property
    def provider_name(self) -> str:
        return "stub"

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[1.0 if "ors" in t.lower() or "dehydration" in t.lower() else 0.0] for t in texts]


class _StubLLM(LLMProvider):
    @property
    def provider_name(self) -> str:
        return "stub"

    async def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> LLMResponse:
        return LLMResponse(
            text="Give ORS 75 ml/kg over 4 hours [WHO IMCI, p. 1].",
            model="stub-model",
            provider="stub",
        )


def _create_test_client() -> TestClient:
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    sf = sessionmaker(bind=engine, expire_on_commit=False)
    repo = PostgresGuidelineRepository(sf)
    log_repo = PostgresGuidanceLogRepository(sf)
    app = create_app(Settings(_env_file=None, app_env="test"))
    app.dependency_overrides[get_guideline_repository] = lambda: repo
    app.dependency_overrides[get_guidance_log_repository] = lambda: log_repo
    app.dependency_overrides[get_embedding_provider] = lambda: _StubEmbedding()
    app.dependency_overrides[get_llm_provider] = lambda: _StubLLM()
    return TestClient(app)


def test_ingest_list_query_and_delete_guideline_lifecycle() -> None:
    client = _create_test_client()

    admin_headers = {"X-User-Role": "clinical_admin"}

    # 1. Reject non-PDF upload cleanly with standardized error envelope
    bad_upload = client.post(
        "/api/v1/guidelines/ingest",
        headers=admin_headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_upload.status_code == 400
    assert bad_upload.json()["status"] == "error"
    assert bad_upload.json()["data"] is None

    # 2. Ingest valid clinical PDF
    upload = client.post(
        "/api/v1/guidelines/ingest",
        headers=admin_headers,
        files={"file": ("who_imci.pdf", _build_pdf(), "application/pdf")},
        data={"title": "WHO IMCI"},
    )
    assert upload.status_code == 201
    upload_body = upload.json()
    assert upload_body["status"] == "success"
    doc_id = upload_body["data"]["document_id"]
    assert upload_body["data"]["pages_processed"] == 1
    assert upload_body["data"]["chunks_created"] == 1

    # 3. List ingested guidelines
    listed = client.get("/api/v1/guidelines")
    assert listed.status_code == 200
    assert listed.json()["status"] == "success"
    assert len(listed.json()["data"]) == 1
    assert listed.json()["data"][0]["guideline_title"] == "WHO IMCI"

    # 4. Query in-scope question -> cited answer
    in_scope = client.post(
        "/api/v1/guidance/query",
        json={"question": "What is the ORS dose for dehydration?"},
    )
    assert in_scope.status_code == 200
    envelope = in_scope.json()
    assert envelope["status"] == "success"
    body = envelope["data"]
    assert body["grounded"] is True
    assert body["refused"] is False
    assert body["citations"][0]["label"] == "[WHO IMCI, p. 1]"

    # 5. Query out-of-scope question -> refusal
    out_of_scope = client.post(
        "/api/v1/guidance/query",
        json={"question": "How do I repair a clinic generator?"},
    )
    assert out_of_scope.status_code == 200
    assert out_of_scope.json()["data"]["refused"] is True
    assert out_of_scope.json()["data"]["citations"] == []

    # 5.5 Verify DB-backed guidance history recorded both queries
    history = client.get("/api/v1/guidance/history")
    assert history.status_code == 200
    assert history.json()["status"] == "success"
    assert len(history.json()["data"]) == 2

    # 6. Delete guideline
    deleted = client.delete(f"/api/v1/guidelines/{doc_id}", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["data"]["chunks_deleted"] == 1

    missing = client.delete(f"/api/v1/guidelines/{doc_id}", headers=admin_headers)
    assert missing.status_code == 404
    assert missing.json()["status"] == "error"
