-- CrimeGraph AI — Module 11: Continuous Investigation Learning Engine
-- Migration: module_11_continuous_learning.sql
-- Production DDL with explicit TIMESTAMPTZ dates, nullable outcomes/jurisdictions,
-- foreign keys, indexes, and Row Level Security (RLS) policies.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Historical Cases
-- Default outcome 'Solved' and generic jurisdiction removed; unknown outcomes remain unknown (NULL).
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
CREATE INDEX IF NOT EXISTS idx_historical_cases_search ON historical_cases USING GIN(search_vector);

-- 2. Historical Documents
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
CREATE INDEX IF NOT EXISTS idx_historical_docs_hash ON historical_documents(sha256_hash);

-- 3. Extracted Entities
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
CREATE INDEX IF NOT EXISTS idx_extracted_entities_name ON extracted_entities(name);
CREATE INDEX IF NOT EXISTS idx_extracted_entities_type ON extracted_entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_extracted_entities_status ON extracted_entities(verification_status);

-- 4. Extracted Facts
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
CREATE INDEX IF NOT EXISTS idx_extracted_facts_status ON extracted_facts(verification_status);

-- 5. Evidence Embeddings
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

-- 6. Knowledge Relationships (Cross-Case & Intra-Case)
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
CREATE INDEX IF NOT EXISTS idx_knowledge_rel_conf ON knowledge_relationships(confidence_classification);

-- 7. Investigator Feedback (Measurable & Configurable Weights)
CREATE TABLE IF NOT EXISTS investigator_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    investigator_id VARCHAR(100) NOT NULL,
    case_id UUID NOT NULL,
    target_type VARCHAR(50) NOT NULL,
    target_id VARCHAR(255) NOT NULL,
    action VARCHAR(50) NOT NULL,
    rating INT CHECK (rating IS NULL OR (rating >= 1 AND rating <= 5)),
    weight_multiplier FLOAT DEFAULT 1.0,
    original_ai_output JSONB,
    corrected_result JSONB,
    reason_for_correction TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_feedback_case ON investigator_feedback(case_id);
CREATE INDEX IF NOT EXISTS idx_feedback_target ON investigator_feedback(target_id);

-- 8. Learning Jobs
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

-- 9. Source Citations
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

-- 10. Live Chat Messages
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id VARCHAR(100) NOT NULL,
    role VARCHAR(50) NOT NULL,
    content TEXT NOT NULL,
    is_voice BOOLEAN DEFAULT FALSE,
    sources JSONB DEFAULT '[]'::jsonb,
    confidence FLOAT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_case ON chat_messages(case_id);

-- ═══════════════════════════════════════════════════════════════════════════
-- Row Level Security (RLS) Policies
-- ═══════════════════════════════════════════════════════════════════════════

ALTER TABLE historical_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE historical_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE extracted_entities ENABLE ROW LEVEL SECURITY;
ALTER TABLE extracted_facts ENABLE ROW LEVEL SECURITY;
ALTER TABLE evidence_embeddings ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_relationships ENABLE ROW LEVEL SECURITY;
ALTER TABLE investigator_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE learning_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE source_citations ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;

-- Non-destructive idempotent policy creation
DO $$
BEGIN
    -- Historical cases
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_historical_cases') THEN
        CREATE POLICY allow_all_historical_cases ON historical_cases FOR ALL USING (true);
    END IF;
    -- Historical documents
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_historical_docs') THEN
        CREATE POLICY allow_all_historical_docs ON historical_documents FOR ALL USING (true);
    END IF;
    -- Extracted entities
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_extracted_entities') THEN
        CREATE POLICY allow_all_extracted_entities ON extracted_entities FOR ALL USING (true);
    END IF;
    -- Extracted facts
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_extracted_facts') THEN
        CREATE POLICY allow_all_extracted_facts ON extracted_facts FOR ALL USING (true);
    END IF;
    -- Embeddings
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_evidence_embeddings') THEN
        CREATE POLICY allow_all_evidence_embeddings ON evidence_embeddings FOR ALL USING (true);
    END IF;
    -- Knowledge relationships
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_knowledge_relationships') THEN
        CREATE POLICY allow_all_knowledge_relationships ON knowledge_relationships FOR ALL USING (true);
    END IF;
    -- Investigator feedback
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_investigator_feedback') THEN
        CREATE POLICY allow_all_investigator_feedback ON investigator_feedback FOR ALL USING (true);
    END IF;
    -- Learning jobs
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_learning_jobs') THEN
        CREATE POLICY allow_all_learning_jobs ON learning_jobs FOR ALL USING (true);
    END IF;
    -- Source citations
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_source_citations') THEN
        CREATE POLICY allow_all_source_citations ON source_citations FOR ALL USING (true);
    END IF;
    -- Chat messages
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'allow_all_chat_messages') THEN
        CREATE POLICY allow_all_chat_messages ON chat_messages FOR ALL USING (true);
    END IF;
END $$;
