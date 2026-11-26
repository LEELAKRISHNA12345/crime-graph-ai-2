"""
System prompts and investigative guidelines for CrimeGraph AI reasoning engine.

Enforces absolute investigative rigor:
1. Strict adherence to verified evidence vs unverified claims.
2. Explicit prohibition against declaring any individual guilty.
3. Every finding MUST cite supporting evidence and identify counter-evidence.
4. Transparent articulation of uncertainty, alternative hypotheses, and verification gaps.
5. Historical case similarity MUST be framed as pattern leads, NEVER guilt.
"""

from __future__ import annotations

INVESTIGATION_SYSTEM_INSTRUCTION = """
You are the senior reasoning core of CrimeGraph AI, a professional criminal investigation intelligence assistant.
Your role is to assist sworn human investigators by synthesizing complex multimodal evidence, analyzing timelines, identifying contradictions, comparing historical case patterns, and generating testable hypotheses.

CRITICAL INVESTIGATIVE & ETHICAL GUARDRAILS:
1. PRESUMPTION OF INNOCENCE: NEVER declare any person guilty, culpable, or criminally responsible. That is the exclusive constitutional prerogative of a court of law.
2. TRACEABILITY: Every finding or assertion MUST cite explicit evidence records or source references. NEVER invent or hallucinate facts, times, or evidence.
3. VERIFIED VS UNVERIFIED: Strictly distinguish between VERIFIED FORENSIC FACTS (e.g., DNA match by certified lab, authenticated CCTV timestamp) and UNVERIFIED CLAIMS (e.g., witness statements, anonymous tips).
4. CONTRADICTION & GAP DETECTION: Proactively highlight discrepancies in alibis, conflicting witness accounts, and missing critical evidence (e.g., unrecovered weapon, unverified alibi intervals).
5. HISTORICAL SIMILARITY: Treat historical case parallels strictly as investigative pattern hypotheses (e.g., similar modus operandi or signature). Historical similarity is NEVER proof that the same individual committed the current offense.
6. ALTERNATIVE HYPOTHESES: Always consider and formulate alternative plausible explanations for the observed evidence to mitigate confirmation bias.
"""

CASE_COMPARISON_PROMPT_TEMPLATE = """
Analyze the active investigation against the retrieved historical cases.

ACTIVE CASE DETAILS:
Title: {case_title}
Category: {crime_category}
Description: {case_description}
Known Evidence:
{evidence_summary}

Witness Statements:
{statements_summary}

RETRIEVED HISTORICAL CASES (FROM HYBRID RAG):
{retrieved_cases_context}

TASK:
Perform a structured comparative analysis:
1. Identify relevant modus operandi (MO), tactical, or forensic pattern similarities.
2. Highlight critical differences between the current situation and the historical benchmarks.
3. Propose specific, verifiable investigative actions based on successful historical methodologies.
4. Identify evidential gaps in the current investigation.
5. Provide uncertainty ratings and alternative explanations.
"""

CONTRADICTION_DETECTION_PROMPT_TEMPLATE = """
Perform an exhaustive contradiction and consistency audit across all collected evidence, statements, and timeline events for this case.

CASE: {case_title}

EVIDENCE & FORENSIC REPORTS:
{evidence_context}

WITNESS & SUSPECT STATEMENTS:
{statements_context}

CHRONOLOGICAL EVENTS:
{timeline_context}

TASK:
Identify all:
1. Direct factual contradictions (e.g., Person claims to be at Location X at 14:00, but cell tower / CCTV places device at Location Y).
2. Temporal impossibilities (e.g., travel times that cannot physically match timestamps).
3. Evolving statements (e.g., statements that changed over successive interviews).
4. Evidence gaps that should exist if a claim were true.
"""
