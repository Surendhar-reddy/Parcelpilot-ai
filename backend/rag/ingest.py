"""
Document ingestion pipeline.

1. Reads every PDF in candidate_data/.
2. Extracts text with PyMuPDF.
3. Splits into meaningful chunks (paragraph/section-based -- these source
   documents are short and structured with numbered sections, so we split
   on numbered-section boundaries and blank lines rather than a fixed
   character window, which keeps each chunk semantically coherent).
4. Attaches metadata (status, authority_level, document_type, customer
   scope, etc.) from the document_registry -- NOT inferred from content.
5. Persists chunks + metadata to a JSON file consumed by retrieval.py.

Run:
    python -m backend.rag.ingest
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.config import settings
from backend.rag.document_registry import DOCUMENT_REGISTRY

CHUNKS_PATH = settings.resolve_path(settings.vector_store_path)

SECTION_SPLIT_RE = re.compile(r"\n(?=\d+\.\s)")  # split before "1. ", "2. " etc.


def extract_text(pdf_path: Path) -> str:
    doc = pymupdf.open(str(pdf_path))
    text_parts = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(text_parts)


def chunk_text(text: str) -> list[str]:
    """Split into meaningful chunks along numbered-section boundaries.
    Falls back to paragraph splitting if no numbered sections are found.
    """
    text = text.strip()
    sections = SECTION_SPLIT_RE.split(text)
    sections = [s.strip() for s in sections if s.strip()]
    if len(sections) <= 1:
        sections = [p.strip() for p in text.split("\n\n") if p.strip()]
    # Merge very short leading chunks (e.g. title/header block) into the first section
    if len(sections) > 1 and len(sections[0]) < 120:
        sections[1] = sections[0] + "\n" + sections[1]
        sections = sections[1:]
    return sections


def build_chunks() -> list[dict]:
    all_chunks: list[dict] = []

    for meta in DOCUMENT_REGISTRY:
        pdf_path = settings.resolved_candidate_data_dir / meta.filename
        if not pdf_path.exists():
            raise FileNotFoundError(f"Expected document not found: {pdf_path}")

        text = extract_text(pdf_path)
        pieces = chunk_text(text)

        for i, piece in enumerate(pieces):
            all_chunks.append({
                "source_id": f"{Path(meta.filename).stem}::chunk{i}",
                "chunk_index": i,
                "text": piece,
                "document_name": meta.document_name,
                "document_type": meta.document_type,
                "filename": meta.filename,
                "status": meta.status,
                "authority_level": meta.authority_level,
                "customer_account_id": meta.customer_account_id,
                "effective_date": meta.effective_date,
                "supersedes": meta.supersedes,
            })

    return all_chunks


def run_ingestion() -> dict:
    chunks = build_chunks()
    CHUNKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CHUNKS_PATH.write_text(json.dumps(chunks, indent=2), encoding="utf-8")

    return {
        "documents_processed": len(DOCUMENT_REGISTRY),
        "chunks_created": len(chunks),
        "current_documents": [m.document_name for m in DOCUMENT_REGISTRY if m.status == "CURRENT"],
        "deprecated_documents": [m.document_name for m in DOCUMENT_REGISTRY if m.status == "DEPRECATED"],
        "customer_specific_documents": [
            f"{m.document_name} (account {m.customer_account_id})"
            for m in DOCUMENT_REGISTRY if m.customer_account_id
        ],
    }


if __name__ == "__main__":
    result = run_ingestion()
    print("Document ingestion complete.")
    print(f"  documents processed: {result['documents_processed']}")
    print(f"  chunks created:      {result['chunks_created']}")
    print(f"  CURRENT documents:   {result['current_documents']}")
    print(f"  DEPRECATED documents:{result['deprecated_documents']}")
    print(f"  customer-specific:   {result['customer_specific_documents']}")
