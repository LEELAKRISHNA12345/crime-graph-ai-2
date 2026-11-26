"""
Complete database schema for CrimeGraph AI.

All SQL DDL is defined here as Python string constants so that
migrations, tests, and tooling can reference a single source of truth.

Table creation order respects foreign-key dependencies.
"""

from __future__ import annotations

# ═══════════════════════════════════════════════════════════════════════════
# Extensions
# ═══════════════════════════════════════════════════════════════════════════

ENABLE_EXTENSIONS_SQL = """
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;
"""

# ═══════════════════════════════════════════════════════════════════════════
# Utility functions (triggers)
# ═══════════════════════════════════════════════════════════════════════════

UPDATED_AT_TRIGGER_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION trigger_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

SEARCH_VECTOR_UPDATE_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION update_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector = to_tsvector(
        'english',
        COALESCE(NEW.title, '') || ' ' ||
        COALESCE(NEW.description, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

STATEMENT_SEARCH_VECTOR_UPDATE_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION update_statement_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector = to_tsvector(
        'english',
        COALESCE(NEW.content, '') || ' ' ||
        COALESCE(NEW.summary, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

# ═══════════════════════════════════════════════════════════════════════════
# Custom ENUM types
# ═══════════════════════════════════════════════════════════════════════════

CREATE_ENUMS_SQL = """
DO $$ BEGIN
    -- Case status
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'case_status') THEN
        CREATE TYPE case_status AS ENUM (
            'active', 'historical', 'closed', 'cold'
        );
    END IF;

    -- Person type / role
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'person_type') THEN
        CREATE TYPE person_type AS ENUM (
            'suspect', 'victim', 'witness', 'investigator', 'other'
        );
    END IF;

    -- Verification status
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'verification_status') THEN
        CREATE TYPE verification_status AS ENUM (
            'verified', 'unverified', 'disputed', 'unknown'
        );
    END IF;

    -- Evidence type
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'evidence_type') THEN
        CREATE TYPE evidence_type AS ENUM (
            'physical', 'digital', 'documentary', 'testimonial',
            'forensic', 'financial', 'multimedia'
        );
    END IF;

    -- Time precision
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'time_precision') THEN
        CREATE TYPE time_precision AS ENUM (
            'exact', 'approximate', 'estimated', 'unknown'
        );
    END IF;

    -- Statement type
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'statement_type') THEN
        CREATE TYPE statement_type AS ENUM (
            'written', 'verbal', 'recorded', 'transcribed'
        );
    END IF;

    -- Finding type
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'finding_type') THEN
        CREATE TYPE finding_type AS ENUM (
            'observation', 'conclusion', 'hypothesis',
            'recommendation', 'contradiction', 'gap'
        );
    END IF;

    -- Source type
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'source_type') THEN
        CREATE TYPE source_type AS ENUM (
            'case_file', 'witness_statement', 'forensic_report',
            'digital_record', 'public_record', 'ai_analysis',
            'investigator_note'
        );
    END IF;

    -- Finding source type (human vs AI)
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'finding_source_type') THEN
        CREATE TYPE finding_source_type AS ENUM (
            'human', 'ai', 'hybrid'
        );
    END IF;
END $$;
"""

# ═══════════════════════════════════════════════════════════════════════════
# Table definitions (ordered by FK dependencies)
# ═══════════════════════════════════════════════════════════════════════════

# ── 1. cases ──────────────────────────────────────────────────────────────

CREATE_CASES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS cases (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_number     VARCHAR(64)  NOT NULL UNIQUE,
    title           VARCHAR(512) NOT NULL,
    crime_category  VARCHAR(128) NOT NULL,
    description     TEXT,
    status          case_status  NOT NULL DEFAULT 'active',
    date_occurred   TIMESTAMPTZ,
    date_reported   TIMESTAMPTZ,
    outcome         TEXT,
    version         INTEGER      NOT NULL DEFAULT 1,
    search_vector   TSVECTOR,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cases_search_vector
    ON cases USING GIN (search_vector);

CREATE INDEX IF NOT EXISTS idx_cases_status
    ON cases (status);

CREATE INDEX IF NOT EXISTS idx_cases_crime_category
    ON cases (crime_category);

-- Auto-update updated_at
DROP TRIGGER IF EXISTS trg_cases_updated_at ON cases;
CREATE TRIGGER trg_cases_updated_at
    BEFORE UPDATE ON cases
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

-- Auto-update search_vector
DROP TRIGGER IF EXISTS trg_cases_search_vector ON cases;
CREATE TRIGGER trg_cases_search_vector
    BEFORE INSERT OR UPDATE OF title, description ON cases
    FOR EACH ROW EXECUTE FUNCTION update_search_vector();
"""

# ── 2. case_versions ─────────────────────────────────────────────────────

CREATE_CASE_VERSIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS case_versions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id         UUID         NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    version_number  INTEGER      NOT NULL,
    changes         JSONB        NOT NULL DEFAULT '{}',
    changed_by      VARCHAR(256),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_case_versions_case_id
    ON case_versions (case_id);
"""

# ── 3. persons ────────────────────────────────────────────────────────────

CREATE_PERSONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS persons (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(512) NOT NULL,
    date_of_birth   DATE,
    gender          VARCHAR(32),
    description     TEXT,
    person_type     person_type  NOT NULL DEFAULT 'other',
    metadata        JSONB        NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_persons_name
    ON persons (name);

DROP TRIGGER IF EXISTS trg_persons_updated_at ON persons;
CREATE TRIGGER trg_persons_updated_at
    BEFORE UPDATE ON persons
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();
"""

# ── 4. case_persons ──────────────────────────────────────────────────────

CREATE_CASE_PERSONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS case_persons (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id                 UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    person_id               UUID              NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    role                    person_type       NOT NULL,
    involvement_description TEXT,
    verification_status     verification_status NOT NULL DEFAULT 'unknown',
    created_at              TIMESTAMPTZ       NOT NULL DEFAULT NOW(),

    UNIQUE (case_id, person_id, role)
);

CREATE INDEX IF NOT EXISTS idx_case_persons_case_id
    ON case_persons (case_id);

CREATE INDEX IF NOT EXISTS idx_case_persons_person_id
    ON case_persons (person_id);
"""

# ── 5. locations ─────────────────────────────────────────────────────────

CREATE_LOCATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS locations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name            VARCHAR(512),
    address         VARCHAR(1024),
    city            VARCHAR(256),
    state           VARCHAR(128),
    country         VARCHAR(128),
    latitude        DOUBLE PRECISION,
    longitude       DOUBLE PRECISION,
    location_type   VARCHAR(128),
    metadata        JSONB        NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
"""

# ── 6. case_locations ────────────────────────────────────────────────────

CREATE_CASE_LOCATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS case_locations (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id                 UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    location_id             UUID NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    relevance_description   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_case_locations_case_id
    ON case_locations (case_id);
"""

# ── 7. evidence ──────────────────────────────────────────────────────────

CREATE_EVIDENCE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS evidence (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id             UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_type       evidence_type     NOT NULL,
    title               VARCHAR(512)      NOT NULL,
    description         TEXT,
    verification_status verification_status NOT NULL DEFAULT 'unknown',
    storage_path        TEXT,
    storage_bucket      VARCHAR(256),
    file_type           VARCHAR(64),
    file_size           BIGINT,
    metadata            JSONB             NOT NULL DEFAULT '{}',
    chain_of_custody    JSONB             NOT NULL DEFAULT '[]',
    collected_at        TIMESTAMPTZ,
    collected_by        VARCHAR(256),
    version             INTEGER           NOT NULL DEFAULT 1,
    search_vector       TSVECTOR,
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_evidence_case_id
    ON evidence (case_id);

CREATE INDEX IF NOT EXISTS idx_evidence_search_vector
    ON evidence USING GIN (search_vector);

DROP TRIGGER IF EXISTS trg_evidence_updated_at ON evidence;
CREATE TRIGGER trg_evidence_updated_at
    BEFORE UPDATE ON evidence
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

DROP TRIGGER IF EXISTS trg_evidence_search_vector ON evidence;
CREATE TRIGGER trg_evidence_search_vector
    BEFORE INSERT OR UPDATE OF title, description ON evidence
    FOR EACH ROW EXECUTE FUNCTION update_search_vector();
"""

# ── 8. evidence_versions ─────────────────────────────────────────────────

CREATE_EVIDENCE_VERSIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS evidence_versions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    evidence_id     UUID         NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    version_number  INTEGER      NOT NULL,
    changes         JSONB        NOT NULL DEFAULT '{}',
    changed_by      VARCHAR(256),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_evidence_versions_evidence_id
    ON evidence_versions (evidence_id);
"""

# ── 9. forensic_reports ──────────────────────────────────────────────────

CREATE_FORENSIC_REPORTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS forensic_reports (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    evidence_id         UUID              NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    case_id             UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    report_type         VARCHAR(256)      NOT NULL,
    laboratory          VARCHAR(512),
    examiner            VARCHAR(512),
    findings            TEXT,
    conclusions         TEXT,
    limitations         TEXT,
    methodology         VARCHAR(512),
    report_date         DATE,
    verification_status verification_status NOT NULL DEFAULT 'unknown',
    metadata            JSONB             NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_forensic_reports_case_id
    ON forensic_reports (case_id);

CREATE INDEX IF NOT EXISTS idx_forensic_reports_evidence_id
    ON forensic_reports (evidence_id);
"""

# ── 10. events ────────────────────────────────────────────────────────────

CREATE_EVENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS events (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id             UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    location_id         UUID              REFERENCES locations(id) ON DELETE SET NULL,
    description         TEXT              NOT NULL,
    event_type          VARCHAR(128),
    event_time          TIMESTAMPTZ,
    time_precision      time_precision    NOT NULL DEFAULT 'unknown',
    verification_status verification_status NOT NULL DEFAULT 'unknown',
    source_description  TEXT,
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_case_id
    ON events (case_id);

CREATE INDEX IF NOT EXISTS idx_events_event_time
    ON events (event_time);
"""

# ── 11. statements ───────────────────────────────────────────────────────

CREATE_STATEMENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS statements (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    person_id           UUID              NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    case_id             UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    content             TEXT              NOT NULL,
    summary             TEXT,
    statement_date      TIMESTAMPTZ,
    statement_type      statement_type    NOT NULL DEFAULT 'written',
    verification_status verification_status NOT NULL DEFAULT 'unknown',
    extracted_claims    JSONB             NOT NULL DEFAULT '[]',
    extracted_timeline  JSONB             NOT NULL DEFAULT '[]',
    contradictions      JSONB             NOT NULL DEFAULT '[]',
    original_file_path  TEXT,
    search_vector       TSVECTOR,
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_statements_case_id
    ON statements (case_id);

CREATE INDEX IF NOT EXISTS idx_statements_person_id
    ON statements (person_id);

CREATE INDEX IF NOT EXISTS idx_statements_search_vector
    ON statements USING GIN (search_vector);

DROP TRIGGER IF EXISTS trg_statements_updated_at ON statements;
CREATE TRIGGER trg_statements_updated_at
    BEFORE UPDATE ON statements
    FOR EACH ROW EXECUTE FUNCTION trigger_set_updated_at();

DROP TRIGGER IF EXISTS trg_statements_search_vector ON statements;
CREATE TRIGGER trg_statements_search_vector
    BEFORE INSERT OR UPDATE OF content, summary ON statements
    FOR EACH ROW EXECUTE FUNCTION update_statement_search_vector();
"""

# ── 12. graph_nodes ──────────────────────────────────────────────────────

CREATE_GRAPH_NODES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS graph_nodes (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type VARCHAR(128) NOT NULL,
    entity_id   UUID         NOT NULL,
    label       VARCHAR(512) NOT NULL,
    properties  JSONB        NOT NULL DEFAULT '{}',
    case_id     UUID         REFERENCES cases(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    UNIQUE (entity_type, entity_id)
);

CREATE INDEX IF NOT EXISTS idx_graph_nodes_entity
    ON graph_nodes (entity_type, entity_id);

CREATE INDEX IF NOT EXISTS idx_graph_nodes_case_id
    ON graph_nodes (case_id);
"""

# ── 13. graph_edges ──────────────────────────────────────────────────────

CREATE_GRAPH_EDGES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS graph_edges (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_node_id      UUID              NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    target_node_id      UUID              NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    relationship_type   VARCHAR(256)      NOT NULL,
    description         TEXT,
    confidence          DOUBLE PRECISION  CHECK (confidence >= 0 AND confidence <= 1),
    source_evidence_id  UUID              REFERENCES evidence(id) ON DELETE SET NULL,
    source_description  TEXT,
    verification_status verification_status NOT NULL DEFAULT 'unknown',
    properties          JSONB             NOT NULL DEFAULT '{}',
    case_id             UUID              REFERENCES cases(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_nodes
    ON graph_edges (source_node_id, target_node_id);

CREATE INDEX IF NOT EXISTS idx_graph_edges_case_id
    ON graph_edges (case_id);
"""

# ── 14. investigation_findings ───────────────────────────────────────────

CREATE_INVESTIGATION_FINDINGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS investigation_findings (
    id                          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id                     UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    finding_type                finding_type      NOT NULL,
    title                       VARCHAR(512)      NOT NULL,
    description                 TEXT              NOT NULL,
    supporting_evidence         JSONB             NOT NULL DEFAULT '[]',
    contradicting_evidence      JSONB             NOT NULL DEFAULT '[]',
    confidence                  DOUBLE PRECISION  CHECK (confidence >= 0 AND confidence <= 1),
    uncertainty_description     TEXT,
    alternative_explanations    JSONB             NOT NULL DEFAULT '[]',
    further_verification_required TEXT,
    source_type                 finding_source_type NOT NULL DEFAULT 'ai',
    created_by                  VARCHAR(256),
    created_at                  TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_investigation_findings_case_id
    ON investigation_findings (case_id);
"""

# ── 15. ai_analyses ──────────────────────────────────────────────────────

CREATE_AI_ANALYSES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS ai_analyses (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id             UUID              NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    analysis_type       VARCHAR(256)      NOT NULL,
    prompt_used         TEXT,
    context_provided    TEXT,
    raw_response        TEXT,
    structured_response JSONB,
    model_used          VARCHAR(128),
    model_version       VARCHAR(64),
    token_count_input   INTEGER,
    token_count_output  INTEGER,
    processing_time_ms  INTEGER,
    findings_generated  JSONB             NOT NULL DEFAULT '[]',
    sources_referenced  JSONB             NOT NULL DEFAULT '[]',
    created_at          TIMESTAMPTZ       NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_analyses_case_id
    ON ai_analyses (case_id);
"""

# ── 16. source_references ────────────────────────────────────────────────

CREATE_SOURCE_REFERENCES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS source_references (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type             VARCHAR(128) NOT NULL,
    entity_id               UUID         NOT NULL,
    source_type             source_type  NOT NULL,
    source_description      TEXT,
    source_url              TEXT,
    source_document_path    TEXT,
    page_number             INTEGER,
    reliability_assessment  VARCHAR(128),
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_source_references_entity
    ON source_references (entity_type, entity_id);
"""

# ── 17. embeddings ───────────────────────────────────────────────────────

CREATE_EMBEDDINGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS embeddings (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type  VARCHAR(128) NOT NULL,
    entity_id    UUID         NOT NULL,
    content_hash VARCHAR(128) NOT NULL,
    source_text  TEXT         NOT NULL,
    embedding    vector(768)  NOT NULL,
    model_used   VARCHAR(128) NOT NULL,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_embeddings_entity
    ON embeddings (entity_type, entity_id);

CREATE INDEX IF NOT EXISTS idx_embeddings_content_hash
    ON embeddings (content_hash);
"""

# NOTE: The IVFFlat index requires the table to have data first (for
# clustering).  We create it as a separate statement so it can be run
# after an initial data load.

CREATE_EMBEDDING_VECTOR_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_embeddings_vector
    ON embeddings USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
"""

# ═══════════════════════════════════════════════════════════════════════════
# Module 11 — Continuous Investigation Learning Engine Tables
# ═══════════════════════════════════════════════════════════════════════════

CREATE_HISTORICAL_CASES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS historical_cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_number VARCHAR(100) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    crime_category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    outcome VARCHAR(255) DEFAULT NULL,
    date_occurred TIMESTAMPTZ DEFAULT NULL,
    date_closed TIMESTAMPTZ DEFAULT NULL,
    modus_operandi TEXT DEFAULT NULL,
    legal_jurisdiction VARCHAR(255) DEFAULT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    search_vector TSVECTOR,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_historical_cases_category ON historical_cases(crime_category);
CREATE INDEX IF NOT EXISTS idx_historical_cases_dates ON historical_cases(date_occurred, date_closed);
"""

CREATE_HISTORICAL_DOCUMENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS historical_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES historical_cases(id) ON DELETE CASCADE,
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_size_bytes BIGINT DEFAULT 0,
    sha256_hash VARCHAR(64) NOT NULL,
    storage_path TEXT,
    extracted_text TEXT,
    page_count INT DEFAULT 1,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_historical_docs_case ON historical_documents(case_id);
"""

CREATE_EXTRACTED_ENTITIES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS extracted_entities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES historical_cases(id) ON DELETE CASCADE,
    document_id UUID REFERENCES historical_documents(id) ON DELETE SET NULL,
    entity_type VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(255),
    mention_context TEXT,
    confidence FLOAT DEFAULT 0.85,
    source_citation TEXT,
    page_number INT,
    verification_status VARCHAR(50) DEFAULT 'unverified',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_extracted_entities_case ON extracted_entities(case_id);
"""

CREATE_EXTRACTED_FACTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS extracted_facts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES historical_cases(id) ON DELETE CASCADE,
    document_id UUID REFERENCES historical_documents(id) ON DELETE SET NULL,
    fact_statement TEXT NOT NULL,
    fact_category VARCHAR(100) DEFAULT 'evidence_finding',
    confidence FLOAT DEFAULT 0.8,
    source_citation TEXT,
    page_number INT,
    verification_status VARCHAR(50) DEFAULT 'unverified',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_extracted_facts_case ON extracted_facts(case_id);
"""

CREATE_EVIDENCE_EMBEDDINGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS evidence_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID REFERENCES historical_cases(id) ON DELETE CASCADE,
    document_id UUID REFERENCES historical_documents(id) ON DELETE SET NULL,
    content_type VARCHAR(100) NOT NULL,
    content_text TEXT NOT NULL,
    embedding VECTOR(768),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_evidence_embeddings_case ON evidence_embeddings(case_id);
"""

CREATE_KNOWLEDGE_RELATIONSHIPS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_relationships (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_case_id UUID,
    target_case_id UUID,
    source_entity VARCHAR(255) NOT NULL,
    target_entity VARCHAR(255) NOT NULL,
    relationship_type VARCHAR(100) NOT NULL,
    confidence_classification VARCHAR(50) DEFAULT 'AI-GENERATED HYPOTHESIS',
    confidence_score FLOAT DEFAULT 0.7,
    evidence_backed BOOLEAN DEFAULT TRUE,
    source_citation TEXT,
    notes TEXT,
    verified_by VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_knowledge_rel_entities ON knowledge_relationships(source_entity, target_entity);
"""

CREATE_INVESTIGATOR_FEEDBACK_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS investigator_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    investigator_id VARCHAR(100) NOT NULL,
    case_id UUID NOT NULL,
    target_type VARCHAR(50) NOT NULL,
    target_id VARCHAR(255) NOT NULL,
    action VARCHAR(50) NOT NULL,
    rating INT,
    original_ai_output JSONB,
    corrected_result JSONB,
    reason_for_correction TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_feedback_case ON investigator_feedback(case_id);
"""

CREATE_LEARNING_JOBS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS learning_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID,
    job_type VARCHAR(100) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    progress_pct INT DEFAULT 0,
    error_message TEXT,
    log JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_learning_jobs_status ON learning_jobs(status);
"""

CREATE_SOURCE_CITATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS source_citations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL,
    document_name VARCHAR(255) NOT NULL,
    page_number INT,
    section_title VARCHAR(255),
    excerpt TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_source_citations_case ON source_citations(case_id);
"""

# ═══════════════════════════════════════════════════════════════════════════
# Composite DDL strings
# ═══════════════════════════════════════════════════════════════════════════

_CREATE_STATEMENTS: list[str] = [
    ENABLE_EXTENSIONS_SQL,
    UPDATED_AT_TRIGGER_FUNCTION_SQL,
    SEARCH_VECTOR_UPDATE_FUNCTION_SQL,
    STATEMENT_SEARCH_VECTOR_UPDATE_FUNCTION_SQL,
    CREATE_ENUMS_SQL,
    CREATE_CASES_TABLE_SQL,
    CREATE_CASE_VERSIONS_TABLE_SQL,
    CREATE_PERSONS_TABLE_SQL,
    CREATE_CASE_PERSONS_TABLE_SQL,
    CREATE_LOCATIONS_TABLE_SQL,
    CREATE_CASE_LOCATIONS_TABLE_SQL,
    CREATE_EVIDENCE_TABLE_SQL,
    CREATE_EVIDENCE_VERSIONS_TABLE_SQL,
    CREATE_FORENSIC_REPORTS_TABLE_SQL,
    CREATE_EVENTS_TABLE_SQL,
    CREATE_STATEMENTS_TABLE_SQL,
    CREATE_GRAPH_NODES_TABLE_SQL,
    CREATE_GRAPH_EDGES_TABLE_SQL,
    CREATE_INVESTIGATION_FINDINGS_TABLE_SQL,
    CREATE_AI_ANALYSES_TABLE_SQL,
    CREATE_SOURCE_REFERENCES_TABLE_SQL,
    CREATE_EMBEDDINGS_TABLE_SQL,
    CREATE_HISTORICAL_CASES_TABLE_SQL,
    CREATE_HISTORICAL_DOCUMENTS_TABLE_SQL,
    CREATE_EXTRACTED_ENTITIES_TABLE_SQL,
    CREATE_EXTRACTED_FACTS_TABLE_SQL,
    CREATE_EVIDENCE_EMBEDDINGS_TABLE_SQL,
    CREATE_KNOWLEDGE_RELATIONSHIPS_TABLE_SQL,
    CREATE_INVESTIGATOR_FEEDBACK_TABLE_SQL,
    CREATE_LEARNING_JOBS_TABLE_SQL,
    CREATE_SOURCE_CITATIONS_TABLE_SQL,
]

CREATE_ALL_TABLES_SQL: str = "\n".join(_CREATE_STATEMENTS)
"""Full DDL to create every table (and supporting objects) in FK-safe order."""

# ── Drop in reverse FK order ─────────────────────────────────────────────

DROP_ALL_TABLES_SQL: str = """
DROP TABLE IF EXISTS embeddings            CASCADE;
DROP TABLE IF EXISTS source_references     CASCADE;
DROP TABLE IF EXISTS ai_analyses           CASCADE;
DROP TABLE IF EXISTS investigation_findings CASCADE;
DROP TABLE IF EXISTS graph_edges           CASCADE;
DROP TABLE IF EXISTS graph_nodes           CASCADE;
DROP TABLE IF EXISTS statements            CASCADE;
DROP TABLE IF EXISTS events                CASCADE;
DROP TABLE IF EXISTS forensic_reports      CASCADE;
DROP TABLE IF EXISTS evidence_versions     CASCADE;
DROP TABLE IF EXISTS evidence              CASCADE;
DROP TABLE IF EXISTS case_locations        CASCADE;
DROP TABLE IF EXISTS locations             CASCADE;
DROP TABLE IF EXISTS case_persons          CASCADE;
DROP TABLE IF EXISTS persons               CASCADE;
DROP TABLE IF EXISTS case_versions         CASCADE;
DROP TABLE IF EXISTS cases                 CASCADE;

-- Drop ENUM types
DROP TYPE IF EXISTS finding_source_type CASCADE;
DROP TYPE IF EXISTS source_type         CASCADE;
DROP TYPE IF EXISTS finding_type        CASCADE;
DROP TYPE IF EXISTS statement_type      CASCADE;
DROP TYPE IF EXISTS time_precision      CASCADE;
DROP TYPE IF EXISTS evidence_type       CASCADE;
DROP TYPE IF EXISTS verification_status CASCADE;
DROP TYPE IF EXISTS person_type         CASCADE;
DROP TYPE IF EXISTS case_status         CASCADE;

-- Drop trigger functions
DROP FUNCTION IF EXISTS trigger_set_updated_at()          CASCADE;
DROP FUNCTION IF EXISTS update_search_vector()            CASCADE;
DROP FUNCTION IF EXISTS update_statement_search_vector()  CASCADE;
"""
