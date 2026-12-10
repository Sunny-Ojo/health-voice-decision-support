"""Unit tests for clinical safety red-flag escalation and noisy transcript detection."""

import pytest

from health_voice_backend.safety.detector import (
    RuleBasedClinicalSafetyDetector,
    detect_noisy_transcript,
    merge_assessments,
)


@pytest.mark.parametrize(
    ("question", "expected_trigger"),
    [
        ("The 2-year-old child is having convulsions right now.", "convulsions / seizures"),
        ("Patient is unconscious and unresponsive after fever.", "unconscious / unresponsive"),
        ("Infant has chest indrawing and stridor.", "severe respiratory distress"),
        ("Mother has severe bleeding after delivery.", "severe bleeding / hemorrhage"),
        (
            "Child is vomiting everything and unable to drink.",
            "unable to drink / vomiting everything",
        ),
        ("Child has a stiff neck and high fever.", "meningitis danger sign"),
    ],
)
def test_emergency_red_flags_trigger_immediate_escalation(
    question: str,
    expected_trigger: str,
) -> None:
    detector = RuleBasedClinicalSafetyDetector()
    result = detector.assess_question(question)

    assert result.requires_escalation is True
    assert result.level == "emergency"
    assert result.banner_title is not None
    assert "ESCALATE TO CLINICIAN" in result.banner_title
    assert expected_trigger in result.matched_triggers


@pytest.mark.parametrize(
    "question",
    [
        "A 10-day-old newborn has a fever of 38.2 C.",
        "Patient has pre-eclampsia at 34 weeks gestation.",
        "Adjust antibiotic dose for patient with renal failure?",
    ],
)
def test_clinician_judgment_cases_trigger_review_escalation(question: str) -> None:
    detector = RuleBasedClinicalSafetyDetector()
    result = detector.assess_question(question)

    assert result.requires_escalation is True
    assert result.level == "clinician_review"
    assert result.banner_title is not None
    assert "ESCALATE TO CLINICIAN" in result.banner_title


def test_routine_question_does_not_trigger_escalation() -> None:
    detector = RuleBasedClinicalSafetyDetector()
    result = detector.assess_question("What is the ORS volume for moderate dehydration?")

    assert result.requires_escalation is False
    assert result.level == "none"
    assert result.matched_triggers == []


def test_post_generation_and_merge_preserve_highest_severity() -> None:
    detector = RuleBasedClinicalSafetyDetector()
    pre = detector.assess_question("What is the dosage for moderate dehydration?")
    post_refusal = detector.assess_answer("Cannot answer.", refused=True)
    merged = merge_assessments(pre, post_refusal)

    assert merged.requires_escalation is True
    assert merged.level == "clinician_review"
    assert "no approved guideline coverage" in merged.matched_triggers

    post_referral = detector.assess_answer("Give first dose and refer urgently.", refused=False)
    merged_urgent = merge_assessments(pre, post_referral)
    assert merged_urgent.level == "emergency"


def test_noisy_transcript_detector_flags_garbled_or_short_input() -> None:
    assert detect_noisy_transcript("uh") is not None
    assert detect_noisy_transcript("@@@ ### $$$ ???") is not None
    assert detect_noisy_transcript("What is the ORS dose for a 10 kg child?") is None
