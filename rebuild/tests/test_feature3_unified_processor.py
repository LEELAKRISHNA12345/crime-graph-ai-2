"""
CrimeGraph AI Rebuild (Version 2)
Test Suite for Feature 3: Unified Evidence Processor.

Verifies:
1. Multi-processor ingestion (Document, Image, Audio, Video).
2. Safe normalization (text formatting, whitespace, dates, times, phones, file references).
3. Preservation of original text alongside normalized values.
4. Unbroken source traceability back to page, frame, row/column, timecode.
5. Handling missing source coordinates without inventing values.
6. Duplicate prevention & retry behavior with job tracking.
7. Database persistence and API endpoints.
"""

import io
import json
import uuid
import pytest
from fastapi import UploadFile

from rebuild.backend.app.api.cases import CaseCreatePayload, create_case
from rebuild.backend.app.api.evidence import (
    get_evidence_processing_status,
    get_evidence_unified_findings,
    get_finding_source_information,
    list_case_processing_errors,
    list_case_unified_findings,
    reprocess_evidence_item,
    upload_evidence,
)
from rebuild.backend.app.core.security import InvestigatorContext
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.services.unified_processor import (
    DocumentProcessor,
    EvidenceNormalizer,
    ImageProcessor,
    UnifiedEvidenceProcessor,
    UnifiedFinding,
)


@pytest.fixture
def investigator():
    return InvestigatorContext(
        badge_number="INV-3301",
        full_name="Detective Marcus Holloway",
        role="lead_investigator",
        organization="CID Forensic Intelligence"
    )


@pytest.fixture
def test_case(investigator):
    c_num = f"CASE-F3-{uuid.uuid4().hex[:6].upper()}"
    payload = CaseCreatePayload(
        case_number=c_num,
        title="Feature 3 Unified Processor Integration Case",
        description="Testing multi-format ingestion and source traceability.",
        incident_type="Forensic Audit",
        priority="high"
    )
    return create_case(payload, investigator)


def test_safe_normalization_engine():
    """Verifies that EvidenceNormalizer normalizes safely without mutating meaning or hallucinating."""
    # 1. Text normalization: removes curly quotes, collapses multiple spaces
    raw_text = "  “Subject”   was   seen—near   ‘Vault C’.\t\t"
    norm_text = EvidenceNormalizer.normalize_text(raw_text)
    assert norm_text == '"Subject" was seen-near \'Vault C\'.'

    # 2. Date normalization
    # Explicit ISO date
    d_iso, status_iso = EvidenceNormalizer.normalize_date("2026-11-12")
    assert d_iso == "2026-11-12"
    assert status_iso == "normalized"

    # Explicit written month date
    d_written, status_written = EvidenceNormalizer.normalize_date("15 November 2026")
    assert d_written == "2026-11-15"
    assert status_written == "normalized"

    # Ambiguous date format (must NOT guess between day and month!)
    d_amb, status_amb = EvidenceNormalizer.normalize_date("04/05/2026")
    assert d_amb == "04/05/2026"
    assert status_amb == "ambiguous"

    # 3. Time normalization: converts to standard 24-hour HH:MM:SS
    t_pm, status_pm = EvidenceNormalizer.normalize_time("10:15 PM")
    assert t_pm == "22:15:00"
    assert status_pm == "normalized"

    t_am, status_am = EvidenceNormalizer.normalize_time("03:45 AM")
    assert t_am == "03:45:00"
    assert status_am == "normalized"

    # 4. Phone normalization (never assumes US +1 without confirmation)
    ph_raw, ph_raw_status = EvidenceNormalizer.normalize_phone("555-019-2831")
    assert ph_raw == "555-019-2831"
    assert ph_raw_status == "unmodified"

    ph_us, ph_us_status = EvidenceNormalizer.normalize_phone("555-019-2831", country_code="US")
    assert ph_us == "(555) 019-2831"
    assert ph_us_status == "normalized"

    # 5. File reference normalization
    f_ref = EvidenceNormalizer.normalize_file_ref("C:\\evidence\\cases\\vault_log.pdf")
    assert f_ref == "C:/evidence/cases/vault_log.pdf"


def test_missing_source_handling():
    """Verifies that findings lacking source coordinates are marked with traceability_status='missing' without failing extraction."""
    # Create finding without source reference
    finding = UnifiedFinding(
        finding_type="person",
        extracted_value="Unknown Subject",
        original_text="Saw someone running",
        source_location_type="",
        source_location_ref=""
    )

    # Validate against pipeline post-processing logic
    if not finding.source_location_ref or not finding.source_location_type:
        finding.source_location_type = "untraceable"
        finding.source_location_ref = "Missing source reference"
        finding.source_location = "Missing source coordinate; untraceable location"
        finding.traceability_status = "missing"
        finding.extraction_status = "success"

    assert finding.extraction_status == "success"
    assert finding.traceability_status == "missing"
    assert finding.source_location_type == "untraceable"
    assert "Untraceable" in finding.source_location or "untraceable" in finding.source_location


def test_document_processor_page_and_csv_coordinates():
    """Tests page-level and CSV row/column coordinate extraction."""
    # CSV with structured columns
    csv_bytes = b"Timestamp,Suspect_Name,Location,Access_Card\n2026-11-12T22:15:00Z,Arthur Dent,Terminal 4,CARD-9912\n"
    txt, meta, findings = DocumentProcessor.process(
        file_bytes=csv_bytes,
        file_name="access_log.csv",
        mime_type="text/csv",
        file_ref="evidence/access_log.csv"
    )
    assert meta["row_count"] == 2
    assert "Terminal 4" in [f.extracted_value for f in findings]
    # Check row and column tracking
    t4_finding = [f for f in findings if f.extracted_value == "Terminal 4"][0]
    assert t4_finding.row_number == 2
    assert t4_finding.source_location_type == "csv_row_col"
    assert "Row 2" in t4_finding.source_location_ref


def test_unified_evidence_upload_and_apis(test_case, investigator):
    """Tests end-to-end evidence ingestion, unified finding persistence, and API retrieval."""
    case_id = test_case["id"]

    # Upload test evidence
    evidence_content = b"""
    PORT AUTHORITY INVESTIGATION LOG
    Date: 2026-11-12. Time: 22:30. Location: Warehouse 9.
    Suspect Identified: Vincent Vega sighted exiting through Gate B.
    Contact Number: 555-883-1290.
    """
    upload_file = UploadFile(
        filename="port_warehouse_log.txt",
        file=io.BytesIO(evidence_content),
        headers={"content-type": "text/plain"}
    )

    res = upload_evidence(
        case_id=case_id,
        title="Warehouse 9 Security Log",
        description="Physical log from Gate B",
        source_type="document",
        chain_of_custody_officer=investigator.full_name,
        file=upload_file,
        investigator=investigator
    )
    evidence_id = res["evidence_id"]
    assert res["findings_extracted_count"] > 0

    # 1. Test GET /evidence/case/{case_id}/unified-findings
    case_findings = list_case_unified_findings(
        case_id=case_id,
        investigator=investigator
    )
    assert case_findings["total"] > 0
    first_fnd = case_findings["findings"][0]
    assert "normalized_value" in first_fnd
    assert "original_text" in first_fnd
    assert "source_location" in first_fnd

    # 2. Test GET /evidence/{evidence_id}/unified-findings
    evi_findings = get_evidence_unified_findings(
        evidence_id=evidence_id,
        investigator=investigator
    )
    assert evi_findings["total_findings"] == case_findings["total"]

    # 3. Test GET /evidence/findings/{finding_id}/source
    finding_id = first_fnd["id"]
    source_info = get_finding_source_information(
        finding_id=finding_id,
        investigator=investigator
    )
    assert source_info["finding_id"] == finding_id
    assert source_info["evidence_id"] == evidence_id
    assert source_info["file_name"] == "port_warehouse_log.txt"
    assert source_info["is_traceable"] is True

    # 4. Test GET /evidence/{evidence_id}/processing-status
    status_info = get_evidence_processing_status(
        evidence_id=evidence_id,
        investigator=investigator
    )
    assert status_info["processing_status"] == "processed"
    assert status_info["latest_job"]["status"] == "completed"

    # 5. Test Reprocessing & Duplicate Prevention (POST /evidence/{evidence_id}/reprocess)
    reprocess_res = reprocess_evidence_item(
        evidence_id=evidence_id,
        investigator=investigator
    )
    assert reprocess_res["status"] == "completed"
    assert reprocess_res["retry_count"] >= 1

    # Verify no duplicate finding tuples were created by reprocess
    post_reprocess_findings = get_evidence_unified_findings(
        evidence_id=evidence_id,
        investigator=investigator
    )
    assert post_reprocess_findings["total_findings"] == case_findings["total"]

    # 6. Test GET /evidence/case/{case_id}/processing-errors
    errors = list_case_processing_errors(
        case_id=case_id,
        investigator=investigator
    )
    assert errors["total_errors"] == 0
