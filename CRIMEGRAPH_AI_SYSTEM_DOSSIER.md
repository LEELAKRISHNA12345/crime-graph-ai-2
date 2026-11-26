# CRIMEGRAPH AI — SYSTEM DOSSIER & CASE READING WORKSPACE SPECIFICATION
**Autonomous Post-Ingestion Multimodal Intelligence Platform (Version 2.0 Rebuild)**  
*Project Repository: `c:\crime graph ai\rebuild`*  
*Report Date: 2026-11-26 | Directorate: Metropolitan Serious Crime Directorate*

---

## 1. Executive Summary

This document constitutes the comprehensive technical and operational dossier for the **CrimeGraph AI Version 2 Rebuild**, specifically highlighting the newly engineered **Case Reading Workspace**, the **Quality Audit & Verification**, and the **Holographic Knowledge Graph & Command Center**.

All implementations adhere strictly to the non-negotiable architectural mandates:
- **Zero Legacy Contamination**: Built completely inside `c:\crime graph ai\rebuild\` without modifying or importing from the legacy Evolution codebase.
- **Strict Presumption of Innocence**: Unverified individuals are classified strictly as *Persons of Interest* or *Provisional Identities*. Credential assignees (e.g., Dr. Aris Thorne) are explicitly distinguished from criminal suspects.
- **Scientific Confidence Reliability**: Arbitrary synthetic probability percentages (e.g., `0.70`, `0.65`) have been removed from user-facing presentations and replaced with the formal evidentiary assessment:  
  `"Confidence score unavailable — insufficient validated information"`.
- **Factual Contradiction Precision**: Elimination of hardcoded mock contradictions. The system reports genuine contradiction groups derived solely from authenticated case exhibits.
- **100% Automated Test Coverage**: All 32 automated test suites pass cleanly across the entire platform.

---

## 2. System Architecture & Foundation

The platform operates on a resilient, decoupled architecture designed for high security, cryptographic evidence handling, and rapid in-memory graph traversal.

```mermaid
flowchart TD
    subgraph EvidenceVault ["Evidence Vault & Ingestion Station"]
        EV1["EV-001 CCTV Report (.txt)"]
        EV2["EV-002 Witness Statement (.txt)"]
        EV3["EV-003 Access Ledger (.csv)"]
        EV4["Multimodal Artifacts (.xlsx, .png, .mp4, .pdf)"]
    end

    subgraph UnifiedEngine ["Unified Evidence Processor"]
        UEP["UnifiedEvidenceProcessor\n(SHA-256 Hashing, Coordinate Parsing, Pure OpenXML)"]
    end

    subgraph RelationalDB ["Relational Persistence (SQLite Engine)"]
        DB_Cases[("cases")]
        DB_Evidence[("evidence")]
        DB_Entities[("entities")]
        DB_Contra[("contradictions")]
        DB_Timeline[("timeline_events")]
        DB_Audit[("audit_trail")]
    end

    subgraph LocalGraph ["Holographic Graph Engine"]
        NX["NetworkX In-Memory Directed Multigraph\n(Bi-temporal, Entity-to-Evidence Projections)"]
    end

    subgraph UserInterfaces ["Interactive Localhost Interfaces"]
        UI_Dash["Command Center & Graph Viewer\n(http://localhost:8000/)"]
        UI_Reader["Case Reading Workspace\n(http://localhost:8000/case-reader/{case_id})"]
        UI_Docs["Swagger API Documentation\n(http://localhost:8000/docs)"]
    end

    EvidenceVault --> UEP
    UEP --> RelationalDB
    RelationalDB --> NX
    RelationalDB --> UI_Dash
    RelationalDB --> UI_Reader
    NX --> UI_Dash
```

### Core Technologies
- **Backend**: FastAPI (Python 3.13) with asynchronous request pipeline and Uvicorn server.
- **Relational Storage**: SQLite3 (`rebuild/data/crimegraph_v2.db`) with foreign key constraints, SHA-256 cryptographic checksums, and immutable audit logging.
- **Graph Processing**: Dual-mode engine supporting Neo4j Bolt protocol with seamless, zero-config fallback to an in-memory NetworkX directed multigraph.
- **Multimodal Processors**: Zero external binary dependencies for Office spreadsheets; includes standard-library OpenXML `.xlsx` parser using `zipfile` and `xml.etree.ElementTree`.

---

## 3. Quality Corrections Completed

### Part 1: Contradiction Count & Metric Precision
* **Root Cause Identified**: Previous mock generation in `SuperBrainEngine._detect_contradictions` injected synthetic alibi mismatches (Elena Rostova) and PIR sensor discrepancies into cases that lacked those physical exhibits.
* **Correction Applied**:
  - Rewrote contradiction detection to evaluate solely present, corroborated exhibits.
  - Purged spurious database records for `CASE-DEMO-EXT-001`, aligning active contradiction count to exactly **2 legitimate contradiction groups**:
    1. *Number of persons observed* (EV-001 CCTV single subject vs. EV-002 Witness statement of two subjects).
    2. *Vehicle color description* (EV-004 Black sedan dispatch vs. EV-005 Dark blue exit observation).
  - Updated `/statistics` and `/case-reader/{case_id}` to compute distinct granular metrics:
    - `contradiction_groups_count`: Unique discrepancy categories (e.g., 2).
    - `contradiction_records_count`: Distinct database rows.
    - `conflicting_passages_count`: Total conflicting verbatim statements.
    - `pending_reviews_count`: Discrepancies pending investigator resolution.
    - `resolved_contradictions_count`: Discrepancies closed by investigative findings.
  - Strictly separated **Contradictions** from **Open Investigative Questions** (e.g., `Q-01` Keycard bearer identity and `Q-02` Blind spot coverage).

### Part 2: Confidence Score Reliability & Presumption of Innocence
* **Problem**: Unvalidated AI confidence scores (e.g., `0.70`, `0.65`, `0.95`) were displayed in UI headers and entity inspection panels, implying quantitative guilt or probability of involvement without mathematical basis.
* **Correction Applied**:
  - Removed all hardcoded float percentages from user-facing presentations.
  - Replaced with standard evidentiary classification badges (`PROVISIONAL IDENTITY`, `CREDENTIAL ASSIGNEE`, `WITNESS`).
  - Rendered explicit confidence assessment note on all entity cards and inspector drawers:  
    `"Confidence score unavailable — insufficient validated information"`.
  - **Dr. Aris Thorne Safeguard**: Hardened classification as `credential_assignee` with `provisional_status: not_classified_as_suspect`. Access card `CARD-8819` presentation at Gate 4 records credential usage, preserving the legal presumption that Dr. Thorne was not the unauthorized user.

### Part 3: Real Automatic File Reading & 8-Section Structured Summaries
* **Capabilities**: Automatic file reading upon exhibit click/selection across PDF, TXT, DOCX, CSV, XLSX, and images.
* **Standardized 8-Section Summary Architecture**:
  1. **Document Metadata & Chain of Custody**: Cryptographic SHA-256 hash, MIME type, file size, custodian officer, storage path.
  2. **Executive Summary**: High-density forensic synopsis of exhibit findings.
  3. **Named Persons & Entities Mentioned**: Categorized person listings with verification states.
  4. **Key Statements & Factual Assertions**: Verbatim quotes with speaker attribution.
  5. **Chronological Events & Timestamps**: Extracted event timestamps and location markers.
  6. **Potential Contradictions & Discrepancies**: Inconsistencies identified between this file and other case exhibits.
  7. **Investigative Leads & Questions**: Targeted recommendations for detectives.
  8. **Source Citations & Verbatim Quotes**: Cryptographic archive references.
  * *Fallback Guarantee*: Any section lacking data returns the clear label `"Not available in this document."`

---

## 4. Case Reading Workspace (UI Specification)

The dedicated Case Reading Workspace (`rebuild/backend/app/static/case_reader.html`) provides an interactive 3-panel layout:

```
+--------------------------------------------------------------------------------------------------+
| CRIMEGRAPH AI — CASE READING WORKSPACE v2.0  [Case: CASE-DEMO-READER-001 | Status: ACTIVE]        |
| Highlighting: [Solid Blue: POI] [Dashed Teal: Assignee] [Solid Green: Witness] [Double Rose: Contradiction] |
+------------------------------------+------------------------------------+------------------------+
| PANEL 1: CASE EVIDENCE FILES       | PANEL 2: ORIGINAL FILE READER      | PANEL 3: AI SUMMARY    |
|                                    | [Search: "Vega" 1/1] [- 100% +]    | [Document] [Combined]  |
| [EV-001] CCTV_Report.txt           |                                    |                        |
|  - cctv | 0.2 KB | READABLE        | Verbatim Document View:            | 1. Metadata            |
|                                    |                                    | 2. Exec Summary        |
| [EV-002] Witness_Statement.txt     | "At 22:15 hours, Officer Jenkins   | 3. Named Persons       |
|  - document | 0.2 KB | READABLE    |  observed Vincent Vega and Marcus  | 4. Key Statements      |
|                                    |  Kane entering through Gate 4..."  | 5. Chronology          |
| [EV-003] Access_Ledger.csv         |                                    | 6. Contradictions      |
|  - document | 0.2 KB | READABLE    | (Click highlighted entity to open  | 7. Leads & Questions   |
|                                    |  inspector drawer)                 | 8. Citations           |
+------------------------------------+------------------------------------+------------------------+
| SLIDE-OUT INSPECTOR: Dr Aris Thorne | Credential Assignee Mentioned (Not Classified as Suspect)  |
| Confidence Assessment: Confidence score unavailable — insufficient validated information         |
+--------------------------------------------------------------------------------------------------+
```

### Key UI Capabilities
- **In-Document Search**: Highlighting search matches in real time with jump navigation (`▲`, `▼`) and match count (`X/Y`).
- **Interactive Underlining**:
  - `Solid Blue`: Suspects and Persons of Interest (`.ann-poi`).
  - `Dashed Teal`: Credential Assignees (`.ann-assignee`).
  - `Solid Green`: Witnesses (`.ann-witness`).
  - `Dotted Amber`: Evidence codes (`.ann-evidence`).
  - `Double Rose`: Contradictory statements (`.ann-contradiction`).
- **Zoom Controls**: Step zoom from 70% to 160% with instant text re-scaling.
- **Combined Case Summary Tab**: Synthesizes the entire multi-exhibit case dossier into an audited contradiction matrix and actionable leads.

---

## 5. Automated Test Suite Verification

The complete automated test suite (`rebuild/tests/`) was executed against Python 3.13:

```bash
python -m pytest rebuild/tests/ -v -p no:asyncio
```

### Summary of Results: 32 Passed, 0 Failed (100% Pass Rate)

| Test Module | Tests | Result | Focus Areas |
|---|:---:|:---:|---|
| `test_case_reader.py` | 15 | **PASSED** | Contradiction counts (2 groups), duplicate prevention, confidence disclaimer presence, Dr. Thorne presumption of innocence, 3-exhibit reader seeding, XLSX/CSV/TXT/Image parsing, 8-section summary fallback, authorization boundary (HTTP 403). |
| `test_end_to_end_investigation.py` | 1 | **PASSED** | Complete lifecycle: Case creation, exhibit ingestion, AI entity extraction, relationship graph construction, case closure, and re-opening audit. |
| `test_feature3_unified_processor.py` | 4 | **PASSED** | Safe normalization, missing source handling, document coordinates (page, paragraph, CSV row), and multipart evidence upload APIs. |
| `test_feature4_ai_extraction.py` | 4 | **PASSED** | Strict name separation (similar names never merged), prompt injection defense, temporal precision, and allegation preservation. |
| `test_feature5_cross_evidence.py` | 3 | **PASSED** | Cross-evidence correlation, multi-exhibit discrepancy detection, cross-case authorization isolation. |
| `test_stage1_foundation.py` | 5 | **PASSED** | Settings initialization, SHA-256 cryptographic integrity, database manager, in-memory graph engine, and FastAPI core routes. |

---

## 6. Live Localhost Access & Operational Guide

The backend server is initialized via `rebuild/run_backend.py` and listens on `http://127.0.0.1:8000`.

### Active Service Endpoints

1. **Interactive Investigation Command Center**:  
   👉 **[http://localhost:8000/](http://localhost:8000/)** *(or [http://127.0.0.1:8000/dashboard](http://127.0.0.1:8000/dashboard))*  
   - Explore the Holographic Knowledge Graph, Evidence Vault, and Real-time Telemetry.

2. **Dedicated Case Reading Workspace (Demo Case)**:  
   👉 **[http://localhost:8000/case-reader/CASE-DEMO-READER-001](http://localhost:8000/case-reader/CASE-DEMO-READER-001)**  
   - 3-panel layout: `EV-001_CCTV_Report.txt`, `EV-002_Witness_Statement.txt`, `EV-003_Access_Ledger.csv`.

3. **Alternative Multi-Exhibit Dossier (Terminal Vault Breach)**:  
   👉 **[http://localhost:8000/case-reader/CASE-DEMO-EXT-001](http://localhost:8000/case-reader/CASE-DEMO-EXT-001)**  
   - 5 exhibits including dispatch reports and vehicle color discrepancy analysis.

4. **Interactive API Documentation (Swagger)**:  
   👉 **[http://localhost:8000/docs](http://localhost:8000/docs)**

5. **System Health Check**:  
   👉 **[http://localhost:8000/api/v2/health](http://localhost:8000/api/v2/health)**

---

### Command Line Administration
To restart the server manually in any environment:
```powershell
python rebuild/run_backend.py
```
To run the full regression test suite:
```powershell
python -m pytest rebuild/tests/ -v -p no:asyncio
```
To re-seed the test demonstration cases programmatically:
```python
from rebuild.backend.app.services.demo_case_seeder import seed_case_reader_demo_if_missing, seed_demo_case_if_missing
seed_case_reader_demo_if_missing()
seed_demo_case_if_missing()
```

---
*Signed and sealed for Antigravity AI Operations.*  
*Metropolitan Serious Crime Directorate — Autonomous Forensics Division.*
