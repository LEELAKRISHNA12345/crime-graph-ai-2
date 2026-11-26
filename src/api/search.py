"""
Search & Hybrid RAG API endpoints for CrimeGraph AI.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.rag.hybrid_retriever import HybridRetriever

router = APIRouter(prefix="/search", tags=["Hybrid RAG Search"])

# Shared retriever instance for API
_api_retriever: Optional[HybridRetriever] = None


def get_api_retriever() -> HybridRetriever:
    global _api_retriever
    if _api_retriever is None:
        _api_retriever = HybridRetriever()
    return _api_retriever


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    category_filter: Optional[str] = None


@router.post("", response_model=List[Dict[str, Any]])
def search_cases(req: SearchRequest):
    retriever = get_api_retriever()
    results = retriever.retrieve(
        query=req.query,
        top_k=req.top_k,
        category_filter=req.category_filter,
    )
    return [r.to_dict() for r in results]
