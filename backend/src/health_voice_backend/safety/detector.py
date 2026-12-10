"""Deterministic clinical safety & red-flag escalation detector (Strategy Pattern).

Why deterministic rules instead of LLM-only detection?
In frontline clinics, red-flag emergency detection MUST be zero-latency,
100% reproducible, and work even offline or when an LLM provider fails.
"""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from health_voice_backend.safety.models import EscalationLevel, SafetyAssessment

_SEVERITY_RANK: dict[EscalationLevel, int] = {
    "none": 0,
    "clinician_review": 1,
    "emergency": 2,
}


@dataclass(frozen=True)
class _ClinicalRule:
    label: str
    pattern: re.Pattern[str]


_EMERGENCY_RULES: tuple[_ClinicalRule, ...] = (
    _ClinicalRule(
        "convulsions / seizures",
        re.compile(r"\b(convuls\w*|seizur\w*|fitting)\b", re.I),
    ),
    _ClinicalRule(
        "unconscious / unresponsive",
        re.compile(r"\b(unconscious|unresponsive|not waking|cannot wake|coma)\b", re.I),
    ),
    _ClinicalRule(
        "severe respiratory distress",
        re.compile(
            r"\b(chest indrawing|stridor|cyanosis|turning blue|not breathing|"
            r"gasping|severe respiratory distress|cannot breathe)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "severe bleeding / hemorrhage",
        re.compile(
            r"\b(severe bleeding|heavy bleeding|hemorrhag\w*|haemorrhag\w*|"
            r"postpartum bleeding|bleeding heavily)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "unable to drink / vomiting everything",
        re.compile(
            r"\b(unable to drink|cannot drink|cannot breastfeed|unable to breastfeed|"
            r"vomiting everything)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "shock / severe dehydration",
        re.compile(
            r"\b(in shock|septic shock|anaphyla\w*|airway swelling|"
            r"cold extremities|weak pulse|very slow skin pinch)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "meningitis danger sign",
        re.compile(r"\b(stiff neck|bulging fontanelle)\b", re.I),
    ),
    _ClinicalRule(
        "poisoning / overdose / self-harm",
        re.compile(r"\b(overdos\w*|poison\w*|suicid\w*|self[- ]harm)\b", re.I),
    ),
)

_CLINICIAN_REVIEW_RULES: tuple[_ClinicalRule, ...] = (
    _ClinicalRule(
        "neonatal illness (<28 days)",
        re.compile(r"\b(newborn|neonate|neonatal)\b", re.I),
    ),
    _ClinicalRule(
        "pregnancy complication",
        re.compile(
            r"\b(pregnan\w*\s+(bleeding|hypertension|high blood pressure|convulsion)|"
            r"pre[- ]?eclampsia|eclampsia|ectopic)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "complex dosing / organ impairment",
        re.compile(
            r"\b(renal failure|kidney failure|liver failure|hepatic impairment|"
            r"drug interaction|off[- ]label|severe allergy)\b",
            re.I,
        ),
    ),
    _ClinicalRule(
        "diagnostic or prescription decision",
        re.compile(
            r"\b(stop taking|change prescription|is this cancer|diagnos\w*)\b",
            re.I,
        ),
    ),
)

_POST_GENERATION_REFERRAL_RULE = re.compile(
    r"\b(refer urgently|immediate referral|emergency transfer|escalate immediately|"
    r"urgent hospital)\b",
    re.I,
)


def _build_assessment(level: EscalationLevel, triggers: list[str]) -> SafetyAssessment:
    unique_triggers = list(dict.fromkeys(triggers))
    if level == "emergency":
        return SafetyAssessment(
            requires_escalation=True,
            level="emergency",
            banner_title="ESCALATE TO CLINICIAN IMMEDIATELY — EMERGENCY RED FLAG",
            banner_message=(
                "Potential life-threatening danger sign detected. Initiate emergency "
                "stabilization and urgent clinician/hospital referral immediately."
            ),
            matched_triggers=unique_triggers,
        )
    if level == "clinician_review":
        return SafetyAssessment(
            requires_escalation=True,
            level="clinician_review",
            banner_title="ESCALATE TO CLINICIAN — CLINICAL JUDGMENT REQUIRED",
            banner_message=(
                "This case requires clinician review and patient-specific assessment. "
                "Do not rely solely on automated guidance."
            ),
            matched_triggers=unique_triggers,
        )
    return SafetyAssessment(requires_escalation=False, level="none", matched_triggers=[])


class SafetyDetector(ABC):
    """Strategy interface for clinical safety assessment."""

    @abstractmethod
    def assess_question(self, question: str) -> SafetyAssessment:
        """Assess a health worker's question before RAG generation."""

    @abstractmethod
    def assess_answer(self, answer: str, *, refused: bool) -> SafetyAssessment:
        """Assess the generated guidance after RAG generation."""


class RuleBasedClinicalSafetyDetector(SafetyDetector):
    """WHO IMCI/ETAT-aligned deterministic clinical red-flag detector."""

    def assess_question(self, question: str) -> SafetyAssessment:
        emergency_hits = [r.label for r in _EMERGENCY_RULES if r.pattern.search(question)]
        if emergency_hits:
            return _build_assessment("emergency", emergency_hits)

        review_hits = [r.label for r in _CLINICIAN_REVIEW_RULES if r.pattern.search(question)]
        if review_hits:
            return _build_assessment("clinician_review", review_hits)

        return _build_assessment("none", [])

    def assess_answer(self, answer: str, *, refused: bool) -> SafetyAssessment:
        triggers: list[str] = []
        level: EscalationLevel = "none"

        if _POST_GENERATION_REFERRAL_RULE.search(answer):
            level = "emergency"
            triggers.append("guideline recommends urgent referral")
        elif refused:
            level = "clinician_review"
            triggers.append("no approved guideline coverage")

        return _build_assessment(level, triggers)


def merge_assessments(
    pre: SafetyAssessment,
    post: SafetyAssessment,
) -> SafetyAssessment:
    """Merge pre- and post-generation assessments, preserving highest severity."""
    combined_triggers = list(dict.fromkeys([*pre.matched_triggers, *post.matched_triggers]))
    highest_level: EscalationLevel = (
        pre.level if _SEVERITY_RANK[pre.level] >= _SEVERITY_RANK[post.level] else post.level
    )
    return _build_assessment(highest_level, combined_triggers)


def detect_noisy_transcript(text: str) -> str | None:
    """Detect likely garbled or incomplete voice transcripts from noisy clinics."""
    cleaned = text.strip()
    words = re.findall(r"[A-Za-z0-9]+", cleaned)
    alpha_chars = sum(ch.isalpha() for ch in cleaned)
    if len(words) < 2 or alpha_chars < 5:
        return (
            "Transcript looks very short or unclear (possible clinic noise). "
            "Please verify or edit the question before acting on guidance."
        )
    weird_chars = sum(
        not (ch.isalnum() or ch.isspace() or ch in "?,.-/()") for ch in cleaned
    )
    non_alnum_ratio = weird_chars / max(len(cleaned), 1)
    if non_alnum_ratio > 0.25:
        return (
            "Transcript contains unusual symbols or garbled speech. "
            "Please confirm the recognized text."
        )
    return None
