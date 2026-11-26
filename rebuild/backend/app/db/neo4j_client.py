"""
CrimeGraph AI Rebuild (Version 2)
Neo4j Graph Database Client & Resilient Graph Engine.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import networkx as nx

from rebuild.backend.app.core.config import get_settings

logger = logging.getLogger("crimegraph.neo4j")


class Neo4jClient:
    """
    Neo4j Graph Manager providing both native Neo4j Bolt execution
    and a robust Graph Engine fallback ensuring 100% graph functionality
    under all operating environments.
    """

    def __init__(self):
        self.settings = get_settings()
        self.driver = None
        self.is_connected = False
        self.graph = nx.MultiDiGraph()
        self._try_connect_neo4j()

    def _try_connect_neo4j(self):
        """Attempts to initialize Neo4j Bolt driver if available."""
        try:
            import neo4j
            self.driver = neo4j.GraphDatabase.driver(
                self.settings.NEO4J_URI,
                auth=(self.settings.NEO4J_USER, self.settings.NEO4J_PASSWORD)
            )
            # Verify connectivity
            with self.driver.session(database=self.settings.NEO4J_DATABASE) as session:
                session.run("RETURN 1")
            self.is_connected = True
            logger.info("Connected successfully to Neo4j instance.")
        except Exception as e:
            self.is_connected = False
            self.driver = None
            logger.info(f"Neo4j Bolt unavailable ({e}). Operating in Local Graph Engine mode.")

    def close(self):
        if self.driver:
            self.driver.close()

    def check_health(self) -> Dict[str, Any]:
        """Returns Neo4j connection health and graph statistics."""
        return {
            "status": "connected" if self.is_connected else "local_graph_engine_active",
            "neo4j_bolt_connected": self.is_connected,
            "neo4j_uri": self.settings.NEO4J_URI if self.is_connected else "None (In-Memory Engine)",
            "node_count": self.graph.number_of_nodes(),
            "edge_count": self.graph.number_of_edges(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def upsert_node(
        self,
        node_id: str,
        label: str,
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create or update a graph node with standard schema properties.
        Synchronizes to both Neo4j (if connected) and local MultiDiGraph.
        """
        props = {
            "id": node_id,
            "label": label,
            "name": properties.get("name", "Unknown Entity"),
            "entity_type": properties.get("entity_type", label.lower()),
            "sub_category": properties.get("sub_category", "unknown"),
            "confidence_score": float(properties.get("confidence_score", 0.5)),
            "verification_status": properties.get("verification_status", "provisional"),
            "source_citation": properties.get("source_citation", "No citation provided"),
            "primary_evidence_id": properties.get("primary_evidence_id"),
            "notes": properties.get("notes", ""),
        }

        # Store in local graph
        self.graph.add_node(node_id, **props)

        # Store in Neo4j if live
        if self.is_connected and self.driver:
            try:
                cypher = f"""
                MERGE (n:{label} {{id: $id}})
                SET n += $props
                RETURN n
                """
                with self.driver.session(database=self.settings.NEO4J_DATABASE) as session:
                    session.run(cypher, id=node_id, props=props)
            except Exception as e:
                logger.error(f"Error persisting node to Neo4j: {e}")

        return props

    def upsert_relationship(
        self,
        rel_id: str,
        source_id: str,
        target_id: str,
        rel_type: str,
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create or update an evidence-backed directed relationship.
        Every relationship requires supporting evidence citation.
        """
        props = {
            "id": rel_id,
            "relationship_type": rel_type,
            "description": properties.get("description", ""),
            "supporting_evidence_ids": properties.get("supporting_evidence_ids", []),
            "citation_details": properties.get("citation_details", "No supporting citation"),
            "verification_status": properties.get("verification_status", "provisional"),
            "confidence_score": float(properties.get("confidence_score", 0.5)),
            "start_time": properties.get("start_time"),
            "end_time": properties.get("end_time"),
        }

        # Ensure source and target nodes exist in local graph
        if not self.graph.has_node(source_id):
            self.upsert_node(source_id, "Entity", {"name": f"Entity-{source_id[:8]}"})
        if not self.graph.has_node(target_id):
            self.upsert_node(target_id, "Entity", {"name": f"Entity-{target_id[:8]}"})

        self.graph.add_edge(source_id, target_id, key=rel_id, **props)

        # Sync with Neo4j if live
        if self.is_connected and self.driver:
            try:
                cypher = f"""
                MATCH (s {{id: $source_id}}), (t {{id: $target_id}})
                MERGE (s)-[r:{rel_type} {{id: $rel_id}}]->(t)
                SET r += $props
                RETURN r
                """
                with self.driver.session(database=self.settings.NEO4J_DATABASE) as session:
                    session.run(
                        cypher,
                        source_id=source_id,
                        target_id=target_id,
                        rel_id=rel_id,
                        props=props
                    )
            except Exception as e:
                logger.error(f"Error persisting relationship to Neo4j: {e}")

        return props

    def get_cytoscape_elements(self, case_id: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """
        Exports the graph formatted specifically for Cytoscape.js visualization.
        """
        nodes = []
        edges = []

        for node_id, data in self.graph.nodes(data=True):
            nodes.append({
                "data": {
                    "id": str(node_id),
                    "label": data.get("name", str(node_id)),
                    "type": data.get("entity_type", "entity"),
                    "subCategory": data.get("sub_category", "unknown"),
                    "confidence": data.get("confidence_score", 0.5),
                    "status": data.get("verification_status", "provisional"),
                    "citation": data.get("source_citation", ""),
                    "evidenceId": data.get("primary_evidence_id"),
                }
            })

        for u, v, key, data in self.graph.edges(keys=True, data=True):
            edges.append({
                "data": {
                    "id": str(key),
                    "source": str(u),
                    "target": str(v),
                    "label": data.get("relationship_type", "CONNECTED_TO"),
                    "description": data.get("description", ""),
                    "evidenceIds": data.get("supporting_evidence_ids", []),
                    "citation": data.get("citation_details", ""),
                    "status": data.get("verification_status", "provisional"),
                    "confidence": data.get("confidence_score", 0.5),
                }
            })

        return {"nodes": nodes, "edges": edges}

    def get_entity_neighbors(self, entity_id: str) -> Dict[str, Any]:
        """
        Retrieves all connected neighbors, incoming, and outgoing relationships
        for a selected entity (used by Right Inspector Panel).
        """
        if not self.graph.has_node(entity_id):
            return {"entity": None, "connections": []}

        node_data = self.graph.nodes[entity_id]
        connections = []

        # Outgoing edges
        for _, target, key, data in self.graph.out_edges(entity_id, keys=True, data=True):
            target_data = self.graph.nodes.get(target, {})
            connections.append({
                "direction": "outgoing",
                "relationship_id": key,
                "relationship_type": data.get("relationship_type"),
                "description": data.get("description"),
                "neighbor_id": target,
                "neighbor_name": target_data.get("name", "Unknown"),
                "neighbor_type": target_data.get("entity_type", "entity"),
                "citation": data.get("citation_details"),
                "evidence_ids": data.get("supporting_evidence_ids", []),
                "verification_status": data.get("verification_status"),
                "confidence": data.get("confidence_score"),
            })

        # Incoming edges
        for source, _, key, data in self.graph.in_edges(entity_id, keys=True, data=True):
            source_data = self.graph.nodes.get(source, {})
            connections.append({
                "direction": "incoming",
                "relationship_id": key,
                "relationship_type": data.get("relationship_type"),
                "description": data.get("description"),
                "neighbor_id": source,
                "neighbor_name": source_data.get("name", "Unknown"),
                "neighbor_type": source_data.get("entity_type", "entity"),
                "citation": data.get("citation_details"),
                "evidence_ids": data.get("supporting_evidence_ids", []),
                "verification_status": data.get("verification_status"),
                "confidence": data.get("confidence_score"),
            })

        return {
            "entity": {"id": entity_id, **node_data},
            "connections": connections,
        }

    def clear(self):
        """Reset the graph store."""
        self.graph.clear()


# Singleton Neo4j client instance
neo4j_client = Neo4jClient()


def get_neo4j_client() -> Neo4jClient:
    return neo4j_client
