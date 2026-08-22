"""
PolicyResolver / SourceResolver.

This is the deterministic core the assessment requires: precedence and
conflict resolution are decided HERE in Python, never by the LLM and
never by vector-similarity ranking. The LLM's job downstream is only to
narrate a PolicyDecision object in natural language -- it does not
re-derive which source wins.

Authority order (encoded explicitly, matches Support Policy v3 section 1
and the assessment brief):
  1. customer-specific ACTIVE agreement       (authority_level 1)
  2. current authoritative policy/SOP          (authority_level 2)
  3. current product documentation             (authority_level 3, product facts)
  4. historical tickets/notes                  (context only, never authoritative)
  9. DEPRECATED documents                      (excluded from current decisions)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from backend.rag.retrieval import get_store

CONFIDENCE_HIGH = "HIGH"
CONFIDENCE_MEDIUM = "MEDIUM"
CONFIDENCE_LOW_ESCALATE = "LOW_ESCALATE"


@dataclass
class Evidence:
    document_name: str
    document_type: str
    status: str
    authority_level: int
    customer_account_id: Optional[str]
    text: str
    source_id: str


@dataclass
class PolicyDecision:
    question: str
    applied_rule_summary: str
    applied_evidence: list[Evidence]
    ignored_evidence: list[Evidence] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    confidence: str = CONFIDENCE_MEDIUM
    escalation_reason: Optional[str] = None
    customer_override_applied: bool = False


def _to_evidence(chunk: dict) -> Evidence:
    return Evidence(
        document_name=chunk["document_name"],
        document_type=chunk["document_type"],
        status=chunk["status"],
        authority_level=chunk["authority_level"],
        customer_account_id=chunk["customer_account_id"],
        text=chunk["text"],
        source_id=chunk["source_id"],
    )


def gather_evidence(
    query: str,
    account_id: Optional[str],
    document_type: Optional[str] = None,
    top_k: int = 6,
) -> list[Evidence]:
    """Retrieve candidate evidence (deprecated excluded) and rank by
    authority_level first, relevance second. This is the resolver
    calling retrieval, not retrieval deciding authority itself.
    """
    store = get_store()
    chunks = store.search(
        query,
        account_id=account_id,
        document_type=document_type,
        include_deprecated=False,
        top_k=top_k,
    )
    chunks.sort(key=lambda c: (c["authority_level"], -c["relevance_score"]))
    return [_to_evidence(c) for c in chunks]


def resolve_topic(
    query: str,
    account_id: Optional[str],
    document_type: Optional[str] = None,
) -> PolicyDecision:
    """General-purpose resolver used by search_documents-backed answers
    (i.e. non-calculation policy questions, e.g. "what are my SLA targets?").

    Precedence rule: if a customer-specific agreement (authority_level 1)
    provides evidence relevant to the query, it is applied and general
    policy at the same topic is recorded as *ignored* (superseded), not
    discarded silently -- so the final answer can say "your agreement
    overrides the general policy" explicitly.
    """
    evidence = gather_evidence(query, account_id, document_type)

    if not evidence:
        return PolicyDecision(
            question=query,
            applied_rule_summary="No relevant current evidence found.",
            applied_evidence=[],
            confidence=CONFIDENCE_LOW_ESCALATE,
            escalation_reason="No matching current policy, SOP, or agreement evidence was found for this question.",
        )

    top_authority = min(e.authority_level for e in evidence)
    applied = [e for e in evidence if e.authority_level == top_authority]
    ignored = [e for e in evidence if e.authority_level != top_authority]

    customer_override = top_authority == 1
    conflicts = []
    if customer_override and any(e.authority_level == 2 for e in ignored):
        conflicts.append(
            f"{applied[0].document_name} (customer-specific agreement) takes precedence over the "
            f"general policy/SOP for this topic where they overlap."
        )

    confidence = CONFIDENCE_HIGH if applied else CONFIDENCE_LOW_ESCALATE

    return PolicyDecision(
        question=query,
        applied_rule_summary=f"Applying {applied[0].document_name} (authority level {top_authority}).",
        applied_evidence=applied,
        ignored_evidence=ignored,
        conflicts=conflicts,
        confidence=confidence,
        customer_override_applied=customer_override,
    )
