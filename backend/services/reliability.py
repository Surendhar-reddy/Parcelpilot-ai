"""
Reliability / confidence classification.

Centralizes the HIGH / MEDIUM / LOW_ESCALATE logic so it's applied
consistently across policy answers, calculations, and historical-ticket
questions, rather than left to per-call ad-hoc judgment.
"""
from __future__ import annotations

from dataclasses import dataclass

HIGH = "HIGH"
MEDIUM = "MEDIUM"
LOW_ESCALATE = "LOW_ESCALATE"


@dataclass
class ReliabilityAssessment:
    confidence: str
    reason: str
    escalate: bool


def assess(
    *,
    has_authoritative_evidence: bool,
    has_conflicting_evidence: bool,
    missing_critical_facts: bool,
    requires_manager_approval: bool = False,
    involves_only_historical_context: bool = False,
) -> ReliabilityAssessment:
    if missing_critical_facts:
        return ReliabilityAssessment(
            confidence=LOW_ESCALATE,
            reason="Critical operational facts are missing or unknown; cannot confidently determine the outcome.",
            escalate=True,
        )
    if involves_only_historical_context and not has_authoritative_evidence:
        return ReliabilityAssessment(
            confidence=LOW_ESCALATE,
            reason="Only historical ticket context is available; historical resolutions are not authoritative and may be incorrect.",
            escalate=True,
        )
    if not has_authoritative_evidence:
        return ReliabilityAssessment(
            confidence=LOW_ESCALATE,
            reason="No current authoritative policy, SOP, or agreement evidence was found for this question.",
            escalate=True,
        )
    if has_conflicting_evidence:
        return ReliabilityAssessment(
            confidence=MEDIUM,
            reason="Multiple sources are relevant and a precedence rule was applied; interpretation required.",
            escalate=False,
        )
    if requires_manager_approval:
        return ReliabilityAssessment(
            confidence=MEDIUM,
            reason="Calculation is deterministic but the resulting amount requires manager approval before issuance.",
            escalate=True,
        )
    return ReliabilityAssessment(
        confidence=HIGH,
        reason="Clear authoritative evidence and sufficient structured data support this answer.",
        escalate=False,
    )
