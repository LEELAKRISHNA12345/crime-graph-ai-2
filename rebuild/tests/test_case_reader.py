"""
CrimeGraph AI Rebuild (Version 2)
Test Suite: Case Reader Quality Correction & Workspace Verification
Covers:
1. Contradiction count accuracy:
   - Exactly 2 contradiction groups for demo case.
   - Distinct metrics (records, conflicting passages, pending reviews, resolved).
   - Duplicate prevention on re-running.
   - Distinct separation between contradictions and open questions.
2. Confidence score reliability:
   - No arbitrary percentages (0.70, 0.65, etc.) in user-facing suspect probability.
   - Exact phrase 'Confidence score unavailable — insufficient validated information'.
   - Presumption of innocence for Dr. Aris Thorne (credential assignee).
3. Automatic file reading & UnifiedEvidenceProcessor:
   - Unified processor support for TXT, CSV, XLSX, and images.
   - 8-section structured summaries with 'Not available in this document' fallback.
   - Reading status 'READABLE' verification.
4. Security and authorization boundaries.
"""

import io
import pytest
from fastapi import HTTPException
from fastapi.responses import FileResponse

from rebuild.backend.app.api.case_reader import (
    generate_case_level_summary,
    generate_document_structured_summary,
    get_case_reader_data,
    get_evidence_reader_file,
)
from rebuild.backend.app.core.security import InvestigatorContext
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.main import get_case_reader_page, get_case_reader_root
from rebuild.backend.app.services.demo_case_seeder import (
    CASE_READER_DEMO_CASE_NUMBER,
    DEMO_CASE_NUMBER,
    seed_case_reader_demo_if_missing,
    seed_demo_case_if_missing,
)
from rebuild.backend.app.services.unified_processor import UnifiedEvidenceProcessor


@pytest.fixture
def lead_investigator():
    return InvestigatorContext(
        user_id="inv-lead-001",
        badge_number="INV-7492",
        full_name="Detective E. Vance",
        role="lead_investigator",
        organization="Metropolitan Serious Crime Directorate",
    )


@pytest.fixture
def foreign_investigator():
    return InvestigatorContext(
        user_id="inv-foreign-002",
        badge_number="INV-9902",
        full_name="Agent R. Deckard",
        role="lead_investigator",
        organization="External Blade Runner Bureau",
    )


# =============================================================================
# PART 1: Contradiction Counting & Accuracy Tests
# =============================================================================

def test_contradiction_count_accuracy_demo_case(lead_investigator):
    """
    Verify that the synthetic demo case has exactly 2 contradiction groups
    (Number of people observed and Vehicle color description), and distinct counts
    for records, conflicting passages, pending reviews, and resolved.
    """
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    data = get_case_reader_data(case_id=case_id, investigator=lead_investigator)
    counts = data["counts"]

    # 1. Contradiction groups must equal 2
    assert counts["contradiction_groups_count"] == 2
    assert counts["contradictions_count"] == 2

    # 2. Conflicting passages count must be >= 4 (2 passages per contradiction)
    assert counts["conflicting_passages_count"] >= 4

    # 3. Pending reviews and resolved must be distinct metrics
    assert "pending_reviews_count" in counts
    assert "resolved_contradictions_count" in counts
    assert counts["pending_reviews_count"] >= 0

    # 4. Contradictions list must reflect the 2 groups
    contradiction_types = [c.get("contradiction_type") for c in data["contradictions"]]
    assert any("people" in str(t).lower() or "count" in str(t).lower() for t in contradiction_types)
    assert any("color" in str(t).lower() or "vehicle" in str(t).lower() for t in contradiction_types)


def test_contradictions_distinct_from_open_questions(lead_investigator):
    """Verify open investigative questions are strictly separate from contradictions."""
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    data = get_case_reader_data(case_id=case_id, investigator=lead_investigator)

    contradictions = data["contradictions"]
    open_questions = data["open_questions"]

    assert len(contradictions) > 0
    assert len(open_questions) > 0
    assert data["counts"]["open_questions_count"] == len(open_questions)

    # Questions should not be in the contradictions array
    question_titles = [q["title"] for q in open_questions]
    for c in contradictions:
        assert c.get("description") not in question_titles


def test_contradiction_duplicate_prevention(lead_investigator):
    """Verify that repeatedly fetching case data does not create duplicate contradiction records."""
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    data1 = get_case_reader_data(case_id=case_id, investigator=lead_investigator)
    data2 = get_case_reader_data(case_id=case_id, investigator=lead_investigator)

    assert data1["counts"]["contradiction_groups_count"] == data2["counts"]["contradiction_groups_count"]
    assert len(data1["contradictions"]) == len(data2["contradictions"])


# =============================================================================
# PART 2: Confidence Score Reliability & Presumption of Innocence Tests
# =============================================================================

def test_confidence_scores_suppressed_and_disclaimer_present(lead_investigator):
    """
    Verify that arbitrary fixed confidence percentages (0.70, 0.65, etc.) are removed
    and replaced with 'Confidence score unavailable — insufficient validated information'.
    """
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    data = get_case_reader_data(case_id=case_id, investigator=lead_investigator)
    all_persons = [
        *(data["entities"]["suspects_and_poi"]),
        *(data["entities"]["credential_assignees"]),
        *(data["entities"]["witnesses"]),
    ]

    assert len(all_persons) > 0
    disclaimer = "Confidence score unavailable — insufficient validated information"

    for person in all_persons:
        # User-facing confidence score display must be the required disclaimer
        assert person.get("confidence_score_display") == disclaimer
        # Ensure no arbitrary float percentage string is given
        assert "0.7" not in str(person.get("confidence_score_display"))
        assert "0.65" not in str(person.get("confidence_score_display"))


def test_credential_assignee_presumption_of_innocence(lead_investigator):
    """
    Verify Dr Aris Thorne is categorized as Credential Assignee (Not Classified as Suspect),
    preserving the presumption of innocence.
    """
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    data = get_case_reader_data(case_id=case_id, investigator=lead_investigator)
    assignees = data["entities"]["credential_assignees"]

    assert len(assignees) >= 1
    thorne = next((a for a in assignees if "Thorne" in a["name"]), None)
    assert thorne is not None
    assert thorne["sub_category"] == "credential_assignee"
    assert thorne["provisional_status"] == "not_classified_as_suspect"
    assert "CARD-8819" in thorne["notes"]
    assert "Not Classified as Suspect" in thorne.get("display_classification", "")


# =============================================================================
# PART 3: Real Automatic File Reading & Unified Evidence Processor Tests
# =============================================================================

def test_case_reader_demo_case_3_physical_exhibits():
    """Verify CASE-DEMO-READER-001 seeds with 3 distinct physical exhibits."""
    case = seed_case_reader_demo_if_missing()
    assert case is not None
    assert case["case_number"] == CASE_READER_DEMO_CASE_NUMBER

    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT file_name, source_type, file_size_bytes FROM evidence WHERE case_id = ?", (case["id"],))
        rows = cur.fetchall()
        assert len(rows) == 3
        fnames = [r["file_name"] for r in rows]
        assert "EV-001_CCTV_Report.txt" in fnames
        assert "EV-002_Witness_Statement.txt" in fnames
        assert "EV-003_Access_Ledger.csv" in fnames
    finally:
        conn.close()


def test_unified_processor_txt_document():
    """Test UnifiedEvidenceProcessor on a plain text / document file."""
    text_content = "WITNESS STATEMENT: Officer Jenkins observed two subjects entering Gate 4 at 22:15."
    file_bytes = text_content.encode("utf-8")

    sha256, text, meta, findings = UnifiedEvidenceProcessor.process_file(
        file_bytes=file_bytes,
        file_name="statement.txt",
        mime_type="text/plain",
        source_type="document",
        case_id="test-case-001",
        evidence_id="ev-txt-001"
    )

    assert len(sha256) == 64
    assert "Officer Jenkins" in text
    assert "Gate 4" in text
    assert len(findings) > 0


def test_unified_processor_csv_structured_file():
    """Test UnifiedEvidenceProcessor on a CSV structured ledger."""
    csv_content = "timestamp,event,credential,status\n2026-11-12T22:14:58Z,Gate 4 Access,CARD-8819,ACCEPTED\n"
    file_bytes = csv_content.encode("utf-8")

    sha256, text, meta, findings = UnifiedEvidenceProcessor.process_file(
        file_bytes=file_bytes,
        file_name="ledger.csv",
        mime_type="text/csv",
        source_type="document",
        case_id="test-case-001",
        evidence_id="ev-csv-001"
    )

    assert len(sha256) == 64
    assert "CARD-8819" in text
    assert meta.get("row_count") in [1, 2]
    assert any(getattr(f, "extracted_value", None) in ["Gate 4", "CARD-8819"] for f in findings)


def test_unified_processor_xlsx_structured_file():
    """Test UnifiedEvidenceProcessor on a synthetic XLSX OpenXML workbook."""
    import zipfile
    import xml.etree.ElementTree as ET

    # Build a minimal in-memory .xlsx zip archive
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # shared strings
        sst = '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Audit Log Entry</t></si><si><t>Gate 4</t></si></sst>'
        zf.writestr("xl/sharedStrings.xml", sst)
        # sheet
        sheet = (
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
            '</sheetData>'
            '</worksheet>'
        )
        zf.writestr("xl/worksheets/sheet1.xml", sheet)

    xlsx_bytes = buf.getvalue()
    sha256, text, meta, findings = UnifiedEvidenceProcessor.process_file(
        file_bytes=xlsx_bytes,
        file_name="records.xlsx",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        source_type="document",
        case_id="test-case-001",
        evidence_id="ev-xlsx-001"
    )

    assert len(sha256) == 64
    assert "Audit Log Entry" in text
    assert "Gate 4" in text


def test_unified_processor_image_file():
    """Test UnifiedEvidenceProcessor on an image file (PNG/JPG)."""
    from PIL import Image
    img = Image.new("RGB", (10, 10), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()

    sha256, text, meta, findings = UnifiedEvidenceProcessor.process_file(
        file_bytes=png_bytes,
        file_name="scene_photo.png",
        mime_type="image/png",
        source_type="image",
        case_id="test-case-001",
        evidence_id="ev-img-001"
    )

    assert len(sha256) == 64
    assert meta.get("dimensions") == "10x10"
    assert meta.get("format") == "PNG"


def test_document_structured_summary_8_sections_and_fallback():
    """Verify generate_document_structured_summary produces all 8 sections with fallback."""
    evidence = {
        "id": "evi-test-99",
        "evidence_number": "EV-099",
        "file_name": "empty_log.txt",
        "mime_type": "text/plain",
        "source_type": "document",
        "chain_of_custody_officer": "Vault Officer",
        "ocr_extracted_text": "Sample text without entities or statements.",
        "file_size_bytes": 100
    }
    case_dict = {"case_number": "TEST-01", "title": "Test Case"}

    summary = generate_document_structured_summary(
        evidence=evidence,
        case_dict=case_dict,
        findings=[],
        entities=[],
        contradictions=[],
        timeline_events=[]
    )

    expected_sections = [
        "document_summary",
        "important_persons",
        "important_evidence",
        "key_events",
        "important_statements",
        "potential_contradictions",
        "unresolved_questions",
        "investigator_attention"
    ]
    for sec in expected_sections:
        assert sec in summary

    # Sections with no data must return fallback
    assert "Not available in this document" in str(summary["important_statements"])


def test_get_evidence_reader_file_endpoint(lead_investigator):
    """Verify focused evidence reader endpoint returns file text and 'READABLE' status."""
    demo_case = seed_case_reader_demo_if_missing()
    case_id = demo_case["id"]

    case_data = get_case_reader_data(case_id=case_id, investigator=lead_investigator)
    first_doc = case_data["evidence_documents"][0]
    evi_id = first_doc["id"]

    file_reader = get_evidence_reader_file(case_id=case_id, evidence_id=evi_id, investigator=lead_investigator)

    assert file_reader["reading_status"] == "READABLE"
    assert file_reader["processing_status"] in ["processed", "completed"]
    assert len(file_reader["content_text"]) > 0
    assert "structured_summary" in file_reader
    assert len(file_reader["structured_summary"]) == 8


def test_combined_case_level_summary():
    """Verify generate_case_level_summary combines multi-exhibit intelligence."""
    case_dict = {"case_number": "CASE-COMBINED-01", "title": "Vault Operation"}
    evidence_rows = [
        {"evidence_number": "EV-001", "file_name": "CCTV.txt", "content_text": "One subject visible."},
        {"evidence_number": "EV-002", "file_name": "Statement.txt", "content_text": "Two subjects visible."}
    ]
    summary = generate_case_level_summary(
        case_dict=case_dict,
        evidence_rows=evidence_rows,
        entities=[],
        contradictions=[{"contradiction_type": "subject_count", "description": "Subject count discrepancy"}],
        timeline_events=[],
        open_questions=[]
    )

    assert "case_overview" in summary or "executive_summary" in summary
    assert "contradictions_summary" in summary
    assert "EV-001" in str(summary)
    assert "EV-002" in str(summary)


# =============================================================================
# PART 4: Authorization & Route Security Tests
# =============================================================================

def test_case_reader_authorization_boundary(foreign_investigator):
    """Verify foreign investigator is blocked with 403 Forbidden."""
    demo_case = seed_demo_case_if_missing()
    case_id = demo_case["id"]

    with pytest.raises(HTTPException) as exc_info:
        get_case_reader_data(case_id=case_id, investigator=foreign_investigator)

    assert exc_info.value.status_code == 403


def test_case_reader_html_endpoints():
    """Verify static Case Reader HTML is served via FastAPI."""
    res_root = get_case_reader_root()
    assert isinstance(res_root, FileResponse)
    assert res_root.path.endswith("case_reader.html")

    res_case = get_case_reader_page("CASE-DEMO-EXT-001")
    assert isinstance(res_case, FileResponse)
    assert res_case.path.endswith("case_reader.html")
