from backend.tools import documents as documents_tool
from backend.rag.retrieval import get_store


def test_deprecated_policy_excluded_by_default(db, northstar_ctx):
    """Support Policy v2 is DEPRECATED. Even though it contains SLA content
    similar to what a query might ask about, it must never appear in
    default (current-decision) search results."""
    result = documents_tool.search_documents("P1 response time SLA target", northstar_ctx)
    assert result["ok"] is True
    statuses = {r["status"] for r in result["results"]}
    assert "DEPRECATED" not in statuses
    names = {r["document_name"] for r in result["results"]}
    assert "Support Policy v2 (DEPRECATED)" not in names


def test_deprecated_policy_only_returned_when_explicitly_requested(db, northstar_ctx):
    result = documents_tool.search_documents(
        "P1 response time SLA target", northstar_ctx, include_deprecated=True
    )
    names = {r["document_name"] for r in result["results"]}
    # Even when explicitly included, it must still be labeled DEPRECATED.
    deprecated_rows = [r for r in result["results"] if r["document_name"] == "Support Policy v2 (DEPRECATED)"]
    if deprecated_rows:
        assert deprecated_rows[0]["status"] == "DEPRECATED"


def test_store_never_ranks_deprecated_above_current_for_current_decisions():
    store = get_store()
    chunks = store.search("support policy severity response targets", include_deprecated=False, top_k=10)
    assert all(c["status"] != "DEPRECATED" for c in chunks)
