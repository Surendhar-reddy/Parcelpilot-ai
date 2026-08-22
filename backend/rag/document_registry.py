"""
Document authority registry.

WHY THIS EXISTS: status (CURRENT/DEPRECATED/HISTORICAL), authority_level,
and customer scoping are business facts about each document, not something
that should be re-derived by an LLM or a similarity score at query time.
This registry is the single explicit place that encodes the "source
authority model" required by the assessment. The PolicyResolver consumes
this registry; retrieval never decides authority on its own.

authority_level (lower number = higher authority):
  1 = customer-specific ACTIVE agreement
  2 = current authoritative policy / SOP
  3 = current product documentation (product facts)
  4 = historical ticket context (never authoritative)
  9 = deprecated / excluded from current decisions
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DocumentMeta:
    filename: str
    document_name: str
    document_type: str          # customer_agreement | support_policy | cancellation_sop | product_documentation
    status: str                 # CURRENT | DEPRECATED
    authority_level: int
    customer_account_id: Optional[str]  # None => applies to all accounts
    effective_date: Optional[str]
    supersedes: Optional[str]


DOCUMENT_REGISTRY: list[DocumentMeta] = [
    DocumentMeta(
        filename="05_Northstar_Logistics_Enterprise_Agreement.pdf",
        document_name="Northstar Logistics Enterprise Agreement",
        document_type="customer_agreement",
        status="CURRENT",
        authority_level=1,
        customer_account_id="ACCT-001",
        effective_date="2026-01-01",
        supersedes=None,
    ),
    DocumentMeta(
        filename="06_LumenWorks_Service_Agreement.pdf",
        document_name="LumenWorks Service Agreement",
        document_type="customer_agreement",
        status="CURRENT",
        authority_level=1,
        customer_account_id="ACCT-002",
        effective_date="2026-03-01",
        supersedes=None,
    ),
    DocumentMeta(
        filename="01_Support_Policy_v3_CURRENT.pdf",
        document_name="Support Policy v3",
        document_type="support_policy",
        status="CURRENT",
        authority_level=2,
        customer_account_id=None,
        effective_date="2026-05-01",
        supersedes="Support Policy v2",
    ),
    DocumentMeta(
        filename="03_Cancellation_and_Service_Credit_SOP_v4.pdf",
        document_name="Cancellation & Service Credit SOP v4",
        document_type="cancellation_sop",
        status="CURRENT",
        authority_level=2,
        customer_account_id=None,
        effective_date="2026-06-15",
        supersedes=None,
    ),
    DocumentMeta(
        filename="04_Product_Operations_Guide_and_Known_Issues.pdf",
        document_name="Product Operations Guide and Known Issues",
        document_type="product_documentation",
        status="CURRENT",
        authority_level=3,
        customer_account_id=None,
        effective_date="2026-08-14",
        supersedes=None,
    ),
    DocumentMeta(
        filename="02_Support_Policy_v2_DEPRECATED.pdf",
        document_name="Support Policy v2 (DEPRECATED)",
        document_type="support_policy",
        status="DEPRECATED",
        authority_level=9,
        customer_account_id=None,
        effective_date="2025-01-01",
        supersedes=None,
    ),
]


def get_document_meta(filename: str) -> Optional[DocumentMeta]:
    for d in DOCUMENT_REGISTRY:
        if d.filename == filename:
            return d
    return None
