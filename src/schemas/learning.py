"""
Pydantic v2 models for Module 11 — Continuous Investigation Learning Engine.

Covers:
- Historical Cases and Documents
- Entity and Fact Extractions
- Embeddings and Semantic Vectors
- Knowledge Relationships with confidence classifications (CONFIRMED, UNVERIFIED, AI-GENERATED HYPOTHESIS)
- Investigator Feedback and Ground-Truth Auditing
- Learning Jobs and Statuses
- Source Citations and Explainability
- Case Comparison Analytics
- Learning Intelligence Dashboard Metrics
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RelationshipConfidence(str, Enum):
    CONFIRMED = "CONFIRMED"
    UNVERIFIED = "UNVERIFIED"
    AI_GENERATED_HYPOTHESIS = "AI-GENERATED HYPOTHESIS"


class FeedbackAction(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    CORRECT = "correct"
    MARK_UNCERTAIN = "mark_uncertain"
    RATE_MATCH = "rate_match"
    ADD_MISSING = "add_missing"


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Schemas ───────────────────────────────────────────────────────────────


class SourceCitation(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    document_name: str
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    excerpt: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class HistoricalDocument(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    filename: str
    file_type: str
    file_size_bytes: int = 0
    sha256_hash: str
    storage_path: str = ""
    extracted_text: Optional[str] = ""
    page_count: Optional[int] = 1
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class ExtractedEntity(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    document_id: Optional[str] = None
    entity_type: str  # person, location, organization, vehicle, weapon, financial, digital
    name: str
    role: Optional[str] = None
    mention_context: Optional[str] = None
    confidence: float = 0.85
    source_citation: Optional[str] = None
    page_number: Optional[int] = None
    verification_status: str = "unverified"  # unverified, verified, rejected
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class ExtractedFact(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    document_id: Optional[str] = None
    fact_statement: str
    fact_category: str = "evidence_finding"  # alibi, timeline, forensic, modus_operandi, motive
    confidence: float = 0.8
    source_citation: Optional[str] = None
    page_number: Optional[int] = None
    verification_status: str = "unverified"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class HistoricalCase(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_number: str
    title: str
    crime_category: str
    description: str
    outcome: Optional[str] = None
    date_occurred: Optional[datetime | str] = None
    date_closed: Optional[datetime | str] = None
    modus_operandi: Optional[str] = None
    legal_jurisdiction: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class EvidenceEmbedding(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    document_id: Optional[str] = None
    content_type: str  # case_summary, document_chunk, fact, entity_summary
    content_text: str
    embedding: List[float] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class KnowledgeRelationship(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    source_case_id: Optional[str] = None
    target_case_id: Optional[str] = None
    source_entity: str
    target_entity: str
    relationship_type: str
    confidence_classification: RelationshipConfidence = RelationshipConfidence.AI_GENERATED_HYPOTHESIS
    confidence_score: float = 0.7
    evidence_backed: bool = True
    source_citation: Optional[str] = None
    notes: Optional[str] = None
    verified_by: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class InvestigatorFeedback(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    investigator_id: str = "INV-CHIEF-01"
    case_id: str
    target_type: str  # finding, entity, relationship, case_match
    target_id: str
    action: FeedbackAction = FeedbackAction.ACCEPT
    rating: Optional[int] = None  # 1 to 5
    original_ai_output: Optional[Any] = None
    corrected_result: Optional[Any] = None
    reason_for_correction: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = ConfigDict(from_attributes=True)


class LearningJob(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    case_id: str
    job_type: str  # ingestion, extraction, embedding, cross_case_graph, feedback_tuning
    status: JobStatus = JobStatus.PENDING
    progress_pct: int = 0
    error_message: Optional[str] = None
    log: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CaseComparisonResult(BaseModel):
    active_case_id: str
    historical_case_id: str
    historical_case_title: str
    similarity_score: float
    matching_evidence_patterns: List[str] = Field(default_factory=list)
    similar_timelines: List[Dict[str, Any]] = Field(default_factory=list)
    related_entities: List[Dict[str, Any]] = Field(default_factory=list)
    relevant_investigative_methods: List[str] = Field(default_factory=list)
    critical_differences: List[str] = Field(default_factory=list)
    source_citations: List[Dict[str, Any]] = Field(default_factory=list)
    constitutional_disclaimer: str = (
        "LEGAL NOTICE: Historical case similarity represents analytical investigative leads only. "
        "It does NOT constitute evidence of guilt or proof of culpability under the constitutional "
        "presumption of innocence."
    )

    model_config = ConfigDict(from_attributes=True)


class LearningDashboardMetrics(BaseModel):
    total_historical_cases: int = 0
    total_documents_processed: int = 0
    total_entities_extracted: int = 0
    total_verified_evidence: int = 0
    total_knowledge_edges: int = 0
    total_feedback_records: int = 0
    pending_jobs: int = 0
    failed_jobs: int = 0
    average_feedback_rating: float = 0.0

    model_config = ConfigDict(from_attributes=True)
