"""
Keyword and BM25 search engine for CrimeGraph AI.

Provides lexical full-text matching to complement semantic embeddings.
Matches exact terminology, serial numbers, names, locations, and legal codes
that dense embeddings might blur.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Set


STOP_WORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but",
    "by", "could", "did", "do", "does", "doing", "down", "during", "each", "few", "for", "from",
    "further", "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "me", "more",
    "most", "my", "myself", "no", "nor", "not", "of", "off", "on", "once", "only", "or", "other",
    "ought", "our", "ours", "ourselves", "out", "over", "own", "same", "she", "should", "so",
    "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves", "then",
    "there", "these", "they", "this", "those", "through", "to", "too", "under", "until", "up",
    "very", "was", "we", "were", "what", "when", "where", "which", "while", "who", "whom",
    "why", "with", "would", "you", "your", "yours", "yourself", "yourselves", "unrelated", "completely",
}


def tokenize(text: str) -> List[str]:
    """Tokenize and normalize text into clean alphanumeric terms, removing stopwords."""
    terms = [term.lower() for term in re.findall(r"\b[a-zA-Z0-9_\-]{2,}\b", text)]
    return [t for t in terms if t not in STOP_WORDS]


class BM25Index:
    """Okapi BM25 ranking algorithm implementation for lexical retrieval."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size: int = 0
        self.avg_doc_len: float = 0.0
        self.doc_lens: Dict[str, int] = {}
        self.doc_term_freqs: Dict[str, Counter[str]] = {}
        self.doc_metadata: Dict[str, Dict[str, Any]] = {}
        self.doc_texts: Dict[str, str] = {}
        self.doc_entity_types: Dict[str, str] = {}
        self.df: Dict[str, int] = {}  # Document frequency per term
        self.idf: Dict[str, float] = {}

    def add_document(
        self,
        entity_id: str,
        entity_type: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add a document to the lexical index."""
        tokens = tokenize(text)
        term_freq = Counter(tokens)
        doc_len = len(tokens)

        # Update term document frequencies
        unique_terms: Set[str] = set(tokens)
        for term in unique_terms:
            self.df[term] = self.df.get(term, 0) + 1

        self.doc_lens[entity_id] = doc_len
        self.doc_term_freqs[entity_id] = term_freq
        self.doc_texts[entity_id] = text
        self.doc_entity_types[entity_id] = entity_type
        self.doc_metadata[entity_id] = metadata or {}
        self.corpus_size = len(self.doc_lens)

        # Recompute average doc length
        total_len = sum(self.doc_lens.values())
        self.avg_doc_len = total_len / self.corpus_size if self.corpus_size > 0 else 0.0

        # Update IDF
        for term, freq in self.df.items():
            self.idf[term] = math.log(
                (self.corpus_size - freq + 0.5) / (freq + 0.5) + 1.0
            )

    def search(
        self,
        query: str,
        top_k: int = 5,
        entity_type_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Search documents using BM25 scoring."""
        query_terms = tokenize(query)
        if not query_terms or self.corpus_size == 0:
            return []

        scores: Dict[str, float] = {}
        for entity_id, term_freq in self.doc_term_freqs.items():
            if entity_type_filter and self.doc_entity_types[entity_id] != entity_type_filter:
                continue

            doc_len = self.doc_lens[entity_id]
            doc_score = 0.0

            for term in query_terms:
                if term not in term_freq:
                    continue
                tf = term_freq[term]
                idf = self.idf.get(term, 0.1)
                num = tf * (self.k1 + 1)
                denom = tf + self.k1 * (
                    1 - self.b + self.b * (doc_len / (self.avg_doc_len or 1.0))
                )
                doc_score += idf * (num / denom)

            if doc_score > 0.0:
                scores[entity_id] = doc_score

        sorted_ids = sorted(scores.keys(), key=lambda eid: scores[eid], reverse=True)[:top_k]
        return [
            {
                "entity_id": eid,
                "entity_type": self.doc_entity_types[eid],
                "score": round(scores[eid], 4),
                "content": self.doc_texts[eid],
                "metadata": self.doc_metadata[eid],
            }
            for eid in sorted_ids
        ]
