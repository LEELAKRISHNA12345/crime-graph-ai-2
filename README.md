# CrimeGraph AI — Multimodal Investigation Intelligence Platform (v2.0)

[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-latest-green.svg)](https://fastapi.tiangolo.com/)
[![Supabase](https://img.shields.io/badge/Database-Supabase%20PostgreSQL-3ECF8E.svg)](https://supabase.com/)
[![pgvector](https://img.shields.io/badge/Vector-pgvector-blue.svg)](https://github.com/pgvector/pgvector)
[![Gemini 3.5](https://img.shields.io/badge/LLM-Gemini%203.5%20Flash%20Lite-orange.svg)](https://ai.google.dev/)
[![Tests](https://img.shields.io/badge/Unit%20Tests-11%2F11%20Passed-brightgreen.svg)]()

> A serious, explainable, and scalable criminal investigation intelligence prototype designed to assist human detectives and analysts by organizing complex evidence, performing Hybrid RAG retrieval, reconstructing timelines, auditing contradictions, and generating evidence-linked structured findings.

---

## ⚖️ Constitutional & Ethical Guardrails

CrimeGraph AI is built strictly as an **investigative decision-support engine**, not an automated judge or jury:
1. **Presumption of Innocence**: The engine is constitutionally barred from declaring any individual guilty or culpable.
2. **Historical Similarity != Guilt**: Historical case parallels are treated strictly as tactical pattern leads, NEVER as evidence of guilt in current proceedings.
3. **No Automated Guilt Scoring**: The system never generates unvalidated suspect rankings or deception scores.
4. **Zero Fabrication**: Every finding MUST trace back to explicit forensic, digital, or testimonial citations.
5. **Certified Forensics Required**: The AI never independently declares DNA or fingerprint matches; lab certification is mandatory.

---

## 🏛️ System Architecture

```
NEW INVESTIGATION
        |
        v
EVIDENCE INGESTION & MULTIMODAL PARSING
(Forensic / DNA, Digital CDR, Testimonial, Text, Image, Video)
        |
        v
SUPABASE POSTGRESQL + PGVECTOR REPOSITORY
(17 Normalized Tables, tsvector Full-Text, Vector(768) Embeddings)
        |
        v
ADVANCED HYBRID RAG
(pgvector Cosine Sim + BM25 Lexical + Reciprocal Rank Fusion)
        |
        v
HISTORICAL CASE COMPARISON (250+ Case Library)
        |
        v
LLM REASONING CORE (Google Gemini 3.5 Flash Lite + Pydantic v2)
        |
        v
KNOWLEDGE GRAPH (NetworkX Traversal, Shortest-Path Evidentiary Chains)
        |
        v
INVESTIGATION ANALYTICS
(Kinematic Velocity Audits, Contradiction Detection, ACH Competing Hypotheses)
        |
        v
EVIDENCE-LINKED FINDINGS & UNCERTAINTY DOSSIER
        |
        v
SWORN HUMAN INVESTIGATOR (Final Authority)
```

---

## 📁 Repository Structure

```
c:\crime graph ai\
├── .env                              # Environment configuration (secrets, gitignored)
├── .env.example                      # Environment configuration template
├── .gitignore
├── requirements.txt                  # Python dependencies
├── README.md
│
├── data/
│   └── historical_cases_250.json     # 250 structured historical criminal cases
│
├── scripts/
│   ├── schema.sql                    # Full PostgreSQL schema for Supabase SQL Editor
│   ├── seed_historical_cases.py      # Seeds cases into RAG index & repository
│   ├── generate_historical_corpus.py # Generates 250 multifaceted cases
│   └── run_validation.py             # Accuracy, precision & latency benchmark
│
├── src/
│   ├── main.py                       # FastAPI application entry point
│   ├── config.py                     # Pydantic Settings (.env loader)
│   │
│   ├── db/                           # Database & repository layer
│   │   ├── connection.py             # Supabase & asyncpg connection factory
│   │   ├── repository.py             # Unified dual-mode entity repository
│   │   ├── schema.py                 # Full SQL DDL definitions in Python
│   │   └── migrations.py             # Database migration executor
│   │
│   ├── schemas/                      # Pydantic v2 data models
│   │   ├── cases.py                  # Case schemas
│   │   ├── evidence.py               # Evidence & forensic models
│   │   ├── persons.py                # Person & statement models
│   │   ├── analysis.py               # Structured LLM output schemas
│   │   └── graph.py                  # Knowledge graph models
│   │
│   ├── rag/                          # Hybrid RAG Engine
│   │   ├── embeddings.py             # Gemini 768-dim embeddings with cache
│   │   ├── semantic_search.py        # Vector similarity search
│   │   ├── keyword_search.py         # Okapi BM25 ranking algorithm
│   │   └── hybrid_retriever.py       # Reciprocal Rank Fusion (RRF)
│   │
│   ├── llm/                          # LLM Reasoning Engine
│   │   ├── adapter.py                # Provider abstraction (Gemini / Mock)
│   │   ├── prompts.py                # Investigative system prompts & guardrails
│   │   └── reasoning.py              # Case analysis & contradiction orchestrator
│   │
│   ├── knowledge_graph/              # Knowledge Graph Engine
│   │   ├── models.py                 # Entity types & source-backed relations
│   │   ├── builder.py                # Graph builder with vis.js export
│   │   └── traversal.py              # Shortest-path chains & centrality
│   │
│   ├── evidence/                     # Multimodal Evidence Processors
│   │   ├── base.py                   # Abstract processor base class
│   │   ├── forensic_processor.py     # DNA / lab reports (with limitations)
│   │   ├── text_processor.py         # Incident reports & documents
│   │   ├── digital_processor.py      # CDR, SMS, and IP logs
│   │   ├── image_processor.py        # Crime scene photos & EXIF
│   │   ├── video_processor.py        # CCTV video metadata
│   │   ├── financial_processor.py    # Banking & location telemetry
│   │   └── statement_processor.py    # Verbatim witness statements
│   │
│   ├── analytics/                    # Specialized Investigation Analytics
│   │   ├── engine.py                 # Unified 8-point analytics engine
│   │   ├── timeline.py               # Kinematic speed / velocity validator
│   │   └── hypotheses.py             # Analysis of Competing Hypotheses (ACH)
│   │
│   └── api/                          # FastAPI REST API Endpoints
│       ├── cases.py                  # Case CRUD
│       ├── evidence.py               # Evidence ingestion
│       ├── search.py                 # Hybrid RAG query endpoint
│       ├── analysis.py               # AI reasoning execution
│       └── graph.py                  # Knowledge graph queries
│
├── tests/                            # Comprehensive Test Suite
│   ├── test_intelligence_engine.py   # 8-point core verification suite
│   ├── test_live_gemini_reasoning.py # Live cloud Gemini 3.5 reasoning test
│   └── test_advanced_analytics.py    # Kinematics & ACH matrix tests
│
└── ui/
    └── app.py                        # Streamlit Testing Console (9 sections)
```

---

## 🚀 Quickstart Guide

### 1. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Configure Environment (`.env`)
Create or edit `.env`:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your_supabase_anon_key_here
SUPABASE_SERVICE_KEY=
SUPABASE_DB_URL=postgresql://postgres:[YOUR-PASSWORD]@your-project.supabase.co:5432/postgres

GOOGLE_API_KEY=your_google_api_key_here
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
```

### 3. Run Validation Tests
```powershell
# 1. Run all unit & analytical tests (11 tests):
python -m pytest tests/test_intelligence_engine.py tests/test_advanced_analytics.py -v

# 2. Run live Gemini reasoning test:
python -m pytest tests/test_live_gemini_reasoning.py -v

# 3. Run quantitative precision & latency benchmark:
python scripts/run_validation.py
```

### 4. Launch the Testing Interface
```powershell
python -m streamlit run ui/app.py
```

### 5. Launch the FastAPI Backend
```powershell
python -m uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation: `http://127.0.0.1:8000/docs`

---

## 🗄️ Supabase Database Deployment

You can deploy the schema in either of two ways:

### Option A: Supabase Dashboard (Fastest, No Password Needed)
1. Open your Supabase Dashboard at `https://supabase.com/dashboard/project/asysalfuengklebnlqsb`.
2. Go to **SQL Editor** in the left navigation.
3. Open `scripts/schema.sql`, copy its entire contents, paste it into the editor, and click **Run**.

### Option B: Automatic Python Migration
Once you have your database password, add it to `SUPABASE_DB_URL` in `.env` and run:
```powershell
python -c "from src.db.migrations import run_migrations; from src.config import get_settings; run_migrations(get_settings().SUPABASE_DB_URL)"
```

---

## 📊 Benchmark Summary

- **Retrieval Precision (@k=1)**: 100.0%
- **Distractor Query Rejection**: 0.0% false positives
- **Average Retrieval Latency**: 613 ms
- **Historical Case Library**: 250 cases loaded and indexed
- **Guardrail Compliance**: 100% (Guilt scoring prohibited, DNA/fingerprint non-identification enforced)
