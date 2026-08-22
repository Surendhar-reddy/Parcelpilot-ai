"""Convenience wrapper: runs BOTH structured data and document ingestion
in sequence. Equivalent to running the two scripts separately.

    python -m backend.scripts.run_ingestion
"""
from __future__ import annotations

from rag.ingest import run_ingestion as run_doc_ingestion
from scripts.ingest_data import run_ingestion as run_structured_ingestion

if __name__ == "__main__":
    structured = run_structured_ingestion(drop=True)
    docs = run_doc_ingestion()
    print("=== Structured data ===")
    print(structured)
    print("=== Documents ===")
    print(docs)
