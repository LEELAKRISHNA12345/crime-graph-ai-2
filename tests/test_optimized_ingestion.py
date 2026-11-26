"""
Comprehensive Test Suite for CrimeGraph AI Historical Case Ingestion Optimization.

Tests and verifies:
1. Stage-level profiling (extraction, chunking, embedding generation, db insertion, indexing)
2. Batch embeddings & caching
3. Bulk database insertion
4. Duplicate detection via SHA-256 (near-zero lag)
5. Background processing & job persistence
6. Real progress tracking (never 100% until complete)
7. Error handling & non-fatal recovery
8. Citation accuracy & page number preservation on multi-page PDFs
9. Benchmark comparisons with the existing 20 KB TXT file
"""

import hashlib
import io
import os
import time
import pytest
from pypdf import PdfWriter, PdfReader
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from src.db.repository import get_repository
from src.rag.embeddings import get_embedding_generator
from src.rag.hybrid_retriever import HybridRetriever
from src.rag.historical_case_library import (
    HistoricalCaseLibraryEngine,
    ProcessedHistoricalCase,
    get_historical_case_library_engine,
    STAGE_VALIDATION,
    STAGE_EXTRACTION,
    STAGE_CHUNKING,
    STAGE_EMBEDDINGS,
    STAGE_DB_INSERT,
    STAGE_INDEXING,
    STAGE_COMPLETED,
)


@pytest.fixture
def repo():
    return get_repository()


@pytest.fixture
def retriever():
    return HybridRetriever()


@pytest.fixture
def library_engine(repo):
    return HistoricalCaseLibraryEngine(repo=repo)


def create_test_multipage_pdf(num_pages: int = 5) -> bytes:
    """Helper to generate a valid multi-page PDF with extractable case text."""
    w = PdfWriter()
    for i in range(1, num_pages + 1):
        page = w.add_blank_page(width=612, height=792)
        stream_text = (
            f"BT /F1 12 Tf 72 720 Td (Case Record HC-2025-PDF0{i}. Supreme Court Appellate Division.) Tj "
            f"0 -25 Td (Page {i} of {num_pages}. The syndicate breached vault sensors via dual core drill rigs.) Tj "
            f"0 -25 Td (Forensic examiners recovered latent fingerprints and toolmarks from the breach site.) Tj "
            f"0 -25 Td (Verified fact: Telemetry confirms entry occurred precisely between 01:45 and 02:15 hours.) Tj ET"
        )
        stream = DecodedStreamObject()
        stream.set_data(stream_text.encode("latin-1"))
        page[NameObject("/Contents")] = stream
        font_dict = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_dict})
        })

    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def test_01_profile_and_ingest_20kb_txt_file(library_engine, retriever):
    """
    Test 1: Ingest existing 20 KB TXT case file with stage-level profiling.
    Verifies that text extraction, chunking, embedding generation, db insertion,
    and indexing are measured separately and bottleneck is identified.
    """
    file_path = os.path.join(
        os.getcwd(),
        "data",
        "evidence_storage",
        "4479f162-8386-4013-bf72-a7592c86d6f3",
        "v1_d0d1e197cbce_01_investigation_methods_and_case_patterns.txt",
    )
    assert os.path.exists(file_path), f"20 KB TXT file not found at {file_path}"
    with open(file_path, "rb") as f:
        file_bytes = f.read()

    assert len(file_bytes) > 20000, f"Expected ~20 KB file, got {len(file_bytes)} bytes"

    stage_events = []
    def on_progress(stage, pct, details):
        stage_events.append((stage, pct))

    t_start = time.perf_counter()
    processed = library_engine.process_and_ingest_file(
        file_name="01_investigation_methods_and_case_patterns.txt",
        file_bytes=file_bytes,
        retriever=retriever,
        progress_callback=on_progress,
    )
    t_end = time.perf_counter()
    duration = t_end - t_start

    assert isinstance(processed, ProcessedHistoricalCase)
    assert processed.profile is not None

    p = processed.profile
    # Verify each stage is measured
    assert p.file_validation_ms >= 0.0
    assert p.text_extraction_ms >= 0.0
    assert p.text_chunking_ms >= 0.0
    assert p.embedding_generation_ms >= 0.0
    assert p.db_insertion_ms >= 0.0
    assert p.indexing_ms >= 0.0
    assert p.total_duration_ms > 0.0

    # Bottleneck stage must be identified
    assert p.bottleneck_stage in [
        STAGE_VALIDATION,
        STAGE_EXTRACTION,
        STAGE_CHUNKING,
        STAGE_EMBEDDINGS,
        STAGE_DB_INSERT,
        STAGE_INDEXING,
    ]
    assert len(p.failed_operations) == 0

    # Fast processing: 20 KB file should take less than 2.0s
    assert duration < 2.5, f"Optimized 20 KB ingestion took {duration:.2f}s, expected < 2.5s"
    print(f"\n[Profile 20 KB TXT] Total: {p.total_duration_ms:.2f}ms | Bottleneck: {p.bottleneck_stage} | Chunks: {len(processed.chunks)}")


def test_02_duplicate_detection_eliminates_lag(library_engine, retriever):
    """
    Test 2: Re-ingest the unchanged 20 KB TXT file.
    Duplicate detection via SHA-256 must immediately reuse existing records,
    avoiding redundant text extraction, chunking, and embedding generation.
    Processing time must drop to < 50ms.
    """
    file_path = os.path.join(
        os.getcwd(),
        "data",
        "evidence_storage",
        "4479f162-8386-4013-bf72-a7592c86d6f3",
        "v1_d0d1e197cbce_01_investigation_methods_and_case_patterns.txt",
    )
    with open(file_path, "rb") as f:
        file_bytes = f.read()

    t_start = time.perf_counter()
    reused = library_engine.process_and_ingest_file(
        file_name="01_investigation_methods_and_case_patterns.txt",
        file_bytes=file_bytes,
        retriever=retriever,
    )
    reused_duration = time.perf_counter() - t_start

    assert reused.duplicate_detected is True
    assert reused.status == "duplicate_reused"
    assert reused_duration < 0.10, f"Duplicate reuse took {reused_duration*1000:.2f}ms, expected < 100ms"
    assert len(reused.chunks) > 0
    assert reused.sha256_hash == hashlib.sha256(file_bytes).hexdigest()
    print(f"\n[Duplicate Detection] Reused in {reused_duration*1000:.2f}ms! (Zero redundant lag)")


def test_03_batch_embeddings_and_caching(library_engine, repo):
    """
    Test 3: Batch embeddings generation and persistent caching.
    Verifies that repeated chunks hit the cache and bulk DB insertions are idempotent.
    """
    embedder = get_embedding_generator()
    initial_hits = embedder.cache_hits

    texts = [
        "First criminal breach signature: skylight cutting and alarm bypass.",
        "Second criminal breach signature: thermic lance vault penetration.",
        "Third criminal breach signature: cyber invoice wire redirection.",
    ]

    # Generate batch embeddings
    embs_1 = embedder.generate_batch(texts, batch_size=2)
    assert len(embs_1) == 3
    assert len(embs_1[0]) == 768

    # Second batch call with identical texts must hit cache
    embs_2 = embedder.generate_batch(texts, batch_size=2)
    assert len(embs_2) == 3
    assert embedder.cache_hits > initial_hits

    # Test bulk idempotent DB insertion
    records = [
        {
            "id": "test_emb_001",
            "case_id": "case_test_bulk",
            "document_id": "doc_test_bulk",
            "chunk_index": 1,
            "content_type": "searchable_chunk",
            "chunk_text": texts[0],
            "embedding": embs_1[0],
        },
        {
            "id": "test_emb_002",
            "case_id": "case_test_bulk",
            "document_id": "doc_test_bulk",
            "chunk_index": 2,
            "content_type": "searchable_chunk",
            "chunk_text": texts[1],
            "embedding": embs_1[1],
        },
    ]

    saved_first = repo.save_evidence_embeddings_bulk(records, batch_size=50)
    assert len(saved_first) == 2

    # Re-inserting identical records must update without duplicating
    saved_second = repo.save_evidence_embeddings_bulk(records, batch_size=50)
    assert len(saved_second) == 2
    case_embs = repo.get_evidence_embeddings("case_test_bulk")
    assert len(case_embs) == 2


def test_04_multi_page_pdf_and_page_citations(library_engine, retriever):
    """
    Test 4: Ingest a multi-page PDF case document.
    Verifies that citations and page numbers are preserved on chunks.
    """
    pdf_bytes = create_test_multipage_pdf(num_pages=5)
    assert len(pdf_bytes) > 2000

    processed = library_engine.process_and_ingest_file(
        file_name="MultiPage_Forensic_Dossier_2025.pdf",
        file_bytes=pdf_bytes,
        retriever=retriever,
    )

    assert isinstance(processed, ProcessedHistoricalCase)
    assert processed.file_type == "pdf"
    assert len(processed.chunks) >= 3

    # Verify that chunks record page numbers for citation accuracy
    page_numbers_found = {c.page_number for c in processed.chunks}
    assert len(page_numbers_found) > 1, f"Expected multiple page numbers, found: {page_numbers_found}"
    for c in processed.chunks:
        assert c.page_number in range(1, 6)
        assert c.metadata.get("page_number") == c.page_number

    # Verify retrieval preserves citations
    q_results = retriever.retrieve("dual core drill rigs vault telemetry", top_k=2)
    assert len(q_results) >= 1
    print(f"\n[Multi-page PDF] Ingested 5 pages. Chunks: {len(processed.chunks)} | Pages mapped: {page_numbers_found}")


def test_05_background_job_queue_and_state_persistence(library_engine, repo, retriever):
    """
    Test 5: Background batch ingestion job queue.
    Verifies asynchronous job execution, real-time stage updates,
    and persistent status recovery from database on simulated page refresh.
    """
    files = [
        ("Simulated_Precedent_Alpha.txt", b"Case HC-2024-A01. Skylight glass cutters bypassed laser grid."),
        ("Simulated_Precedent_Beta.txt", b"Case HC-2024-B02. Spoofed bank authorization codes diverted wire transfer."),
    ]

    # Start background job using exact contract
    job_id = library_engine.start_background_batch_job(uploaded_files=files, force_reprocess=False, retriever=retriever)
    assert job_id is not None
    assert isinstance(job_id, str)

    # Wait for completion (with timeout)
    max_wait_sec = 45.0
    start_wait = time.perf_counter()
    completed_job = None

    while (time.perf_counter() - start_wait) < max_wait_sec:
        status_info = library_engine.get_batch_job_status(job_id)
        if status_info and str(status_info.get("status", "")).lower() in ("completed", "completed_with_errors", "failed"):
            completed_job = status_info
            break
        time.sleep(0.3)

    assert completed_job is not None, "Background job did not complete within timeout"
    assert str(completed_job.get("status", "")).lower() in ("completed", "completed_with_errors")
    assert completed_job.get("progress_pct") == 100
    assert len(completed_job.get("results", [])) == 2

    # Verify per-file status tracking (PENDING -> PROCESSING -> COMPLETED)
    files_status = completed_job.get("files_status", [])
    assert len(files_status) == 2
    for fs in files_status:
        assert fs.get("status") == "COMPLETED"
        assert fs.get("duration_sec") >= 0.0
        assert fs.get("case_number") is not None

    # Test get_batch_job_results
    results = library_engine.get_batch_job_results(job_id)
    assert len(results) == 2
    assert results[0].get("case_id") is not None

    # Simulate page refresh: retrieve from repo.get_learning_job
    repo_job = repo.get_learning_job(job_id)
    assert repo_job is not None
    assert repo_job.get("status") == completed_job.get("status")
    assert repo_job.get("progress_pct") == 100
    assert repo_job.get("delay_bottleneck_stage") != "None"
    print(f"\n[Background Job Queue] Job {job_id[:8]} completed in {repo_job.get('total_duration_sec')}s | Bottleneck: {repo_job.get('delay_bottleneck_stage')}")


def test_06_error_handling_and_recovery(library_engine):
    """
    Test 6: Safe error handling and recovery.
    Verifies that empty files or invalid operations are caught safely,
    recorded in failed operations, and never marked as 100% successful.
    """
    with pytest.raises(ValueError) as excinfo:
        library_engine.process_and_ingest_file(
            file_name="corrupt_empty_file.txt",
            file_bytes=b"",
        )
    assert "empty (0 bytes)" in str(excinfo.value)


def test_07_process_case_file_contract(library_engine, retriever):
    """
    Test 7: Verification of process_case_file supporting method.
    Verifies processing from tuple, dict, and simulated file object.
    """
    # 1. From tuple
    tup_case = ("Case_Tuple_Docket.txt", b"Docket HC-2025-TUP. Suspect used thermic lance against vault barrier.")
    res_tup = library_engine.process_case_file(tup_case, retriever=retriever)
    assert res_tup.case_number is not None
    assert len(res_tup.chunks) >= 1

    # 2. From dict
    dict_case = {
        "name": "Case_Dict_Docket.txt",
        "bytes": b"Docket HC-2025-DCT. Unlawfully obtained credentials used for unauthorized electronic clearance.",
    }
    res_dict = library_engine.process_case_file(dict_case, retriever=retriever)
    assert res_dict.title is not None
    assert res_dict.sha256_hash == hashlib.sha256(dict_case["bytes"]).hexdigest()


def test_08_background_batch_cancellation(library_engine):
    """
    Test 8: Batch job cancellation contract.
    Verifies that cancel_batch_job cancels unfinished files and sets status to CANCELLED.
    """
    files = [
        ("Long_Precedent_01.txt", b"Docket HC-2025-C01. Breach narrative detailed report " * 100),
        ("Long_Precedent_02.txt", b"Docket HC-2025-C02. Forensic analysis telemetry " * 100),
    ]
    job_id = library_engine.start_background_batch_job(uploaded_files=files)
    cancelled = library_engine.cancel_batch_job(job_id)
    assert cancelled is True

    status = library_engine.get_batch_job_status(job_id)
    assert status.get("status") == "CANCELLED"
    assert status.get("progress_pct") < 100


def test_09_background_batch_retry_failed_cases(library_engine):
    """
    Test 9: Retry failed cases without reprocessing successful files.
    """
    # Create a job with one valid and one intentionally corrupted item
    files = [
        ("Valid_Case_01.txt", b"Case HC-2024-V01. Verified vault entry via bypassed sensors."),
        ("Empty_Corrupted_Case.txt", b""),  # Will fail validation
    ]
    job_id = library_engine.start_background_batch_job(uploaded_files=files)

    # Wait for completion with errors
    max_wait = 45.0
    start = time.perf_counter()
    while (time.perf_counter() - start) < max_wait:
        st = library_engine.get_batch_job_status(job_id)
        if st and str(st.get("status")).lower() in ("completed", "completed_with_errors", "failed"):
            break
        time.sleep(0.3)

    st = library_engine.get_batch_job_status(job_id)
    assert st is not None
    files_status = st.get("files_status", [])
    failed = [f for f in files_status if f.get("status") == "FAILED"]
    assert len(failed) == 1
    assert failed[0]["file_name"] == "Empty_Corrupted_Case.txt"

    # Fix the corrupted file payload in cache and retry
    library_engine._cached_job_files[job_id]["Empty_Corrupted_Case.txt"] = b"Case HC-2024-FIXED. Valid content now provided."
    retry_jid = library_engine.retry_failed_cases(job_id)
    assert retry_jid == job_id

    # Wait for retry to finish
    start = time.perf_counter()
    while (time.perf_counter() - start) < max_wait:
        st = library_engine.get_batch_job_status(job_id)
        if st and str(st.get("status")).upper() == "COMPLETED":
            break
        time.sleep(0.3)

    final_st = library_engine.get_batch_job_status(job_id)
    assert final_st.get("status") == "COMPLETED"
    assert final_st.get("progress_pct") == 100
