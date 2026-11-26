"""
CrimeGraph AI Rebuild (Version 2)
Synthetic Demonstration Case Seeder: Operation Nightshade (CASE-DEMO-EXT-001).
Idempotently creates the 5 actual physical test exhibit files and ingests them into the database.
"""

from __future__ import annotations

import io
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import UploadFile

from rebuild.backend.app.api.cases import CaseCreatePayload, create_case
from rebuild.backend.app.api.evidence import upload_evidence
from rebuild.backend.app.core.security import InvestigatorContext, compute_sha256
from rebuild.backend.app.db.database import get_db

logger = logging.getLogger("crimegraph.demo_seeder")

DEMO_CASE_NUMBER = "CASE-DEMO-EXT-001"
DEMO_CASE_TITLE = "Operation Nightshade — Marine Terminal Vault Breach"
CASE_READER_DEMO_CASE_NUMBER = "CASE-DEMO-READER-001"
CASE_READER_DEMO_CASE_TITLE = "Operation Nightshade — Case Reader Demonstration"
DEMO_DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "demo_evidence"


# Sample exhibit file definitions
EXHIBIT_FILES = {
    "EV-001_CCTV_Camera4_Review.txt": """SYNTHETIC TEST EVIDENCE — NOT REAL CCTV FOOTAGE.

Camera: Terminal Gate 4, Camera 4.
Date: 12 November 2026.

22:15:02 — One person wearing a dark jacket is visible entering Gate 4.
22:15:10–22:16:00 — No second person is visible in the sampled frames.

Camera coverage is incomplete. There is a service-road blind area.
The person's face is not sufficiently visible for identity confirmation.

Important limitation:
These observations come from a synthetic written CCTV review log, not an actual video recording.
Do not conclude that the person was Vincent Vega or that no accomplice existed.
""",
    "EV-002_Officer_Jenkins_Statement.txt": """SYNTHETIC TEST EVIDENCE.

Witness: Officer Jenkins.
Date: 12 November 2026.

Statement:
"At approximately 22:15, I saw Vincent Vega entering Gate 4 with Marcus Kane. Both appeared to be moving toward the terminal building.

Visibility was poor, and I could not clearly see their faces.

I did not personally inspect the gate access records."
""",
    "EV-003_Gate_Access_Ledger.csv": """timestamp,event,credential_id,assigned_to,result
2026-11-12 22:14:58,Gate 4 Access,CARD-8819,Dr Aris Thorne,Accepted
2026-11-12 22:18:31,Vault C Override,SYS-OVR-17,Unknown,Recorded
""",
    "EV-004_Dispatch_Report.txt": """SYNTHETIC TEST EVIDENCE.

Date: 12 November 2026.
Time: 22:40.

Dispatch entry:
"One black sedan was reported leaving Gate 4 toward the service road."
""",
    "EV-005_Exit_Witness_Note.txt": """SYNTHETIC TEST EVIDENCE.

Date: 12 November 2026.
Time: 22:41.

Witness note:
"A dark blue sedan was observed moving toward the service road."
"""
}


def ensure_demo_files_exist() -> Dict[str, Path]:
    """Writes actual physical exhibit files to disk in data/demo_evidence/."""
    DEMO_DATA_DIR.mkdir(parents=True, exist_ok=True)
    file_paths = {}
    for filename, content in EXHIBIT_FILES.items():
        path = DEMO_DATA_DIR / filename
        if not path.exists():
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        file_paths[filename] = path
    return file_paths


def seed_demo_case_if_missing() -> Dict[str, Any]:
    """
    Idempotent seeder: Checks if CASE-DEMO-EXT-001 exists in database.
    If already seeded, returns existing case.
    If missing, creates case, ingests all 5 exhibits, creates unified findings,
    timeline events, and contradictions.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM cases WHERE case_number = ?", (DEMO_CASE_NUMBER,))
        existing = cur.fetchone()
        if existing:
            return dict(existing)

        # 1. Physical files
        file_paths = ensure_demo_files_exist()

        # 2. Investigator context
        investigator = InvestigatorContext(
            badge_number="INV-7492",
            full_name="Detective Senior Inspector E. Vance",
            role="lead_investigator",
            organization="Metropolitan Serious Crime Directorate"
        )

        # 3. Create Case
        case_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        desc = (
            "SYNTHETIC DEMONSTRATION DATA — NOT A REAL CRIMINAL CASE.\n\n"
            "A fictional marine terminal reports a nighttime security breach involving Vault C.\n"
            "The investigation needs to establish:\n"
            "- Who was reportedly present.\n"
            "- Which access records are relevant.\n"
            "- Whether the witness statement matches the available camera observations.\n"
            "- Whether the vehicle descriptions agree.\n"
            "- Which information remains unverified."
        )

        cur.execute("""
            INSERT INTO cases (
                id, case_number, title, description, incident_type,
                incident_date, status, lead_investigator_name, organization_name,
                priority, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, 'critical', ?, ?)
        """, (
            case_id,
            DEMO_CASE_NUMBER,
            DEMO_CASE_TITLE,
            desc,
            "Marine Terminal Vault Breach & Physical Intrusion",
            "2026-11-12T22:15:00Z",
            investigator.full_name,
            investigator.organization,
            now,
            now
        ))
        conn.commit()

        # 4. Ingest All 5 Exhibits
        exhibit_meta = [
            ("EV-001_CCTV_Camera4_Review.txt", "EV-001", "CCTV Review Log — Terminal Gate 4", "cctv", "text/plain"),
            ("EV-002_Officer_Jenkins_Statement.txt", "EV-002", "Witness Statement — Officer Jenkins", "document", "text/plain"),
            ("EV-003_Gate_Access_Ledger.csv", "EV-003", "Gate 4 Access & Override Ledger", "document", "text/csv"),
            ("EV-004_Dispatch_Report.txt", "EV-004", "Dispatch Log — Egress Report", "document", "text/plain"),
            ("EV-005_Exit_Witness_Note.txt", "EV-005", "Exit Witness Note — Service Road", "document", "text/plain")
        ]

        created_evidences = {}
        for fname, ev_code, ev_title, src_type, mime in exhibit_meta:
            fpath = file_paths[fname]
            with open(fpath, "rb") as f:
                content_bytes = f.read()

            upload_file = UploadFile(
                filename=fname,
                file=io.BytesIO(content_bytes),
                headers={"content-type": mime}
            )

            res = upload_evidence(
                case_id=case_id,
                title=f"[{ev_code}] {ev_title}",
                description=f"Synthetic demonstration exhibit {ev_code} from Marine Terminal 4.",
                source_type=src_type,
                chain_of_custody_officer=investigator.full_name,
                file=upload_file,
                investigator=investigator
            )
            created_evidences[ev_code] = res["evidence_id"]

        # 5. Populate Entities with Cautious Classifications
        entities = [
            {
                "id": str(uuid.uuid4()),
                "name": "Vincent Vega",
                "entity_type": "person",
                "sub_category": "person_of_interest",
                "provisional_status": "unverified",
                "confidence_score": 0.70,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Officer Jenkins Statement",
                "notes": "Mentioned by witness Officer Jenkins as entering Gate 4. Unverified identity. Face was not visible on CCTV."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Marcus Kane",
                "entity_type": "person",
                "sub_category": "person_of_interest",
                "provisional_status": "unverified",
                "confidence_score": 0.65,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Officer Jenkins Statement",
                "notes": "Mentioned as accompanying Vincent Vega toward terminal building. Unconfirmed identity. Not observed in sampled camera keyframes."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Dr Aris Thorne",
                "entity_type": "person",
                "sub_category": "credential_assignee",
                "provisional_status": "not_classified_as_suspect",
                "confidence_score": 0.95,
                "primary_evidence_id": created_evidences["EV-003"],
                "source_citation": "EV-003 Gate Access Ledger",
                "notes": "Assigned holder of access credential CARD-8819. Record does not establish who physically presented the card at Gate 4."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Officer Jenkins",
                "entity_type": "person",
                "sub_category": "witness",
                "provisional_status": "verified",
                "confidence_score": 0.98,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Officer Jenkins Statement",
                "notes": "Terminal security officer who provided written statement regarding gate observations."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Terminal Gate 4",
                "entity_type": "location",
                "sub_category": "perimeter_gate",
                "provisional_status": "verified",
                "confidence_score": 0.99,
                "primary_evidence_id": created_evidences["EV-001"],
                "source_citation": "EV-001 CCTV Review Log",
                "notes": "Perimeter entry gate monitored by Camera 4."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Vault C",
                "entity_type": "location",
                "sub_category": "crime_scene",
                "provisional_status": "verified",
                "confidence_score": 0.99,
                "primary_evidence_id": created_evidences["EV-003"],
                "source_citation": "EV-003 Gate Access Ledger",
                "notes": "Secure storage vault where system override event SYS-OVR-17 occurred at 22:18:31."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Black Sedan",
                "entity_type": "vehicle",
                "sub_category": "reported_egress_vehicle",
                "provisional_status": "unverified",
                "confidence_score": 0.72,
                "primary_evidence_id": created_evidences["EV-004"],
                "source_citation": "EV-004 Dispatch Report",
                "notes": "Reported departing Gate 4 toward service road at 22:40. Unverified description."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Dark Blue Sedan",
                "entity_type": "vehicle",
                "sub_category": "observed_egress_vehicle",
                "provisional_status": "unverified",
                "confidence_score": 0.70,
                "primary_evidence_id": created_evidences["EV-005"],
                "source_citation": "EV-005 Exit Witness Note",
                "notes": "Observed moving toward service road at 22:41. Conflicting color description with EV-004."
            }
        ]

        for ent in entities:
            cur.execute("""
                INSERT INTO entities (
                    id, case_id, name, entity_type, sub_category,
                    alias_names, identifiers, provisional_status, confidence_score,
                    primary_evidence_id, source_citation, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, '[]', '{}', ?, ?, ?, ?, ?, ?, ?)
            """, (
                ent["id"], case_id, ent["name"], ent["entity_type"], ent["sub_category"],
                ent["provisional_status"], ent["confidence_score"], ent["primary_evidence_id"],
                ent["source_citation"], ent["notes"], now, now
            ))

        # 6. Populate Reconstructed Timeline Events
        timeline_events = [
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:14:58Z", 0,
                "Gate 4 Credential Access (Accepted)",
                "CARD-8819 assigned to Dr Aris Thorne registered accepted swipe at Gate 4. Physical presenter unconfirmed.",
                "Terminal Gate 4", created_evidences["EV-003"], "verified", 0.96
            ),
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:15:02Z", 0,
                "Single Subject Enters Gate 4 (CCTV)",
                "One person wearing a dark jacket visible entering Gate 4. Camera coverage has blind area. Face not clearly visible.",
                "Terminal Gate 4", created_evidences["EV-001"], "supported", 0.88
            ),
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:15:00Z", 1,
                "Reported Entry by Vincent Vega & Marcus Kane",
                "Officer Jenkins claims seeing Vincent Vega and Marcus Kane entering together. Visibility was poor.",
                "Terminal Gate 4", created_evidences["EV-002"], "unverified", 0.68
            ),
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:18:31Z", 0,
                "Vault C Security Override Event",
                "System override code SYS-OVR-17 recorded at Vault C. Operator identity unknown.",
                "Vault C", created_evidences["EV-003"], "verified", 0.99
            ),
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:40:00Z", 0,
                "Black Sedan Egress Logged by Dispatch",
                "Dispatch entry records one black sedan leaving Gate 4 toward service road.",
                "Gate 4 / Service Road", created_evidences["EV-004"], "supported", 0.75
            ),
            (
                str(uuid.uuid4()), case_id, "2026-11-12T22:41:00Z", 0,
                "Dark Blue Sedan Observed by Witness",
                "Exit witness note records a dark blue sedan moving toward service road.",
                "Service Road", created_evidences["EV-005"], "supported", 0.72
            )
        ]

        for tid, cid, ets, is_est, title, tdesc, loc, se_id, vstat, conf in timeline_events:
            cur.execute("""
                INSERT INTO timeline_events (
                    id, case_id, event_timestamp, is_timestamp_estimated,
                    title, description, location, supporting_evidence_id,
                    verification_status, confidence_score, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (tid, cid, ets, is_est, title, tdesc, loc, se_id, vstat, conf, now, now))

        # 7. Populate Actual Contradictions Side-by-Side
        cur.execute("""
            INSERT INTO contradictions (
                id, case_id, contradiction_type, severity, status, description,
                first_claim_statement, first_claim_evidence_id,
                conflicting_claim_statement, conflicting_claim_evidence_id,
                resolution_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'detected', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()),
            case_id,
            "number_of_people_observed",
            "high",
            "Potential inconsistency in the number of people observed entering Gate 4.",
            "EV-001 (CCTV Review Log): '22:15:02 — One person wearing a dark jacket is visible entering Gate 4. No second person is visible in the sampled frames.'",
            created_evidences["EV-001"],
            "EV-002 (Officer Jenkins Statement): 'At approximately 22:15, I saw Vincent Vega entering Gate 4 with Marcus Kane. Both appeared to be moving toward the terminal building.'",
            created_evidences["EV-002"],
            "Important limitation: Camera 4 only contains sampled frames and incomplete coverage with a service-road blind area. It cannot conclusively establish that no accomplice existed. Re-interview Officer Jenkins and subpoena uncompressed continuous video.",
            now, now
        ))

        cur.execute("""
            INSERT INTO contradictions (
                id, case_id, contradiction_type, severity, status, description,
                first_claim_statement, first_claim_evidence_id,
                conflicting_claim_statement, conflicting_claim_evidence_id,
                resolution_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'detected', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()),
            case_id,
            "vehicle_color_description",
            "medium",
            "Conflicting vehicle color descriptions between dispatch report and exit witness.",
            "EV-004 (Dispatch Report): 'One black sedan was reported leaving Gate 4 toward the service road at 22:40.'",
            created_evidences["EV-004"],
            "EV-005 (Exit Witness Note): 'A dark blue sedan was observed moving toward the service road at 22:41.'",
            created_evidences["EV-005"],
            "Possible explanation: Low-light sodium vapor night illumination, viewing angles, or multiple distinct vehicles egressing sequentially. Request spectral sensor calibration on Gate 4 cameras.",
            now, now
        ))

        # 8. Record in Audit Logs
        cur.execute("""
            INSERT INTO audit_logs (
                id, case_id, user_id, action, entity_affected,
                record_id, previous_state, new_state, created_at
            ) VALUES (?, ?, ?, 'demo_case_seeded', 'cases', ?, '{}', ?, ?)
        """, (
            str(uuid.uuid4()),
            case_id,
            investigator.user_id,
            case_id,
            json.dumps({"case_number": DEMO_CASE_NUMBER, "exhibits_seeded": len(created_evidences)}),
            now
        ))

        conn.commit()

        cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
        return dict(cur.fetchone())
    finally:
        conn.close()


READER_DEMO_EXHIBIT_FILES = {
    "EV-001_CCTV_Report.txt": "On 12 November 2026, at approximately 22:15, one person wearing a dark jacket was visible entering Gate 4 in the sampled CCTV frames. The face was not sufficiently visible for identity confirmation. The camera had incomplete coverage.",
    "EV-002_Witness_Statement.txt": "Witness Officer Jenkins stated that Vincent Vega entered Gate 4 with Marcus Kane at approximately 22:15. The witness could not clearly see their faces because of poor lighting.",
    "EV-003_Access_Ledger.csv": """timestamp,event,credential_id,assigned_to,result
2026-11-12 22:14:58,Gate 4 Access,CARD-8819,Dr Aris Thorne,Accepted
2026-11-12 22:18:31,Vault C Override,SYS-OVR-17,Unknown,Recorded
"""
}


def ensure_reader_demo_files_exist() -> Dict[str, Path]:
    """Writes the 3 test exhibit files for CASE-DEMO-READER-001 to disk."""
    DEMO_DATA_DIR.mkdir(parents=True, exist_ok=True)
    file_paths = {}
    for filename, content in READER_DEMO_EXHIBIT_FILES.items():
        path = DEMO_DATA_DIR / filename
        if not path.exists():
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        file_paths[filename] = path
    return file_paths


def seed_case_reader_demo_if_missing() -> Dict[str, Any]:
    """
    Idempotent seeder: Checks if CASE-DEMO-READER-001 exists in database.
    If already seeded, returns existing case.
    If missing, creates case, ingests the 3 sample exhibits, creates unified findings,
    entities (with presumption of innocence for Dr Aris Thorne), timeline events,
    and the CCTV vs Witness contradiction.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM cases WHERE case_number = ?", (CASE_READER_DEMO_CASE_NUMBER,))
        existing = cur.fetchone()
        if existing:
            return dict(existing)

        # 1. Physical files
        file_paths = ensure_reader_demo_files_exist()

        # 2. Investigator context
        investigator = InvestigatorContext(
            badge_number="INV-7492",
            full_name="Detective Senior Inspector E. Vance",
            role="lead_investigator",
            organization="Metropolitan Serious Crime Directorate"
        )

        # 3. Create Case
        case_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        desc = (
            "SYNTHETIC TEST DATA — NOT A REAL CASE.\n\n"
            "Operation Nightshade — Case Reader Demonstration.\n"
            "A demonstration case evaluating the Case Reading Workspace on heterogeneous multimodal exhibits:\n"
            "- EV-001_CCTV_Report.txt: Incomplete camera coverage; single subject visible in sampled keyframes.\n"
            "- EV-002_Witness_Statement.txt: Witness statement by Officer Jenkins mentioning Vincent Vega and Marcus Kane entering together.\n"
            "- EV-003_Access_Ledger.csv: Gate 4 entry accepted using credential CARD-8819 (assigned to Dr Aris Thorne) followed by Vault C system override SYS-OVR-17.\n"
        )

        cur.execute("""
            INSERT INTO cases (
                id, case_number, title, description, incident_type,
                incident_date, status, lead_investigator_name, organization_name,
                priority, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, 'critical', ?, ?)
        """, (
            case_id,
            CASE_READER_DEMO_CASE_NUMBER,
            CASE_READER_DEMO_CASE_TITLE,
            desc,
            "Perimeter Breach & Data Vault Tampering",
            "2026-11-12T22:15:00Z",
            investigator.full_name,
            investigator.organization,
            now, now
        ))
        conn.commit()

        # 4. Ingest Exhibits
        exhibit_specs = [
            ("EV-001", "EV-001_CCTV_Report.txt", "cctv", "CCTV Review Report — Terminal Gate 4"),
            ("EV-002", "EV-002_Witness_Statement.txt", "document", "Witness Statement — Officer Jenkins"),
            ("EV-003", "EV-003_Access_Ledger.csv", "document", "Gate 4 Access & Vault C Override Ledger"),
        ]

        created_evidences = {}
        for ev_num, filename, stype, title in exhibit_specs:
            fpath = file_paths[filename]
            with open(fpath, "rb") as f:
                content_bytes = f.read()

            upload_file = UploadFile(
                filename=filename,
                file=io.BytesIO(content_bytes),
                headers={"content-type": "text/plain" if filename.endswith(".txt") else "text/csv"}
            )

            res = upload_evidence(
                case_id=case_id,
                file=upload_file,
                title=title,
                description=f"Synthetic exhibit {ev_num} for Case Reader demonstration.",
                source_type=stype,
                chain_of_custody_officer="Officer D. Miller (ID-4491)",
                collection_date="2026-11-12T22:30:00Z",
                investigator=investigator
            )
            created_evidences[ev_num] = res["evidence_id"]

        # 5. Populate Entities with Presumption of Innocence
        entities_data = [
            {
                "id": str(uuid.uuid4()),
                "name": "Vincent Vega",
                "entity_type": "person",
                "sub_category": "person_of_interest",
                "provisional_status": "unverified",
                "confidence_score": 0.70,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Witness Statement (Officer Jenkins)",
                "notes": "Person mentioned by witness Officer Jenkins as entering Gate 4 at ~22:15. Provisional identity; face was not visible on CCTV."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Marcus Kane",
                "entity_type": "person",
                "sub_category": "person_of_interest",
                "provisional_status": "unverified",
                "confidence_score": 0.65,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Witness Statement (Officer Jenkins)",
                "notes": "Person mentioned as entering Gate 4 with Vincent Vega. Provisional identity; not visible in sampled CCTV frames."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Dr Aris Thorne",
                "entity_type": "person",
                "sub_category": "credential_assignee",
                "provisional_status": "not_classified_as_suspect",
                "confidence_score": 0.95,
                "primary_evidence_id": created_evidences["EV-003"],
                "source_citation": "EV-003 Gate Access Ledger",
                "notes": "Assigned holder of access credential CARD-8819. Record does not establish who physically presented the card at Gate 4. Presumed innocent / not classified as suspect."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Officer Jenkins",
                "entity_type": "person",
                "sub_category": "witness",
                "provisional_status": "verified",
                "confidence_score": 0.98,
                "primary_evidence_id": created_evidences["EV-002"],
                "source_citation": "EV-002 Witness Statement",
                "notes": "Terminal security officer who provided written statement regarding gate observations."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Terminal Gate 4",
                "entity_type": "location",
                "sub_category": "perimeter_gate",
                "provisional_status": "verified",
                "confidence_score": 0.99,
                "primary_evidence_id": created_evidences["EV-001"],
                "source_citation": "EV-001 CCTV Report",
                "notes": "Perimeter entry gate monitored by Camera 4."
            },
            {
                "id": str(uuid.uuid4()),
                "name": "Vault C",
                "entity_type": "location",
                "sub_category": "crime_scene",
                "provisional_status": "verified",
                "confidence_score": 0.99,
                "primary_evidence_id": created_evidences["EV-003"],
                "source_citation": "EV-003 Access Ledger",
                "notes": "Secure storage vault where system override event SYS-OVR-17 occurred at 22:18:31."
            }
        ]

        for ent in entities_data:
            cur.execute("""
                INSERT INTO entities (
                    id, case_id, name, entity_type, sub_category,
                    provisional_status, confidence_score, primary_evidence_id,
                    source_citation, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ent["id"], case_id, ent["name"], ent["entity_type"], ent["sub_category"],
                ent["provisional_status"], ent["confidence_score"], ent["primary_evidence_id"],
                ent["source_citation"], ent["notes"], now, now
            ))

        # 6. Populate Timeline Events
        timeline_events = [
            (
                "2026-11-12T22:14:58Z", 0, "Gate 4 Access Accepted (CARD-8819)",
                "Access credential CARD-8819 presented and accepted at Gate 4 electronic reader. Credential administratively assigned to Dr Aris Thorne.",
                "Terminal Gate 4", created_evidences["EV-003"]
            ),
            (
                "2026-11-12T22:15:00Z", 0, "Gate 4 Entry Observations (CCTV vs. Witness)",
                "CCTV Report logs one person entering in sampled frames with face not visible. Witness Officer Jenkins claims seeing Vincent Vega and Marcus Kane entering together.",
                "Terminal Gate 4", created_evidences["EV-001"]
            ),
            (
                "2026-11-12T22:18:31Z", 0, "Vault C Security System Override (SYS-OVR-17)",
                "Automated system override recorded at Vault C electronic door lock. User identity logged as Unknown.",
                "Vault C", created_evidences["EV-003"]
            )
        ]

        for ts, est, tit, desc_e, loc, evi_id in timeline_events:
            cur.execute("""
                INSERT INTO timeline_events (
                    id, case_id, event_timestamp, is_timestamp_estimated,
                    title, description, location, supporting_evidence_id,
                    verification_status, confidence_score, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'supported', 0.90, ?, ?)
            """, (
                str(uuid.uuid4()), case_id, ts, est, tit, desc_e, loc, evi_id, now, now
            ))

        # 7. Populate Contradiction: CCTV 1 Subject vs. Witness 2 Subjects
        cur.execute("""
            INSERT INTO contradictions (
                id, case_id, contradiction_type, severity, status, description,
                first_claim_statement, first_claim_evidence_id,
                conflicting_claim_statement, conflicting_claim_evidence_id,
                resolution_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'detected', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()),
            case_id,
            "subject_count_discrepancy",
            "high",
            "Potential inconsistency in the number of people observed entering Gate 4.",
            "EV-001 (CCTV Report): 'On 12 November 2026, at approximately 22:15, one person wearing a dark jacket was visible entering Gate 4 in the sampled CCTV frames.'",
            created_evidences["EV-001"],
            "EV-002 (Witness Statement): 'Witness Officer Jenkins stated that Vincent Vega entered Gate 4 with Marcus Kane at approximately 22:15.'",
            created_evidences["EV-002"],
            "Important limitation: Incomplete CCTV coverage means this is a potential inconsistency, not proof that the witness was wrong. Re-interview Officer Jenkins and inspect continuous video.",
            now, now
        ))

        # 8. Record in Audit Logs
        cur.execute("""
            INSERT INTO audit_logs (
                id, case_id, user_id, action, entity_affected,
                record_id, previous_state, new_state, created_at
            ) VALUES (?, ?, ?, 'demo_reader_case_seeded', 'cases', ?, '{}', ?, ?)
        """, (
            str(uuid.uuid4()),
            case_id,
            investigator.user_id,
            case_id,
            json.dumps({"case_number": CASE_READER_DEMO_CASE_NUMBER, "exhibits_seeded": len(created_evidences)}),
            now
        ))

        conn.commit()

        cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
        return dict(cur.fetchone())
    finally:
        conn.close()
