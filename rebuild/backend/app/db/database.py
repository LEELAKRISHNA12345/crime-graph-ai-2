"""
CrimeGraph AI Rebuild (Version 2)
Unified Relational Database Manager (Supabase PostgreSQL / SQLite Engine).
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from rebuild.backend.app.core.config import get_settings

logger = logging.getLogger("crimegraph.db")


class DatabaseManager:
    """
    Unified Database Manager providing transactional relational persistence
    with automatic table initialization, audit trails, and health diagnostics.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.settings = get_settings()
        self.db_path = db_path or self.settings.LOCAL_DB_PATH
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self.supabase_client = None
        self._init_supabase()
        self.init_db()

    def _init_supabase(self):
        """Attempt initializing Supabase client if credentials are configured."""
        if self.settings.SUPABASE_URL and self.settings.SUPABASE_ANON_KEY:
            try:
                from supabase import create_client
                self.supabase_client = create_client(
                    self.settings.SUPABASE_URL,
                    self.settings.SUPABASE_ANON_KEY
                )
                logger.info("Supabase client successfully initialized.")
            except Exception as e:
                logger.warning(f"Supabase initialization skipped or failed: {e}")

    def get_connection(self) -> sqlite3.Connection:
        """Returns SQLite connection with dict row factory and foreign keys enabled."""
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self):
        """Creates tables, triggers, and indexes if they do not exist."""
        conn = self.get_connection()
        cur = conn.cursor()

        # 1. Cases Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS cases (
                id TEXT PRIMARY KEY,
                case_number TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                incident_type TEXT,
                incident_date TEXT,
                status TEXT DEFAULT 'active',
                lead_investigator_name TEXT NOT NULL,
                organization_name TEXT DEFAULT 'Metropolitan CID',
                priority TEXT DEFAULT 'medium',
                closed_reason TEXT,
                closed_at TEXT,
                reopened_at TEXT,
                reopened_reason TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 2. Evidence Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS evidence (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                evidence_number TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                mime_type TEXT NOT NULL,
                file_hash_sha256 TEXT NOT NULL,
                source_type TEXT NOT NULL,
                chain_of_custody_officer TEXT NOT NULL,
                collection_date TEXT,
                processing_status TEXT DEFAULT 'pending',
                ocr_extracted_text TEXT,
                extracted_metadata TEXT DEFAULT '{}',
                is_duplicate INTEGER DEFAULT 0,
                duplicate_of_id TEXT,
                uploaded_by TEXT DEFAULT 'Lead Investigator',
                created_at TEXT NOT NULL,
                processed_at TEXT,
                UNIQUE(case_id, file_hash_sha256)
            );
        """)

        # 3. Entities Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                neo4j_id TEXT,
                name TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                sub_category TEXT,
                alias_names TEXT DEFAULT '[]',
                identifiers TEXT DEFAULT '{}',
                provisional_status TEXT DEFAULT 'provisional',
                confidence_score REAL DEFAULT 0.5,
                primary_evidence_id TEXT,
                source_citation TEXT,
                notes TEXT,
                is_human_reviewed INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 4. Relationships Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS relationships (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                source_entity_id TEXT NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                target_entity_id TEXT NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                relationship_type TEXT NOT NULL,
                description TEXT NOT NULL,
                supporting_evidence_ids TEXT DEFAULT '[]',
                citation_details TEXT NOT NULL,
                verification_status TEXT DEFAULT 'provisional',
                confidence_score REAL DEFAULT 0.5,
                start_time TEXT,
                end_time TEXT,
                is_human_reviewed INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 5. Timeline Events Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS timeline_events (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                event_timestamp TEXT NOT NULL,
                is_timestamp_estimated INTEGER DEFAULT 0,
                time_window_start TEXT,
                time_window_end TEXT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT,
                related_entity_ids TEXT DEFAULT '[]',
                supporting_evidence_id TEXT,
                verification_status TEXT DEFAULT 'supported',
                confidence_score REAL DEFAULT 0.7,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 6. Contradictions Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS contradictions (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                contradiction_type TEXT NOT NULL,
                severity TEXT DEFAULT 'medium',
                status TEXT DEFAULT 'detected',
                description TEXT NOT NULL,
                involved_entity_ids TEXT DEFAULT '[]',
                involved_evidence_ids TEXT DEFAULT '[]',
                first_claim_statement TEXT NOT NULL,
                first_claim_evidence_id TEXT,
                conflicting_claim_statement TEXT NOT NULL,
                conflicting_claim_evidence_id TEXT,
                resolution_notes TEXT,
                resolved_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # 7. Competing Hypotheses Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS hypotheses (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                hypothesis_type TEXT NOT NULL,
                description TEXT NOT NULL,
                probability_rating TEXT DEFAULT 'plausible',
                supporting_evidence_ids TEXT DEFAULT '[]',
                disconfirming_evidence_ids TEXT DEFAULT '[]',
                supporting_points TEXT DEFAULT '[]',
                disconfirming_points TEXT DEFAULT '[]',
                created_at TEXT NOT NULL
            );
        """)

        # 8. Analysis History Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                trigger_type TEXT NOT NULL,
                trigger_source_evidence_id TEXT,
                previous_findings_snapshot TEXT DEFAULT '{}',
                new_findings_snapshot TEXT DEFAULT '{}',
                deltas_detected TEXT DEFAULT '{}',
                reassessed_entities_count INTEGER DEFAULT 0,
                reassessed_relationships_count INTEGER DEFAULT 0,
                new_contradictions_count INTEGER DEFAULT 0,
                super_brain_reasoning_summary TEXT,
                executed_by TEXT DEFAULT 'SuperBrain Engine',
                created_at TEXT NOT NULL
            );
        """)

        # 9. Investigation Summaries Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS investigation_summaries (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                version INTEGER NOT NULL DEFAULT 1,
                case_background TEXT NOT NULL,
                incident_overview TEXT NOT NULL,
                case_identification_number TEXT NOT NULL,
                lead_investigator_name TEXT NOT NULL,
                start_date TEXT NOT NULL,
                completion_date TEXT NOT NULL,
                closure_date TEXT,
                closure_reason TEXT NOT NULL,
                investigation_steps TEXT DEFAULT '[]',
                evidence_collected_summary TEXT DEFAULT '[]',
                key_evidentiary_findings TEXT DEFAULT '[]',
                identified_network_summary TEXT DEFAULT '{}',
                chronological_narrative TEXT NOT NULL,
                contradictions_summary TEXT NOT NULL,
                how_contradictions_addressed TEXT NOT NULL,
                evidentiary_contribution_summary TEXT NOT NULL,
                case_resolution_status TEXT NOT NULL,
                final_investigation_outcome TEXT NOT NULL,
                remaining_uncertainties TEXT NOT NULL,
                full_narrative_markdown TEXT NOT NULL,
                pdf_report_path TEXT,
                is_final INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
        """)

        # 10. Audit Logs Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                case_id TEXT,
                user_id TEXT,
                action TEXT NOT NULL,
                entity_affected TEXT NOT NULL,
                record_id TEXT,
                previous_state TEXT DEFAULT '{}',
                new_state TEXT DEFAULT '{}',
                ip_address TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 11. Processing Jobs Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS processing_jobs (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
                job_type TEXT NOT NULL,
                processor_type TEXT DEFAULT 'document_processor',
                status TEXT DEFAULT 'pending',
                processing_version TEXT DEFAULT '2.1-unified',
                retry_count INTEGER DEFAULT 0,
                input_file_name TEXT,
                input_file_size INTEGER,
                findings_count INTEGER DEFAULT 0,
                started_at TEXT,
                completed_at TEXT,
                error_message TEXT,
                error_details TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 12. Evidence Findings Table (Unified Evidence Processor Output)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS evidence_findings (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
                processing_job_id TEXT,
                processor_type TEXT DEFAULT 'document_processor',
                finding_type TEXT NOT NULL,
                extracted_value TEXT NOT NULL,
                normalized_value TEXT NOT NULL,
                original_text TEXT NOT NULL,
                source_location TEXT,
                source_location_type TEXT NOT NULL,
                source_location_ref TEXT NOT NULL,
                start_timestamp TEXT,
                end_timestamp TEXT,
                page_number INTEGER,
                frame_reference TEXT,
                timestamp_offset_seconds REAL,
                row_number INTEGER,
                column_name TEXT,
                bounding_box TEXT DEFAULT '{}',
                file_reference TEXT,
                processing_method TEXT NOT NULL,
                processing_version TEXT DEFAULT '2.1-unified',
                extraction_status TEXT DEFAULT 'success',
                traceability_status TEXT DEFAULT 'complete',
                review_status TEXT DEFAULT 'provisional',
                normalization_status TEXT DEFAULT 'normalized',
                extraction_confidence REAL DEFAULT 0.8,
                verification_status TEXT DEFAULT 'provisional',
                investigator_notes TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 13. Evidence Reviews Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS evidence_reviews (
                id TEXT PRIMARY KEY,
                finding_id TEXT NOT NULL REFERENCES evidence_findings(id) ON DELETE CASCADE,
                evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                reviewer_name TEXT NOT NULL,
                badge_number TEXT NOT NULL,
                review_action TEXT NOT NULL,
                original_value TEXT NOT NULL,
                reviewed_value TEXT,
                reason TEXT,
                reviewed_at TEXT NOT NULL
            );
        """)

        # 14. Evidence Correlations Table (Feature 5: Cross-Evidence Intelligence)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS evidence_correlations (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                primary_finding_id TEXT,
                correlated_finding_id TEXT,
                primary_evidence_id TEXT,
                correlated_evidence_id TEXT,
                correlation_type TEXT NOT NULL,
                explanation TEXT NOT NULL,
                confidence_score REAL DEFAULT 0.75,
                supporting_source_refs TEXT DEFAULT '[]',
                contradicting_source_refs TEXT DEFAULT '[]',
                review_status TEXT DEFAULT 'candidate',
                analysis_version TEXT DEFAULT '2.1',
                created_at TEXT NOT NULL
            );
        """)

        # 15. AI Structured Extractions Table (Feature 4)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ai_extractions (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                evidence_id TEXT NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
                finding_id TEXT REFERENCES evidence_findings(id) ON DELETE SET NULL,
                entity_or_event_type TEXT NOT NULL,
                extracted_text TEXT NOT NULL,
                normalized_value TEXT NOT NULL,
                source_location TEXT NOT NULL,
                source_location_type TEXT NOT NULL,
                source_location_ref TEXT NOT NULL,
                page_number INTEGER,
                timestamp_offset_seconds REAL,
                start_timestamp TEXT,
                end_timestamp TEXT,
                extraction_method TEXT NOT NULL,
                model_name TEXT DEFAULT 'gemini-2.5-flash',
                model_version TEXT DEFAULT '1.0',
                extraction_timestamp TEXT NOT NULL,
                uncertainty_information TEXT DEFAULT '{}',
                review_status TEXT DEFAULT 'provisional',
                speaker_attribution TEXT,
                is_allegation INTEGER DEFAULT 0,
                participants TEXT DEFAULT '[]',
                raw_model_response TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 16. External Intelligence Connectors Table (Feature 5.1-5.4)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_connectors (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                connector_type TEXT NOT NULL,
                provider_name TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'active',
                base_url TEXT,
                api_version TEXT DEFAULT '1.0',
                rate_limit_per_minute INTEGER DEFAULT 60,
                supported_queries TEXT DEFAULT '["name", "organization", "vehicle", "location", "phone"]',
                is_enabled INTEGER DEFAULT 1,
                last_ping_at TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 17. External Intelligence Searches Audit Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_searches (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                investigator_id TEXT NOT NULL,
                connector_id TEXT NOT NULL REFERENCES external_connectors(id),
                query_type TEXT NOT NULL,
                query_value TEXT NOT NULL,
                query_parameters TEXT DEFAULT '{}',
                status TEXT DEFAULT 'completed',
                results_count INTEGER DEFAULT 0,
                latency_ms REAL DEFAULT 0.0,
                error_message TEXT,
                created_at TEXT NOT NULL
            );
        """)

        # 18. External Intelligence Records Table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_records (
                id TEXT PRIMARY KEY,
                search_id TEXT REFERENCES external_searches(id) ON DELETE SET NULL,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                connector_id TEXT NOT NULL REFERENCES external_connectors(id),
                external_record_id TEXT,
                record_type TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                content_snippet TEXT,
                raw_payload TEXT DEFAULT '{}',
                source_url TEXT,
                source_title TEXT,
                publication_date TEXT,
                retrieval_date TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                confidence_score REAL DEFAULT 0.70,
                is_imported_to_evidence INTEGER DEFAULT 0,
                imported_evidence_id TEXT REFERENCES evidence(id) ON DELETE SET NULL,
                review_status TEXT DEFAULT 'candidate',
                reviewer_notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # Indexes
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cases_case_number ON cases(case_number);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_evidence_case_id ON evidence(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_evidence_hash ON evidence(file_hash_sha256);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_entities_case_id ON entities(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_relationships_case_id ON relationships(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_timeline_case_id ON timeline_events(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_contradictions_case_id ON contradictions(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_hypotheses_case_id ON hypotheses(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_audit_case_id ON audit_logs(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_findings_case ON evidence_findings(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_findings_evidence ON evidence_findings(evidence_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_findings_type ON evidence_findings(finding_type);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_correlations_case ON evidence_correlations(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_jobs_evidence ON processing_jobs(evidence_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_extractions_case ON ai_extractions(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_extractions_evidence ON ai_extractions(evidence_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_extractions_type ON ai_extractions(entity_or_event_type);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ext_records_case ON external_records(case_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ext_records_connector ON external_records(connector_id);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_ext_searches_case ON external_searches(case_id);")

        # Schema migrations for existing databases
        self._migrate_existing_schema(cur)

        conn.commit()
        conn.close()
        logger.info(f"Database schema initialized successfully at {self.db_path}")

    def _migrate_existing_schema(self, cur: sqlite3.Cursor):
        """Idempotently adds missing columns to existing SQLite tables."""
        # Check processing_jobs columns
        cur.execute("PRAGMA table_info(processing_jobs);")
        job_cols = {row["name"] for row in cur.fetchall()}
        jobs_migrations = [
            ("processor_type", "TEXT DEFAULT 'document_processor'"),
            ("processing_version", "TEXT DEFAULT '2.1-unified'"),
            ("retry_count", "INTEGER DEFAULT 0"),
            ("input_file_name", "TEXT"),
            ("input_file_size", "INTEGER"),
            ("findings_count", "INTEGER DEFAULT 0"),
            ("error_details", "TEXT"),
        ]
        for col_name, col_def in jobs_migrations:
            if col_name not in job_cols:
                cur.execute(f"ALTER TABLE processing_jobs ADD COLUMN {col_name} {col_def};")

        # Check evidence_findings columns
        cur.execute("PRAGMA table_info(evidence_findings);")
        finding_cols = {row["name"] for row in cur.fetchall()}
        finding_migrations = [
            ("processing_job_id", "TEXT"),
            ("processor_type", "TEXT DEFAULT 'document_processor'"),
            ("source_location", "TEXT"),
            ("start_timestamp", "TEXT"),
            ("end_timestamp", "TEXT"),
            ("frame_reference", "TEXT"),
            ("file_reference", "TEXT"),
            ("extraction_status", "TEXT DEFAULT 'success'"),
            ("traceability_status", "TEXT DEFAULT 'complete'"),
            ("review_status", "TEXT DEFAULT 'provisional'"),
            ("normalization_status", "TEXT DEFAULT 'normalized'"),
        ]
        for col_name, col_def in finding_migrations:
            if col_name not in finding_cols:
                cur.execute(f"ALTER TABLE evidence_findings ADD COLUMN {col_name} {col_def};")

        # Repair legacy records where extraction_status was incorrectly marked 'untraceable'
        cur.execute("""
            UPDATE evidence_findings
            SET extraction_status = 'success', traceability_status = 'missing'
            WHERE extraction_status = 'untraceable';
        """)

        # Check evidence_correlations columns (Feature 5)
        cur.execute("PRAGMA table_info(evidence_correlations);")
        corr_cols = {row["name"] for row in cur.fetchall()}
        corr_migrations = [
            ("primary_evidence_id", "TEXT"),
            ("correlated_evidence_id", "TEXT"),
            ("supporting_source_refs", "TEXT DEFAULT '[]'"),
            ("contradicting_source_refs", "TEXT DEFAULT '[]'"),
            ("review_status", "TEXT DEFAULT 'candidate'"),
            ("analysis_version", "TEXT DEFAULT '2.1'"),
        ]
        for col_name, col_def in corr_migrations:
            if col_name not in corr_cols:
                cur.execute(f"ALTER TABLE evidence_correlations ADD COLUMN {col_name} {col_def};")

        # Feature 5.1-5.4 External Intelligence Connectors Tables
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_connectors (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                connector_type TEXT NOT NULL,
                provider_name TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'active',
                base_url TEXT,
                api_version TEXT DEFAULT '1.0',
                rate_limit_per_minute INTEGER DEFAULT 60,
                supported_queries TEXT DEFAULT '["name", "organization", "vehicle", "location", "phone"]',
                is_enabled INTEGER DEFAULT 1,
                last_ping_at TEXT,
                created_at TEXT NOT NULL
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_searches (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                investigator_id TEXT NOT NULL,
                connector_id TEXT NOT NULL REFERENCES external_connectors(id),
                query_type TEXT NOT NULL,
                query_value TEXT NOT NULL,
                query_parameters TEXT DEFAULT '{}',
                status TEXT DEFAULT 'completed',
                results_count INTEGER DEFAULT 0,
                latency_ms REAL DEFAULT 0.0,
                error_message TEXT,
                created_at TEXT NOT NULL
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS external_records (
                id TEXT PRIMARY KEY,
                search_id TEXT REFERENCES external_searches(id) ON DELETE SET NULL,
                case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                connector_id TEXT NOT NULL REFERENCES external_connectors(id),
                external_record_id TEXT,
                record_type TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                content_snippet TEXT,
                raw_payload TEXT DEFAULT '{}',
                source_url TEXT,
                source_title TEXT,
                publication_date TEXT,
                retrieval_date TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                confidence_score REAL DEFAULT 0.70,
                is_imported_to_evidence INTEGER DEFAULT 0,
                imported_evidence_id TEXT REFERENCES evidence(id) ON DELETE SET NULL,
                review_status TEXT DEFAULT 'candidate',
                reviewer_notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

    def check_health(self) -> Dict[str, Any]:
        """Perform database health check and return diagnostics."""
        try:
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT count(*) as count FROM cases")
            cases_count = cur.fetchone()["count"]
            cur.execute("SELECT count(*) as count FROM evidence")
            evidence_count = cur.fetchone()["count"]
            conn.close()

            supabase_status = "connected" if self.supabase_client else "not_configured"
            return {
                "status": "healthy",
                "engine": "sqlite_relational_engine",
                "database_file": str(self.db_path),
                "supabase_integration": supabase_status,
                "counts": {
                    "cases": cases_count,
                    "evidence": evidence_count,
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }


# Singleton database instance
db_manager = DatabaseManager()


def get_db() -> DatabaseManager:
    return db_manager
