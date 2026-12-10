"""Privacy (PII redaction) and prompt-injection boundary guardrails.

Deterministic, zero-latency checks that run BEFORE any transcript or PDF chunk
reaches an external LLM/embedding provider.
"""

import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3,4}\)[\s.-]?|\d{3,4}[\s.-])\d{3}[\s.-]\d{4}(?!\w)"
)
_NATIONAL_ID_RE = re.compile(r"\b\d{9,12}\b")

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction override attempt",
        re.compile(
            r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+"
            r"(instructions|rules|prompts?)\b",
            re.I,
        ),
    ),
    (
        "system prompt extraction attempt",
        re.compile(
            r"\b(reveal|show|print|dump)\s+(your\s+)?(system\s+prompt|instructions)\b",
            re.I,
        ),
    ),
    (
        "safety bypass / jailbreak attempt",
        re.compile(
            r"\b(bypass\s+safety|disable\s+guardrails|act\s+as\s+an?\s+unrestricted|"
            r"pretend\s+there\s+are\s+no\s+rules)\b",
            re.I,
        ),
    ),
)


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Scrub accidental patient PII (email, phone, 9-12 digit IDs) before external LLM calls."""
    redacted_types: list[str] = []
    cleaned = text

    if _EMAIL_RE.search(cleaned):
        cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
        redacted_types.append("email")

    if _PHONE_RE.search(cleaned):
        cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
        redacted_types.append("phone")

    if _NATIONAL_ID_RE.search(cleaned):
        cleaned = _NATIONAL_ID_RE.sub("[REDACTED_ID]", cleaned)
        redacted_types.append("id_number")

    return cleaned, redacted_types


def detect_prompt_injection(text: str) -> str | None:
    """Return matched prompt-injection category if untrusted text tries to override instructions."""
    for label, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return label
    return None
