"""
Tool 1: search_documents

Searches current policies, SOPs, product documentation, and (if the
requesting user's account has one) their customer agreement. Deprecated
documents are excluded from authoritative results by default. Returns
source metadata (status, authority) alongside every result so the LLM
can never present a document without knowing what it is.
"""
from __future__ import annotations

from typing import Optional

from backend.database.repository import UserContext
from backend.rag.retrieval import get_store


def search_documents(
    query: str,
    user_context: UserContext,
    document_type: Optional[str] = None,
    include_deprecated: bool = False,
) -> dict:
    """Access control: a customer's search is always scoped to their own
    account_id (their agreement + general docs); an internal user may pass
    no account scoping and see everything (still excluding deprecated by
    default -- deprecated must be explicitly requested for historical review).
    """
    account_id = user_context.account_id if user_context.role == "customer" else None

    store = get_store()
    results = store.search(
        query,
        account_id=account_id,
        document_type=document_type,
        include_deprecated=include_deprecated,
        top_k=5,
    )

    return {
        "ok": True,
        "query": query,
        "results": [
            {
                "document_name": r["document_name"],
                "document_type": r["document_type"],
                "status": r["status"],
                "authority_level": r["authority_level"],
                "customer_specific": r["customer_account_id"] is not None,
                "effective_date": r["effective_date"],
                "excerpt": r["text"],
            }
            for r in results
        ],
        "note": (
            f"{len(results)} source(s) found. Customer-specific agreements override general "
            f"policy where they overlap. Deprecated documents are excluded unless explicitly requested."
        ),
    }
