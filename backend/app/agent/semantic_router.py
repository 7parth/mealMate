"""Embedding-based semantic intent router backed by an injected VectorStoreBase."""

from __future__ import annotations

from typing import Any, Optional

from fastembed import TextEmbedding

from app.db.vector_store_base import VectorStoreBase
from app.lang.normalize import normalize_code_mixed

EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class SemanticRouter:
    """Routes user utterances to intents via KNN similarity + top-k agreement."""

    def __init__(
        self,
        store: VectorStoreBase,
        embedder: Optional[Any] = None,
    ) -> None:
        self._store = store
        self._embedder = embedder

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            self._embedder = TextEmbedding(model_name=EMBEDDING_MODEL_NAME)
        return self._embedder

    def _embed_query(self, text: str) -> list[float]:
        embedder = self._get_embedder()
        vec = next(iter(embedder.embed([text])))
        return [float(x) for x in vec]

    def route(
        self,
        query: str,
        k: int = 5,
        language: Optional[str] = None,
    ) -> dict[str, Any]:
        """Embed normalized query, run KNN search, and aggregate confidence."""
        normalized = normalize_code_mixed(query)
        if not normalized:
            return {"intent": "unknown", "confidence": 0.0, "top_k": []}

        query_vec = self._embed_query(normalized)
        neighbors = self._store.search_similar(query_vec, k=k, language=language)
        if not neighbors:
            return {"intent": "unknown", "confidence": 0.0, "top_k": []}

        top_labels = [n["intent"] for n in neighbors]
        top_scores = [float(n.get("similarity", 1.0 - float(n.get("distance", 1.0)))) for n in neighbors]

        best_label = top_labels[0]
        agreement = sum(1 for lbl in top_labels if lbl == best_label) / max(1, len(top_labels))
        confidence = float(top_scores[0] * agreement)

        top_k = [(lbl, round(score, 4)) for lbl, score in zip(top_labels, top_scores)]
        return {
            "intent": best_label,
            "confidence": round(confidence, 4),
            "top_k": top_k,
        }
