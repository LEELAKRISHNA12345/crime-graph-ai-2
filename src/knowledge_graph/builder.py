"""
Knowledge Graph Builder for CrimeGraph AI.

Constructs an evidentiary network from verified facts, statements, forensic reports,
and relationships, backed by networkx in-memory and convertible to PostgreSQL tables.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import networkx as nx

from src.knowledge_graph.models import EntityType, GraphEdge, GraphNode, RelationType

logger = logging.getLogger(__name__)


class KnowledgeGraph:
    """Investigative Knowledge Graph backed by NetworkX MultiDiGraph."""

    def __init__(self, case_id: Optional[str] = None):
        self.case_id = case_id
        self.graph = nx.MultiDiGraph()
        self._nodes: Dict[str, GraphNode] = {}
        self._edges: Dict[str, GraphEdge] = {}

    def add_node(
        self,
        label: str,
        entity_type: EntityType | str,
        entity_id: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        node_id: Optional[str] = None,
    ) -> GraphNode:
        """Add an entity node to the knowledge graph."""
        nid = node_id or str(uuid4())
        etype = EntityType(entity_type) if isinstance(entity_type, str) else entity_type

        node = GraphNode(
            id=nid,
            entity_type=etype,
            label=label,
            entity_id=entity_id,
            properties=properties or {},
            case_id=self.case_id,
        )
        self._nodes[nid] = node
        self.graph.add_node(
            nid,
            label=label,
            entity_type=etype.value,
            properties=node.properties,
        )
        return node

    def add_edge(
        self,
        source_id: str,
        target_id: str,
        relation_type: RelationType | str,
        source_description: str,
        confidence: float = 0.8,
        source_evidence_id: Optional[str] = None,
        verification_status: str = "verified",
        properties: Optional[Dict[str, Any]] = None,
    ) -> GraphEdge:
        """
        Add a source-backed evidentiary link between two existing nodes.
        Raises ValueError if source or target node is missing.
        """
        if source_id not in self._nodes:
            raise ValueError(f"Source node ID '{source_id}' does not exist in graph.")
        if target_id not in self._nodes:
            raise ValueError(f"Target node ID '{target_id}' does not exist in graph.")

        rtype = RelationType(relation_type) if isinstance(relation_type, str) else relation_type
        edge_id = str(uuid4())

        edge = GraphEdge(
            id=edge_id,
            source_id=source_id,
            target_id=target_id,
            relation_type=rtype,
            confidence=confidence,
            source_evidence_id=source_evidence_id,
            source_description=source_description,
            verification_status=verification_status,
            properties=properties or {},
            case_id=self.case_id,
        )
        self._edges[edge_id] = edge
        self.graph.add_edge(
            source_id,
            target_id,
            key=edge_id,
            relation=rtype.value,
            confidence=confidence,
            source=source_description,
            status=verification_status,
        )
        return edge

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        return self._nodes.get(node_id)

    def find_nodes_by_label(self, label: str) -> List[GraphNode]:
        lbl = label.lower().strip()
        return [n for n in self._nodes.values() if lbl in n.label.lower()]

    def find_nodes_by_type(self, entity_type: EntityType | str) -> List[GraphNode]:
        target = entity_type.value if isinstance(entity_type, EntityType) else entity_type
        return [n for n in self._nodes.values() if n.entity_type.value == target]

    def to_visualization_dict(self) -> Dict[str, Any]:
        """Export graph formatted for vis.js or pyvis frontend rendering."""
        color_map = {
            "person": "#3b82f6",  # blue
            "suspect": "#ef4444",  # red
            "victim": "#f59e0b",  # amber
            "witness": "#10b981",  # emerald
            "location": "#8b5cf6",  # purple
            "event": "#ec4899",  # pink
            "evidence": "#06b6d4",  # cyan
            "vehicle": "#64748b",  # slate
            "historical_case": "#6366f1",  # indigo
        }

        nodes = []
        for n in self._nodes.values():
            nodes.append({
                "id": n.id,
                "label": n.label,
                "group": n.entity_type.value,
                "color": color_map.get(n.entity_type.value, "#94a3b8"),
                "title": f"Type: {n.entity_type.value}\n{n.properties}",
            })

        edges = []
        for e in self._edges.values():
            edges.append({
                "id": e.id,
                "from": e.source_id,
                "to": e.target_id,
                "label": e.relation_type.value.replace("_", " "),
                "title": f"Source: {e.source_description}\nConfidence: {e.confidence}\nStatus: {e.verification_status}",
                "arrows": "to",
            })

        return {"nodes": nodes, "edges": edges}
