"""
Unit & Integration Tests for Historical Case Library & Batch Ingestion Engine.
"""

import io
import pytest
from src.db.repository import get_repository
from src.rag.hybrid_retriever import HybridRetriever
from src.rag.historical_case_library import (
    HistoricalCaseLibraryEngine,
    ProcessedHistoricalCase,
    get_historical_case_library_engine,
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


def test_01_text_chunking_and_metadata_inference(library_engine):
    """Test text chunking with overlap and heuristic metadata extraction."""
    sample_text = (
        "Docket No. CR-2019-4412. State of New York v. Gregory Finch. "
        "The defendant was charged with Commercial Burglary following an intrusion into the Madison Jewelry Exchange. "
        "The perpetrators penetrated the rear reinforced steel vault using oxyacetylene torch rigs. "
        "Alarm logs confirmed that the motion sensors were bypassed using silver-foil contact shunts. "
        "Latent fingerprints recovered from the oxygen regulator valve were verified by forensic examiners. "
        "An anonymous witness claimed seeing two individuals in dark overalls loading duffel bags into a grey sedan."
    )

    chunks = library_engine.chunk_text(sample_text, chunk_size=150, chunk_overlap=30)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c) > 20

    meta = library_engine.extract_case_metadata("NY_Madison_Jewelry_Case.txt", sample_text)
    assert "CR-2019-4412" in meta["case_number"] or "4412" in meta["case_number"]
    assert "Finch" in meta["title"] or "State of New York" in meta["title"]
    assert meta["crime_category"] in ["Commercial Burglary", "Bank Burglary"]
    assert len(meta["verified_facts"]) >= 1


def test_02_process_and_ingest_historical_file(library_engine, repo, retriever):
    """Verify end-to-end processing of a historical case text file."""
    case_facts = (
        "Case No. HC-1952-0369. K. N. Mehra v. State of Rajasthan. "
        "Supreme Court of India. Criminal Appellate Jurisdiction. "
        "K. N. Mehra and M. Z. Phillips, who were flight cadets, took an Indian Air Force Harvard aircraft "
        "without authorization from military command and flew across the border to Pakistan, landing near Karachi. "
        "The Supreme Court confirmed that dishonest taking without consent constitutes theft under Section 378 IPC. "
        "Air traffic control logs and witness flight controllers verified the unauthorized departure at 05:00 hours."
    )
    file_bytes = case_facts.encode("utf-8")
    file_name = "Supreme_Court_Mehra_v_Rajasthan.txt"

    processed = library_engine.process_and_ingest_file(
        file_name=file_name,
        file_bytes=file_bytes,
        retriever=retriever,
    )

    assert isinstance(processed, ProcessedHistoricalCase)
    assert "Mehra" in processed.title or "Rajasthan" in processed.title or "Mehra" in processed.case_number
    assert processed.file_size_bytes == len(file_bytes)
    assert len(processed.sha256_hash) == 64
    assert processed.embeddings_count >= 1
    assert processed.hybrid_rag_indexed is True

    # Verify repository storage
    saved_case = repo.get_historical_case(processed.case_id)
    assert saved_case is not None
    assert saved_case["title"] == processed.title

    # Verify document record storage
    docs = repo.get_historical_documents(processed.case_id)
    assert len(docs) >= 1
    assert docs[0]["filename"] == file_name


def test_03_hybrid_rag_retrieval_of_ingested_case(library_engine, retriever):
    """Verify that after ingestion, Hybrid RAG immediately retrieves the historical case."""
    case_facts = (
        "Case No. HC-2024-8801. State v. Apex Microelectronics Heist. "
        "Commercial Burglary. Sophisticated perpetrators entered via warehouse roof skylight. "
        "Cut through double-pane laminated glass with tungsten carbide wheel cutters. "
        "Bypassed digital infrared beams using optical thermal mirrors and extracted 2,000 GPU units."
    )
    processed = library_engine.process_and_ingest_file(
        file_name="Apex_Electronics_Heist.txt",
        file_bytes=case_facts.encode("utf-8"),
        retriever=retriever,
    )

    # Search in Hybrid RAG for the exact pattern
    query = "perpetrators entered via roof skylight cut glass thermal mirrors microelectronics"
    results = retriever.retrieve(query=query, top_k=3)

    assert len(results) >= 1
    matched = next((r for r in results if r.case_id == processed.case_id), None)
    assert matched is not None
    assert matched.rrf_score > 0.0
    assert matched.crime_category == processed.crime_category
    assert "Historical similarity is an analytical lead" in matched.warning


def test_04_batch_process_multiple_files(library_engine, retriever):
    """Verify batch ingestion of multiple simulated case files."""
    files = [
        ("Vault_Penetration_Heist.txt", b"Case HC-2022-001. Core drill penetration of commercial bank vault wall."),
        ("Cyber_Wire_Interception.txt", b"Case HC-2023-002. Spoofed SWIFT invoices diverting $4.2M to offshore accounts."),
    ]

    progress_log = []
    def on_progress(current, total, msg):
        progress_log.append((current, total, msg))

    results = library_engine.batch_process_files(
        files=files,
        retriever=retriever,
        progress_callback=on_progress,
    )

    assert len(results) == 2
    assert len(progress_log) == 2
    assert results[0].hybrid_rag_indexed is True
    assert results[1].hybrid_rag_indexed is True


def test_05_cross_case_comparison_and_pattern_learning(library_engine, repo, retriever):
    """Verify comparing two cases, learning Modus Operandi signatures, and generating recommendations."""
    case_1 = library_engine.process_and_ingest_file(
        file_name="Mercer_Warehouse_Heist.txt",
        file_bytes=b"Case No. HC-2021-0842. Mercer Warehouse Heist. Commercial Burglary. Perpetrators cut skylight and bypassed magnetic alarm shunts, severing fiber optics.",
        retriever=retriever,
    )

    case_2 = library_engine.process_and_ingest_file(
        file_name="Midtown_Electronics_Breach.txt",
        file_bytes=b"Case No. HC-2024-9911. Midtown Electronics Breach. Commercial Burglary. Perpetrators penetrated skylight with glass cutter, bypassed alarm using magnetic shunts.",
        retriever=retriever,
    )

    comparison = library_engine.compare_cases(case_1.case_id, case_2.case_id)
    assert comparison["similarity_score"] > 0.0
    assert any("Commercial Burglary" in s or "skylight" in s.lower() or "bypass" in s.lower() for s in comparison["matching_signatures"])
    assert len(comparison["learned_recommendations"]) >= 2
    assert len(comparison["critical_differences"]) >= 1
