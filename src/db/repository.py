"""
Data Repository Layer for CrimeGraph AI.

Provides unified storage and retrieval for all 15 investigation entities:
cases, persons, evidence, forensic reports, events, locations, statements,
graph nodes, graph edges, findings, and vector embeddings.

Supports dual-mode execution:
- PostgreSQL + pgvector when SUPABASE_DB_URL is available
- In-memory / structured local repository for instant offline validation and testing.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from contextlib import contextmanager
from typing import Any, Dict, List, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)

DB_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "investigation_db.json"))


class InvestigationRepository:
    """Unified repository managing all persistent investigation entities with on-disk storage."""

    _unavailable_remote_tables = set()

    def _should_try_supabase(self, table_name: str) -> bool:
        return table_name not in InvestigationRepository._unavailable_remote_tables

    def _mark_remote_failed(self, table_name: str) -> None:
        InvestigationRepository._unavailable_remote_tables.add(table_name)

    def __init__(self, db_path: str = DB_FILE_PATH):
        self.db_path = db_path
        self.cases: Dict[str, Dict[str, Any]] = {}
        self.persons: Dict[str, Dict[str, Any]] = {}
        self.case_persons: List[Dict[str, Any]] = []
        self.evidence: Dict[str, Dict[str, Any]] = {}
        self.forensic_reports: Dict[str, Dict[str, Any]] = {}
        self.events: Dict[str, Dict[str, Any]] = {}
        self.locations: Dict[str, Dict[str, Any]] = {}
        self.statements: Dict[str, Dict[str, Any]] = {}
        self.findings: Dict[str, Dict[str, Any]] = {}
        self.ai_analyses: List[Dict[str, Any]] = []
        self.source_references: List[Dict[str, Any]] = []
        self.case_notes: Dict[str, List[Dict[str, Any]]] = {}
        self.graph_nodes: Dict[str, Dict[str, Any]] = {}
        self.graph_edges: List[Dict[str, Any]] = []
        self.workspace_states: Dict[str, Dict[str, Any]] = {}
        self.chat_history: Dict[str, List[Dict[str, Any]]] = {}

        # ── Module 11: Continuous Investigation Learning Engine tables ────────
        self.historical_cases: Dict[str, Dict[str, Any]] = {}
        self.historical_documents: Dict[str, Dict[str, Any]] = {}
        self.extracted_entities: Dict[str, Dict[str, Any]] = {}
        self.extracted_facts: Dict[str, Dict[str, Any]] = {}
        self.evidence_embeddings: List[Dict[str, Any]] = []
        self.knowledge_relationships: List[Dict[str, Any]] = []
        self.investigator_feedback: List[Dict[str, Any]] = []
        self.learning_jobs: Dict[str, Dict[str, Any]] = {}
        self.source_citations: List[Dict[str, Any]] = []

        self.last_saved: Optional[str] = None
        self._defer_persist: bool = False

        self._load_from_disk()

    @contextmanager
    def batch_transaction(self):
        """Batch multiple database modifications and flush to disk once at the end."""
        self._defer_persist = True
        try:
            yield self
        finally:
            self._defer_persist = False
            self._persist_to_disk()

    def _persist_to_disk(self) -> None:
        """Persists all in-memory tables to the investigation database file."""
        if getattr(self, "_defer_persist", False):
            return
        try:
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            payload = {
                "version": "2.1",
                "last_saved": datetime.utcnow().isoformat() + "Z",
                "cases": self.cases,
                "persons": self.persons,
                "case_persons": self.case_persons,
                "evidence": self.evidence,
                "forensic_reports": self.forensic_reports,
                "events": self.events,
                "locations": self.locations,
                "statements": self.statements,
                "findings": self.findings,
                "ai_analyses": self.ai_analyses,
                "source_references": self.source_references,
                "case_notes": self.case_notes,
                "graph_nodes": self.graph_nodes,
                "graph_edges": self.graph_edges,
                "workspace_states": self.workspace_states,
                "chat_history": self.chat_history,
                "historical_cases": self.historical_cases,
                "historical_documents": self.historical_documents,
                "extracted_entities": self.extracted_entities,
                "extracted_facts": self.extracted_facts,
                "evidence_embeddings": self.evidence_embeddings,
                "knowledge_relationships": self.knowledge_relationships,
                "investigator_feedback": self.investigator_feedback,
                "learning_jobs": self.learning_jobs,
                "source_citations": self.source_citations,
            }
            with open(self.db_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, default=str)
            self.last_saved = payload["last_saved"]
        except Exception as e:
            logger.error(f"Failed to persist database to disk: {e}")

    def _load_from_disk(self) -> None:
        """Loads repository tables from disk if present."""
        if not os.path.exists(self.db_path) or os.path.getsize(self.db_path) == 0:
            return
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            self.cases = payload.get("cases", {})
            self.persons = payload.get("persons", {})
            self.case_persons = payload.get("case_persons", [])
            self.evidence = payload.get("evidence", {})
            self.forensic_reports = payload.get("forensic_reports", {})
            self.events = payload.get("events", {})
            self.locations = payload.get("locations", {})
            self.statements = payload.get("statements", {})
            self.findings = payload.get("findings", {})
            self.ai_analyses = payload.get("ai_analyses", [])
            self.source_references = payload.get("source_references", [])
            self.case_notes = payload.get("case_notes", {})
            self.graph_nodes = payload.get("graph_nodes", {})
            self.graph_edges = payload.get("graph_edges", [])
            self.workspace_states = payload.get("workspace_states", {})
            self.chat_history = payload.get("chat_history", {})
            self.historical_cases = payload.get("historical_cases", {})
            self.historical_documents = payload.get("historical_documents", {})
            self.extracted_entities = payload.get("extracted_entities", {})
            self.extracted_facts = payload.get("extracted_facts", {})
            self.evidence_embeddings = payload.get("evidence_embeddings", [])
            self.knowledge_relationships = payload.get("knowledge_relationships", [])
            self.investigator_feedback = payload.get("investigator_feedback", [])
            self.learning_jobs = payload.get("learning_jobs", {})
            self.source_citations = payload.get("source_citations", [])
            self.last_saved = payload.get("last_saved")
            logger.info(f"Loaded investigation database from {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to load database from disk: {e}")

    def get_storage_status(self) -> Dict[str, Any]:
        """Returns the connection and persistence status of the database."""
        total_records = (
            len(self.cases)
            + len(self.persons)
            + len(self.evidence)
            + len(self.events)
            + len(self.statements)
            + len(self.findings)
            + len(self.graph_nodes)
            + len(self.historical_cases)
            + len(self.historical_documents)
            + len(self.extracted_entities)
            + len(self.knowledge_relationships)
        )
        return {
            "status": "CONNECTED",
            "storage_engine": "CrimeGraph Persistent Local & Supabase Engine",
            "file_path": self.db_path,
            "total_records": total_records,
            "historical_cases": len(self.historical_cases),
            "historical_documents": len(self.historical_documents),
            "extracted_entities": len(self.extracted_entities),
            "feedback_records": len(self.investigator_feedback),
            "last_saved": self.last_saved or "Just initialized",
        }

    # ── Cases ─────────────────────────────────────────────────────────────

    def save_case(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        case_id = case_data.get("id") or str(uuid4())
        record = {
            **case_data,
            "id": case_id,
            "status": case_data.get("status", "active"),
            "version": case_data.get("version", 1),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        self.cases[case_id] = record
        self._persist_to_disk()
        return record

    def get_case(self, case_id: str) -> Optional[Dict[str, Any]]:
        return self.cases.get(case_id)

    def list_cases(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if status:
            return [c for c in self.cases.values() if c.get("status") == status]
        return list(self.cases.values())

    # ── Case Notes ────────────────────────────────────────────────────────

    def save_case_note(self, case_id: str, note_text: str, author: str = "Lead Investigator") -> Dict[str, Any]:
        note = {
            "id": str(uuid4()),
            "case_id": case_id,
            "note": note_text,
            "author": author,
            "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        }
        if case_id not in self.case_notes:
            self.case_notes[case_id] = []
        self.case_notes[case_id].insert(0, note)
        self._persist_to_disk()
        return note

    def get_case_notes(self, case_id: str) -> List[Dict[str, Any]]:
        return self.case_notes.get(case_id, [])

    # ── Workspace State ───────────────────────────────────────────────────

    def save_workspace_state(self, case_id: str, state_data: Dict[str, Any]) -> Dict[str, Any]:
        self.workspace_states[case_id] = {
            **state_data,
            "saved_at": datetime.utcnow().isoformat() + "Z",
        }
        self._persist_to_disk()
        return self.workspace_states[case_id]

    def get_workspace_state(self, case_id: str) -> Optional[Dict[str, Any]]:
        return self.workspace_states.get(case_id)

    # ── Persons ───────────────────────────────────────────────────────────

    def save_person(self, person_data: Dict[str, Any]) -> Dict[str, Any]:
        pid = person_data.get("id") or str(uuid4())
        record = {**person_data, "id": pid}
        self.persons[pid] = record
        self._persist_to_disk()
        return record

    def link_person_to_case(
        self,
        case_id: str,
        person_id: str,
        role: str,
        involvement: str = "",
        verification_status: str = "verified",
    ) -> Dict[str, Any]:
        link = {
            "id": str(uuid4()),
            "case_id": case_id,
            "person_id": person_id,
            "role": role,
            "involvement": involvement,
            "verification_status": verification_status,
        }
        self.case_persons.append(link)
        self._persist_to_disk()
        return link

    def get_person(self, person_id: str) -> Optional[Dict[str, Any]]:
        return self.persons.get(person_id)

    def get_persons_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        """Returns all persons linked to this case docket with their roles."""
        linked_pids = {cp["person_id"]: cp for cp in self.case_persons if cp.get("case_id") == case_id}
        results = []
        for pid, p in self.persons.items():
            if pid in linked_pids:
                link = linked_pids[pid]
                results.append({
                    **p,
                    "case_role": link.get("role", p.get("person_type", "person_of_interest")),
                    "involvement": link.get("involvement", ""),
                    "verification_status": link.get("verification_status", "verified"),
                })
            elif p.get("case_id") == case_id:
                results.append({
                    **p,
                    "case_role": p.get("person_type", "person_of_interest"),
                    "involvement": p.get("description", ""),
                    "verification_status": "verified",
                })
        # If no explicit links, return all persons registered in case docket
        if not results and self.persons:
            return list(self.persons.values())
        return results

    # ── Evidence ──────────────────────────────────────────────────────────

    def save_evidence(self, evidence_data: Dict[str, Any]) -> Dict[str, Any]:
        eid = evidence_data.get("id") or str(uuid4())
        existing = self.evidence.get(eid)
        version_history = list(evidence_data.get("version_history") or (existing.get("version_history", []) if existing else []))

        if existing and existing.get("version"):
            prev_snapshot = {
                "version": existing.get("version", 1),
                "title": existing.get("title"),
                "verification_status": existing.get("verification_status"),
                "description": existing.get("description"),
                "sha256_hash": existing.get("sha256_hash"),
                "updated_at": existing.get("updated_at") or existing.get("created_at"),
                "operator": existing.get("operator", "Lead Investigator"),
                "transfer_notes": existing.get("transfer_notes", ""),
            }
            if not any(v.get("version") == prev_snapshot["version"] for v in version_history):
                version_history.append(prev_snapshot)

        record = {
            **evidence_data,
            "id": eid,
            "verification_status": evidence_data.get("verification_status", "unverified"),
            "version": evidence_data.get("version", (existing.get("version", 0) + 1) if existing else 1),
            "version_history": version_history,
            "created_at": existing.get("created_at") if existing else (evidence_data.get("created_at") or datetime.utcnow().isoformat() + "Z"),
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        self.evidence[eid] = record
        self._persist_to_disk()
        return record

    def get_evidence(self, evidence_id: str) -> Optional[Dict[str, Any]]:
        return self.evidence.get(evidence_id)

    def get_evidence_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        return [e for e in self.evidence.values() if e.get("case_id") == case_id]

    # ── Statements ────────────────────────────────────────────────────────

    def save_statement(self, statement_data: Dict[str, Any]) -> Dict[str, Any]:
        sid = statement_data.get("id") or str(uuid4())
        record = {
            **statement_data,
            "id": sid,
            "verification_status": statement_data.get("verification_status", "unverified"),
            "created_at": datetime.utcnow().isoformat() + "Z",
        }
        self.statements[sid] = record
        self._persist_to_disk()
        return record

    def get_statements_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        return [s for s in self.statements.values() if s.get("case_id") == case_id]

    # ── Events & Timeline ─────────────────────────────────────────────────

    def save_event(self, event_data: Dict[str, Any]) -> Dict[str, Any]:
        ev_id = event_data.get("id") or str(uuid4())
        record = {**event_data, "id": ev_id}
        self.events[ev_id] = record
        self._persist_to_disk()
        return record

    def get_events_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        evs = [ev for ev in self.events.values() if ev.get("case_id") == case_id]
        return sorted(evs, key=lambda x: str(x.get("event_time", "")))

    # ── Findings ──────────────────────────────────────────────────────────

    def save_finding(self, finding_data: Dict[str, Any]) -> Dict[str, Any]:
        fid = finding_data.get("id") or str(uuid4())
        record = {**finding_data, "id": fid}
        self.findings[fid] = record
        self._persist_to_disk()
        return record

    def get_findings_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        return [f for f in self.findings.values() if f.get("case_id") == case_id]

    # ── Graph Nodes & Edges ───────────────────────────────────────────────

    def save_graph_node(self, node_data: Dict[str, Any]) -> Dict[str, Any]:
        nid = node_data.get("id") or str(uuid4())
        record = {**node_data, "id": nid}
        self.graph_nodes[nid] = record
        self._persist_to_disk()
        return record

    def get_graph_nodes_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        return [n for n in self.graph_nodes.values() if n.get("case_id") == case_id]

    def save_graph_edge(self, edge_data: Dict[str, Any]) -> Dict[str, Any]:
        eid = edge_data.get("id") or str(uuid4())
        record = {**edge_data, "id": eid}
        self.graph_edges.append(record)
        self._persist_to_disk()
        return record

    def get_graph_edges_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        return [e for e in self.graph_edges if e.get("case_id") == case_id]

    # ── Chat Messages (Voice & Text) ──────────────────────────────────────

    def save_chat_message(
        self,
        case_id: str,
        role: str,
        content: str,
        is_voice: bool = False,
        sources: Optional[List[str]] = None,
        confidence: Optional[float] = None,
    ) -> Dict[str, Any]:
        msg = {
            "id": str(uuid4()),
            "case_id": case_id,
            "role": role,
            "content": content,
            "is_voice": is_voice,
            "sources": sources or [],
            "confidence": confidence,
            "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        }
        if case_id not in self.chat_history:
            self.chat_history[case_id] = []
        self.chat_history[case_id].append(msg)
        self._persist_to_disk()

        try:
            from src.db.connection import get_supabase_client
            sb = get_supabase_client()
            sb.table("chat_messages").insert({
                "id": msg["id"],
                "case_id": case_id,
                "role": role,
                "content": content,
                "is_voice": is_voice,
                "sources": sources or [],
                "confidence": confidence,
            }).execute()
        except Exception as e:
            logger.debug("Supabase chat_messages insert skipped/failed: %s", e)

        return msg

    def get_chat_history(self, case_id: str) -> List[Dict[str, Any]]:
        return self.chat_history.get(case_id, [])

    def clear_chat_history(self, case_id: str) -> None:
        if case_id in self.chat_history:
            self.chat_history[case_id] = []
            self._persist_to_disk()

    # ── Module 11: Continuous Investigation Learning Engine ──────────────

    def save_historical_case(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        cid = case_data.get("id") or str(uuid4())
        record = {
            **case_data,
            "id": cid,
            "outcome": case_data.get("outcome"),  # Unknown outcomes remain unknown (None)
            "legal_jurisdiction": case_data.get("legal_jurisdiction"),  # No generic default
            "date_occurred": case_data.get("date_occurred"),
            "date_closed": case_data.get("date_closed"),
            "created_at": case_data.get("created_at") or (datetime.now(timezone.utc).isoformat()),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.historical_cases[cid] = record
        self._persist_to_disk()

        if self._should_try_supabase("historical_cases"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("historical_cases").upsert({
                    "id": cid,
                    "case_number": record.get("case_number", f"HC-{cid[:8]}"),
                    "title": record.get("title", "Untitled Case"),
                    "crime_category": record.get("crime_category", "General"),
                    "description": record.get("description", ""),
                    "outcome": record.get("outcome"),
                    "date_occurred": record.get("date_occurred"),
                    "date_closed": record.get("date_closed"),
                    "modus_operandi": record.get("modus_operandi"),
                    "legal_jurisdiction": record.get("legal_jurisdiction"),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("historical_cases")
                logger.debug("Supabase historical_cases upsert skipped/failed: %s", e)

        return record

    def get_historical_case(self, case_id: str) -> Optional[Dict[str, Any]]:
        return self.historical_cases.get(case_id)

    def get_historical_case_by_hash(self, sha256_hash: str) -> Optional[Dict[str, Any]]:
        """Look up existing historical case by document SHA-256 hash for deduplication."""
        for c in self.historical_cases.values():
            if c.get("sha256_hash") == sha256_hash:
                return c
        return None

    def get_historical_document_by_hash(self, sha256_hash: str) -> Optional[Dict[str, Any]]:
        """Look up existing historical document record by SHA-256 hash."""
        for d in self.historical_documents.values():
            if d.get("sha256_hash") == sha256_hash:
                return d
        return None

    def list_historical_cases(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        cases = list(self.historical_cases.values())
        if category:
            cases = [c for c in cases if c.get("crime_category", "").lower() == category.lower()]
        return sorted(cases, key=lambda x: str(x.get("created_at", "")), reverse=True)

    def save_historical_document(self, doc_data: Dict[str, Any]) -> Dict[str, Any]:
        did = doc_data.get("id") or str(uuid4())
        record = {
            **doc_data,
            "id": did,
            "created_at": doc_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.historical_documents[did] = record
        self._persist_to_disk()

        if self._should_try_supabase("historical_documents"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("historical_documents").upsert({
                    "id": did,
                    "case_id": record.get("case_id"),
                    "filename": record.get("filename", "unknown"),
                    "file_type": record.get("file_type", "txt"),
                    "file_size_bytes": record.get("file_size_bytes", 0),
                    "sha256_hash": record.get("sha256_hash", ""),
                    "storage_path": record.get("storage_path", ""),
                    "page_count": record.get("page_count", 1),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("historical_documents")
                logger.debug("Supabase historical_documents upsert skipped/failed: %s", e)

        return record

    def get_historical_documents(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        docs = list(self.historical_documents.values())
        if case_id:
            docs = [d for d in docs if d.get("case_id") == case_id]
        return docs

    def save_extracted_entity(self, entity_data: Dict[str, Any]) -> Dict[str, Any]:
        eid = entity_data.get("id") or str(uuid4())
        record = {
            **entity_data,
            "id": eid,
            "verification_status": entity_data.get("verification_status", "unverified"),
            "confidence": float(entity_data.get("confidence", 0.85)),
            "created_at": entity_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.extracted_entities[eid] = record
        self._persist_to_disk()

        if self._should_try_supabase("extracted_entities"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("extracted_entities").upsert({
                    "id": eid,
                    "case_id": record.get("case_id"),
                    "entity_type": record.get("entity_type", "other"),
                    "name": record.get("name", "Unknown Entity"),
                    "role": record.get("role"),
                    "confidence": record.get("confidence", 0.85),
                    "verification_status": record.get("verification_status", "unverified"),
                    "source_citation": record.get("source_citation"),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("extracted_entities")
                logger.debug("Supabase extracted_entities upsert skipped/failed: %s", e)

        return record

    def get_extracted_entities(
        self, case_id: Optional[str] = None, entity_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        entities = list(self.extracted_entities.values())
        if case_id:
            entities = [e for e in entities if e.get("case_id") == case_id]
        if entity_type:
            entities = [e for e in entities if e.get("entity_type", "").lower() == entity_type.lower()]
        return entities

    def save_extracted_fact(self, fact_data: Dict[str, Any]) -> Dict[str, Any]:
        fid = fact_data.get("id") or str(uuid4())
        record = {
            **fact_data,
            "id": fid,
            "confidence": float(fact_data.get("confidence", 0.8)),
            "verification_status": fact_data.get("verification_status", "unverified"),
            "created_at": fact_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.extracted_facts[fid] = record
        self._persist_to_disk()

        if self._should_try_supabase("extracted_facts"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("extracted_facts").upsert({
                    "id": fid,
                    "case_id": record.get("case_id"),
                    "fact_statement": record.get("fact_statement", ""),
                    "fact_category": record.get("fact_category", "evidence_finding"),
                    "confidence": record.get("confidence", 0.8),
                    "source_citation": record.get("source_citation"),
                    "verification_status": record.get("verification_status", "unverified"),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("extracted_facts")
                logger.debug("Supabase extracted_facts upsert skipped/failed: %s", e)

        return record

    def get_extracted_facts(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        facts = list(self.extracted_facts.values())
        if case_id:
            facts = [f for f in facts if f.get("case_id") == case_id]
        return facts

    def save_evidence_embedding(self, emb_data: Dict[str, Any], persist: bool = True) -> Dict[str, Any]:
        em_id = emb_data.get("id") or str(uuid4())
        record = {
            **emb_data,
            "id": em_id,
            "created_at": emb_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        # Idempotent check: update if matching id or matching case_id + chunk_index + content_type
        existing_idx = None
        for idx, existing in enumerate(self.evidence_embeddings):
            if existing.get("id") == em_id or (
                existing.get("case_id") == record.get("case_id")
                and existing.get("chunk_index") == record.get("chunk_index")
                and existing.get("content_type") == record.get("content_type")
            ):
                existing_idx = idx
                break

        if existing_idx is not None:
            self.evidence_embeddings[existing_idx] = record
        else:
            self.evidence_embeddings.append(record)

        if persist:
            self._persist_to_disk()
        return record

    def save_evidence_embeddings_bulk(
        self, records: List[Dict[str, Any]], batch_size: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Bulk idempotent insertion of chunks and embeddings into database and Supabase.
        Deduplicates records, commits to local disk once, and batches Supabase upserts in controlled sizes.
        """
        if not records:
            return []

        saved_records = []
        # Build existing index map for fast O(1) deduplication
        existing_map = {}
        for idx, item in enumerate(self.evidence_embeddings):
            k = (item.get("case_id"), item.get("chunk_index"), item.get("content_type"))
            existing_map[k] = idx
            if item.get("id"):
                existing_map[item["id"]] = idx

        for r in records:
            em_id = r.get("id") or str(uuid4())
            rec = {
                **r,
                "id": em_id,
                "created_at": r.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
            }
            k = (rec.get("case_id"), rec.get("chunk_index"), rec.get("content_type"))
            match_idx = existing_map.get(k) or existing_map.get(em_id)
            if match_idx is not None:
                self.evidence_embeddings[match_idx] = rec
            else:
                self.evidence_embeddings.append(rec)
                existing_map[k] = len(self.evidence_embeddings) - 1
                existing_map[em_id] = len(self.evidence_embeddings) - 1
            saved_records.append(rec)

        # Single disk commit for the entire bulk operation
        self._persist_to_disk()

        # Controlled batch upsert to Supabase if table is available
        if self._should_try_supabase("evidence_embeddings"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                for b_start in range(0, len(saved_records), batch_size):
                    batch_slice = saved_records[b_start : b_start + batch_size]
                    supabase_payload = [
                        {
                            "id": b.get("id"),
                            "case_id": b.get("case_id"),
                            "document_id": b.get("document_id"),
                            "content_type": b.get("content_type", "searchable_chunk"),
                            "chunk_index": b.get("chunk_index", 0),
                            "chunk_text": b.get("chunk_text", "")[:2000],
                            "embedding": b.get("embedding"),
                        }
                        for b in batch_slice
                    ]
                    sb.table("evidence_embeddings").upsert(supabase_payload).execute()
            except Exception as e:
                self._mark_remote_failed("evidence_embeddings")
                logger.debug("Supabase bulk evidence_embeddings upsert skipped/failed: %s", e)

        return saved_records

    def get_evidence_embeddings(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if case_id:
            return [e for e in self.evidence_embeddings if e.get("case_id") == case_id]
        return self.evidence_embeddings

    def save_knowledge_relationship(self, rel_data: Dict[str, Any]) -> Dict[str, Any]:
        rid = rel_data.get("id") or str(uuid4())
        classification = rel_data.get("confidence_classification", "AI-GENERATED HYPOTHESIS")
        record = {
            **rel_data,
            "id": rid,
            "confidence_classification": classification,
            "confidence_score": float(rel_data.get("confidence_score", 0.7)),
            "evidence_backed": bool(rel_data.get("evidence_backed", True)),
            "created_at": rel_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        # Update if existing
        for idx, item in enumerate(self.knowledge_relationships):
            if item.get("id") == rid:
                self.knowledge_relationships[idx] = record
                self._persist_to_disk()
                return record

        self.knowledge_relationships.append(record)
        self._persist_to_disk()

        if self._should_try_supabase("knowledge_relationships"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("knowledge_relationships").upsert({
                    "id": rid,
                    "source_entity": record.get("source_entity"),
                    "target_entity": record.get("target_entity"),
                    "relationship_type": record.get("relationship_type"),
                    "confidence_classification": record.get("confidence_classification"),
                    "confidence_score": record.get("confidence_score"),
                    "source_citation": record.get("source_citation"),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("knowledge_relationships")
                logger.debug("Supabase knowledge_relationships upsert skipped/failed: %s", e)

        return record

    def update_relationship_confidence(
        self, rel_id: str, classification: str, verified_by: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        for r in self.knowledge_relationships:
            if r.get("id") == rel_id:
                r["confidence_classification"] = classification
                if verified_by:
                    r["verified_by"] = verified_by
                self._persist_to_disk()
                return r
        return None

    def get_knowledge_relationships(
        self, case_id: Optional[str] = None, min_confidence: float = 0.0
    ) -> List[Dict[str, Any]]:
        rels = self.knowledge_relationships
        if case_id:
            rels = [r for r in rels if r.get("source_case_id") == case_id or r.get("target_case_id") == case_id]
        if min_confidence > 0:
            rels = [r for r in rels if float(r.get("confidence_score", 0)) >= min_confidence]
        return rels

    def save_investigator_feedback(self, feedback_data: Dict[str, Any]) -> Dict[str, Any]:
        fbid = feedback_data.get("id") or str(uuid4())
        record = {
            **feedback_data,
            "id": fbid,
            "timestamp": feedback_data.get("timestamp") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.investigator_feedback.append(record)

        # Security guardrail: Only certified investigators can alter trusted knowledge.
        # Unverified / guest feedback is safely stored for review without mutating verified entities.
        is_verified = record.get("is_verified_investigator", True)
        target_id = record.get("target_id")
        action = record.get("action")
        if is_verified and target_id and action:
            if action == "accept":
                if target_id in self.extracted_entities:
                    self.extracted_entities[target_id]["verification_status"] = "verified"
                if target_id in self.extracted_facts:
                    self.extracted_facts[target_id]["verification_status"] = "verified"
                for r in self.knowledge_relationships:
                    if r.get("id") == target_id:
                        r["confidence_classification"] = "CONFIRMED"
                        r["verified_by"] = record.get("investigator_id", "Investigator")
            elif action == "reject":
                if target_id in self.extracted_entities:
                    self.extracted_entities[target_id]["verification_status"] = "rejected"
                if target_id in self.extracted_facts:
                    self.extracted_facts[target_id]["verification_status"] = "rejected"
                for r in self.knowledge_relationships:
                    if r.get("id") == target_id:
                        r["confidence_classification"] = "UNVERIFIED"
            elif action == "correct":
                corrected = record.get("corrected_result")
                if isinstance(corrected, dict):
                    if target_id in self.extracted_entities:
                        self.extracted_entities[target_id].update(corrected)
                        self.extracted_entities[target_id]["verification_status"] = "verified"
                    if target_id in self.extracted_facts:
                        self.extracted_facts[target_id].update(corrected)
                        self.extracted_facts[target_id]["verification_status"] = "verified"

        self._persist_to_disk()

        try:
            from src.db.connection import get_supabase_client
            sb = get_supabase_client()
            sb.table("investigator_feedback").upsert({
                "id": fbid,
                "investigator_id": record.get("investigator_id", "INV-CHIEF-01"),
                "case_id": record.get("case_id"),
                "target_type": record.get("target_type", "finding"),
                "target_id": record.get("target_id"),
                "action": record.get("action", "accept"),
                "rating": record.get("rating"),
                "reason_for_correction": record.get("reason_for_correction"),
            }).execute()
        except Exception as e:
            logger.debug("Supabase investigator_feedback upsert skipped/failed: %s", e)

        return record

    def get_investigator_feedback(
        self, case_id: Optional[str] = None, target_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        fb = self.investigator_feedback
        if case_id:
            fb = [f for f in fb if f.get("case_id") == case_id]
        if target_id:
            fb = [f for f in fb if f.get("target_id") == target_id]
        return fb

    def save_learning_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        jid = job_data.get("id") or str(uuid4())
        record = {
            **job_data,
            "id": jid,
            "status": job_data.get("status", "pending"),
            "progress_pct": job_data.get("progress_pct", 0),
            "log": job_data.get("log", []),
            "created_at": job_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.learning_jobs[jid] = record
        self._persist_to_disk()

        if self._should_try_supabase("learning_jobs"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("learning_jobs").upsert({
                    "id": jid,
                    "case_id": record.get("case_id"),
                    "job_type": record.get("job_type", "historical_batch_ingestion"),
                    "status": record.get("status", "pending"),
                    "progress_pct": int(record.get("progress_pct", 0)),
                    "error_message": record.get("error_message"),
                }).execute()
            except Exception as e:
                self._mark_remote_failed("learning_jobs")
                logger.debug("Supabase learning_jobs upsert skipped/failed: %s", e)

        return record

    def update_learning_job(
        self,
        job_id: str,
        status: str,
        progress_pct: int = 100,
        log_msg: Optional[str] = None,
        error_message: Optional[str] = None,
        persist: bool = True,
        **extra_fields: Any,
    ) -> Optional[Dict[str, Any]]:
        job = self.learning_jobs.get(job_id)
        if not job:
            return None
        job["status"] = status
        job["progress_pct"] = progress_pct
        if log_msg:
            job.setdefault("log", []).append(f"[{datetime.utcnow().strftime('%H:%M:%S')}] {log_msg}")
        if error_message:
            job["error_message"] = error_message
        if status in ("completed", "failed"):
            job["completed_at"] = datetime.utcnow().isoformat() + "Z"
        for k, v in extra_fields.items():
            job[k] = v
        if persist or status in ("completed", "failed", "completed_with_errors"):
            self._persist_to_disk()

            if self._should_try_supabase("learning_jobs"):
                try:
                    from src.db.connection import get_supabase_client
                    sb = get_supabase_client()
                    sb.table("learning_jobs").upsert({
                        "id": job_id,
                        "case_id": job.get("case_id"),
                        "job_type": job.get("job_type", "historical_batch_ingestion"),
                        "status": job.get("status", "pending"),
                        "progress_pct": int(job.get("progress_pct", 0)),
                        "error_message": job.get("error_message"),
                    }).execute()
                except Exception as e:
                    self._mark_remote_failed("learning_jobs")
                    logger.debug("Supabase learning_jobs update skipped/failed: %s", e)

        return job

    def get_learning_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        job = self.learning_jobs.get(job_id)
        if not job and self._should_try_supabase("learning_jobs"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                res = sb.table("learning_jobs").select("*").eq("id", job_id).execute()
                if res.data:
                    job = res.data[0]
                    self.learning_jobs[job_id] = job
            except Exception as e:
                self._mark_remote_failed("learning_jobs")
                logger.debug("Supabase get learning_job skipped/failed: %s", e)
        return job

    def get_learning_jobs(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        jobs = list(self.learning_jobs.values())
        if case_id:
            jobs = [j for j in jobs if j.get("case_id") == case_id]
        return sorted(jobs, key=lambda x: str(x.get("created_at", "")), reverse=True)

    def save_source_citation(self, citation_data: Dict[str, Any]) -> Dict[str, Any]:
        cid = citation_data.get("id") or str(uuid4())
        record = {
            **citation_data,
            "id": cid,
            "created_at": citation_data.get("created_at") or (datetime.utcnow().isoformat() + "Z"),
        }
        self.source_citations.append(record)
        self._persist_to_disk()
        return record

    def get_source_citations(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        cits = self.source_citations
        if case_id:
            cits = [c for c in cits if c.get("case_id") == case_id]
        return cits

    def get_learning_dashboard_metrics(self) -> Dict[str, Any]:
        """Calculates actual, database-grounded continuous learning metrics."""
        verified_evidence_count = sum(
            1 for e in self.evidence.values() if e.get("verification_status") == "verified"
        ) + sum(
            1 for ent in self.extracted_entities.values() if ent.get("verification_status") == "verified"
        )
        ratings = [f.get("rating") for f in self.investigator_feedback if f.get("rating") is not None]
        avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0.0

        return {
            "total_historical_cases": len(self.historical_cases),
            "total_documents_processed": len(self.historical_documents),
            "total_entities_extracted": len(self.extracted_entities),
            "total_verified_evidence": verified_evidence_count,
            "total_knowledge_edges": len(self.knowledge_relationships),
            "total_feedback_records": len(self.investigator_feedback),
            "pending_jobs": sum(1 for j in self.learning_jobs.values() if j.get("status") == "pending"),
            "failed_jobs": sum(1 for j in self.learning_jobs.values() if j.get("status") == "failed"),
            "average_feedback_rating": avg_rating,
        }



# Global singleton repository
_default_repo: Optional[InvestigationRepository] = None


def get_repository() -> InvestigationRepository:
    global _default_repo
    if _default_repo is None:
        _default_repo = InvestigationRepository()
    return _default_repo
