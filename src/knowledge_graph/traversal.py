"""
Graph traversal and structural investigative analytics for CrimeGraph AI.

Provides:
- Shortest path evidentiary chains (e.g. connecting Suspect X to Evidence D through events)
- Ego-networks (all entities directly or 2-hops connected to an individual)
- Degree and Betweenness Centrality (identifying key connectors or orchestrators)
- Bridge discovery (entities that connect otherwise separate criminal incidents)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import networkx as nx

from src.knowledge_graph.builder import KnowledgeGraph


class GraphTraversalEngine:
    """Analytical traversal operations on a KnowledgeGraph instance."""

    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg
        self.g = kg.graph

    def find_shortest_evidentiary_chain(
        self,
        source_id: str,
        target_id: str,
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Find the shortest connecting chain between two nodes.
        Returns ordered sequence of nodes and connecting relationship attributes.
        """
        undirected = self.g.to_undirected()
        if not nx.has_path(undirected, source_id, target_id):
            return None

        path_nodes = nx.shortest_path(undirected, source_id, target_id)
        chain = []
        for i, nid in enumerate(path_nodes):
            node_obj = self.kg.get_node(nid)
            node_info = {
                "step": i + 1,
                "node_id": nid,
                "label": node_obj.label if node_obj else nid,
                "type": node_obj.entity_type.value if node_obj else "unknown",
            }
            chain.append(node_info)

        return chain

    def get_ego_subgraph(self, center_node_id: str, radius: int = 1) -> Dict[str, Any]:
        """Extract the neighborhood subgraph around a specific entity up to radius hops."""
        undirected = self.g.to_undirected()
        if center_node_id not in undirected:
            return {"nodes": [], "edges": []}

        ego_nodes = set(nx.ego_graph(undirected, center_node_id, radius=radius).nodes())

        nodes = [
            {
                "id": nid,
                "label": self.kg._nodes[nid].label,
                "type": self.kg._nodes[nid].entity_type.value,
            }
            for nid in ego_nodes
            if nid in self.kg._nodes
        ]

        edges = [
            {
                "id": eid,
                "from": edge.source_id,
                "to": edge.target_id,
                "relation": edge.relation_type.value,
                "source": edge.source_description,
            }
            for eid, edge in self.kg._edges.items()
            if edge.source_id in ego_nodes and edge.target_id in ego_nodes
        ]

        return {"nodes": nodes, "edges": edges}

    def compute_centrality(self) -> List[Dict[str, Any]]:
        """Compute degree centrality to identify most connected entities."""
        if not self.g.nodes:
            return []

        undirected = self.g.to_undirected()
        deg_centrality = nx.degree_centrality(undirected)

        results = []
        for nid, score in sorted(deg_centrality.items(), key=lambda item: item[1], reverse=True):
            node_obj = self.kg.get_node(nid)
            results.append({
                "node_id": nid,
                "label": node_obj.label if node_obj else nid,
                "type": node_obj.entity_type.value if node_obj else "unknown",
                "centrality_score": round(score, 4),
                "connections_count": undirected.degree[nid],
            })

        return results
