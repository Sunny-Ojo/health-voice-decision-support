"""Clinical guideline ingestion and grounded Q&A API routes."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from health_voice_backend.api.dependencies import (
    DecisionSupportDep,
    GuidanceLogDep,
    RAGServiceDep,
    RepositoryDep,
)
from health_voice_backend.core.auth import AuthenticatedUser
from health_voice_backend.core.exceptions import GuidelineIngestionError
from health_voice_backend.core.responses import ApiResponse, ok
from health_voice_backend.core.security import get_optional_user, require_clinical_admin
from health_voice_backend.rag.models import (
    GuidelineDocumentSummary,
    IngestResult,
)
from health_voice_backend.safety.models import DecisionSupportResponse

router = APIRouter(tags=["guidelines"])


class GuidanceQueryRequest(BaseModel):
    """Confirmed health worker question submitted after transcript verification."""

    question: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class DeleteGuidelineResponse(BaseModel):
    document_id: str
    chunks_deleted: int


@router.post(
    "/guidelines/ingest",
    response_model=ApiResponse[IngestResult],
    status_code=201,
    dependencies=[Depends(require_clinical_admin)],
)
async def ingest_guideline(
    rag_service: RAGServiceDep,
    file: UploadFile = File(...),  # noqa: B008
    title: str | None = Form(default=None),  # noqa: B008
) -> ApiResponse[IngestResult]:
    """Ingest an approved clinical guideline PDF into the hybrid RAG index."""
    filename = file.filename or "guideline.pdf"
    if not filename.lower().endswith(".pdf"):
        raise GuidelineIngestionError("Only PDF clinical guidelines are supported.")

    pdf_bytes = await file.read()
    resolved_title = (title or Path(filename).stem).strip()
    result = await rag_service.ingest_pdf(pdf_bytes=pdf_bytes, guideline_title=resolved_title)
    return ok(
        data=result,
        message=f"Ingested '{result.guideline_title}' ({result.chunks_created} chunks).",
    )


@router.get("/guidelines", response_model=ApiResponse[list[GuidelineDocumentSummary]])
async def list_guidelines(
    repository: RepositoryDep,
) -> ApiResponse[list[GuidelineDocumentSummary]]:
    """List all approved clinical guidelines currently indexed."""
    docs = repository.list_documents()
    return ok(data=docs, message=f"Found {len(docs)} approved guideline(s).")


@router.delete(
    "/guidelines/{document_id}",
    response_model=ApiResponse[DeleteGuidelineResponse],
    dependencies=[Depends(require_clinical_admin)],
)
async def delete_guideline(
    document_id: str,
    repository: RepositoryDep,
) -> ApiResponse[DeleteGuidelineResponse]:
    """Remove an ingested clinical guideline by document_id."""
    deleted = repository.delete_document(document_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail=f"Guideline '{document_id}' not found.")
    return ok(
        data=DeleteGuidelineResponse(document_id=document_id, chunks_deleted=deleted),
        message="Guideline removed.",
    )


@router.post("/guidance/query", response_model=ApiResponse[DecisionSupportResponse])
async def query_guidance(
    payload: GuidanceQueryRequest,
    decision_support: DecisionSupportDep,
    log_repo: GuidanceLogDep,
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_user)] = None,
) -> ApiResponse[DecisionSupportResponse]:
    """Answer a confirmed question, log to PostgreSQL, and return cited guidance."""
    result = await decision_support.ask(payload.question, top_k=payload.top_k)
    log_repo.log_interaction(response=result, user_email=user.email if user else None)
    msg = (
        "Guidance generated from approved clinical guidelines."
        if result.grounded
        else "No approved guideline coverage found; refused safely."
    )
    return ok(data=result, message=msg)


@router.get("/guidance/history", response_model=ApiResponse[list[dict[str, object]]])
async def guidance_history(
    log_repo: GuidanceLogDep,
    limit: int = Query(default=25, ge=1, le=100),  # noqa: B008
) -> ApiResponse[list[dict[str, object]]]:
    """Return recent clinical guidance interactions stored in PostgreSQL."""
    entries = log_repo.list_recent(limit=limit)
    return ok(data=entries, message=f"Loaded {len(entries)} recent guidance record(s).")
