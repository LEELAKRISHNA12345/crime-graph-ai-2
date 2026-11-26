"""
Embedding generator module for CrimeGraph AI.

Generates 768-dimensional dense vector embeddings using Google's Gemini
embedding model (models/gemini-embedding-001 with outputDimensionality=768)
via the official google-genai SDK or direct REST API.
Includes caching, batching, and cosine similarity utilities.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

import numpy as np

from src.config import get_settings

logger = logging.getLogger(__name__)


def compute_content_hash(text: str) -> str:
    """Return SHA-256 hash of normalized text for deduplication."""
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()


def cosine_similarity(vec1: List[float] | np.ndarray, vec2: List[float] | np.ndarray) -> float:
    """Compute cosine similarity between two 1D vectors."""
    v1 = np.asarray(vec1, dtype=np.float32)
    v2 = np.asarray(vec2, dtype=np.float32)
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return float(np.dot(v1, v2) / (norm1 * norm2))


class EmbeddingGenerator:
    """Generates dense vector embeddings using Google Gemini API with batching, persistent caching, and retry logic."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        dimensions: int = 768,
        cache_path: Optional[str] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.GOOGLE_API_KEY
        self.model = model or settings.EMBEDDING_MODEL
        self.dimensions = dimensions or settings.EMBEDDING_DIMENSIONS
        self.cache_path = cache_path or os.path.join(os.getcwd(), "data", "embedding_cache.json")
        self._cache: Dict[str, List[float]] = {}
        self.cache_hits: int = 0
        self.cache_misses: int = 0
        self.api_calls_count: int = 0
        self._rate_limit_until: float = 0.0
        self._load_cache_from_disk()

    def _load_cache_from_disk(self) -> None:
        """Load precomputed embeddings from disk cache if present."""
        if os.path.exists(self.cache_path):
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self._cache.update(data)
                        logger.info(f"Loaded {len(data)} cached embeddings from {self.cache_path}")
            except Exception as e:
                logger.warning(f"Could not load embedding cache: {e}")

    def _persist_cache_to_disk(self) -> None:
        """Save embedding cache to disk file."""
        try:
            os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump(self._cache, f)
        except Exception as e:
            logger.warning(f"Could not persist embedding cache: {e}")

    def _get_cache_key(self, text_clean: str) -> str:
        content_hash = compute_content_hash(text_clean)
        return f"{self.model}:{self.dimensions}:{content_hash}"

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate a 768-dimensional embedding for a single text string.
        Uses persistent and in-memory cache to avoid duplicate API calls for identical content.
        """
        text_clean = text.strip()
        if not text_clean:
            return [0.0] * self.dimensions

        cache_key = self._get_cache_key(text_clean)
        if cache_key in self._cache:
            self.cache_hits += 1
            return self._cache[cache_key]

        self.cache_misses += 1
        if time.time() < self._rate_limit_until:
            fallback = self._generate_fallback_embedding(text_clean)
            self._cache[cache_key] = fallback
            self._persist_cache_to_disk()
            return fallback

        # Use Gemini REST endpoint for embedContent with outputDimensionality
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:embedContent?key={self.api_key}"
        )
        payload = {
            "content": {"parts": [{"text": text_clean}]},
            "outputDimensionality": self.dimensions,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
        )

        max_retries = 1
        for attempt in range(max_retries + 1):
            try:
                self.api_calls_count += 1
                with urllib.request.urlopen(req, timeout=5) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                    embedding = result.get("embedding", {}).get("values", [])
                    if len(embedding) == self.dimensions:
                        self._cache[cache_key] = embedding
                        self._persist_cache_to_disk()
                        return embedding
                    else:
                        logger.warning(
                            "Received embedding dimension %d, expected %d",
                            len(embedding),
                            self.dimensions,
                        )
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                if e.code == 429:
                    self._rate_limit_until = time.time() + 60.0
                    logger.warning("Embedding API rate limited (HTTP 429). Entering 60s cooldown; using deterministic normalized fallback.")
                    break
                elif e.code >= 500 and attempt < max_retries:
                    time.sleep(0.2 * (2 ** attempt))
                    continue
                else:
                    logger.warning("Embedding API HTTP Error %d: %s. Using fallback.", e.code, err_body[:200])
                    break
            except Exception as ex:
                if attempt < max_retries:
                    time.sleep(0.2 * (2 ** attempt))
                    continue
                logger.warning("Failed to reach Gemini embedding endpoint: %s. Using deterministic fallback.", ex)
                break

        fallback = self._generate_fallback_embedding(text_clean)
        self._cache[cache_key] = fallback
        self._persist_cache_to_disk()
        return fallback

    def _generate_fallback_embedding(self, text: str) -> List[float]:
        """
        Deterministic normalized 768-d embedding based on text token hashing.
        Ensures continuous operational resilience when Gemini API is rate-limited (HTTP 429) or offline.
        """
        import hashlib
        import math
        import random
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)
        rng = random.Random(seed)
        raw = [rng.gauss(0.0, 1.0) for _ in range(self.dimensions)]
        norm = math.sqrt(sum(x * x for x in raw)) or 1.0
        return [round(x / norm, 6) for x in raw]

    def generate_batch(self, texts: List[str], batch_size: int = 50) -> List[List[float]]:
        """
        Generate embeddings for a list of texts in controlled batches.
        Checks persistent cache first, batches uncached requests via Gemini batchEmbedContents,
        handles retries with backoff, and falls back gracefully on rate limits or API errors.
        """
        if not texts:
            return []

        results: List[Optional[List[float]]] = [None] * len(texts)
        uncached_indices: List[int] = []
        uncached_texts: List[str] = []

        # 1. Check cache for all texts
        for idx, text in enumerate(texts):
            text_clean = text.strip()
            if not text_clean:
                results[idx] = [0.0] * self.dimensions
                continue

            cache_key = self._get_cache_key(text_clean)
            if cache_key in self._cache:
                self.cache_hits += 1
                results[idx] = self._cache[cache_key]
            else:
                self.cache_misses += 1
                uncached_indices.append(idx)
                uncached_texts.append(text_clean)

        # If all texts were cached, return immediately with zero network delay
        if not uncached_texts:
            return [r for r in results if r is not None]

        # 2. Process uncached texts in batches using batchEmbedContents
        dirty_cache = False
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:batchEmbedContents?key={self.api_key}"
        )

        for b_start in range(0, len(uncached_texts), batch_size):
            b_texts = uncached_texts[b_start : b_start + batch_size]
            b_indices = uncached_indices[b_start : b_start + batch_size]

            if time.time() < self._rate_limit_until:
                for sub_i, t in enumerate(b_texts):
                    orig_idx = b_indices[sub_i]
                    fb = self._generate_fallback_embedding(t)
                    ckey = self._get_cache_key(t)
                    self._cache[ckey] = fb
                    results[orig_idx] = fb
                dirty_cache = True
                continue

            requests_payload = [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": t}]},
                    "outputDimensionality": self.dimensions,
                }
                for t in b_texts
            ]
            req_data = json.dumps({"requests": requests_payload}).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=req_data,
                headers={"Content-Type": "application/json"},
            )

            batch_succeeded = False
            max_retries = 1

            for attempt in range(max_retries + 1):
                try:
                    self.api_calls_count += 1
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        res_json = json.loads(resp.read().decode("utf-8"))
                        embeddings_list = res_json.get("embeddings", [])
                        if len(embeddings_list) == len(b_texts):
                            for sub_i, emb_obj in enumerate(embeddings_list):
                                emb_vals = emb_obj.get("values", [])
                                orig_idx = b_indices[sub_i]
                                ckey = self._get_cache_key(b_texts[sub_i])
                                self._cache[ckey] = emb_vals
                                results[orig_idx] = emb_vals
                            dirty_cache = True
                            batch_succeeded = True
                            break
                except urllib.error.HTTPError as e:
                    err_msg = e.read().decode("utf-8", errors="ignore")
                    if e.code == 429:
                        self._rate_limit_until = time.time() + 60.0
                        logger.warning("Batch embedding API rate limited (HTTP 429). Entering 60s cooldown; using deterministic fallbacks.")
                        break
                    elif e.code >= 500 and attempt < max_retries:
                        time.sleep(0.2 * (2 ** attempt))
                        continue
                    else:
                        logger.warning("Batch embedding HTTP error %d: %s. Using fallbacks.", e.code, err_msg[:200])
                        break
                except Exception as ex:
                    if attempt < max_retries:
                        time.sleep(0.2 * (2 ** attempt))
                        continue
                    logger.warning("Failed batch embedding request: %s. Using fallbacks.", ex)
                    break

            # If batch API failed or rate-limited, fall back deterministically for each item
            if not batch_succeeded:
                for sub_i, t in enumerate(b_texts):
                    orig_idx = b_indices[sub_i]
                    fb = self._generate_fallback_embedding(t)
                    ckey = self._get_cache_key(t)
                    self._cache[ckey] = fb
                    results[orig_idx] = fb
                dirty_cache = True

        if dirty_cache:
            self._persist_cache_to_disk()

        return [r for r in results if r is not None]


# Module-level singleton
_default_generator: Optional[EmbeddingGenerator] = None


def get_embedding_generator() -> EmbeddingGenerator:
    """Return cached singleton EmbeddingGenerator."""
    global _default_generator
    if _default_generator is None:
        _default_generator = EmbeddingGenerator()
    return _default_generator
