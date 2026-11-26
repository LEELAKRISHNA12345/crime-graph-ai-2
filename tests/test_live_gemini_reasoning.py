"""
Live Google Gemini Reasoning & RAG Integration Test.

Runs an actual end-to-end investigative analysis using:
1. Google Gemini embeddings (models/gemini-embedding-001)
2. Hybrid RAG retrieval (BM25 + Semantic with Reciprocal Rank Fusion)
3. Google Gemini 2.5 Flash LLM structured output
"""

import pytest
from src.llm.adapter import GeminiAdapter
from src.llm.reasoning import InvestigationReasoningEngine
from src.rag.hybrid_retriever import HybridRetriever
from scripts.seed_historical_cases import seed_case_library


def test_live_gemini_investigation_analysis():
    # 1. Prepare retriever and seed cases
    retriever = HybridRetriever()
    seed_case_library(retriever=retriever, target_count=6)

    # 2. Instantiate live Gemini adapter
    gemini_adapter = GeminiAdapter()
    engine = InvestigationReasoningEngine(llm_adapter=gemini_adapter, retriever=retriever)

    # 3. Present a realistic new active investigation
    result = engine.analyze_investigation(
        case_id="active-case-909",
        case_title="Industrial Tech Hub Roof Breach",
        crime_category="Commercial Burglary",
        case_description=(
            "Unknown perpetrators cut through roof skylight at high-tech distribution center, "
            "disabled internal alarm transmission lines, and accessed warehouse inventory. "
            "Found: rotary glass cutting disc fragment and glove fiber."
        ),
        evidence_items=[
            {
                "title": "Glass Cutting Tool Fragment",
                "evidence_type": "physical",
                "description": "Tungsten carbide segment from high-speed rotary cutting disc.",
                "verification_status": "verified",
            },
            {
                "title": "Alarm Log Extract",
                "evidence_type": "digital",
                "description": "Primary signal drop at 02:05 EST; no tamper siren triggered.",
                "verification_status": "verified",
            },
        ],
        statements=[
            {
                "person_name": "Guard Henderson",
                "summary": "Reported seeing dark utility van near loading dock shortly before power fluctuation.",
                "verification_status": "unverified",
            }
        ],
        top_k_historical=2,
    )

    assert result["case_id"] == "active-case-909"
    assert len(result["retrieved_historical_cases"]) > 0

    analysis = result["analysis"]
    assert "summary" in analysis
    assert len(analysis["summary"]) > 20

    # Ensure findings exist and adhere to schema
    assert "findings" in analysis
    print(f"\n--- LIVE GEMINI REASONING SUMMARY ---\n{analysis['summary']}")
    for f in analysis["findings"][:3]:
        print(f"Finding: {f.get('finding')}")
        print(f"Confidence: {f.get('confidence')}")
        print(f"Uncertainty: {f.get('uncertainty_description')}")
