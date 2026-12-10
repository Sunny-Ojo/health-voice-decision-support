"""Domain models for clinical guideline storage, retrieval, and cited answers."""

from pydantic import BaseModel, Field


class GuidelineChunk(BaseModel):
    """A single page-bounded, section-aware chunk from an approved clinical PDF."""

    chunk_id: str
    document_id: str
    guideline_title: str
    page_number: int = Field(ge=1)
    section: str = "General"
    text: str
    embedding: list[float] = Field(default_factory=list)


class GuidelineDocumentSummary(BaseModel):
    """Metadata summary for an ingested clinical guideline document."""

    document_id: str
    guideline_title: str
    chunk_count: int
    page_count: int


class RetrievedChunk(BaseModel):
    """A retrieved chunk annotated with hybrid retrieval scores."""

    chunk: GuidelineChunk
    rrf_score: float
    bm25_score: float
    dense_score: float


class Citation(BaseModel):
    """Structured clickable citation `[Guideline, p. X]` returned to the UI."""

    label: str
    chunk_id: str
    document_id: str
    guideline_title: str
    page_number: int
    section: str
    excerpt: str


class IngestResult(BaseModel):
    """Response returned after ingesting a clinical guideline PDF."""

    document_id: str
    guideline_title: str
    pages_processed: int
    chunks_created: int


class GuidanceAnswer(BaseModel):
    """Grounded clinical decision-support answer with strict citations or refusal."""

    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    grounded: bool
    refused: bool
    provider: str | None = None
    model: str | None = None
