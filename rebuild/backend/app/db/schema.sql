-- CrimeGraph AI Rebuild (Version 2)
-- Supabase / PostgreSQL Schema Definition

-- Enable pgvector if available
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Organizations
CREATE TABLE IF NOT EXISTS organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    jurisdiction VARCHAR(255),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Users / Investigators
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    badge_number VARCHAR(100) UNIQUE NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    role VARCHAR(50) DEFAULT 'investigator', -- lead_investigator, investigator, forensic_analyst, supervisor, auditor
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Cases
CREATE TABLE IF NOT EXISTS cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_number VARCHAR(100) UNIQUE NOT NULL,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    incident_type VARCHAR(100),
    incident_date TIMESTAMPTZ,
    status VARCHAR(50) DEFAULT 'active', -- active, completed, closed, reopened
    lead_investigator_id UUID REFERENCES users(id) ON DELETE SET NULL,
    lead_investigator_name VARCHAR(255),
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    priority VARCHAR(50) DEFAULT 'medium', -- low, medium, high, critical
    closed_reason TEXT,
    closed_at TIMESTAMPTZ,
    reopened_at TIMESTAMPTZ,
    reopened_reason TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Evidence Metadata
CREATE TABLE IF NOT EXISTS evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_number VARCHAR(100) NOT NULL,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    file_name VARCHAR(500) NOT NULL,
    file_path VARCHAR(1000) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_hash_sha256 CHAR(64) NOT NULL,
    storage_bucket VARCHAR(100) DEFAULT 'evidence_vault',
    source_type VARCHAR(100) NOT NULL, -- cctv, witness_statement, forensic_dna, digital_cdr, financial_record, document, physical
    chain_of_custody_officer VARCHAR(255) NOT NULL,
    collection_date TIMESTAMPTZ,
    processing_status VARCHAR(50) DEFAULT 'pending', -- pending, processing, processed, failed, verified
    ocr_extracted_text TEXT,
    extracted_metadata JSONB DEFAULT '{}'::jsonb,
    is_duplicate BOOLEAN DEFAULT FALSE,
    duplicate_of_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    CONSTRAINT uq_case_file_hash UNIQUE (case_id, file_hash_sha256)
);

-- 5. Extracted Entities
CREATE TABLE IF NOT EXISTS entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    neo4j_id VARCHAR(100),
    name VARCHAR(500) NOT NULL,
    entity_type VARCHAR(100) NOT NULL, -- person, location, vehicle, organization, weapon, digital_device, event
    sub_category VARCHAR(100), -- suspect, witness, victim, person_of_interest, officer, unknown
    alias_names JSONB DEFAULT '[]'::jsonb,
    identifiers JSONB DEFAULT '{}'::jsonb, -- national_id, phone, plate_number, dna_profile
    provisional_status VARCHAR(50) DEFAULT 'provisional', -- verified, supported, provisional, contradicted, uncertain
    confidence_score FLOAT DEFAULT 0.5,
    primary_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    source_citation TEXT,
    notes TEXT,
    is_human_reviewed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Relationships
CREATE TABLE IF NOT EXISTS relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    source_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    target_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    relationship_type VARCHAR(100) NOT NULL, -- ASSOCIATED_WITH, COMMUNICATED_WITH, PRESENT_AT, OWNS, EMPLOYED_BY, SIGHTED_WITH, CONFLICTS_WITH
    description TEXT NOT NULL,
    supporting_evidence_ids JSONB DEFAULT '[]'::jsonb,
    citation_details TEXT NOT NULL,
    verification_status VARCHAR(50) DEFAULT 'provisional', -- verified, supported, provisional, contradicted, uncertain
    confidence_score FLOAT DEFAULT 0.5,
    start_time TIMESTAMPTZ,
    end_time TIMESTAMPTZ,
    is_human_reviewed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. Timeline Events
CREATE TABLE IF NOT EXISTS timeline_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    event_timestamp TIMESTAMPTZ NOT NULL,
    is_timestamp_estimated BOOLEAN DEFAULT FALSE,
    time_window_start TIMESTAMPTZ,
    time_window_end TIMESTAMPTZ,
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    location VARCHAR(500),
    related_entity_ids JSONB DEFAULT '[]'::jsonb,
    supporting_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    verification_status VARCHAR(50) DEFAULT 'supported', -- verified, supported, provisional, disputed
    confidence_score FLOAT DEFAULT 0.7,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. Contradictions & Discrepancies
CREATE TABLE IF NOT EXISTS contradictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    contradiction_type VARCHAR(100) NOT NULL, -- direct_statement_clash, alibi_mismatch, timestamp_discrepancy, physical_impossibility, unverified_claim
    severity VARCHAR(50) DEFAULT 'medium', -- low, medium, high, critical
    status VARCHAR(50) DEFAULT 'detected', -- detected, under_review, resolved, dismissed
    description TEXT NOT NULL,
    involved_entity_ids JSONB DEFAULT '[]'::jsonb,
    involved_evidence_ids JSONB DEFAULT '[]'::jsonb,
    first_claim_statement TEXT NOT NULL,
    first_claim_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    conflicting_claim_statement TEXT NOT NULL,
    conflicting_claim_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    resolution_notes TEXT,
    resolved_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 9. Investigation Analysis History & Super Brain Logs
CREATE TABLE IF NOT EXISTS analysis_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    trigger_type VARCHAR(100) NOT NULL, -- manual_analyze_case, continuous_reassessment, wind_up
    trigger_source_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    previous_findings_snapshot JSONB DEFAULT '{}'::jsonb,
    new_findings_snapshot JSONB DEFAULT '{}'::jsonb,
    deltas_detected JSONB DEFAULT '{}'::jsonb,
    reassessed_entities_count INT DEFAULT 0,
    reassessed_relationships_count INT DEFAULT 0,
    new_contradictions_count INT DEFAULT 0,
    super_brain_reasoning_summary TEXT,
    executed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 10. Investigation Final Summaries & Reports
CREATE TABLE IF NOT EXISTS investigation_summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    version INT NOT NULL DEFAULT 1,
    case_background TEXT NOT NULL,
    incident_overview TEXT NOT NULL,
    case_identification_number VARCHAR(100) NOT NULL,
    lead_investigator_name VARCHAR(255) NOT NULL,
    start_date TIMESTAMPTZ NOT NULL,
    completion_date TIMESTAMPTZ NOT NULL,
    closure_date TIMESTAMPTZ,
    closure_reason TEXT NOT NULL,
    investigation_steps JSONB DEFAULT '[]'::jsonb,
    evidence_collected_summary JSONB DEFAULT '[]'::jsonb,
    key_evidentiary_findings JSONB DEFAULT '[]'::jsonb,
    identified_network_summary JSONB DEFAULT '{}'::jsonb,
    chronological_narrative TEXT NOT NULL,
    contradictions_summary TEXT NOT NULL,
    how_contradictions_addressed TEXT NOT NULL,
    evidentiary_contribution_summary TEXT NOT NULL,
    case_resolution_status VARCHAR(100) NOT NULL, -- solved, unresolved, insufficient_evidence, referred_for_prosecution
    final_investigation_outcome TEXT NOT NULL,
    remaining_uncertainties TEXT NOT NULL,
    full_narrative_markdown TEXT NOT NULL,
    pdf_report_path VARCHAR(1000),
    is_final BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 11. Audit Logs (Chain of Custody & Investigator Edits)
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id) ON DELETE SET NULL,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(100) NOT NULL, -- case_created, evidence_uploaded, analysis_triggered, finding_verified, finding_rejected, case_wound_up, case_reopened, report_exported
    entity_affected VARCHAR(100) NOT NULL,
    record_id UUID,
    previous_state JSONB DEFAULT '{}'::jsonb,
    new_state JSONB DEFAULT '{}'::jsonb,
    ip_address VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 12. Processing Jobs (Feature 3)
CREATE TABLE IF NOT EXISTS processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_id UUID NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    job_type VARCHAR(100) NOT NULL,
    processor_type VARCHAR(100) DEFAULT 'document_processor',
    status VARCHAR(50) DEFAULT 'pending',
    processing_version VARCHAR(50) DEFAULT '2.1-unified',
    retry_count INT DEFAULT 0,
    input_file_name VARCHAR(500),
    input_file_size BIGINT,
    findings_count INT DEFAULT 0,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    error_message TEXT,
    error_details TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 13. Evidence Findings (Feature 3 - Unified Evidence Processor Output)
CREATE TABLE IF NOT EXISTS evidence_findings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_id UUID NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    processing_job_id UUID REFERENCES processing_jobs(id) ON DELETE SET NULL,
    processor_type VARCHAR(100) DEFAULT 'document_processor',
    finding_type VARCHAR(100) NOT NULL,
    extracted_value TEXT NOT NULL,
    normalized_value TEXT NOT NULL,
    original_text TEXT NOT NULL,
    source_location TEXT,
    source_location_type VARCHAR(100) NOT NULL,
    source_location_ref VARCHAR(255) NOT NULL,
    start_timestamp VARCHAR(50),
    end_timestamp VARCHAR(50),
    page_number INT,
    frame_reference VARCHAR(100),
    timestamp_offset_seconds FLOAT,
    row_number INT,
    column_name VARCHAR(255),
    bounding_box JSONB DEFAULT '{}'::jsonb,
    file_reference VARCHAR(500),
    processing_method VARCHAR(100) NOT NULL,
    processing_version VARCHAR(50) DEFAULT '2.1-unified',
    extraction_status VARCHAR(50) DEFAULT 'success',
    traceability_status VARCHAR(50) DEFAULT 'complete',
    review_status VARCHAR(50) DEFAULT 'provisional',
    normalization_status VARCHAR(50) DEFAULT 'normalized',
    extraction_confidence FLOAT DEFAULT 0.8,
    verification_status VARCHAR(50) DEFAULT 'provisional',
    investigator_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 14. Evidence Reviews (Investigator Station)
CREATE TABLE IF NOT EXISTS evidence_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    finding_id UUID NOT NULL REFERENCES evidence_findings(id) ON DELETE CASCADE,
    evidence_id UUID NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    reviewer_name VARCHAR(255) NOT NULL,
    badge_number VARCHAR(100) NOT NULL,
    review_action VARCHAR(50) NOT NULL,
    original_value TEXT NOT NULL,
    reviewed_value TEXT,
    reason TEXT,
    reviewed_at TIMESTAMPTZ DEFAULT NOW()
);

-- 15. Evidence Correlations (Feature 5: Cross-Evidence Intelligence)
CREATE TABLE IF NOT EXISTS evidence_correlations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    primary_finding_id UUID REFERENCES evidence_findings(id) ON DELETE SET NULL,
    correlated_finding_id UUID REFERENCES evidence_findings(id) ON DELETE SET NULL,
    primary_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    correlated_evidence_id UUID REFERENCES evidence(id) ON DELETE SET NULL,
    correlation_type VARCHAR(100) NOT NULL,
    explanation TEXT NOT NULL,
    confidence_score FLOAT DEFAULT 0.75,
    supporting_source_refs JSONB DEFAULT '[]'::jsonb,
    contradicting_source_refs JSONB DEFAULT '[]'::jsonb,
    review_status VARCHAR(50) DEFAULT 'candidate', -- candidate, investigator_reviewed, verified, contradicted
    analysis_version VARCHAR(50) DEFAULT '2.1',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 15. AI Structured Extractions (Feature 4 - Structured Information Extraction)
CREATE TABLE IF NOT EXISTS ai_extractions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_id UUID NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    finding_id UUID REFERENCES evidence_findings(id) ON DELETE SET NULL,
    entity_or_event_type VARCHAR(100) NOT NULL,
    extracted_text TEXT NOT NULL,
    normalized_value TEXT NOT NULL,
    source_location TEXT NOT NULL,
    source_location_type VARCHAR(100) NOT NULL,
    source_location_ref VARCHAR(255) NOT NULL,
    page_number INT,
    timestamp_offset_seconds FLOAT,
    start_timestamp VARCHAR(50),
    end_timestamp VARCHAR(50),
    extraction_method VARCHAR(100) NOT NULL,
    model_name VARCHAR(100) DEFAULT 'gemini-2.5-flash',
    model_version VARCHAR(50) DEFAULT '1.0',
    extraction_timestamp TIMESTAMPTZ NOT NULL,
    uncertainty_information JSONB DEFAULT '{}'::jsonb,
    review_status VARCHAR(50) DEFAULT 'provisional',
    speaker_attribution VARCHAR(255),
    is_allegation BOOLEAN DEFAULT FALSE,
    participants JSONB DEFAULT '[]'::jsonb,
    raw_model_response TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_cases_case_number ON cases(case_number);
CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);
CREATE INDEX IF NOT EXISTS idx_evidence_case_id ON evidence(case_id);
CREATE INDEX IF NOT EXISTS idx_evidence_hash ON evidence(file_hash_sha256);
CREATE INDEX IF NOT EXISTS idx_entities_case_id ON entities(case_id);
CREATE INDEX IF NOT EXISTS idx_relationships_case_id ON relationships(case_id);
CREATE INDEX IF NOT EXISTS idx_timeline_case_id ON timeline_events(case_id);
CREATE INDEX IF NOT EXISTS idx_timeline_timestamp ON timeline_events(event_timestamp);
CREATE INDEX IF NOT EXISTS idx_contradictions_case_id ON contradictions(case_id);
CREATE INDEX IF NOT EXISTS idx_audit_case_id ON audit_logs(case_id);
CREATE INDEX IF NOT EXISTS idx_findings_case ON evidence_findings(case_id);
CREATE INDEX IF NOT EXISTS idx_findings_evidence ON evidence_findings(evidence_id);
CREATE INDEX IF NOT EXISTS idx_findings_type ON evidence_findings(finding_type);
CREATE INDEX IF NOT EXISTS idx_jobs_evidence ON processing_jobs(evidence_id);
CREATE INDEX IF NOT EXISTS idx_extractions_case ON ai_extractions(case_id);
CREATE INDEX IF NOT EXISTS idx_extractions_evidence ON ai_extractions(evidence_id);
CREATE INDEX IF NOT EXISTS idx_extractions_type ON ai_extractions(entity_or_event_type);
