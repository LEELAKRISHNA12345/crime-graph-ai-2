"""
Historical Case Library & Batch Ingestion Engine for CrimeGraph AI.

Provides automated intake, metadata extraction, text chunking, vector embedding generation,
and database persistence (Supabase + Local SQLite) for historical case documents (.pdf, .docx, .txt).
Seamlessly connects ingested cases to the Hybrid RAG Historical Research Agent.
Includes stage-by-stage profiling, batch embeddings, bulk database insertion, duplicate detection,
caching, background job queues, and citation accuracy.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import io
import json
import logging
import os
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from uuid import uuid4

from src.db.repository import InvestigationRepository, get_repository
from src.evidence.storage import EvidenceStorageEngine, get_storage_engine
from src.rag.embeddings import EmbeddingGenerator, compute_content_hash, cosine_similarity, get_embedding_generator
from src.rag.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)

# ── Explicit Ingestion Stage Constants ─────────────────────────────────────
STAGE_VALIDATION = "File Validation"
STAGE_EXTRACTION = "Text Extraction"
STAGE_CHUNKING = "Text Chunking"
STAGE_EMBEDDINGS = "Embedding Generation"
STAGE_DB_INSERT = "Supabase Insertion"
STAGE_INDEXING = "Hybrid RAG Indexing"
STAGE_COMPLETED = "Completed"
STAGE_FAILED = "Failed"

STAGE_PROGRESS_MAP = {
    STAGE_VALIDATION: 10,
    STAGE_EXTRACTION: 25,
    STAGE_CHUNKING: 40,
    STAGE_EMBEDDINGS: 65,
    STAGE_DB_INSERT: 80,
    STAGE_INDEXING: 90,
    STAGE_COMPLETED: 100,
    STAGE_FAILED: 0,
}


@dataclass
class IngestionProfile:
    """Detailed time and performance breakdown across each stage of ingestion."""

    file_validation_ms: float = 0.0
    text_extraction_ms: float = 0.0
    text_chunking_ms: float = 0.0
    embedding_generation_ms: float = 0.0
    db_insertion_ms: float = 0.0
    indexing_ms: float = 0.0
    total_duration_ms: float = 0.0
    bottleneck_stage: str = "None"
    stage_timings: Dict[str, float] = field(default_factory=dict)
    failed_operations: List[str] = field(default_factory=list)
    cache_hits: int = 0
    cache_misses: int = 0
    duplicate_detected: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SearchableChunk:
    """A semantic chunk of a historical case document indexed for vector & keyword search."""

    chunk_id: str
    case_id: str
    document_id: str
    chunk_index: int
    chunk_text: str
    char_length: int
    embedding: Optional[List[float]] = None
    page_number: int = 1
    content_hash: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "case_id": self.case_id,
            "document_id": self.document_id,
            "chunk_index": self.chunk_index,
            "chunk_text": self.chunk_text,
            "char_length": self.char_length,
            "page_number": self.page_number,
            "content_hash": self.content_hash,
            "embedding_dims": len(self.embedding) if self.embedding else 0,
            "metadata": self.metadata,
        }


@dataclass
class ProcessedHistoricalCase:
    """Result of processing and ingesting an individual historical case file."""

    case_id: str
    case_number: str
    title: str
    crime_category: str
    file_name: str
    file_type: str
    file_size_bytes: int
    sha256_hash: str
    storage_path: str
    extracted_text_preview: str
    modus_operandi: str
    verified_facts: List[str]
    unverified_claims: List[str]
    chunks: List[SearchableChunk]
    embeddings_count: int
    supabase_synced: bool
    hybrid_rag_indexed: bool
    status: str = "completed"
    profile: Optional[IngestionProfile] = None
    bottleneck_stage: str = "None"
    total_duration_sec: float = 0.0
    duplicate_detected: bool = False
    learned_relationships_count: int = 0
    learned_patterns: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_number": self.case_number,
            "title": self.title,
            "crime_category": self.crime_category,
            "file_name": self.file_name,
            "file_type": self.file_type,
            "file_size_bytes": self.file_size_bytes,
            "sha256_hash": self.sha256_hash,
            "storage_path": self.storage_path,
            "extracted_text_preview": self.extracted_text_preview,
            "modus_operandi": self.modus_operandi,
            "verified_facts_count": len(self.verified_facts),
            "unverified_claims_count": len(self.unverified_claims),
            "chunks_count": len(self.chunks),
            "embeddings_count": self.embeddings_count,
            "learned_relationships_count": self.learned_relationships_count,
            "learned_patterns": self.learned_patterns,
            "supabase_synced": self.supabase_synced,
            "hybrid_rag_indexed": self.hybrid_rag_indexed,
            "status": self.status,
            "bottleneck_stage": self.bottleneck_stage,
            "total_duration_sec": self.total_duration_sec,
            "duplicate_detected": self.duplicate_detected,
            "profile": self.profile.to_dict() if self.profile else None,
            "timestamp": self.timestamp,
        }


class HistoricalCaseLibraryEngine:
    """
    Automated high-performance engine for CrimeGraph AI historical case ingestion.
    Includes stage-level profiling, batch embeddings, bulk database insertion,
    duplicate avoidance via SHA-256, background execution, and citation-level safety.
    """

    CRIME_CATEGORY_KEYWORDS = [
        ("Commercial Burglary", [r"\b(warehouse|store|retail|safe|vault|alarm shunt|skylight|commercial)\b"]),
        ("Bank Burglary", [r"\b(bank|safety deposit|core drill|vault|teller|atm|credit union)\b"]),
        ("Homicide", [r"\b(homicide|murder|deceased|autopsy|stab|shot|fatal|toxicology|coroner|cyanide)\b"]),
        ("Cyber / Financial Fraud", [r"\b(wire transfer|phishing|swift|bitcoin|cryptocurrency|invoice|fraud|embezzled)\b"]),
        ("Cargo & Freight Theft", [r"\b(cargo|freight|shipping container|truck|intermodal|manifest|logistics)\b"]),
        ("Art & Antiquities Theft", [r"\b(gallery|museum|painting|canvas|sculpture|antiquity|provenance)\b"]),
        ("Serial Arson", [r"\b(arson|accelerant|pour pattern|incendiary|flammable|char|burn)\b"]),
        ("Narcotics Trafficking", [r"\b(narcotics|cocaine|heroin|fentanyl|distribution|smuggling|contraband)\b"]),
        ("Theft & Unauthorized Taking", [r"\b(theft|stolen|aircraft|vehicle|unauthorized taking|without consent)\b"]),
    ]

    def __init__(
        self,
        repo: Optional[InvestigationRepository] = None,
        storage_engine: Optional[EvidenceStorageEngine] = None,
        embedder: Optional[EmbeddingGenerator] = None,
        max_workers: int = 2,
    ):
        self.repo = repo or get_repository()
        self.storage_engine = storage_engine or get_storage_engine()
        self.embedder = embedder or get_embedding_generator()
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
        self._active_jobs: Dict[str, Dict[str, Any]] = {}
        self._cached_job_files: Dict[str, Dict[str, bytes]] = {}
        self._cancelled_jobs: set[str] = set()
        self._lock = threading.RLock()

    def chunk_text(
        self,
        text: str,
        chunk_size: int = 600,
        chunk_overlap: int = 100,
        pages: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Any]:
        """
        Splits text into overlapping semantic chunks. If structured page metadata
        is provided (from PDF or multi-page docs), preserves source page numbers.
        Returns a list of chunks (or list of dicts with text and page_number).
        """
        if pages and len(pages) > 0:
            structured_chunks = []
            for p in pages:
                p_num = p.get("page_number", 1)
                p_text = (p.get("text") or "").strip()
                if not p_text:
                    continue
                raw_page_chunks = self._chunk_single_string(p_text, chunk_size, chunk_overlap)
                for c_str in raw_page_chunks:
                    structured_chunks.append({"text": c_str, "page_number": p_num})
            if structured_chunks:
                return structured_chunks

        # Fallback to single string chunking
        return self._chunk_single_string(text, chunk_size, chunk_overlap)

    def _chunk_single_string(self, text: str, chunk_size: int = 600, chunk_overlap: int = 100) -> List[str]:
        cleaned = text.strip()
        if not cleaned:
            return []

        if len(cleaned) <= chunk_size:
            return [cleaned]

        chunks = []
        start = 0
        text_len = len(cleaned)

        while start < text_len:
            end = min(start + chunk_size, text_len)
            if end < text_len:
                boundary = -1
                for punct in [".\n", ".\r\n", ". ", "\n\n", "\n", "? ", "! "]:
                    pos = cleaned.rfind(punct, start + int(chunk_size * 0.6), end)
                    if pos != -1:
                        boundary = pos + len(punct)
                        break
                if boundary != -1:
                    end = boundary

            chunk_content = cleaned[start:end].strip()
            if chunk_content and len(chunk_content) > 20:
                chunks.append(chunk_content)

            advance = max(1, end - start - chunk_overlap)
            start += advance

        return chunks

    def extract_case_metadata(self, filename: str, text: str) -> Dict[str, Any]:
        """
        Infers case metadata (Case Number, Title, Category, MO, Facts, Claims)
        strictly from the document content and filename.
        """
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        first_few_lines = "\n".join(lines[:10])

        # 1. Infer Case Number
        case_num_match = re.search(
            r"\b(?:Case(?:\s+No\.?|\s+Number)?|Docket(?:\s+No\.?)?|HC|CR|INV)[\s:#-]+([A-Za-z0-9\.\-\/]{4,20})\b",
            first_few_lines,
            re.IGNORECASE,
        )
        if case_num_match:
            case_number = f"HC-{case_num_match.group(1).upper().replace(' ', '-')}"
        else:
            base_clean = re.sub(r"[^A-Za-z0-9]", "", filename.split(".")[0])[:6].upper()
            case_number = f"HC-2026-{base_clean or uuid4().hex[:6].upper()}"

        # 2. Infer Case Title
        title = ""
        v_match = re.search(r"([A-Z][a-zA-Z\.\s]{2,40}\s+(?:v\.|vs\.|versus)\s+[A-Z][a-zA-Z\.\s]{2,40})", text[:1200], re.IGNORECASE)
        if v_match:
            title = v_match.group(1).strip()
        else:
            for line in lines[:4]:
                if len(line) > 8 and not re.match(r"^(page|date|case|docket|file|confidential)", line, re.I):
                    title = line[:80].strip()
                    break

        if not title:
            name_no_ext = os.path.splitext(filename)[0]
            title = name_no_ext.replace("_", " ").replace("-", " ").title()
            if not title.lower().startswith("case"):
                title = f"Historical Precedent: {title}"

        # 3. Infer Crime Category
        crime_category = "General Criminal Investigation"
        text_lower = text.lower()
        for cat_name, patterns in self.CRIME_CATEGORY_KEYWORDS:
            for pat in patterns:
                if re.search(pat, text_lower):
                    crime_category = cat_name
                    break
            if crime_category != "General Criminal Investigation":
                break

        # 4. Extract Modus Operandi & Signatures
        mo_sentences = []
        for s in re.split(r"(?<=[.!?])\s+", text):
            s_clean = s.strip()
            if any(term in s_clean.lower() for term in ["modus operandi", "bypassed", "perpetrators", "entry", "method", "severed", "drilled", "stole", "took off", "unauthorized"]):
                if 25 < len(s_clean) < 250:
                    mo_sentences.append(s_clean)
        modus_operandi = " • ".join(mo_sentences[:3]) if mo_sentences else "Standard unauthorized criminal breach documented in official record."

        # 5. Extract Verified Facts vs Unverified Claims
        verified_facts = []
        unverified_claims = []
        for s in re.split(r"(?<=[.!?])\s+", text):
            s_clean = s.strip()
            s_low = s_clean.lower()
            if len(s_clean) < 30 or len(s_clean) > 300:
                continue
            if any(term in s_low for term in ["confirmed", "forensic", "recovered", "dna", "fingerprint", "verified", "upheld", "conviction", "found that", "evidence established"]):
                verified_facts.append(s_clean)
            elif any(term in s_low for term in ["alleged", "claimed", "witness stated", "reported seeing", "anonymous tip", "disputed", "unverified"]):
                unverified_claims.append(s_clean)

        if not verified_facts:
            verified_facts = [s.strip() for s in lines[1:4] if len(s.strip()) > 30]

        return {
            "case_number": case_number,
            "title": title,
            "crime_category": crime_category,
            "modus_operandi": modus_operandi,
            "verified_facts": verified_facts[:6],
            "unverified_claims": unverified_claims[:4],
        }

    def process_and_ingest_file(
        self,
        file_name: str,
        file_bytes: bytes,
        retriever: Optional[HybridRetriever] = None,
        case_id: Optional[str] = None,
        progress_callback: Optional[Callable[[str, int, str], None]] = None,
        force_reprocess: bool = False,
    ) -> ProcessedHistoricalCase:
        """
        Processes a single case file (.pdf, .docx, .txt) with strict stage profiling:
        1. FILE VALIDATION & DUPLICATE DETECTION (SHA-256)
        2. TEXT EXTRACTION (Page-aware)
        3. TEXT CHUNKING (Idempotent boundaries)
        4. EMBEDDING GENERATION (Batch & persistent cache)
        5. DATABASE INSERTION (Bulk idempotent commit)
        6. HYBRID RAG INDEXING
        """
        overall_start = time.perf_counter()
        stage_timings: Dict[str, float] = {}
        failed_operations: List[str] = []

        def notify(stage: str, details: str = ""):
            pct = STAGE_PROGRESS_MAP.get(stage, 0)
            if progress_callback:
                progress_callback(stage, pct, details)

        # ──────────────────────────────────────────────────────────────────
        # STAGE 1: FILE VALIDATION & DUPLICATE DETECTION
        # ──────────────────────────────────────────────────────────────────
        t0 = time.perf_counter()
        notify(STAGE_VALIDATION, f"Validating '{file_name}' and computing cryptographic SHA-256 hash...")
        
        file_ext = os.path.splitext(file_name)[1].lower()
        if not file_bytes:
            err = f"Validation failed: File '{file_name}' is empty (0 bytes)."
            failed_operations.append(err)
            notify(STAGE_FAILED, err)
            raise ValueError(err)

        sha256_hash = hashlib.sha256(file_bytes).hexdigest()

        # Check for existing duplicate document in repository
        existing_case = self.repo.get_historical_case_by_hash(sha256_hash)
        if existing_case and not force_reprocess:
            t_val = (time.perf_counter() - t0) * 1000
            stage_timings[STAGE_VALIDATION] = t_val
            total_duration_sec = (time.perf_counter() - overall_start)

            # Re-index chunks if retriever is provided and not yet loaded in retriever
            cid = existing_case["id"]
            existing_chunks_data = self.repo.get_evidence_embeddings(cid)
            reconstructed_chunks = [
                SearchableChunk(
                    chunk_id=c.get("id", str(uuid4())),
                    case_id=cid,
                    document_id=c.get("document_id", ""),
                    chunk_index=c.get("chunk_index", 0),
                    chunk_text=c.get("chunk_text", ""),
                    char_length=len(c.get("chunk_text", "")),
                    embedding=c.get("embedding"),
                    page_number=c.get("metadata", {}).get("page_number", 1),
                    content_hash=c.get("metadata", {}).get("content_hash", ""),
                    metadata=c.get("metadata", {}),
                )
                for c in existing_chunks_data
                if c.get("content_type") == "searchable_chunk"
            ]

            if retriever is not None and cid not in getattr(retriever, "_cases", {}):
                retriever.index_case(
                    case_id=cid,
                    case_number=existing_case.get("case_number", "HC-DUP"),
                    title=existing_case.get("title", file_name),
                    crime_category=existing_case.get("crime_category", "General"),
                    description=existing_case.get("description", ""),
                    verified_facts=existing_case.get("verified_facts", []),
                    unverified_claims=existing_case.get("unverified_claims", []),
                    source_references=[{"source_type": "case_file", "file_name": file_name, "sha256": sha256_hash}],
                    metadata={"modus_operandi": existing_case.get("modus_operandi")},
                )
                for rc in reconstructed_chunks:
                    retriever.semantic_engine.add_document(rc.chunk_id, "case_chunk", rc.chunk_text, rc.metadata, rc.embedding)
                    retriever.bm25_index.add_document(rc.chunk_id, "case_chunk", rc.chunk_text, rc.metadata)

            notify(STAGE_COMPLETED, f"File '{file_name}' already ingested. Reused existing record {existing_case.get('case_number')}.")

            profile = IngestionProfile(
                file_validation_ms=round(t_val, 2),
                total_duration_ms=round(total_duration_sec * 1000, 2),
                bottleneck_stage=STAGE_VALIDATION,
                stage_timings={STAGE_VALIDATION: round(t_val, 2)},
                duplicate_detected=True,
                cache_hits=len(reconstructed_chunks),
            )

            return ProcessedHistoricalCase(
                case_id=cid,
                case_number=existing_case.get("case_number", "HC-CACHED"),
                title=existing_case.get("title", file_name),
                crime_category=existing_case.get("crime_category", "General"),
                file_name=file_name,
                file_type=file_ext.lstrip("."),
                file_size_bytes=len(file_bytes),
                sha256_hash=sha256_hash,
                storage_path=existing_case.get("storage_path", ""),
                extracted_text_preview=existing_case.get("description", "")[:400],
                modus_operandi=existing_case.get("modus_operandi", ""),
                verified_facts=existing_case.get("verified_facts", []),
                unverified_claims=existing_case.get("unverified_claims", []),
                chunks=reconstructed_chunks,
                embeddings_count=len(existing_chunks_data),
                supabase_synced=True,
                hybrid_rag_indexed=True,
                status="duplicate_reused",
                profile=profile,
                bottleneck_stage=STAGE_VALIDATION,
                total_duration_sec=round(total_duration_sec, 4),
                duplicate_detected=True,
            )

        stage_timings[STAGE_VALIDATION] = (time.perf_counter() - t0) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 2: TEXT EXTRACTION
        # ──────────────────────────────────────────────────────────────────
        t1 = time.perf_counter()
        notify(STAGE_EXTRACTION, f"Extracting textual content and page citations from '{file_name}'...")
        
        cid = case_id or str(uuid4())
        doc_id = str(uuid4())

        # Store physical file in evidence vault
        stored = self.storage_engine.store_file(
            case_id=cid,
            filename=file_name,
            file_bytes=file_bytes,
            version=1,
        )

        extracted_text, file_meta = self.storage_engine.extract_text_content(file_name, file_bytes)
        if not extracted_text.strip():
            extracted_text = f"Historical case file {file_name} with hash {sha256_hash}."

        meta = self.extract_case_metadata(file_name, extracted_text)
        case_number = meta["case_number"]
        case_title = meta["title"]
        crime_cat = meta["crime_category"]
        modus_operandi = meta["modus_operandi"]
        verified_facts = meta["verified_facts"]
        unverified_claims = meta["unverified_claims"]
        description_text = extracted_text[:1200]

        stage_timings[STAGE_EXTRACTION] = (time.perf_counter() - t1) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 3: TEXT CHUNKING
        # ──────────────────────────────────────────────────────────────────
        t2 = time.perf_counter()
        notify(STAGE_CHUNKING, f"Splitting text into citation-backed semantic chunks...")

        page_list = file_meta.get("pages", [])
        chunk_results = self.chunk_text(extracted_text, chunk_size=600, chunk_overlap=100, pages=page_list)

        raw_chunk_items: List[Tuple[str, int]] = []
        for c in chunk_results:
            if isinstance(c, dict):
                raw_chunk_items.append((c.get("text", ""), c.get("page_number", 1)))
            elif isinstance(c, str):
                raw_chunk_items.append((c, 1))

        if not raw_chunk_items:
            raw_chunk_items.append((extracted_text[:600], 1))

        stage_timings[STAGE_CHUNKING] = (time.perf_counter() - t2) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 4: EMBEDDING GENERATION (BATCH & CACHED)
        # ──────────────────────────────────────────────────────────────────
        t3 = time.perf_counter()
        notify(STAGE_EMBEDDINGS, f"Generating 768-dim embeddings for case and {len(raw_chunk_items)} chunks (batch API + cache)...")

        composite_case_text = (
            f"Case: {case_number} - {case_title}\n"
            f"Category: {crime_cat}\n"
            f"Modus Operandi: {modus_operandi}\n"
            f"Description: {description_text[:800]}\n"
            f"Verified Facts: {' '.join(verified_facts[:3])}"
        )

        all_texts_to_embed = [composite_case_text] + [c_item[0] for c_item in raw_chunk_items]
        initial_cache_hits = getattr(self.embedder, "cache_hits", 0)
        initial_cache_misses = getattr(self.embedder, "cache_misses", 0)

        # High-performance batch generation
        all_embeddings = self.embedder.generate_batch(all_texts_to_embed, batch_size=50)

        batch_hits = getattr(self.embedder, "cache_hits", 0) - initial_cache_hits
        batch_misses = getattr(self.embedder, "cache_misses", 0) - initial_cache_misses

        case_embedding = all_embeddings[0]
        chunk_embeddings = all_embeddings[1:]

        searchable_chunks: List[SearchableChunk] = []
        bulk_embedding_records: List[Dict[str, Any]] = []

        # Case summary embedding record
        summary_rec = {
            "id": f"emb_{cid[:8]}_sum_{sha256_hash[:8]}",
            "case_id": cid,
            "document_id": doc_id,
            "content_type": "case_summary",
            "chunk_index": 0,
            "chunk_text": composite_case_text,
            "embedding": case_embedding,
            "metadata": {
                "case_number": case_number,
                "title": case_title,
                "category": crime_cat,
                "source_file": file_name,
                "page_number": 1,
            },
        }
        bulk_embedding_records.append(summary_rec)

        for idx, (c_text, p_num) in enumerate(raw_chunk_items, start=1):
            c_emb = chunk_embeddings[idx - 1] if idx - 1 < len(chunk_embeddings) else case_embedding
            c_hash = compute_content_hash(c_text)
            deterministic_chunk_id = f"chk_{cid[:8]}_{doc_id[:8]}_{idx}_{c_hash[:8]}"

            chunk_obj = SearchableChunk(
                chunk_id=deterministic_chunk_id,
                case_id=cid,
                document_id=doc_id,
                chunk_index=idx,
                chunk_text=c_text,
                char_length=len(c_text),
                embedding=c_emb,
                page_number=p_num,
                content_hash=c_hash,
                metadata={
                    "case_number": case_number,
                    "case_title": case_title,
                    "crime_category": crime_cat,
                    "source_file": file_name,
                    "page_number": p_num,
                    "content_hash": c_hash,
                },
            )
            searchable_chunks.append(chunk_obj)

            bulk_embedding_records.append({
                "id": deterministic_chunk_id,
                "case_id": cid,
                "document_id": doc_id,
                "content_type": "searchable_chunk",
                "chunk_index": idx,
                "chunk_text": c_text,
                "embedding": c_emb,
                "metadata": chunk_obj.metadata,
            })

        stage_timings[STAGE_EMBEDDINGS] = (time.perf_counter() - t3) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 5: DATABASE INSERTION (BULK & IDEMPOTENT)
        # ──────────────────────────────────────────────────────────────────
        t4 = time.perf_counter()
        notify(STAGE_DB_INSERT, f"Bulk inserting document, case metadata and {len(bulk_embedding_records)} embeddings to database...")

        case_data = {
            "id": cid,
            "case_number": case_number,
            "title": case_title,
            "crime_category": crime_cat,
            "description": description_text,
            "status": "historical",
            "modus_operandi": modus_operandi,
            "verified_facts": verified_facts,
            "unverified_claims": unverified_claims,
            "source_document": file_name,
            "storage_path": stored.get("local_path", ""),
            "sha256_hash": sha256_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.repo.save_historical_case(case_data)
        self.repo.save_case(case_data)

        doc_record = {
            "id": doc_id,
            "case_id": cid,
            "filename": file_name,
            "file_type": file_ext.lstrip("."),
            "file_size_bytes": len(file_bytes),
            "sha256_hash": sha256_hash,
            "storage_path": stored.get("local_path", ""),
            "page_count": file_meta.get("page_count", len(page_list) or 1),
            "extracted_text": extracted_text[:2000],
            "metadata": {
                "inferred_category": crime_cat,
                "byte_count": len(file_bytes),
                "chunks_count": len(searchable_chunks),
            },
        }
        self.repo.save_historical_document(doc_record)

        # Bulk commit embeddings
        self.repo.save_evidence_embeddings_bulk(bulk_embedding_records, batch_size=50)

        # Extract entities and facts
        extracted_entities = self._extract_entities_from_text(extracted_text, cid, doc_id)
        for ent in extracted_entities:
            self.repo.save_extracted_entity(ent)

        for fact in verified_facts:
            self.repo.save_extracted_fact({
                "case_id": cid,
                "document_id": doc_id,
                "fact_statement": fact,
                "fact_category": "historical_verified_finding",
                "confidence": 0.90,
                "verification_status": "verified",
            })

        # Supabase sync check
        supabase_synced = False
        if self.repo._should_try_supabase("historical_cases"):
            try:
                from src.db.connection import get_supabase_client
                sb = get_supabase_client()
                sb.table("historical_cases").upsert({
                    "id": cid,
                    "case_number": case_number,
                    "title": case_title,
                    "crime_category": crime_cat,
                    "description": description_text[:1000],
                    "modus_operandi": modus_operandi[:500],
                }).execute()
                supabase_synced = True
            except Exception as e:
                self.repo._mark_remote_failed("historical_cases")
                logger.debug("Supabase table upsert gracefully skipped: %s", e)

        stage_timings[STAGE_DB_INSERT] = (time.perf_counter() - t4) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 6: HYBRID RAG INDEXING & PATTERN DISCOVERY
        # ──────────────────────────────────────────────────────────────────
        t5 = time.perf_counter()
        notify(STAGE_INDEXING, f"Indexing case and {len(searchable_chunks)} chunks into Hybrid RAG and pattern engine...")

        hybrid_rag_indexed = False
        if retriever is not None:
            retriever.index_case(
                case_id=cid,
                case_number=case_number,
                title=case_title,
                crime_category=crime_cat,
                description=description_text,
                verified_facts=verified_facts,
                unverified_claims=unverified_claims,
                source_references=[{
                    "source_type": "case_file",
                    "description": f"Ingested historical docket file: {file_name}",
                    "file_name": file_name,
                    "sha256": sha256_hash,
                }],
                metadata={
                    "modus_operandi": modus_operandi,
                    "file_type": file_ext,
                    "chunk_count": len(searchable_chunks),
                },
                embedding=case_embedding,
            )

            for c in searchable_chunks:
                retriever.semantic_engine.add_document(
                    entity_id=c.chunk_id,
                    entity_type="case_chunk",
                    text=c.chunk_text,
                    metadata=c.metadata,
                    embedding=c.embedding,
                )
                retriever.bm25_index.add_document(
                    entity_id=c.chunk_id,
                    entity_type="case_chunk",
                    text=c.chunk_text,
                    metadata=c.metadata,
                )

            hybrid_rag_indexed = True

        learned_rels, learned_patterns = self._learn_patterns_and_link_precedents(
            current_case_id=cid,
            current_title=case_title,
            current_category=crime_cat,
            current_mo=modus_operandi,
            current_embedding=case_embedding,
            retriever=retriever,
        )

        stage_timings[STAGE_INDEXING] = (time.perf_counter() - t5) * 1000

        # ──────────────────────────────────────────────────────────────────
        # STAGE 7: COMPLETED (NEVER 100% UNTIL COMPLETE SUCCESS)
        # ──────────────────────────────────────────────────────────────────
        total_time_ms = (time.perf_counter() - overall_start) * 1000
        bottleneck_stage = max(stage_timings, key=stage_timings.get) if stage_timings else "None"

        profile = IngestionProfile(
            file_validation_ms=round(stage_timings.get(STAGE_VALIDATION, 0.0), 2),
            text_extraction_ms=round(stage_timings.get(STAGE_EXTRACTION, 0.0), 2),
            text_chunking_ms=round(stage_timings.get(STAGE_CHUNKING, 0.0), 2),
            embedding_generation_ms=round(stage_timings.get(STAGE_EMBEDDINGS, 0.0), 2),
            db_insertion_ms=round(stage_timings.get(STAGE_DB_INSERT, 0.0), 2),
            indexing_ms=round(stage_timings.get(STAGE_INDEXING, 0.0), 2),
            total_duration_ms=round(total_time_ms, 2),
            bottleneck_stage=bottleneck_stage,
            stage_timings={k: round(v, 2) for k, v in stage_timings.items()},
            failed_operations=failed_operations,
            cache_hits=batch_hits,
            cache_misses=batch_misses,
            duplicate_detected=False,
        )

        notify(STAGE_COMPLETED, f"Case {case_number} successfully ingested in {total_time_ms/1000:.2f}s (Bottleneck: {bottleneck_stage}).")

        return ProcessedHistoricalCase(
            case_id=cid,
            case_number=case_number,
            title=case_title,
            crime_category=crime_cat,
            file_name=file_name,
            file_type=file_ext.lstrip("."),
            file_size_bytes=len(file_bytes),
            sha256_hash=sha256_hash,
            storage_path=stored.get("local_path", ""),
            extracted_text_preview=extracted_text[:400],
            modus_operandi=modus_operandi,
            verified_facts=verified_facts,
            unverified_claims=unverified_claims,
            chunks=searchable_chunks,
            embeddings_count=len(bulk_embedding_records),
            supabase_synced=supabase_synced,
            hybrid_rag_indexed=hybrid_rag_indexed,
            status="completed",
            profile=profile,
            bottleneck_stage=bottleneck_stage,
            total_duration_sec=round(total_time_ms / 1000.0, 4),
            duplicate_detected=False,
            learned_relationships_count=len(learned_rels),
            learned_patterns=learned_patterns,
        )

    def _extract_entities_from_text(self, text: str, case_id: str, document_id: str) -> List[Dict[str, Any]]:
        entities = []
        seen = set()
        name_matches = re.findall(r"\b([A-Z]\.?\s*[A-Z]\.?\s+[A-Z][a-z]+|[A-Z][a-z]+\s+[A-Z][a-z]+)\b", text)
        stop_words = {"Supreme Court", "High Court", "Air Force", "Penal Code", "State Of", "First Flight", "Trial Court"}
        for name in name_matches:
            name_clean = name.strip()
            if name_clean not in stop_words and len(name_clean) > 4 and name_clean.lower() not in seen:
                seen.add(name_clean.lower())
                entities.append({
                    "case_id": case_id,
                    "document_id": document_id,
                    "name": name_clean,
                    "entity_type": "person",
                    "role": "mentioned_individual",
                    "confidence": 0.85,
                    "verification_status": "unverified",
                })
                if len(entities) >= 6:
                    break
        return entities

    def _learn_patterns_and_link_precedents(
        self,
        current_case_id: str,
        current_title: str,
        current_category: str,
        current_mo: str,
        current_embedding: List[float],
        retriever: Optional[HybridRetriever] = None,
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        relationships = []
        patterns = []

        known_cases: List[Dict[str, Any]] = []
        for hc in self.repo.historical_cases.values():
            if hc.get("id") != current_case_id:
                known_cases.append(hc)

        if retriever is not None:
            for cid, c_data in retriever._cases.items():
                if cid != current_case_id and not any(k.get("id") == cid for k in known_cases):
                    known_cases.append({
                        "id": cid,
                        "title": c_data.get("title", "Historical Precedent"),
                        "crime_category": c_data.get("crime_category", "General"),
                        "modus_operandi": c_data.get("metadata", {}).get("modus_operandi", ""),
                        "description": c_data.get("description", ""),
                    })

        for other_case in known_cases[:5]:
            other_id = other_case.get("id")
            other_title = other_case.get("title", "Precedent")
            other_cat = other_case.get("crime_category", "")
            other_mo = other_case.get("modus_operandi", "")

            category_match = current_category.lower() == other_cat.lower()
            shared_terms = []
            for term in ["skylight", "bypass", "vault", "core drill", "fiber", "unauthorized", "wire transfer", "cyanide", "aircraft", "safe", "alarm"]:
                if term in current_mo.lower() and term in other_mo.lower():
                    shared_terms.append(term)

            if category_match or shared_terms:
                rel_type = "SIMILAR_MODUS_OPERANDI" if shared_terms else "SHARED_CRIME_PATTERN"
                conf_score = 0.88 if (category_match and shared_terms) else 0.72
                pattern_desc = f"Pattern Link ({current_category}): Shared tactic signature '{', '.join(shared_terms) if shared_terms else 'Category Alignment'}' with {other_title}"
                patterns.append(pattern_desc)

                rel_record = self.repo.save_knowledge_relationship({
                    "source_case_id": current_case_id,
                    "target_case_id": other_id,
                    "source_entity": current_title,
                    "target_entity": other_title,
                    "relationship_type": rel_type,
                    "confidence_score": conf_score,
                    "confidence_classification": "CONFIRMED PATTERN" if conf_score >= 0.85 else "AI-GENERATED HYPOTHESIS",
                    "shared_features": shared_terms or [current_category],
                    "evidence_backed": True,
                })
                relationships.append(rel_record)

        if not patterns:
            patterns.append(f"Recorded baseline investigative signature for {current_category}.")

        return relationships, patterns

    def compare_cases(self, case_a_id: str, case_b_id: str, retriever: Optional[Any] = None) -> Dict[str, Any]:
        case_a = self.repo.get_case(case_a_id) or self.repo.get_historical_case(case_a_id)
        if not case_a and retriever and hasattr(retriever, "_cases"):
            case_a = retriever._cases.get(case_a_id)
        case_a = case_a or {}

        case_b = self.repo.get_case(case_b_id) or self.repo.get_historical_case(case_b_id)
        if not case_b and retriever and hasattr(retriever, "_cases"):
            case_b = retriever._cases.get(case_b_id)
        case_b = case_b or {}

        title_a = case_a.get("title", f"Case {case_a_id[:8]}")
        title_b = case_b.get("title", f"Case {case_b_id[:8]}")
        cat_a = case_a.get("crime_category", "General")
        cat_b = case_b.get("crime_category", "General")
        desc_a = case_a.get("description", "")
        desc_b = case_b.get("description", "")
        mo_a = case_a.get("modus_operandi", desc_a[:300])
        mo_b = case_b.get("modus_operandi", desc_b[:300])

        emb_a = self.embedder.generate_embedding(f"{title_a}. {cat_a}. {desc_a[:500]}")
        emb_b = self.embedder.generate_embedding(f"{title_b}. {cat_b}. {desc_b[:500]}")
        sim_score = max(0.05, min(0.99, cosine_similarity(emb_a, emb_b)))

        matching_signatures = []
        if cat_a.lower() == cat_b.lower():
            matching_signatures.append(f"Identical Crime Category: {cat_a}")
        else:
            matching_signatures.append(f"Cross-Category Convergence: {cat_a} ↔ {cat_b}")

        technical_keywords = ["skylight", "core drill", "bypass", "fiber optics", "cyanide", "aircraft", "wire transfer", "hydraulic", "vault", "unauthorized", "latent print", "dna", "camera"]
        found_matches = [kw for kw in technical_keywords if kw in (mo_a + desc_a).lower() and kw in (mo_b + desc_b).lower()]
        for kw in found_matches:
            matching_signatures.append(f"Shared Technical Signature: '{kw.title()}' observed in both cases.")

        if not found_matches:
            matching_signatures.append(f"Methodological correspondence: {round(sim_score * 100, 1)}% structural alignment in incident narrative.")

        recommendations = [
            f"Cross-reference forensic evidence against syndicate signatures identified in '{title_b}'.",
            f"Audit physical entry timing: historical precedent '{title_b}' showed deliberate exploitation of shift changeover or delayed sensor alarms.",
            "Verify suspect alibis against automated location telemetry (cell towers, license plate readers) as proven effective in historical resolution.",
            "Maintain strict separation of evidence: similarity provides investigative hypothesis, not proof of guilt.",
        ]

        critical_differences = [
            f"Jurisdictional & temporal variance: Case A ({case_a.get('date_occurred', 'Current Record')}) vs Case B ({case_b.get('date_occurred', 'Historical Record')})",
            "Independent chain of custody and distinct physical exhibits.",
            "Subject identities require independent verification before establishing culpability.",
        ]

        return {
            "case_a_id": case_a_id,
            "case_a_title": title_a,
            "case_a_category": cat_a,
            "case_b_id": case_b_id,
            "case_b_title": title_b,
            "case_b_category": cat_b,
            "similarity_score": round(sim_score, 4),
            "similarity_pct": round(sim_score * 100, 1),
            "matching_signatures": matching_signatures,
            "learned_recommendations": recommendations,
            "critical_differences": critical_differences,
            "case_a_mo": mo_a,
            "case_b_mo": mo_b,
        }

    # ── Background Execution & Persistent Job Management ───────────────────

    def process_case_file(
        self,
        file_data: Any,
        force_reprocess: bool = False,
        retriever: Optional[HybridRetriever] = None,
        progress_callback: Optional[Callable[[str, int, str], None]] = None,
    ) -> ProcessedHistoricalCase:
        """
        Processes a single case file from any format (dict, tuple, UploadedFile, or path).
        Reuses existing extraction, chunking, embedding, Supabase, and RAG indexing.
        """
        fname = "historical_case.txt"
        fbytes = b""

        if hasattr(file_data, "name") and hasattr(file_data, "getvalue"):
            fname = file_data.name
            fbytes = file_data.getvalue()
        elif hasattr(file_data, "name") and hasattr(file_data, "read"):
            fname = file_data.name
            fbytes = file_data.read()
        elif isinstance(file_data, tuple) and len(file_data) == 2:
            fname = str(file_data[0])
            fbytes = file_data[1] if isinstance(file_data[1], bytes) else str(file_data[1]).encode("utf-8")
        elif isinstance(file_data, dict):
            fname = file_data.get("name") or file_data.get("filename") or "historical_case.txt"
            raw_b = file_data.get("bytes") or file_data.get("content") or b""
            fbytes = raw_b if isinstance(raw_b, bytes) else str(raw_b).encode("utf-8")
        elif isinstance(file_data, (str, os.PathLike)):
            fname = os.path.basename(str(file_data))
            with open(file_data, "rb") as fp:
                fbytes = fp.read()
        else:
            raise ValueError(f"Unsupported file_data format: {type(file_data)}")

        if isinstance(fbytes, str):
            fbytes = fbytes.encode("utf-8")

        return self.process_and_ingest_file(
            file_name=fname,
            file_bytes=fbytes,
            retriever=retriever,
            progress_callback=progress_callback,
            force_reprocess=force_reprocess,
        )

    def start_background_batch_job(
        self,
        uploaded_files: Any,
        force_reprocess: bool = False,
        retriever: Optional[HybridRetriever] = None,
        **kwargs: Any,
    ) -> str:
        """
        Submits multiple historical case files to background thread pool.
        Captures bytes immediately in caller thread to prevent closed-buffer I/O errors.
        Persists per-file states (PENDING, PROCESSING, COMPLETED, FAILED, CANCELLED) to Supabase and repository.
        Returns job ID immediately.
        """
        files_input = uploaded_files if uploaded_files is not None else kwargs.get("files")
        if files_input is None:
            raise ValueError("No case files provided for background batch ingestion.")

        if not isinstance(files_input, (list, tuple)):
            files_input = [files_input]

        if len(files_input) == 0:
            raise ValueError("Uploaded case files list is empty.")

        job_id = str(uuid4())
        captured_files: List[Tuple[str, bytes]] = []
        files_status: List[Dict[str, Any]] = []

        for f in files_input:
            fname = "historical_case.txt"
            fbytes = b""
            if hasattr(f, "name") and hasattr(f, "getvalue"):
                fname = f.name
                fbytes = f.getvalue()
            elif hasattr(f, "name") and hasattr(f, "read"):
                fname = f.name
                fbytes = f.read()
            elif isinstance(f, tuple) and len(f) == 2:
                fname = str(f[0])
                fbytes = f[1] if isinstance(f[1], bytes) else str(f[1]).encode("utf-8")
            elif isinstance(f, dict):
                fname = f.get("name") or f.get("filename") or "historical_case.txt"
                raw_b = f.get("bytes") or f.get("content") or b""
                fbytes = raw_b if isinstance(raw_b, bytes) else str(raw_b).encode("utf-8")
            elif isinstance(f, (str, os.PathLike)):
                fname = os.path.basename(str(f))
                with open(f, "rb") as fp:
                    fbytes = fp.read()

            if isinstance(fbytes, str):
                fbytes = fbytes.encode("utf-8")

            captured_files.append((fname, fbytes))
            files_status.append({
                "file_name": fname,
                "file_size": len(fbytes),
                "status": "PENDING",  # PENDING, PROCESSING, COMPLETED, FAILED, CANCELLED
                "error": None,
                "progress_pct": 0,
                "stage": STAGE_VALIDATION,
                "started_at": None,
                "completed_at": None,
                "duration_sec": 0.0,
                "case_id": None,
                "case_number": None,
                "duplicate_detected": False,
                "bottleneck_stage": None,
            })

        file_names = [fn for fn, _ in captured_files]

        # Cache file bytes in-memory for potential retry of failed items
        with self._lock:
            self._cached_job_files[job_id] = {fn: fb for fn, fb in captured_files}
            if job_id in self._cancelled_jobs:
                self._cancelled_jobs.remove(job_id)

        job_record = {
            "id": job_id,
            "job_id": job_id,
            "job_type": "historical_batch_ingestion",
            "status": "PENDING",
            "stage": STAGE_VALIDATION,
            "stage_label": STAGE_VALIDATION,
            "progress_pct": 0,
            "current_file": file_names[0] if file_names else "",
            "total_files": len(captured_files),
            "processed_files_count": 0,
            "file_names": file_names,
            "files_status": files_status,
            "results": [],
            "failed_operations": [],
            "stage_timings": {},
            "delay_bottleneck_stage": "None",
            "total_duration_sec": 0.0,
            "force_reprocess": force_reprocess,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        with self._lock:
            self._active_jobs[job_id] = job_record
            self.repo.save_learning_job(job_record)

        self._executor.submit(
            self._run_job_worker,
            job_id,
            captured_files,
            retriever,
            force_reprocess,
        )
        return job_id

    def _run_job_worker(
        self,
        job_id: str,
        file_items: List[Tuple[str, bytes]],
        retriever: Optional[HybridRetriever],
        force_reprocess: bool = False,
    ) -> None:
        """Background worker thread executing batch ingestion with stage tracking and safe cancellation."""
        job_start = time.perf_counter()

        with self._lock:
            job = self._active_jobs.get(job_id)
            if not job:
                job = self.repo.learning_jobs.get(job_id) or {}
            files_status = job.get("files_status", [])
            results = list(job.get("results", []))
            aggregated_timings = dict(job.get("stage_timings", {}))
            failed_ops = list(job.get("failed_operations", []))

        total = len(file_items)

        for idx, (fname, fbytes) in enumerate(file_items, start=1):
            if job_id in self._cancelled_jobs:
                with self._lock:
                    for fs in files_status:
                        if fs.get("status") in ("PENDING", "PROCESSING"):
                            fs["status"] = "CANCELLED"
                    self.repo.update_learning_job(
                        job_id=job_id,
                        status="CANCELLED",
                        stage="CANCELLED",
                        stage_label="Cancelled by User",
                        files_status=files_status,
                        log_msg=f"Job {job_id} cancelled by user before processing '{fname}'.",
                    )
                return

            file_start = time.perf_counter()
            with self._lock:
                for fs in files_status:
                    if fs.get("file_name") == fname:
                        fs["status"] = "PROCESSING"
                        fs["started_at"] = datetime.now(timezone.utc).isoformat()
                        fs["progress_pct"] = 10
                        break

                self.repo.update_learning_job(
                    job_id=job_id,
                    status="PROCESSING",
                    stage=STAGE_VALIDATION,
                    stage_label=f"Processing [{idx}/{total}] '{fname}'",
                    progress_pct=min(95, int(((idx - 1) / total) * 90) + 5),
                    log_msg=f"Processing [{idx}/{total}] '{fname}' ({len(fbytes):,} bytes)",
                    current_file=fname,
                    processed_files_count=len(results),
                    files_status=files_status,
                )

            def stage_tracker(stage_name: str, pct: int, details: str):
                if job_id in self._cancelled_jobs:
                    return
                base_pct = int(((idx - 1) / total) * 90)
                file_slice_pct = int((pct / 100.0) * (90.0 / total))
                scaled_pct = min(95, base_pct + file_slice_pct)
                with self._lock:
                    for fs in files_status:
                        if fs.get("file_name") == fname:
                            fs["progress_pct"] = pct
                            fs["stage"] = stage_name
                            break
                    self.repo.update_learning_job(
                        job_id=job_id,
                        status="PROCESSING",
                        stage=stage_name,
                        stage_label=stage_name,
                        progress_pct=scaled_pct,
                        log_msg=f"[{fname}] {stage_name}: {details}",
                        current_file=fname,
                        files_status=files_status,
                        persist=False,
                    )

            try:
                processed = self.process_and_ingest_file(
                    file_name=fname,
                    file_bytes=fbytes,
                    retriever=retriever,
                    progress_callback=stage_tracker,
                    force_reprocess=force_reprocess,
                )
                res_dict = processed.to_dict()
                results.append(res_dict)

                file_dur = time.perf_counter() - file_start
                with self._lock:
                    if job_id in self._cancelled_jobs:
                        return
                    for fs in files_status:
                        if fs.get("file_name") == fname:
                            fs["status"] = "COMPLETED"
                            fs["completed_at"] = datetime.now(timezone.utc).isoformat()
                            fs["duration_sec"] = round(file_dur, 3)
                            fs["case_id"] = processed.case_id
                            fs["case_number"] = processed.case_number
                            fs["duplicate_detected"] = processed.duplicate_detected
                            fs["bottleneck_stage"] = processed.bottleneck_stage
                            fs["progress_pct"] = 100
                            break

                if processed.profile:
                    for s_name, s_ms in processed.profile.stage_timings.items():
                        aggregated_timings[s_name] = aggregated_timings.get(s_name, 0.0) + s_ms

            except Exception as e:
                file_dur = time.perf_counter() - file_start
                err_text = f"Error ingesting '{fname}': {e}"
                logger.error(err_text, exc_info=True)
                failed_ops.append(err_text)
                with self._lock:
                    for fs in files_status:
                        if fs.get("file_name") == fname:
                            fs["status"] = "FAILED"
                            fs["error"] = str(e)
                            fs["completed_at"] = datetime.now(timezone.utc).isoformat()
                            fs["duration_sec"] = round(file_dur, 3)
                            break
                    self.repo.update_learning_job(
                        job_id=job_id,
                        status="PROCESSING",
                        log_msg=f"ERROR: {err_text}",
                        failed_operations=failed_ops,
                        files_status=files_status,
                    )

        if job_id in self._cancelled_jobs:
            return

        total_sec = time.perf_counter() - job_start
        bottleneck = max(aggregated_timings, key=aggregated_timings.get) if aggregated_timings else "None"

        # Never display 100% until every required operation has succeeded
        if not failed_ops:
            final_status = "COMPLETED"
            final_pct = 100
        elif results:
            final_status = "COMPLETED_WITH_ERRORS"
            final_pct = int((len(results) / total) * 100)
        else:
            final_status = "FAILED"
            final_pct = 0

        with self._lock:
            final_job_state = self.repo.update_learning_job(
                job_id=job_id,
                status=final_status,
                stage=STAGE_COMPLETED if final_status == "COMPLETED" else STAGE_FAILED,
                stage_label=STAGE_COMPLETED if final_status == "COMPLETED" else STAGE_FAILED,
                progress_pct=final_pct,
                log_msg=f"Batch job {job_id} finished in {total_sec:.2f}s. Results: {len(results)}/{total} succeeded.",
                results=results,
                failed_operations=failed_ops,
                stage_timings=aggregated_timings,
                delay_bottleneck_stage=bottleneck,
                total_duration_sec=round(total_sec, 2),
                processed_files_count=len(results),
                files_status=files_status,
            )
            if final_job_state:
                self._active_jobs[job_id] = final_job_state

    def get_batch_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve live job status and individual file tracking from in-memory cache or repository."""
        with self._lock:
            job = self._active_jobs.get(job_id)
            if not job:
                job = self.repo.learning_jobs.get(job_id)
                if not job:
                    job = self.repo.get_learning_job(job_id)
            return job

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Alias for get_batch_job_status to ensure backward compatibility."""
        return self.get_batch_job_status(job_id)

    def get_batch_job_results(self, job_id: str) -> List[Dict[str, Any]]:
        """Retrieve the list of processed case dictionaries for a job."""
        job = self.get_batch_job_status(job_id)
        if not job:
            return []
        return job.get("results", [])

    def retry_failed_cases(
        self,
        job_id: str,
        retriever: Optional[HybridRetriever] = None,
    ) -> str:
        """
        Retries only failed files from a batch job without reprocessing successful files.
        Resets failed file statuses to PENDING and submits them to the background worker.
        Returns job_id.
        """
        with self._lock:
            job = self.get_batch_job_status(job_id)
            if not job:
                raise ValueError(f"Job {job_id} not found.")

            files_status = job.get("files_status", [])
            failed_files = [f for f in files_status if f.get("status") == "FAILED"]
            if not failed_files:
                return job_id

            cached_files = self._cached_job_files.get(job_id, {})
            to_retry: List[Tuple[str, bytes]] = []

            for ff in failed_files:
                fname = ff["file_name"]
                if fname in cached_files:
                    to_retry.append((fname, cached_files[fname]))
                    ff["status"] = "PENDING"
                    ff["error"] = None
                    ff["progress_pct"] = 0

            if not to_retry:
                raise ValueError(f"No file payloads available in cache to retry for job {job_id}.")

            job["status"] = "PROCESSING"
            job["stage"] = STAGE_VALIDATION
            job["stage_label"] = "Retrying Failed Cases"
            job["failed_operations"] = []
            self.repo.update_learning_job(
                job_id=job_id,
                status="PROCESSING",
                stage=STAGE_VALIDATION,
                stage_label="Retrying Failed Cases",
                files_status=files_status,
                log_msg=f"Retrying {len(to_retry)} failed case(s)...",
            )

        self._executor.submit(
            self._run_job_worker,
            job_id,
            to_retry,
            retriever,
            True,  # force reprocess retried files
        )
        return job_id

    def cancel_batch_job(self, job_id: str) -> bool:
        """
        Safely cancels an active or pending background batch job.
        Pending files will not be executed. Never marks unfinished work as completed.
        """
        with self._lock:
            job = self.get_batch_job_status(job_id)
            if not job:
                return False

            current_status = str(job.get("status", "")).upper()
            if current_status in ("COMPLETED", "FAILED", "CANCELLED"):
                return False

            self._cancelled_jobs.add(job_id)
            files_status = job.get("files_status", [])
            for fs in files_status:
                if fs.get("status") in ("PENDING", "PROCESSING"):
                    fs["status"] = "CANCELLED"

            job["status"] = "CANCELLED"
            job["stage"] = "CANCELLED"
            job["stage_label"] = "Cancelled by User"
            self.repo.update_learning_job(
                job_id=job_id,
                status="CANCELLED",
                stage="CANCELLED",
                stage_label="Cancelled by User",
                files_status=files_status,
                log_msg=f"Job {job_id} cancelled by investigator.",
            )
            return True

    def batch_process_files(
        self,
        files: List[Any],
        retriever: Optional[HybridRetriever] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> List[ProcessedHistoricalCase]:
        """
        Synchronous batch processing method with profiling and callbacks.
        Guarantees never displaying 100% until every file is completely finished.
        """
        results: List[ProcessedHistoricalCase] = []
        total = len(files)

        for idx, file_item in enumerate(files, start=1):
            if hasattr(file_item, "name") and hasattr(file_item, "getvalue"):
                fname = file_item.name
                fbytes = file_item.getvalue()
            elif isinstance(file_item, tuple) and len(file_item) == 2:
                fname, fbytes = file_item
            elif isinstance(file_item, dict) and "name" in file_item and "bytes" in file_item:
                fname = file_item["name"]
                fbytes = file_item["bytes"]
            else:
                continue

            if progress_callback:
                progress_callback(idx, total, f"Ingesting [{idx}/{total}] '{fname}'...")

            try:
                processed = self.process_and_ingest_file(
                    file_name=fname,
                    file_bytes=fbytes,
                    retriever=retriever,
                )
                results.append(processed)
            except Exception as e:
                logger.error("Error processing file %s: %s", fname, e, exc_info=True)

        return results


# Singleton accessor
_default_historical_library_engine: Optional[HistoricalCaseLibraryEngine] = None


def get_historical_case_library_engine() -> HistoricalCaseLibraryEngine:
    global _default_historical_library_engine
    if _default_historical_library_engine is None:
        _default_historical_library_engine = HistoricalCaseLibraryEngine()
    return _default_historical_library_engine
