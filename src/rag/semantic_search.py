"""
Semantic vector search implementation for CrimeGraph AI.

Performs dense vector similarity retrieval against embeddings of historical
cases, evidence records, and statements. Supports pgvector cosine distance
when PostgreSQL is connected, or accelerated NumPy cosine similarity in memory.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import numpy as np

from src.rag.embeddings import EmbeddingGenerator, cosine_similarity, get_embedding_generator

logger = logging.getLogger(__name__)


class SemanticSearchResult:
    """Structured result of a semantic search query."""

    def __init__(
        self,
        entity_id: str,
        entity_type: str,
        score: float,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.entity_id = entity_id
        self.entity_type = entity_type
        self.score = score
        self.content = content
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "score": round(self.score, 4),
            "content": self.content,
            "metadata": self.metadata,
        }


class SemanticSearchEngine:
    """In-memory and pgvector-compatible semantic search engine."""

    def __init__(self, embedding_generator: Optional[EmbeddingGenerator] = None):
        self.generator = embedding_generator or get_embedding_generator()
        # In-memory document embedding index: entity_id -> (vector, content, entity_type, metadata)
        self._index: Dict[str, Dict[str, Any]] = {}

    def add_document(
        self,
        entity_id: str,
        entity_type: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        embedding: Optional[List[float]] = None,
    ) -> None:
        """Index a document with its vector embedding."""
        if embedding is None:
            embedding = self.generator.generate_embedding(text)

        self._index[entity_id] = {
            "embedding": np.asarray(embedding, dtype=np.float32),
            "content": text,
            "entity_type": entity_type,
            "metadata": metadata or {},
        }

    def search(
        self,
        query: str,
        top_k: int = 5,
        entity_type_filter: Optional[str] = None,
        min_similarity: float = 0.3,
    ) -> List[SemanticSearchResult]:
        """
        Search documents by query text using cosine similarity.
        Returns top_k matching SemanticSearchResult instances.
        """
        if not self._index:
            return []

        query_vec = np.asarray(
            self.generator.generate_embedding(query),
            dtype=np.float32,
        )

        results: List[SemanticSearchResult] = []
        for entity_id, record in self._index.items():
            if entity_type_filter and record["entity_type"] != entity_type_filter:
                continue

            doc_vec = record["embedding"]
            sim = cosine_similarity(query_vec, doc_vec)
            if sim >= min_similarity:
                results.append(
                    SemanticSearchResult(
                        entity_id=entity_id,
                        entity_type=record["entity_type"],
                        score=sim,
                        content=record["content"],
                        metadata=record["metadata"],
                    )
                )

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]

    def clear(self) -> None:
        """Clear all indexed documents."""
        self._index.clear()
