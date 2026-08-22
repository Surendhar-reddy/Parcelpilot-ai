"""
Document retrieval.

Design note (trade-off, documented in ARCHITECTURE.md): the assessment
permits "Chroma or another simple local vector store" with a configurable
local/open embedding model. This environment has very limited disk space,
which makes installing sentence-transformers/torch impractical. Given the
candidate data pack is six short documents (20 chunks total), a heavier
embedding stack would add deployment risk for no real retrieval-quality
benefit at this corpus size. Instead we use scikit-learn TF-IDF (a real,
local, reproducible vector representation -- just not a neural embedding)
combined with keyword/substring matching, both scoped by mandatory
metadata filters. This is swappable for a neural embedding model later
without changing the retrieval interface (see `search_documents`).

IMPORTANT: retrieval returns *candidate evidence only*. It never decides
which source overrides another -- that is the PolicyResolver's job.
Deprecated documents ARE excluded here by default (current-decision mode),
but retrieval is not where authority ranking/precedence is decided.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.config import settings


CHUNKS_PATH = settings.resolve_path(settings.vector_store_path)


class DocumentStore:
    def __init__(self, chunks_path: Path = CHUNKS_PATH):
        self.chunks_path = chunks_path
        self._chunks: list[dict] = []
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._matrix = None
        self._load()

    def _load(self) -> None:
        if not self.chunks_path.exists():
            raise FileNotFoundError(
                f"{self.chunks_path} not found. Run `python -m backend.rag.ingest` first."
            )
        self._chunks = json.loads(self.chunks_path.read_text(encoding="utf-8"))
        texts = [c["text"] for c in self._chunks]
        self._vectorizer = TfidfVectorizer(stop_words="english")
        self._matrix = self._vectorizer.fit_transform(texts)

    def search(
        self,
        query: str,
        *,
        account_id: Optional[str] = None,
        document_type: Optional[str] = None,
        include_deprecated: bool = False,
        top_k: int = 5,
    ) -> list[dict]:
        """Return candidate evidence chunks ranked by relevance.

        Metadata filtering (mandatory step, applied BEFORE ranking):
          - include_deprecated=False (default) excludes DEPRECATED docs
            entirely from the candidate pool for current decisions.
          - account_id, if given, includes: (a) documents scoped to that
            account, and (b) documents with no customer scope (general
            policy/SOP/product docs). It EXCLUDES another customer's
            agreement.
          - document_type, if given, restricts to that type.
        """
        candidates = self._chunks
        if not include_deprecated:
            candidates = [c for c in candidates if c["status"] != "DEPRECATED"]
        if account_id is not None:
            candidates = [
                c for c in candidates
                if c["customer_account_id"] in (None, account_id)
            ]
        if document_type is not None:
            candidates = [c for c in candidates if c["document_type"] == document_type]

        if not candidates:
            return []

        idxs = [self._chunks.index(c) for c in candidates]
        sub_matrix = self._matrix[idxs]
        query_vec = self._vectorizer.transform([query])
        sims = cosine_similarity(query_vec, sub_matrix).flatten()

        # Combine with a simple keyword-overlap boost (helps short queries
        # with exact terms like "P1" or "ORD-1001" that TF-IDF alone may
        # under-weight against longer chunks).
        q_terms = set(query.lower().split())
        scored = []
        for local_i, chunk in enumerate(candidates):
            keyword_hits = sum(1 for t in q_terms if t in chunk["text"].lower())
            score = float(sims[local_i]) + 0.05 * keyword_hits
            scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:top_k]

        return [
            {
                "source_id": c["source_id"],
                "document_name": c["document_name"],
                "document_type": c["document_type"],
                "status": c["status"],
                "authority_level": c["authority_level"],
                "customer_account_id": c["customer_account_id"],
                "effective_date": c["effective_date"],
                "text": c["text"],
                "relevance_score": round(score, 4),
            }
            for score, c in top
            if score > 0
        ]


_store: Optional[DocumentStore] = None


def get_store() -> DocumentStore:
    global _store
    if _store is None:
        _store = DocumentStore()
    return _store
