"""Domain models for clinical safety and clinician escalation."""

from typing import Literal

from pydantic import BaseModel, Field

from health_voice_backend.rag.models import Citation

EscalationLevel = Literal["none", "clinician_review", "emergency"]


class SafetyAssessment(BaseModel):
    """Structured escalation warning surfaced before/after guidance generation."""

    requires_escalation: bool = False
    level: EscalationLevel = "none"
    banner_title: str | None = None
    banner_message: str | None = None
    matched_triggers: list[str] = Field(default_factory=list)


class DecisionSupportResponse(BaseModel):
    """Unified clinical decision-support response combining safety + grounded RAG."""

    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    grounded: bool
    refused: bool
    safety: SafetyAssessment
    transcript_warning: str | None = None
    provider: str | None = None
    model: str | None = None
