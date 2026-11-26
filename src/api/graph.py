"""
Knowledge Graph API endpoints for CrimeGraph AI.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.knowledge_graph.builder import KnowledgeGraph
from src.knowledge_graph.traversal import GraphTraversalEngine

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])

# Active graph instance
_case_graphs: Dict[str, KnowledgeGraph] = {}


def get_or_create_graph(case_id: str) -> KnowledgeGraph:
    if case_id not in _case_graphs:
        _case_graphs[case_id] = KnowledgeGraph(case_id=case_id)
    return _case_graphs[case_id]


class AddNodeRequest(BaseModel):
    case_id: str
    label: str
    entity_type: str
    properties: Dict[str, Any] = {}


class AddEdgeRequest(BaseModel):
    case_id: str
    source_id: str
    target_id: str
    relation_type: str
    source_description: str
    confidence: float = 0.8
    verification_status: str = "verified"


@router.post("/nodes")
def add_node(req: AddNodeRequest):
    kg = get_or_create_graph(req.case_id)
    node = kg.add_node(
        label=req.label,
        entity_type=req.entity_type,
        properties=req.properties,
    )
    return node.model_dump()


@router.post("/edges")
def add_edge(req: AddEdgeRequest):
    kg = get_or_create_graph(req.case_id)
    try:
        edge = kg.add_edge(
            source_id=req.source_id,
            target_id=req.target_id,
            relation_type=req.relation_type,
            source_description=req.source_description,
            confidence=req.confidence,
            verification_status=req.verification_status,
        )
        return edge.model_dump()
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.get("/{case_id}/visualization")
def get_graph_viz(case_id: str):
    kg = get_or_create_graph(case_id)
    return kg.to_visualization_dict()


@router.get("/{case_id}/centrality")
def get_centrality(case_id: str):
    kg = get_or_create_graph(case_id)
    traversal = GraphTraversalEngine(kg)
    return traversal.compute_centrality()
