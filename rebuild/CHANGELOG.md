# Changelog — CrimeGraph AI (Version 2 Rebuild)

## [Stage 1: Foundation] - 2026-11-15
### Added
- Independent project workspace established under `rebuild/` with strict separation from previous Evolution project.
- Complete Supabase / PostgreSQL schema definition (`schema.sql`) covering all 11 core tables: `organizations`, `users`, `cases`, `evidence`, `entities`, `relationships`, `timeline_events`, `contradictions`, `analysis_history`, `investigation_summaries`, and `audit_logs`.
- Core configuration (`rebuild/backend/app/core/config.py`) using `pydantic-settings` with `.env.example`.
- Unified Relational `DatabaseManager` with automatic table initialization, foreign key enforcement, and health diagnostics.
- Resilient `Neo4jClient` supporting Neo4j Bolt protocol and in-memory multi-directed graph store with Cytoscape.js export and neighbor traversal.
- Security module (`rebuild/backend/app/core/security.py`) with SHA-256 cryptographic hashing, investigator context verification, and immutable audit logging.
- FastAPI core application (`rebuild/backend/app/main.py`) with CORS, health diagnostic endpoints (`/api/v2/health`), and system status.
- React + TypeScript + Tailwind CSS structure in `rebuild/frontend/` with domain type definitions (`types/investigation.ts`) and 3-panel UI layout.
- Stage 1 Foundation test suite (`rebuild/tests/test_stage1_foundation.py`) passing 5/5 tests (100%).
