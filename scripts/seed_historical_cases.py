"""
Seed Historical Case Knowledge Base for CrimeGraph AI.

Generates realistic, structured criminal investigation cases containing:
- Formal case identifiers & crime classifications
- Verified forensic facts vs. unverified testimonial claims
- Suspects, victims, and witness accounts
- Evidential items (DNA, fingerprints, digital CDRs, ballistics)
- Granular chronological events and locations
- Source citations and investigation outcomes

Seeds both the database repository and the Hybrid RAG retriever index.
"""

from __future__ import annotations

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json
import logging
from typing import Any, Dict, List
from uuid import uuid4

from src.db.repository import get_repository
from src.rag.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)

HISTORICAL_CASE_TEMPLATES = [
    {
        "case_number": "HC-2021-0842",
        "title": "State v. Mercer Warehouse Heist",
        "crime_category": "Commercial Burglary",
        "description": "Sophisticated after-hours breach of a bonded electronics distribution facility. The perpetrators bypassed magnetic perimeter alarms using shunt bypasses and severed secondary fiber communications.",
        "verified_facts": [
            "Alarm logs confirm communications severed at 01:14:22 EST.",
            "Roof skylight glass cut with tungsten-carbide rotary glass tool.",
            "High-grade copper wiring and 1,200 microprocessors removed via commercial loading dock.",
            "Latent fingerprint lifted from roof hatch exterior matching regional database entry.",
        ],
        "unverified_claims": [
            "Anonymous tip stated that an off-duty security guard was seen accepting cash behind the warehouse.",
            "Nearby resident reported a dark panel van idling with headlights off at 01:00 EST.",
        ],
        "suspects": [{"name": "Arthur Pendelton", "role": "suspect", "status": "convicted"}],
        "victims": [{"name": "Apex Micro-Distribution Corp", "role": "victim"}],
        "evidence_records": [
            {"title": "Latent Fingerprint FP-01", "type": "forensic", "lab": "State Police Crime Lab"},
            {"title": "Cut Skylight Glass Fragments", "type": "physical", "lab": "Materials Analysis Bureau"},
        ],
        "timeline": [
            {"time": "2021-04-12T01:14:00Z", "event": "Perimeter fiber severed"},
            {"time": "2021-04-12T01:35:00Z", "event": "Loading dock door breached from interior"},
            {"time": "2021-04-12T02:10:00Z", "event": "Loading dock sensor restored"},
        ],
        "outcome": "Solved - Conviction obtained through matching latent fingerprint and commercial van toll records.",
        "source_references": [
            {"source_type": "court_record", "description": "Superior Court Docket CR-2021-9912", "page": 44},
            {"source_type": "forensic_report", "description": "State Crime Lab Ballistics/Latent Report #FL-881"},
        ],
    },
    {
        "case_number": "HC-2022-1109",
        "title": "The Oakridge Bank Vault Core Drill",
        "crime_category": "Bank Burglary",
        "description": "Perpetrators gained access to adjacent abandoned commercial property, drilling a 45cm reinforced concrete core through the vault wall over a holiday weekend without triggering vibration sensors.",
        "verified_facts": [
            "Diamond core drill slurry containing industrial coolant recovered at scene.",
            "Water supply line tapped from adjacent municipal meter.",
            "Safety deposit boxes breached mechanically with hydraulic spreader.",
            "Security DVR hard drives physically extracted and removed from premises.",
        ],
        "unverified_claims": [
            "Night auditor at adjacent hotel claimed seeing three individuals carrying heavy Pelican flight cases at 04:30 AM.",
        ],
        "suspects": [{"name": "Marek Varga", "role": "suspect", "status": "indicted"}],
        "victims": [{"name": "Oakridge First Federal Credit Union", "role": "victim"}],
        "evidence_records": [
            {"title": "Core Drill Slurry Sample", "type": "physical", "lab": "Geological & Petrographic Lab"},
            {"title": "Abandoned Hydraulic Cylinder", "type": "physical", "lab": "Toolmark Identification Unit"},
        ],
        "timeline": [
            {"time": "2022-09-03T22:00:00Z", "event": "Water meter activity surge registered"},
            {"time": "2022-09-04T03:15:00Z", "event": "Thermal camera in vault disabled"},
        ],
        "outcome": "Solved - DNA recovered from abandoned water bottle in staging area linked to international syndicate.",
        "source_references": [
            {"source_type": "case_file", "description": "Federal Bureau Field Office Case #FB-8841-B"},
            {"source_type": "forensic_report", "description": "FBI Laboratory DNA Analysis Unit Report #DNA-0922"},
        ],
    },
    {
        "case_number": "HC-2023-0418",
        "title": "Homicide of Dr. Julian Vance",
        "crime_category": "Homicide",
        "description": "Victim discovered deceased in private pharmaceutical research laboratory from acute cyanide intoxication. Forced entry absent; electronic access keycard log registered at 21:15.",
        "verified_facts": [
            "Toxicology panel confirmed fatal concentration of potassium cyanide in bloodstream.",
            "Victim's personal keycard swiped at laboratory access door at 21:15.",
            "Victim's desktop computer accessed at 21:42; patent draft files copied to encrypted USB drive.",
            "Partial touch DNA recovered from coffee mug handle.",
        ],
        "unverified_claims": [
            "Laboratory technician stated that Dr. Vance had received threatening anonymous emails regarding clinical trial results.",
            "Security guard claimed seeing a visitor wearing lab attire exiting rear fire stairwell at 22:00.",
        ],
        "suspects": [{"name": "Dr. Elena Rostova", "role": "suspect", "status": "charged"}],
        "victims": [{"name": "Dr. Julian Vance", "role": "victim"}],
        "evidence_records": [
            {"title": "Post-Mortem Toxicology Report", "type": "forensic", "lab": "State Medical Examiner's Office"},
            {"title": "Laboratory Access Control Electronic Audit", "type": "digital", "lab": "Digital Forensics Unit"},
        ],
        "timeline": [
            {"time": "2023-01-14T20:30:00Z", "event": "Victim entered research wing"},
            {"time": "2023-01-14T21:15:00Z", "event": "Victim's keycard used at lab door"},
            {"time": "2023-01-14T21:42:00Z", "event": "Patent files downloaded to external media"},
        ],
        "outcome": "Solved - Digital forensics linked USB serial number to hardware purchased by co-researcher.",
        "source_references": [
            {"source_type": "autopsy_report", "description": "County Coroner Autopsy Report #ME-2023-0114"},
            {"source_type": "digital_record", "description": "Access Control Database Export SHA-256 Verified"},
        ],
    },
    {
        "case_number": "HC-2023-0902",
        "title": "Operation Ghost Wire (Business Email Compromise)",
        "crime_category": "Cyber / Financial Fraud",
        "description": "Multi-million dollar unauthorized diversion of municipal infrastructure bond funds via spoofed executive email domain and manipulated SWIFT transfer authorization.",
        "verified_facts": [
            "Corporate domain spoofed with punycode lookalike registration.",
            "Wire transfer of $4.2M routed through intermediate domestic correspondent bank into offshore accounts.",
            "Internal email server logs reveal session cookie hijacking on Chief Financial Officer's workstation.",
        ],
        "unverified_claims": [
            "Accounting clerk claimed to have received verbal phone authorization from voice resembling the City Treasurer.",
        ],
        "suspects": [{"name": "Cyber Syndicate 'Silent Courier'", "role": "suspect", "status": "unresolved"}],
        "victims": [{"name": "Municipal Transport Financing Authority", "role": "victim"}],
        "evidence_records": [
            {"title": "SWIFT MT103 Wire Confirmation", "type": "financial", "lab": "Financial Crimes Enforcement Bureau"},
            {"title": "Mail Server Authentication Logs", "type": "digital", "lab": "Cybersecurity Incident Response Team"},
        ],
        "timeline": [
            {"time": "2023-08-20T09:12:00Z", "event": "Spoofed invoice received by procurement"},
            {"time": "2023-08-22T14:30:00Z", "event": "Wire transfer executed by treasury"},
            {"time": "2023-08-23T08:00:00Z", "event": "Funds disbursed to offshore accounts"},
        ],
        "outcome": "Partial Recovery - $1.8M frozen at correspondent institution; perpetrators unapprehended.",
        "source_references": [
            {"source_type": "financial_record", "description": "Treasury Transaction Audit Ledger #TX-4401"},
            {"source_type": "digital_record", "description": "DKIM / SPF Diagnostic Report #CY-994"},
        ],
    },
]


def seed_case_library(
    retriever: HybridRetriever,
    target_count: int = 250,
) -> List[Dict[str, Any]]:
    """
    Populate both the InvestigationRepository and the HybridRetriever.
    Loads from data/historical_cases_250.json if present, or generates dynamically.
    """
    repo = get_repository()
    created_cases = []

    corpus_file = os.path.join(os.path.dirname(__file__), "..", "data", "historical_cases_250.json")
    if os.path.exists(corpus_file):
        with open(corpus_file, "r", encoding="utf-8") as f:
            cases_data = json.load(f)
    else:
        from scripts.generate_historical_corpus import generate_case_corpus
        cases_data = generate_case_corpus(target_count)

    for idx, c in enumerate(cases_data[:target_count]):
        repo.save_case(c)
        retriever.index_case(
            case_id=c["id"],
            case_number=c["case_number"],
            title=c["title"],
            crime_category=c["crime_category"],
            description=c["description"],
            verified_facts=c.get("verified_facts", []),
            unverified_claims=c.get("unverified_claims", []),
            source_references=c.get("source_references", []),
            metadata={
                "assumptions": c.get("investigative_assumptions", []),
                "ai_hypotheses": c.get("ai_generated_hypotheses", []),
                "missing_information": c.get("missing_information", []),
            },
        )
        created_cases.append(c)

    logger.info("Seeded %d historical cases into repository and RAG index.", len(created_cases))
    return created_cases
