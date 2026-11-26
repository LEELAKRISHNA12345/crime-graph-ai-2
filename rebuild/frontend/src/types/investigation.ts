/**
 * CrimeGraph AI Rebuild (Version 2)
 * Core Investigation Domain Types
 */

export type CaseStatus = 'active' | 'completed' | 'closed' | 'reopened';
export type VerificationStatus = 'verified' | 'supported' | 'provisional' | 'contradicted' | 'uncertain' | 'insufficient_evidence';
export type EntityType = 'person' | 'location' | 'vehicle' | 'organization' | 'weapon' | 'digital_device' | 'event';
export type SubCategory = 'suspect' | 'witness' | 'victim' | 'person_of_interest' | 'officer' | 'unknown';

export interface Case {
  id: string;
  case_number: string;
  title: string;
  description: string;
  incident_type?: string;
  incident_date?: string;
  status: CaseStatus;
  lead_investigator_name: string;
  organization_name: string;
  priority: 'low' | 'medium' | 'high' | 'critical';
  closed_reason?: string;
  closed_at?: string;
  reopened_at?: string;
  reopened_reason?: string;
  created_at: string;
  updated_at: string;
}

export interface EvidenceItem {
  id: string;
  case_id: string;
  evidence_number: string;
  title: string;
  description: string;
  file_name: string;
  file_path: string;
  file_size_bytes: number;
  mime_type: string;
  file_hash_sha256: string;
  source_type: string;
  chain_of_custody_officer: string;
  collection_date?: string;
  processing_status: 'pending' | 'processing' | 'processed' | 'failed' | 'verified';
  ocr_extracted_text?: string;
  extracted_metadata?: Record<string, any>;
  is_duplicate: boolean;
  duplicate_of_id?: string;
  created_at: string;
}

export interface EntityNode {
  id: string;
  case_id: string;
  neo4j_id?: string;
  name: string;
  entity_type: EntityType;
  sub_category: SubCategory;
  alias_names: string[];
  identifiers: Record<string, any>;
  provisional_status: VerificationStatus;
  confidence_score: number;
  primary_evidence_id?: string;
  source_citation: string;
  notes?: string;
  is_human_reviewed: boolean;
}

export interface RelationshipEdge {
  id: string;
  case_id: string;
  source_entity_id: string;
  target_entity_id: string;
  relationship_type: string;
  description: string;
  supporting_evidence_ids: string[];
  citation_details: string;
  verification_status: VerificationStatus;
  confidence_score: number;
  start_time?: string;
  end_time?: string;
  is_human_reviewed: boolean;
}

export interface TimelineEvent {
  id: string;
  case_id: string;
  event_timestamp: string;
  is_timestamp_estimated: boolean;
  time_window_start?: string;
  time_window_end?: string;
  title: string;
  description: string;
  location?: string;
  related_entity_ids: string[];
  supporting_evidence_id?: string;
  verification_status: VerificationStatus;
  confidence_score: number;
}

export interface Contradiction {
  id: string;
  case_id: string;
  contradiction_type: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: 'detected' | 'under_review' | 'resolved' | 'dismissed';
  description: string;
  involved_entity_ids: string[];
  involved_evidence_ids: string[];
  first_claim_statement: string;
  first_claim_evidence_id?: string;
  conflicting_claim_statement: string;
  conflicting_claim_evidence_id?: string;
  resolution_notes?: string;
  resolved_by?: string;
}

export interface CaseStatistics {
  total_evidence: number;
  processed_evidence: number;
  pending_evidence: number;
  people_identified: number;
  locations_identified: number;
  events_identified: number;
  relationships_identified: number;
  contradictions_detected: number;
  investigation_updates: number;
}
