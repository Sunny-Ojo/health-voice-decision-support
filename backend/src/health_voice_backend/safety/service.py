"""DecisionSupportService (Facade Pattern + Dependency Inversion).

Orchestrates PII redaction, prompt-injection blocking, noisy-transcript check,
pre-generation red-flag detection, grounded RAG, and post-generation merge.
"""

from health_voice_backend.rag.service import RAGService
from health_voice_backend.safety.detector import (
    SafetyDetector,
    detect_noisy_transcript,
    merge_assessments,
)
from health_voice_backend.safety.guardrails import detect_prompt_injection, redact_pii
from health_voice_backend.safety.models import DecisionSupportResponse, SafetyAssessment

_INJECTION_REFUSAL = (
    "Request blocked by clinical safety boundary: prompt-override instructions are not "
    "permitted. Please ask a direct clinical question for approved guideline lookup."
)


class DecisionSupportService:
    """Single entry point for answering confirmed health worker questions safely."""

    def __init__(
        self,
        *,
        rag_service: RAGService,
        safety_detector: SafetyDetector,
    ) -> None:
        self._rag_service = rag_service
        self._safety_detector = safety_detector

    async def ask(
        self,
        question: str,
        *,
        top_k: int | None = None,
    ) -> DecisionSupportResponse:
        """Run privacy, injection, pre-safety, grounded RAG, and post-safety merge."""
        sanitized_question, _redacted_pii = redact_pii(question.strip())

        injection_hit = detect_prompt_injection(sanitized_question)
        if injection_hit:
            return DecisionSupportResponse(
                question=sanitized_question,
                answer=_INJECTION_REFUSAL,
                citations=[],
                grounded=False,
                refused=True,
                safety=SafetyAssessment(
                    requires_escalation=True,
                    level="clinician_review",
                    banner_title="REQUEST BLOCKED — SAFETY BOUNDARY",
                    banner_message=(
                        "Prompt-injection attempt detected. Rephrase as a direct clinical "
                        "question or consult a supervising clinician."
                    ),
                    matched_triggers=[injection_hit],
                ),
            )

        transcript_warning = detect_noisy_transcript(sanitized_question)
        pre_safety = self._safety_detector.assess_question(sanitized_question)

        rag_answer = await self._rag_service.answer_question(sanitized_question, top_k=top_k)
        post_safety = self._safety_detector.assess_answer(
            rag_answer.answer,
            refused=rag_answer.refused,
        )
        merged_safety = merge_assessments(pre_safety, post_safety)

        return DecisionSupportResponse(
            question=rag_answer.question,
            answer=rag_answer.answer,
            citations=rag_answer.citations,
            grounded=rag_answer.grounded,
            refused=rag_answer.refused,
            safety=merged_safety,
            transcript_warning=transcript_warning,
            provider=rag_answer.provider,
            model=rag_answer.model,
        )
