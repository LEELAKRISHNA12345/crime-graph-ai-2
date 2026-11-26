-- =====================================================================
-- CRIMEGRAPH AI v2.0 — FULL SUPABASE POSTGRESQL SCHEMA
-- Ready to run directly in the Supabase SQL Editor
-- =====================================================================

-- 1. Enable Required Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Custom ENUM Types
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'case_status') THEN
        CREATE TYPE case_status AS ENUM ('active', 'historical', 'closed', 'cold');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'person_type') THEN
        CREATE TYPE person_type AS ENUM ('suspect', 'victim', 'witness', 'investigator', 'other');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'verification_status') THEN
        CREATE TYPE verification_status AS ENUM ('verified', 'unverified', 'disputed', 'unknown');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'evidence_type') THEN
        CREATE TYPE evidence_type AS ENUM ('physical', 'digital', 'documentary', 'testimonial', 'forensic', 'financial', 'multimedia', 'other');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'relation_type') THEN
        CREATE TYPE relation_type AS ENUM ('associated_with', 'located_at', 'connected_to', 'supported_by', 'contradicts', 'communicated_with', 'owns', 'employed_by', 'observed_at', 'family_member_of', 'suspected_in');
    END IF;
END $$;

-- 3. Core Investigation Tables

-- Cases Table
CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_number VARCHAR(64) UNIQUE NOT NULL,
    title VARCHAR(255) NOT NULL,
    crime_category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    status case_status NOT NULL DEFAULT 'active',
    date_occurred TIMESTAMPTZ,
    date_reported TIMESTAMPTZ DEFAULT NOW(),
    outcome TEXT,
    version INT NOT NULL DEFAULT 1,
    search_vector TSVECTOR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cases_category ON cases(crime_category);
CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);
CREATE INDEX IF NOT EXISTS idx_cases_search_vector ON cases USING GIN(search_vector);

-- Case Versions Table (Audit Trail)
CREATE TABLE IF NOT EXISTS case_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    version_number INT NOT NULL,
    changes JSONB NOT NULL,
    changed_by VARCHAR(128) DEFAULT 'system',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Persons Table
CREATE TABLE IF NOT EXISTS persons (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    date_of_birth DATE,
    gender VARCHAR(32),
    description TEXT,
    person_type person_type NOT NULL DEFAULT 'other',
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Case-Persons Linking Table
CREATE TABLE IF NOT EXISTS case_persons (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    person_id UUID NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    role person_type NOT NULL,
    involvement_description TEXT,
    verification_status verification_status NOT NULL DEFAULT 'unverified',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_case_person_role UNIQUE (case_id, person_id, role)
);

-- Evidence Table
CREATE TABLE IF NOT EXISTS evidence (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_type evidence_type NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    verification_status verification_status NOT NULL DEFAULT 'unverified',
    storage_path TEXT,
    storage_bucket VARCHAR(64),
    file_type VARCHAR(64),
    file_size BIGINT,
    metadata JSONB DEFAULT '{}'::jsonb,
    chain_of_custody JSONB DEFAULT '[]'::jsonb,
    collected_at TIMESTAMPTZ,
    collected_by VARCHAR(128),
    version INT NOT NULL DEFAULT 1,
    search_vector TSVECTOR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence(case_id);
CREATE INDEX IF NOT EXISTS idx_evidence_type ON evidence(evidence_type);
CREATE INDEX IF NOT EXISTS idx_evidence_search_vector ON evidence USING GIN(search_vector);

-- Forensic Reports Table
CREATE TABLE IF NOT EXISTS forensic_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    report_type VARCHAR(64) NOT NULL,
    laboratory VARCHAR(255) NOT NULL,
    examiner VARCHAR(255) NOT NULL,
    findings TEXT NOT NULL,
    conclusions TEXT NOT NULL,
    limitations TEXT,
    methodology VARCHAR(255),
    report_date DATE,
    verification_status verification_status NOT NULL DEFAULT 'verified',
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Locations Table
CREATE TABLE IF NOT EXISTS locations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    address TEXT,
    city VARCHAR(100),
    state VARCHAR(100),
    country VARCHAR(100) DEFAULT 'USA',
    latitude FLOAT8,
    longitude FLOAT8,
    location_type VARCHAR(64),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Events & Timeline Table
CREATE TABLE IF NOT EXISTS events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    location_id UUID REFERENCES locations(id) ON DELETE SET NULL,
    description TEXT NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    time_precision VARCHAR(32) DEFAULT 'exact',
    verification_status verification_status NOT NULL DEFAULT 'unverified',
    source_description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_case_time ON events(case_id, event_time);

-- Statements Table
CREATE TABLE IF NOT EXISTS statements (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    person_id UUID NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    summary TEXT,
    statement_date TIMESTAMPTZ,
    statement_type VARCHAR(32) DEFAULT 'recorded',
    verification_status verification_status NOT NULL DEFAULT 'unverified',
    extracted_claims JSONB DEFAULT '[]'::jsonb,
    extracted_timeline JSONB DEFAULT '[]'::jsonb,
    contradictions JSONB DEFAULT '[]'::jsonb,
    original_file_path TEXT,
    search_vector TSVECTOR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Knowledge Graph Nodes Table
CREATE TABLE IF NOT EXISTS graph_nodes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID,
    label VARCHAR(255) NOT NULL,
    properties JSONB DEFAULT '{}'::jsonb,
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_graph_node UNIQUE (entity_type, entity_id)
);

-- Knowledge Graph Edges Table (Mandatory Source Attribution)
CREATE TABLE IF NOT EXISTS graph_edges (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_node_id UUID NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    target_node_id UUID NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    relation_type relation_type NOT NULL,
    description TEXT,
    confidence FLOAT4 NOT NULL DEFAULT 0.8 CHECK (confidence >= 0.0 AND confidence <= 1.0),
    source_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    source_description TEXT NOT NULL,
    verification_status verification_status NOT NULL DEFAULT 'verified',
    properties JSONB DEFAULT '{}'::jsonb,
    case_id UUID REFERENCES cases(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_endpoints ON graph_edges(source_node_id, target_node_id);

-- Investigation Findings Table
CREATE TABLE IF NOT EXISTS investigation_findings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    finding_type VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    supporting_evidence JSONB DEFAULT '[]'::jsonb,
    contradicting_evidence JSONB DEFAULT '[]'::jsonb,
    confidence FLOAT4 NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    uncertainty_description TEXT,
    alternative_explanations JSONB DEFAULT '[]'::jsonb,
    further_verification_required TEXT,
    source_type VARCHAR(32) DEFAULT 'ai',
    created_by VARCHAR(128) DEFAULT 'CrimeGraph AI Core',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- AI Analysis Audit Table
CREATE TABLE IF NOT EXISTS ai_analyses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    analysis_type VARCHAR(64) NOT NULL,
    prompt_used TEXT NOT NULL,
    context_provided TEXT,
    raw_response TEXT NOT NULL,
    structured_response JSONB NOT NULL,
    model_used VARCHAR(64) NOT NULL,
    model_version VARCHAR(32),
    token_count_input INT,
    token_count_output INT,
    processing_time_ms INT,
    findings_generated JSONB DEFAULT '[]'::jsonb,
    sources_referenced JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Source References Table
CREATE TABLE IF NOT EXISTS source_references (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    source_type VARCHAR(64) NOT NULL,
    source_description TEXT NOT NULL,
    source_url TEXT,
    source_document_path TEXT,
    page_number INT,
    reliability_assessment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Embeddings Table (pgvector 768 dimensions for Gemini / nomic-embed)
CREATE TABLE IF NOT EXISTS embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type VARCHAR(64) NOT NULL,
    entity_id UUID NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    source_text TEXT NOT NULL,
    embedding VECTOR(768) NOT NULL,
    model_used VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_embedding_hash UNIQUE (entity_type, entity_id, content_hash)
);

CREATE INDEX IF NOT EXISTS idx_embeddings_entity ON embeddings(entity_type, entity_id);
-- IVFFlat vector index using cosine similarity:
-- (Requires data to build clusters, created conditionally)
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'idx_embeddings_vector_cosine') THEN
        CREATE INDEX idx_embeddings_vector_cosine ON embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
    END IF;
EXCEPTION WHEN OTHERS THEN
    -- If table is empty, ivfflat will be created later when populated
    RAISE NOTICE 'Vector index creation deferred until table is populated.';
END $$;

-- 5. Automatic Full-Text Search Triggers
CREATE OR REPLACE FUNCTION trigger_update_case_search_vector() RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector = to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.description, ''));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_case_search_vector ON cases;
CREATE TRIGGER trg_case_search_vector BEFORE INSERT OR UPDATE ON cases
FOR EACH ROW EXECUTE FUNCTION trigger_update_case_search_vector();
