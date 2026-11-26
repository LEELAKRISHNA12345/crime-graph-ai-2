# ANTIGRAVITY HANDOFF PROMPT — CRIMEGRAPH AI (v2.0 REBUILD)
*Copy and paste this entire file directly into Google Antigravity or any agent to load complete project context, architectural rules, test verification, and live endpoints.*

---

## 1. PROJECT IDENTITY & GOAL
You are working on **CrimeGraph AI (Version 2 Rebuild)**, an Autonomous Post-Ingestion Multimodal Intelligence Platform for criminal and corporate forensic investigations.

- **Workspace Root**: `c:\crime graph ai`
- **Active Codebase**: `c:\crime graph ai\rebuild\` (Strict rule: NEVER modify or import from legacy `c:\crime graph ai\backend` or `c:\crime graph ai\frontend`).
- **Database Engine**: SQLite relational database at `rebuild/data/crimegraph_v2.db`
- **Graph Engine**: Dual-mode Neo4j Bolt + in-memory NetworkX directed multigraph
- **Evidence Storage**: `rebuild/data/evidence/`

---

## 2. STRICT FORENSIC & LEGAL MANDATES
1. **Presumption of Innocence**:
   - Mentions in evidence do not prove guilt or identity.
   - Provisional persons are classified as `provisional` or `person_of_interest`.
   - Credential assignees (e.g., **Dr. Aris Thorne**) whose keycards (`CARD-8819`) appear in entry logs are classified strictly as `credential_assignee` with status `not_classified_as_suspect`.
2. **Confidence Score Suppression**:
   - NEVER output arbitrary synthetic probability scores (e.g. `0.70`, `0.65`, `0.95`) implying guilt.
   - For all unvalidated or provisional findings, output the mandatory legal assessment:  
     `"Confidence score unavailable — insufficient validated information"`.
3. **Contradiction Counting Precision**:
   - Report genuine contradiction groups based solely on corroborated case exhibits.
   - Do NOT inject synthetic alibis or sensors when exhibits are absent.
   - For `CASE-DEMO-READER-001` and `CASE-DEMO-EXT-001`, the system detects exactly **2 contradiction groups**:
     1. Number of persons observed (single subject in CCTV vs. two subjects in witness statement).
     2. Vehicle color description (black sedan in dispatch vs. dark blue sedan at exit).
   - Distinguish contradiction records from conflicting passages and open investigative questions.
4. **Automatic File Reading & Summaries**:
   - The Unified Processor parses TXT, CSV, XLSX, PNG/JPG, MP3, and MP4 without manual extraction prompts.
   - Every file viewed in the Case Reading Workspace automatically generates an **8-section structured AI intelligence summary**:
     1. Document Metadata & Chain of Custody
     2. Executive Summary
     3. Named Persons & Entities Mentioned
     4. Key Statements & Factual Assertions
     5. Chronological Events & Timestamps
     6. Potential Contradictions & Discrepancies
     7. Investigative Leads & Questions
     8. Source Citations & Verbatim Quotes
     *(Any empty section outputs: "Not available in this document.")*

---

## 3. LIVE APPLICATION ROUTES & ENDPOINTS
The application server runs via FastAPI and Uvicorn on port `8000`:

- **Main Dashboard / Command Center**:  
  `http://localhost:8000/` *(or `http://localhost:8000/dashboard`)*
- **Case Reading Workspace**:  
  `http://localhost:8000/case-reader/CASE-DEMO-READER-001`
- **Alternative Demo Dossier**:  
  `http://localhost:8000/case-reader/CASE-DEMO-EXT-001`
- **Interactive Swagger API Docs**:  
  `http://localhost:8000/docs`
- **Health Check & Telemetry**:  
  `http://localhost:8000/api/v2/health`

---

## 4. ESSENTIAL CLI COMMANDS

### Start the Live Server
```powershell
python rebuild/run_backend.py
```

### Run the Full Regression Test Suite (32 Tests Passing)
```powershell
python -m pytest rebuild/tests/ -v -p no:asyncio
```

### Seed Demonstration Cases
```powershell
python -c "from rebuild.backend.app.services.demo_case_seeder import seed_case_reader_demo_if_missing, seed_demo_case_if_missing; seed_case_reader_demo_if_missing(); seed_demo_case_if_missing()"
```

---

## 5. REPOSITORY FILE STRUCTURE
```
c:\crime graph ai\
├── rebuild\
│   ├── backend\app\
│   │   ├── api\
│   │   │   ├── case_reader.py       # Case Reader API & 8-section summarizer
│   │   │   ├── cases.py             # Case management endpoints
│   │   │   ├── evidence.py          # Unified evidence upload & ingestion
│   │   │   ├── super_brain.py       # Cross-evidence correlation & contradiction metrics
│   │   │   └── intelligence.py      # Entity intelligence panels
│   │   ├── core\
│   │   │   └── security.py          # Case authorization boundary & SHA-256
│   │   ├── services\
│   │   │   ├── unified_processor.py # Pure-Python multi-format parser (TXT, CSV, XLSX, Img)
│   │   │   ├── super_brain_engine.py# Contradiction detection engine
│   │   │   └── demo_case_seeder.py  # Demonstration case seeder
│   │   ├── static\
│   │   │   ├── dashboard.html       # Holographic Command Center frontend
│   │   │   └── case_reader.html     # Dedicated 3-panel Case Reading Workspace
│   │   └── main.py                  # FastAPI application entrypoint & lifespan
│   ├── tests\
│   │   ├── test_case_reader.py      # Case Reader & Quality correction test suite (15 tests)
│   │   └── ...                      # Full regression suite (32 tests total, 100% passing)
│   └── run_backend.py               # Backend runner script
├── CRIMEGRAPH_AI_SYSTEM_DOSSIER.md  # Detailed forensic architecture specification
└── ANTIGRAVITY_PROMPT.md            # This handoff file
```
