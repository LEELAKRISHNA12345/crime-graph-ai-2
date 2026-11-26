# CrimeGraph AI – Version 2 Rebuild

## Platform Overview
CrimeGraph AI is a professional, explainable criminal investigation intelligence platform designed to assist human detectives, forensic specialists, and analysts.

### Core Principle
**ONE PLATFORM. FOUR MAIN MODULES. ONE SUPER BRAIN.**
1. **Module 1 – Case Manager**: Complete investigation lifecycle tracking (Active, Completed, Closed/Archived, Reopened).
2. **Module 2 – Evidence Hub**: Multi-format evidentiary ingestion (PDF, Images, CCTV, Audio, Text, CDR), SHA-256 integrity, OCR metadata extraction, duplicate detection, and verification audit.
3. **Module 3 – Intelligence Engine (CrimeGraph Super Brain)**: Coordinates RAG reference libraries, entity resolution with strict provisional identities, evidence-backed relationship discovery, timeline reconstruction, and contradiction detection.
4. **Module 4 – Investigation Dashboard**: 3-panel professional dark navy workspace with interactive Cytoscape.js relationship graph, statistical dashboard, chronological timeline, and evidence-traceable inspector.

---

## Directory Architecture
```
rebuild/
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI REST endpoints
│   │   ├── core/            # Config, security, crypto & audit
│   │   ├── db/              # DatabaseManager (PostgreSQL/Supabase + SQLite) & Neo4jClient
│   │   ├── services/        # Evidence processor, Super Brain, entity, timeline, contradiction engines
│   │   └── main.py          # FastAPI application entry point
│   └── run_backend.py       # Development server launcher
├── frontend/
│   ├── src/
│   │   ├── components/      # 3-Panel workspace components (Cytoscape graph, inspector, timeline)
│   │   ├── types/           # Domain TypeScript definitions
│   │   ├── App.tsx          # Main investigation dashboard
│   │   └── main.tsx         # React root
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── tests/
│   ├── test_stage1_foundation.py
│   └── ...
└── data/
    ├── crimegraph_v2.db     # Relational database persistence
    └── evidence/            # Secure evidence storage vault
```
