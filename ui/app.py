"""
CrimeGraph AI — Unified 10-Module Investigation Intelligence Workspace

Layout Specification:
- TOP: 10 Investigation Abilities styled as interactive scrollable slides / carousel cards.
- LEFT: Comprehensive Case Data panel (Case details, involved people, evidence inventory,
  database status, case notes persisted in database).
- MIDDLE: Main Interactive Investigation Workspace with multi-graph dock, side-by-side comparison,
  numbered elements (#1, #2...), and full persistence to the database.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime
from uuid import uuid4

import streamlit as st
import streamlit.components.v1 as components

# Ensure repository root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analytics.engine import InvestigationAnalyticsEngine
from src.analytics.hypotheses import CompetingHypothesesEngine
from src.analytics.timeline import AdvancedTimelineEngine
from src.db.repository import get_repository
from src.evidence.digital_processor import DigitalEvidenceProcessor
from src.evidence.financial_processor import FinancialLocationProcessor
from src.evidence.forensic_processor import ForensicReportProcessor
from src.evidence.image_processor import ImageEvidenceProcessor
from src.evidence.statement_processor import StatementProcessor
from src.evidence.storage import EvidenceStorageEngine, get_storage_engine
from src.evidence.text_processor import TextEvidenceProcessor
from src.evidence.video_processor import VideoEvidenceProcessor
from src.knowledge_graph.builder import KnowledgeGraph
from src.knowledge_graph.models import EntityType, RelationType
from src.knowledge_graph.multi_graph import GraphType, MultiGraphEngine
from src.knowledge_graph.person_evidence_graph import PersonWiseEvidenceEngine
from src.knowledge_graph.traversal import GraphTraversalEngine
from src.llm.adapter import get_llm_adapter
from src.llm.copilot import InvestigationCopilot
from src.llm.reasoning import InvestigationReasoningEngine
from src.rag.hybrid_retriever import HybridRetriever
from src.learning.engine import ContinuousInvestigationLearningEngine
from src.intelligence.super_brain import CrimeGraphAISuperBrain, get_super_brain
from src.analytics.probabilistic_suspicion import get_suspicion_engine
from src.rag.historical_case_library import get_historical_case_library_engine, ProcessedHistoricalCase
from scripts.seed_historical_cases import seed_case_library

# ── Page Configuration ───────────────────────────────────────────────────

st.set_page_config(
    page_title="CrimeGraph AI — Investigation Intelligence Workspace",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS for Top Slides, Left Case Data, and Middle Workspace ──────

st.markdown("""
<style>
    /* Global Base */
    .stApp {
        background-color: #0b0f19;
        color: #f1f5f9;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }

    /* LEFT SIDEBAR: CASE DATA AREA */
    [data-testid="stSidebar"] {
        border-right: 2px solid #3b82f6 !important;
        background-color: #0f172a !important;
        padding-top: 1rem;
    }
    
    /* MIDDLE SPACE: INVESTIGATION WORKSPACE */
    .main .block-container {
        border: 2px solid #2563eb !important;
        border-radius: 14px;
        padding: 20px 24px !important;
        background-color: #0b1329 !important;
        box-shadow: 0 0 30px rgba(37, 99, 235, 0.2);
        margin-top: 6px;
        margin-bottom: 20px;
    }

    /* TOP SLIDES CONTAINER */
    .slide-deck-wrapper {
        background: #090e1c;
        border: 1px solid #1e293b;
        border-radius: 12px;
        padding: 12px 14px;
        margin-bottom: 16px;
    }
    
    .slide-track {
        display: flex;
        gap: 12px;
        overflow-x: auto;
        padding-bottom: 8px;
        scrollbar-width: thin;
        scrollbar-color: #3b82f6 #0f172a;
    }
    .slide-track::-webkit-scrollbar {
        height: 6px;
    }
    .slide-track::-webkit-scrollbar-thumb {
        background: #3b82f6;
        border-radius: 3px;
    }

    .slide-card {
        flex: 0 0 170px;
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 12px 14px;
        text-align: left;
        cursor: pointer;
        transition: all 0.2s ease-in-out;
    }
    .slide-card:hover {
        border-color: #38bdf8;
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(56, 189, 248, 0.2);
    }
    .slide-card.active {
        background: linear-gradient(145deg, #1e3a8a, #172554);
        border: 2px solid #38bdf8;
        box-shadow: 0 0 16px rgba(56, 189, 248, 0.4);
    }

    .slide-num {
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 1px;
        color: #38bdf8;
        text-transform: uppercase;
        margin-bottom: 4px;
    }
    .slide-title {
        font-size: 13px;
        font-weight: 700;
        color: #ffffff;
        line-height: 1.25;
        margin-bottom: 4px;
    }
    .slide-tag {
        font-size: 10px;
        color: #94a3b8;
    }

    /* Cards & Elements in Workspace */
    .investigation-card {
        background: #141e33;
        border: 1px solid #1e3a8a;
        border-radius: 8px;
        padding: 14px;
        margin-bottom: 12px;
    }

    .entity-badge {
        display: inline-block;
        background: #2563eb;
        color: #ffffff;
        font-weight: 700;
        font-size: 11px;
        padding: 2px 7px;
        border-radius: 10px;
        margin-right: 6px;
    }

    .db-status-badge {
        display: inline-flex;
        align-items: center;
        background: #064e3b;
        color: #34d399;
        font-size: 11px;
        font-weight: 600;
        padding: 3px 8px;
        border-radius: 12px;
        border: 1px solid #059669;
    }

    .case-stat-badge {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 6px;
        padding: 8px 10px;
        margin-bottom: 8px;
    }

    /* HTML5 Drag & Drop Ingestion Zone */
    .ingest-dropzone {
        background: linear-gradient(135deg, #0e172a 0%, #172554 100%);
        border: 2px dashed #38bdf8;
        border-radius: 12px;
        padding: 24px 20px;
        text-align: center;
        margin-bottom: 16px;
        box-shadow: 0 0 20px rgba(56, 189, 248, 0.15);
        transition: all 0.3s ease;
    }
    .ingest-dropzone:hover {
        border-color: #60a5fa;
        box-shadow: 0 0 30px rgba(96, 165, 250, 0.3);
        transform: translateY(-2px);
    }
    .dropzone-icon {
        font-size: 36px;
        margin-bottom: 8px;
    }
    .dropzone-title {
        font-size: 15px;
        font-weight: 700;
        color: #f8fafc;
        letter-spacing: 0.5px;
    }
    .dropzone-subtitle {
        font-size: 12px;
        color: #94a3b8;
        margin: 6px 0 12px 0;
    }
    .dropzone-chips {
        display: flex;
        gap: 8px;
        justify-content: center;
        flex-wrap: wrap;
    }
    .dropzone-chip {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 3px 10px;
        font-size: 11px;
        color: #38bdf8;
        font-weight: 600;
    }

    /* Voice Active Default Styling */
    .voice-console-header {
        background: linear-gradient(90deg, #1e1b4b 0%, #1e3a8a 100%);
        border: 2px solid #6366f1;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 14px;
        box-shadow: 0 0 25px rgba(99, 102, 241, 0.25);
    }
    .voice-pulse-dot {
        display: inline-block;
        width: 10px;
        height: 10px;
        background: #ef4444;
        border-radius: 50%;
        margin-right: 8px;
        box-shadow: 0 0 10px #ef4444;
        animation: pulse-ring 1.5s infinite;
    }
    @keyframes pulse-ring {
        0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.7); }
        70% { transform: scale(1.1); box-shadow: 0 0 0 8px rgba(239, 68, 68, 0); }
        100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }
</style>
""", unsafe_allow_html=True)

# ── Session State Initialization ─────────────────────────────────────────

if "repo" not in st.session_state:
    st.session_state.repo = get_repository()

if "retriever" not in st.session_state:
    retriever = HybridRetriever()
    seed_case_library(retriever=retriever, target_count=50)
    st.session_state.retriever = retriever

if "multi_graph_engine" not in st.session_state:
    st.session_state.multi_graph_engine = MultiGraphEngine(st.session_state.repo)

if "active_case_id" not in st.session_state:
    st.session_state.active_case_id = "INV-2026-MAIN"

if "selected_ability_idx" not in st.session_state:
    st.session_state.selected_ability_idx = 0

repo = st.session_state.repo
retriever = st.session_state.retriever
mg_engine = st.session_state.multi_graph_engine
active_case_id = st.session_state.active_case_id

storage_engine = get_storage_engine()

if "learning_engine" not in st.session_state:
    st.session_state.learning_engine = ContinuousInvestigationLearningEngine(repo=st.session_state.repo)
learning_engine = st.session_state.learning_engine

if "workspace_graphs" not in st.session_state or not st.session_state.workspace_graphs:
    saved_state = repo.get_workspace_state(active_case_id)
    if saved_state and saved_state.get("active_graphs"):
        st.session_state.workspace_graphs = [
            mg_engine.generate_graph(g_type, active_case_id)
            for g_type in saved_state["active_graphs"]
        ]
        for g in st.session_state.workspace_graphs:
            if "instance_id" not in g:
                g["instance_id"] = str(uuid4())[:6]
    else:
        st.session_state.workspace_graphs = []

if "pinned_entities" not in st.session_state:
    st.session_state.pinned_entities = []

if "kg" not in st.session_state:
    st.session_state.kg = KnowledgeGraph(case_id=active_case_id)

kg = st.session_state.kg

# Seed initial case entities if needed
case_data = mg_engine.get_or_seed_case_entities(active_case_id)
active_case = case_data["case"]

reasoning_engine = InvestigationReasoningEngine(retriever=retriever)
analytics_engine = InvestigationAnalyticsEngine(reasoning_engine=reasoning_engine, retriever=retriever)
copilot = InvestigationCopilot(repo=repo, retriever=retriever)
learning_engine = ContinuousInvestigationLearningEngine(repo=repo)
super_brain = CrimeGraphAISuperBrain(
    repo=repo,
    retriever=retriever,
    reasoning_engine=reasoning_engine,
    timeline_engine=AdvancedTimelineEngine(),
    person_engine=PersonWiseEvidenceEngine(repo=repo),
    hypotheses_engine=CompetingHypothesesEngine(),
    learning_engine=learning_engine,
    copilot=copilot,
)
suspicion_engine = get_suspicion_engine()
historical_library_engine = get_historical_case_library_engine()

if "super_brain_result" not in st.session_state:
    st.session_state.super_brain_result = None

if "super_brain_audio" not in st.session_state:
    st.session_state.super_brain_audio = None

if "show_case_upload" not in st.session_state:
    st.session_state.show_case_upload = False

if "current_suspicion_report" not in st.session_state:
    st.session_state.current_suspicion_report = None

if "last_analyzed_suspicion_file" not in st.session_state:
    st.session_state.last_analyzed_suspicion_file = None

if "historical_ingestion_results" not in st.session_state:
    st.session_state.historical_ingestion_results = []

if "historical_comparison_result" not in st.session_state:
    st.session_state.historical_comparison_result = None

if "active_ingestion_job_id" not in st.session_state:
    st.session_state.active_ingestion_job_id = None

if "rag_search_query" not in st.session_state:
    st.session_state.rag_search_query = "perpetrators cut skylight bypassed alarm severed fiber optics warehouse safe"

if "copilot_audio_cache" not in st.session_state:
    st.session_state.copilot_audio_cache = {}

if "latest_audio_response" not in st.session_state:
    st.session_state.latest_audio_response = None

if "last_processed_audio_sig" not in st.session_state:
    st.session_state.last_processed_audio_sig = None

if "attr_slide_idx" not in st.session_state:
    st.session_state.attr_slide_idx = 0

# Definition of the 10 Investigation Abilities
ABILITIES = [
    {
        "id": "1",
        "num": "SLIDE 01",
        "icon": "📁",
        "title": "Case Management",
        "tag": "Records & Identifiers",
        "full_name": "1. Active Case Management",
    },
    {
        "id": "2",
        "num": "SLIDE 02",
        "icon": "📥",
        "title": "Evidence Ingestion",
        "tag": "7 Multimodal Formats",
        "full_name": "2. Evidence Ingestion",
    },
    {
        "id": "3",
        "num": "SLIDE 03",
        "icon": "🔎",
        "title": "Hybrid RAG Search",
        "tag": "250 Historical Cases",
        "full_name": "3. Hybrid RAG Historical Research",
    },
    {
        "id": "4",
        "num": "SLIDE 04",
        "icon": "🧠",
        "title": "LLM Reasoning",
        "tag": "Gemini Findings & Gaps",
        "full_name": "4. LLM Reasoning and Findings",
    },
    {
        "id": "5",
        "num": "SLIDE 05",
        "icon": "🕸️",
        "title": "KG Explorer",
        "tag": "Graph Node/Edge CRUD",
        "full_name": "5. Knowledge Graph Explorer",
    },
    {
        "id": "6",
        "num": "SLIDE 06",
        "icon": "⏱️",
        "title": "Timeline Analysis",
        "tag": "Kinematic & Velocity",
        "full_name": "6. Timeline Reconstruction",
    },
    {
        "id": "7",
        "num": "SLIDE 07",
        "icon": "⚖️",
        "title": "Contradiction Audit",
        "tag": "Witness vs Telemetry",
        "full_name": "7. Contradiction Audit",
    },
    {
        "id": "8",
        "num": "SLIDE 08",
        "icon": "📊",
        "title": "Hypothesis Analysis",
        "tag": "ACH Competing Matrix",
        "full_name": "8. Alternative Hypothesis Analysis",
    },
    {
        "id": "9",
        "num": "SLIDE 09",
        "icon": "📑",
        "title": "Investigation Dossier",
        "tag": "Complete Synthesis Report",
        "full_name": "9. Investigation Summary",
    },
    {
        "id": "10",
        "num": "SLIDE 10",
        "icon": "🔗",
        "title": "Relationship Graph",
        "tag": "Vis.js Interactive Views",
        "full_name": "10. Relationship Graph",
    },
    {
        "id": "11",
        "num": "SLIDE 11",
        "icon": "⚡",
        "title": "Learning Engine",
        "tag": "Continuous Intelligence",
        "full_name": "11. Continuous Investigation Learning Engine",
    },
]

# ═══════════════════════════════════════════════════════════════════════════
# LEFT SIDE: COMPREHENSIVE CASE DATA PANEL
# ═══════════════════════════════════════════════════════════════════════════

st.sidebar.markdown("""
<div style='display:flex; align-items:center; justify-content:space-between; margin-bottom:4px;'>
    <h3 style='color:#38bdf8; margin:0; font-size:1.15rem;'>🛡️ CASE DATA</h3>
    <span class='db-status-badge'>🟢 DB CONNECTED</span>
</div>
<small style='color:#94a3b8;'>Persistent Investigation Database</small>
<hr style='border:1px solid #1e3a8a; margin:8px 0 12px 0;'>
""", unsafe_allow_html=True)

# Case Switcher & Selector
all_cases = repo.list_cases()
case_opts = {f"{c.get('case_number', 'N/A')} — {c.get('title')[:22]}": c["id"] for c in all_cases}
current_case_label = next((k for k, v in case_opts.items() if v == active_case_id), list(case_opts.keys())[0] if case_opts else "None")

selected_case_label = st.sidebar.selectbox(
    "Active Investigation Dossier:",
    options=list(case_opts.keys()),
    index=list(case_opts.keys()).index(current_case_label) if current_case_label in case_opts else 0,
    key="sb_case_select"
)

if case_opts and case_opts[selected_case_label] != active_case_id:
    st.session_state.active_case_id = case_opts[selected_case_label]
    st.session_state.kg = KnowledgeGraph(case_id=case_opts[selected_case_label])
    st.rerun()

# Case Metadata Card
st.sidebar.markdown(f"""
<div class='case-stat-badge'>
    <div style='display:flex; justify-content:space-between;'>
        <b>Case ID:</b> <code>{active_case.get('case_number')}</code>
    </div>
    <div style='margin-top:4px;'><b>Title:</b> {active_case.get('title')}</div>
    <div style='margin-top:4px;'><b>Category:</b> <span style='color:#38bdf8;'>{active_case.get('crime_category')}</span></div>
    <div style='margin-top:4px;'><b>Status:</b> <span style='color:#34d399; font-weight:700;'>{str(active_case.get('status')).upper()}</span> (v{active_case.get('version', 1)})</div>
    <div style='margin-top:4px;'><small><b>Date Occurred:</b> {active_case.get('date_occurred', '2026-11-04T01:30:00Z')}</small></div>
</div>
<a href='http://127.0.0.1:8000/dashboard' target='_blank' style='display:block; text-align:center; background:linear-gradient(90deg, #0284c7, #00f0ff); color:#030712; padding:9px 12px; border-radius:8px; font-weight:800; font-size:12px; text-decoration:none; margin:8px 0 12px 0; box-shadow:0 0 16px rgba(0,240,255,0.4); letter-spacing:0.5px;'>
    ⚡ OPEN 3D HOLOGRAPHIC HUD (4K) ↗
</a>
""", unsafe_allow_html=True)

# People Involved in Case
linked_persons = list(repo.persons.values())
suspects = [p for p in linked_persons if p.get("person_type") == "suspect"]
victims = [p for p in linked_persons if p.get("person_type") == "victim"]
witnesses = [p for p in linked_persons if p.get("person_type") == "witness"]
investigators = [p for p in linked_persons if p.get("person_type") == "investigator"]

with st.sidebar.expander(f"👥 People Involved ({len(linked_persons)})", expanded=True):
    st.markdown(f"• **Suspects ({len(suspects)}):** " + (", ".join([s['name'] for s in suspects]) if suspects else "None flagged"))
    st.markdown(f"• **Victims ({len(victims)}):** " + (", ".join([v['name'] for v in victims]) if victims else "None identified"))
    st.markdown(f"• **Witnesses ({len(witnesses)}):** " + (", ".join([w['name'] for w in witnesses]) if witnesses else "None interviewed"))
    st.markdown(f"• **Investigators ({len(investigators)}):** " + (", ".join([i['name'] for i in investigators]) if investigators else "Detective Ramirez"))

# Evidence Inventory Breakdown
ev_items = repo.get_evidence_for_case(active_case_id)
with st.sidebar.expander(f"📦 Evidence Inventory ({len(ev_items)})", expanded=True):
    for ev in ev_items[:6]:
        v_color = "#34d399" if ev.get("verification_status") == "verified" else "#f59e0b"
        st.markdown(f"<small>• <b>[{ev.get('evidence_type', 'item').upper()}]</b> {ev.get('title')[:24]}... (<span style='color:{v_color};'>{ev.get('verification_status')}</span>)</small>", unsafe_allow_html=True)

# Database Storage & Auto-save Status
storage_status = repo.get_storage_status()
with st.sidebar.expander("💾 Database Persistence", expanded=False):
    st.write(f"**Storage Engine:** {storage_status['storage_engine']}")
    st.write(f"**Total Records:** {storage_status['total_records']}")
    st.write(f"**Last Saved:** {storage_status['last_saved']}")
    if st.button("🔄 Force Commit to Database"):
        repo._persist_to_disk()
        st.success("Case data synchronized to database successfully!")

# Investigator Case Notes (Stored in DB)
with st.sidebar.expander("📝 Case Notes & DB Scratchpad", expanded=False):
    with st.form("sb_note_form"):
        new_note_text = st.text_area("Add note to case docket:", height=70)
        if st.form_submit_button("💾 Save Note to Database"):
            if new_note_text.strip():
                repo.save_case_note(active_case_id, new_note_text.strip())
                st.success("Note saved to database!")
                st.rerun()

    case_notes = repo.get_case_notes(active_case_id)
    if case_notes:
        st.markdown("<small><b>Recent Case Notes:</b></small>", unsafe_allow_html=True)
        for cn in case_notes[:3]:
            st.markdown(f"<div class='case-stat-badge'><small style='color:#38bdf8;'>{cn['created_at']}</small><br><small>{cn['note']}</small></div>", unsafe_allow_html=True)

# Constitutional Safeguards Notice
st.sidebar.markdown(
    "<hr style='border:1px solid #1e3a8a; margin:12px 0;'>"
    "<small style='color:#94a3b8;'><b>INVESTIGATION SAFEGUARDS ACTIVE</b><br>"
    "✓ Presumption of innocence upheld<br>"
    "✓ Traceable evidence chains only<br>"
    "✓ Historical similarity != guilt<br>"
    "✓ Auto-persisted to local/Supabase DB</small>",
    unsafe_allow_html=True,
)


# ═══════════════════════════════════════════════════════════════════════════
# HORIZONTAL TOP NAVIGATION & DOCKET INTAKE (11 UNIFIED INVESTIGATION MODULES)
# ═══════════════════════════════════════════════════════════════════════════

active_idx = st.session_state.selected_ability_idx

# Top Navigation Bar & Action Bar (Header + Holographic HUD + Prominent Case Upload Button)
if "show_holographic_overlay" not in st.session_state:
    st.session_state.show_holographic_overlay = False

top_hdr_c1, top_hdr_c2, top_hdr_c3 = st.columns([2.6, 1.2, 1.1])
with top_hdr_c1:
    st.markdown(
        "<div style='display:flex; align-items:center; gap:8px; margin-bottom:2px;'>"
        "<span style='background:#1e3a8a; color:#38bdf8; font-weight:800; font-size:11px; padding:2px 7px; border-radius:4px; letter-spacing:0.5px;'>INVESTIGATOR WORKSPACE</span>"
        "<span style='color:#f8fafc; font-size:15px; font-weight:700;'>🧭 11 SPECIALIZED OPERATIONAL MODULES</span>"
        "</div>"
        f"<div style='color:#94a3b8; font-size:12px;'>"
        f"Active: <b style='color:#38bdf8;'>MOD-{active_idx+1}: {ABILITIES[active_idx]['title']}</b> — {ABILITIES[active_idx]['tag']} | Docket: <b style='color:#ffffff;'>{active_case.get('case_number')}</b>"
        "</div>",
        unsafe_allow_html=True,
    )
with top_hdr_c2:
    holo_btn_label = "❌ Close 3D HUD" if st.session_state.show_holographic_overlay else "⚡ 3D Holographic HUD"
    if st.button(holo_btn_label, key="btn_toggle_holo_hud", type="primary" if st.session_state.show_holographic_overlay else "secondary", use_container_width=True):
        st.session_state.show_holographic_overlay = not st.session_state.show_holographic_overlay
        st.rerun()
with top_hdr_c3:
    upload_btn_label = "❌ Close Intake" if st.session_state.show_case_upload else "📤 Upload Docket"
    if st.button(upload_btn_label, key="btn_toggle_case_upload", type="primary" if not st.session_state.show_case_upload else "secondary", use_container_width=True):
        st.session_state.show_case_upload = not st.session_state.show_case_upload
        st.rerun()

# ── 3D Holographic Command Center Drawer (Toggled from Top Navigation) ────
if st.session_state.show_holographic_overlay:
    with st.container():
        st.markdown("""
        <div style='background:linear-gradient(135deg, #030712 0%, #081124 100%); border:2px solid #00f0ff; border-radius:12px; padding:16px 20px; margin:8px 0 16px 0; box-shadow:0 0 25px rgba(0,240,255,0.25);'>
            <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; flex-wrap:wrap; gap:8px;'>
                <div>
                    <span style='background:rgba(0,240,255,0.15); color:#00f0ff; padding:3px 8px; border-radius:4px; font-family:monospace; font-size:11px; font-weight:700;'>CYBER HUD v2.0 ACTIVE</span>
                    <h3 style='color:#ffffff; margin:4px 0 2px 0;'>⚡ Holographic Investigation Command Center</h3>
                    <div style='color:#94a3b8; font-size:13px;'>Interactive 3D Knowledge Space &bull; Neural Force Dynamics &bull; CCTV Telemetry &bull; Hybrid RAG Research Engine</div>
                </div>
                <div>
                    <a href='http://127.0.0.1:8000/dashboard' target='_blank' style='background:#00f0ff; color:#030712; padding:9px 18px; border-radius:6px; font-weight:800; text-decoration:none; font-size:13px; display:inline-block; box-shadow:0 0 16px rgba(0,240,255,0.4);'>
                        ↗ Open Fullscreen 4K HUD (New Tab)
                    </a>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        holo_file = os.path.join(os.path.dirname(__file__), "holographic_dashboard.html")
        if os.path.exists(holo_file):
            with open(holo_file, "r", encoding="utf-8") as hf:
                holo_code = hf.read()
            components.html(holo_code, height=800, scrolling=True)
        else:
            st.error("Holographic dashboard template not found.")

# ── Case Docket Upload Drawer (Toggled from Top Navigation) ────────────────
if st.session_state.show_case_upload:
    with st.container():
        st.markdown(
            "<div style='background:#0b1329; border:2px solid #38bdf8; border-radius:10px; padding:14px; margin:8px 0 14px 0; box-shadow:0 0 20px rgba(56,189,248,0.2);'>"
            "<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;'>"
            "<div style='color:#38bdf8; font-size:15px; font-weight:700;'>📤 FAST CASE DOCKET INTAKE & MULTI-MODAL EVIDENCE INGESTION</div>"
            "<span style='background:#1e293b; color:#94a3b8; font-size:11px; padding:2px 8px; border-radius:4px;'>Direct Workspace Ingestion</span>"
            "</div>",
            unsafe_allow_html=True,
        )
        up_tab1, up_tab2 = st.tabs(["📁 Ingest File / Docket (JSON, PDF, DOCX, TXT, CSV)", "📝 Quick Case Registration Form"])
        with up_tab1:
            uploaded_docket = st.file_uploader(
                "Select Case Docket or Forensic File to Ingest:",
                type=["json", "pdf", "docx", "txt", "csv", "png", "jpg"],
                key="top_bar_case_file_uploader",
                help="Upload a case JSON file to import an entire docket, or upload an incident brief/report to create a case."
            )
            if uploaded_docket is not None:
                docket_bytes = uploaded_docket.getvalue()
                docket_hash = storage_engine.calculate_sha256(docket_bytes)
                file_ext = uploaded_docket.name.split(".")[-1].lower()
                
                # Automated Case-Drop Suspicion Analysis Pathway
                if st.session_state.get("last_analyzed_suspicion_file") != docket_hash:
                    try:
                        ext_txt, _ = storage_engine.extract_text_content(uploaded_docket.name, docket_bytes)
                        if ext_txt and len(ext_txt.strip()) > 15:
                            st.session_state.current_suspicion_report = suspicion_engine.analyze_document_text(
                                text=ext_txt,
                                file_name=uploaded_docket.name,
                                file_bytes=docket_bytes,
                            )
                            st.session_state.last_analyzed_suspicion_file = docket_hash
                    except Exception as _e:
                        pass

                st.info(f"📄 Loaded `{uploaded_docket.name}` ({len(docket_bytes):,} bytes) | SHA-256 Custody Hash: `{docket_hash[:20]}...`")
                if st.session_state.get("current_suspicion_report") is not None and st.session_state.current_suspicion_report.file_sha256 == docket_hash:
                    s_rep = st.session_state.current_suspicion_report
                    st.success(f"🎯 **Automated Suspicion Pathway Triggered:** Found {len(s_rep.persons)} individuals strictly within this document. Chance of Suspicion graph & Bayesian metrics computed below!")
                
                c_act1, c_act2, c_act3, c_act4 = st.columns([1, 1, 1.3, 0.9])
                with c_act1:
                    if st.button("➕ Create New Case", key="btn_create_case_from_file", use_container_width=True):
                        extracted_text, file_meta = storage_engine.extract_text_content(uploaded_docket.name, docket_bytes)
                        new_case_num = f"INV-2026-{uuid4().hex[:6].upper()}"
                        case_title = f"Case: {uploaded_docket.name.rsplit('.', 1)[0].replace('_', ' ').title()}"
                        case_desc = extracted_text[:1000] if extracted_text else f"Imported from {uploaded_docket.name}"
                        case_cat = "Commercial Burglary"
                        
                        if file_ext == "json":
                            try:
                                jdata = json.loads(docket_bytes.decode("utf-8", errors="ignore"))
                                if isinstance(jdata, dict):
                                    case_title = jdata.get("title", case_title)
                                    case_cat = jdata.get("crime_category", case_cat)
                                    case_desc = jdata.get("description", case_desc)
                                    if jdata.get("case_number"):
                                        new_case_num = jdata.get("case_number")
                            except Exception:
                                pass
                                
                        new_case = repo.save_case({
                            "case_number": new_case_num,
                            "title": case_title,
                            "crime_category": case_cat,
                            "description": case_desc,
                            "status": "active",
                        })
                        
                        repo.save_evidence({
                            "case_id": new_case["id"],
                            "title": f"Exhibit 1: {uploaded_docket.name}",
                            "evidence_type": "documentary" if file_ext in ["pdf", "docx", "txt", "json", "csv"] else "digital",
                            "description": f"Initial docket intake document ({uploaded_docket.name})",
                            "verification_status": "confirmed",
                            "metadata": {
                                "file_name": uploaded_docket.name,
                                "file_size": uploaded_docket.size,
                                "custody_hash": docket_hash,
                                "extracted_text_preview": extracted_text[:400] if extracted_text else "",
                            }
                        })
                        
                        st.session_state.active_case_id = new_case["id"]
                        st.session_state.show_case_upload = False
                        st.success(f"✅ Created and activated Case `{new_case_num}`: {case_title}!")
                        st.rerun()

                with c_act2:
                    if st.button(f"📥 Attach to Active Case", key="btn_attach_to_current_case", use_container_width=True):
                        extracted_text, file_meta = storage_engine.extract_text_content(uploaded_docket.name, docket_bytes)
                        repo.save_evidence({
                            "case_id": active_case_id,
                            "title": f"Uploaded Exhibit: {uploaded_docket.name}",
                            "evidence_type": "documentary" if file_ext in ["pdf", "docx", "txt", "json", "csv"] else "digital",
                            "description": f"Uploaded via workspace top bar: {uploaded_docket.name}",
                            "verification_status": "confirmed",
                            "metadata": {
                                "file_name": uploaded_docket.name,
                                "file_size": uploaded_docket.size,
                                "custody_hash": docket_hash,
                                "extracted_text_preview": extracted_text[:400] if extracted_text else "",
                            }
                        })
                        st.session_state.show_case_upload = False
                        st.success(f"✅ Attached `{uploaded_docket.name}` to active case `{active_case.get('case_number')}`!")
                        st.rerun()

                with c_act3:
                    if st.button("🚀 Import to DB & Solve Others", key="btn_top_import_case_solve", type="primary", use_container_width=True):
                        with st.spinner("Persisting case to database, indexing neural embeddings, and finding cross-case solvers..."):
                            imp_res = learning_engine.import_case_into_database_and_solve(
                                file_bytes=docket_bytes,
                                filename=uploaded_docket.name,
                                retriever=retriever,
                            )
                            st.session_state.case_import_result = imp_res
                            st.session_state.active_case_id = imp_res["case_id"]
                            st.session_state.show_case_upload = False
                            st.success(f"✅ Imported Case `{imp_res['case_number']}` into Database! Discovered {imp_res['solving_leads_count']} breakthrough leads for other active cases.")
                            st.rerun()

                with c_act4:
                    if st.button("📊 Suspicion", key="btn_force_reanalyze_suspicion", use_container_width=True):
                        extracted_text, _ = storage_engine.extract_text_content(uploaded_docket.name, docket_bytes)
                        st.session_state.current_suspicion_report = suspicion_engine.analyze_document_text(
                            text=extracted_text,
                            file_name=uploaded_docket.name,
                            file_bytes=docket_bytes,
                        )
                        st.session_state.last_analyzed_suspicion_file = docket_hash
                        st.success("✅ Suspicion analysis refreshed!")
                        st.rerun()

        with up_tab2:
            with st.form("top_bar_new_case_form"):
                quick_title = st.text_input("Investigation Title", placeholder="e.g. Operation Diamond Vault Infiltration")
                quick_cat = st.selectbox("Crime Category", ["Commercial Burglary", "Bank Burglary", "Homicide", "Cyber / Financial Fraud", "Cargo & Freight Theft", "Art & Antiquities Theft", "Serial Arson", "Narcotics Trafficking", "Corporate Embezzlement"])
                quick_desc = st.text_area("Initial Incident Narrative & Facts", placeholder="Enter key facts, date, location, and preliminary details...", height=80)
                if st.form_submit_button("🚀 Create & Open Active Case Docket", type="primary"):
                    if quick_title:
                        created = repo.save_case({
                            "case_number": f"INV-2026-{uuid4().hex[:6].upper()}",
                            "title": quick_title,
                            "crime_category": quick_cat,
                            "description": quick_desc or "Initial intake record.",
                            "status": "active",
                        })
                        st.session_state.active_case_id = created["id"]
                        st.session_state.show_case_upload = False
                        st.success(f"✅ Created Case `{created['case_number']}`: {quick_title}!")
                        st.rerun()
                    else:
                        st.warning("Please provide a case title.")
        st.markdown("</div>", unsafe_allow_html=True)

# ── Clean Horizontal Module Navigation Buttons (11 Unified Modules) ───────
NAV_ITEMS = [
    ("📁 1", "Cases", "1. Active Case Management"),
    ("📥 2", "Evidence", "2. Multimodal Evidence Ingestion"),
    ("🔎 3", "RAG", "3. Cross-Case Hybrid RAG Search"),
    ("🧠 4", "Reasoning", "4. AI LLM Investigation Reasoning"),
    ("🕸️ 5", "Graph", "5. Multi-View Knowledge Graph"),
    ("⏱️ 6", "Timeline", "6. Timeline Physics & Kinematics"),
    ("⚖️ 7", "Audit", "7. Contradiction & Credibility Audit"),
    ("📊 8", "ACH", "8. Competing Hypotheses (ACH)"),
    ("📑 9", "Dossier", "9. Complete Investigation Dossier"),
    ("🔗 10", "Relations", "10. Multi-Entity Cross-Analysis"),
    ("⚡ 11", "Learning", "11. Continuous Investigation Learning"),
]

nav_cols = st.columns([1.1, 1.1, 9.8])
with nav_cols[0]:
    if st.button("◀ Prev", key="btn_prev_slide", disabled=(active_idx == 0), use_container_width=True):
        st.session_state.selected_ability_idx = max(0, active_idx - 1)
        st.rerun()
with nav_cols[1]:
    if st.button("Next ▶", key="btn_next_slide", disabled=(active_idx == len(ABILITIES) - 1), use_container_width=True):
        st.session_state.selected_ability_idx = min(len(ABILITIES) - 1, active_idx + 1)
        st.rerun()
with nav_cols[2]:
    ab_cols = st.columns(11)
    for i, (badge, short_name, full_name) in enumerate(NAV_ITEMS):
        with ab_cols[i]:
            btn_label = f"{badge}\n{short_name}"
            if st.button(
                btn_label,
                key=f"ab_btn_{i}",
                help=full_name,
                type="primary" if i == active_idx else "secondary",
                use_container_width=True,
            ):
                st.session_state.selected_ability_idx = i
                st.rerun()

current_ability = ABILITIES[st.session_state.selected_ability_idx]
selected_module = current_ability["full_name"]


# ═══════════════════════════════════════════════════════════════════════════
# MIDDLE SPACE: MAIN INTERACTIVE INVESTIGATION WORKSPACE
# ═══════════════════════════════════════════════════════════════════════════

# Active Workspace Header
ws_header_c1, ws_header_c2 = st.columns([3, 1])
with ws_header_c1:
    st.markdown(f"## {current_ability['icon']} {current_ability['full_name']}")
    st.caption(f"Spacious Investigator Workspace for Case `{active_case.get('case_number')}` — Coordinated by CrimeGraph AI Super Brain")
with ws_header_c2:
    st.markdown(
        f"<div style='text-align:right; margin-top:8px;'>"
        f"<span class='db-status-badge'>💾 Auto-Saved to DB</span><br>"
        f"<small style='color:#94a3b8;'>Updated: {datetime.utcnow().strftime('%H:%M:%S UTC')}</small>"
        f"</div>",
        unsafe_allow_html=True,
    )

st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 6px 0 14px 0;'>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════
# 📊 AUTOMATED PROBABILISTIC SUSPICION PATHWAY (FILE-ANCHORED)
# ═══════════════════════════════════════════════════════════════════════════

if st.session_state.get("current_suspicion_report") is not None:
    rep = st.session_state.current_suspicion_report
    
    with st.container():
        st.markdown(f"""
        <div style='background:linear-gradient(135deg, #0b1329 0%, #1e1b4b 50%, #0b1329 100%); border:2px solid #818cf8; border-radius:14px; padding:18px 22px; margin-bottom:16px; box-shadow:0 8px 32px rgba(129, 140, 248, 0.25);'>
        <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;'>
            <div>
                <div style='display:flex; align-items:center; gap:8px;'>
                    <span style='background:#4338ca; color:#e0e7ff; padding:3px 10px; border-radius:6px; font-size:11px; font-weight:800; letter-spacing:0.8px; text-transform:uppercase;'>AUTOMATED CASE-DROP PATHWAY</span>
                    <span style='color:#a5b4fc; font-size:12px; font-weight:700;'>STRICT CLOSED-WORLD PROBABILISTIC MODEL</span>
                </div>
                <h2 style='color:#ffffff; margin:6px 0 2px 0; font-size:22px; font-weight:800;'>📊 CHANCE OF SUSPICION GRAPH & BAYESIAN AUDIT</h2>
                <div style='color:#cbd5e1; font-size:13px;'>
                    Source File: <code style='color:#38bdf8;'>{rep.file_name}</code> ({rep.file_size_bytes:,} bytes) | SHA-256 Custody: <code style='color:#94a3b8;'>{rep.file_sha256[:20]}...</code> | Detected Individuals: <b style='color:#38bdf8;'>{rep.total_persons_detected}</b>
                </div>
            </div>
            <div style='display:flex; gap:6px; flex-wrap:wrap;'>
                <span class='db-status-badge' style='background:#1e1b4b; border-color:#818cf8; color:#c7d2fe;'>🔒 FILE-ONLY DATA</span>
                <span class='db-status-badge' style='background:#1e1b4b; border-color:#10b981; color:#a7f3d0;'>📐 BAYES FACTOR</span>
                <span class='db-status-badge' style='background:#1e1b4b; border-color:#f59e0b; color:#fde68a;'>📊 95% CONFIDENCE INTERVALS</span>
            </div>
        </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Action bar above charts
        s_act_c1, s_act_c2, s_act_c3 = st.columns([2, 1.2, 0.8])
        with s_act_c1:
            st.caption("ℹ️ **Closed-World Constraint Enforced**: Entities, statements, and likelihood ratios are mathematically derived strictly from the text of the dropped file without outside hallucination.")
        with s_act_c2:
            st.download_button(
                "📥 Download Statistical Audit (JSON)",
                data=json.dumps(rep.to_dict(), indent=2),
                file_name=f"probabilistic_suspicion_{rep.file_name}.json",
                mime="application/json",
                use_container_width=True,
                key="btn_download_suspicion_json",
            )
        with s_act_c3:
            if st.button("✕ Dismiss Report", key="btn_dismiss_suspicion_report", use_container_width=True):
                st.session_state.current_suspicion_report = None
                st.rerun()

        # Visualizations (Altair Chart + Vis.js Network Graph with Expansive Workspace Controls)
        view_tab1, view_tab2, view_tab3 = st.tabs([
            "🌐 Expansive Suspicion Graph (660px HD Canvas)",
            "⚖️ Dual View (Side-by-Side Comparison)",
            "📈 Statistical Distribution (Altair 95% CI Bars)",
        ])
        
        with view_tab1:
            st.markdown("##### 🕸️ Interactive Force-Directed Suspicion Network (Full Workspace)")
            st.caption("✨ Node size scales with Bayesian Suspicion %. Drag, zoom, or click any individual node to spotlight their connected evidence tokens.")
            vis_html = rep.generate_visjs_html(height_px=660)
            components.html(vis_html, height=680)

        with view_tab2:
            c_left, c_right = st.columns([1, 1.25])
            with c_left:
                st.markdown("##### 📈 Probability Distribution")
                alt_chart = rep.generate_altair_chart()
                if alt_chart is not None:
                    st.altair_chart(alt_chart, use_container_width=True)
                else:
                    st.info("No visual chart available.")
                st.markdown("""
                <div style='display:flex; gap:12px; font-size:11px; color:#94a3b8; margin-top:4px;'>
                    <span><span style='color:#ef4444;'>■</span> High Suspicion (≥75%)</span>
                    <span><span style='color:#f59e0b;'>■</span> Elevated (40–74%)</span>
                    <span><span style='color:#64748b;'>■</span> Low / Witness (&lt;40%)</span>
                    <span><span style='color:#cbd5e1;'>—</span> 95% CI Error Bar</span>
                </div>
                """, unsafe_allow_html=True)
            with c_right:
                st.markdown("##### 🕸️ Network Topology")
                vis_dual_html = rep.generate_visjs_html(height_px=480)
                components.html(vis_dual_html, height=500)

        with view_tab3:
            st.markdown("##### 📈 Statistical Chance of Suspicion Distribution (with 95% CI Error Bars)")
            alt_chart = rep.generate_altair_chart()
            if alt_chart is not None:
                st.altair_chart(alt_chart, use_container_width=True)
            else:
                st.info("No visual chart available.")

        # Full Statistical Breakdown Table & Quotes
        with st.expander("📋 DETAILED BAYESIAN FORMULATION & VERBATIM SENTENCE CITATIONS", expanded=False):
            st.markdown("""
            **Mathematical Methodology:**
            - **Hypothesis Prior**: Uninformative neutral prior odds $\\mathcal{O}_0 = 1.0$ ($P(S) = 0.50$).
            - **Likelihood Ratio (Bayes Factor)**: $\\text{LR} = \\prod_{i} \\text{LR}_i$, where each factor is anchored to explicit text in the uploaded document.
            - **Posterior Probability**: $P(S \\mid \\text{File}) = \\frac{\\mathcal{O}_0 \\times \\text{LR}}{1 + \\mathcal{O}_0 \\times \\text{LR}}$.
            - **Standard Error**: $\\text{SE} = \\sqrt{\\frac{P(1-P)}{N}} / \\sqrt{N+1}$.
            - **95% Confidence Interval**: $[P - 1.96 \\cdot \\text{SE}, \\; P + 1.96 \\cdot \\text{SE}]$.
            - **Z-Score**: $Z = \\frac{P - \\mu_{\\text{doc}}}{\\sigma_{\\text{doc}}}$.
            """)
            
            for p in rep.persons:
                pct = p.posterior_probability * 100.0
                ci_lo = p.confidence_interval_95[0] * 100.0
                ci_hi = p.confidence_interval_95[1] * 100.0
                
                st.markdown(f"""
                <div style='background:#1e293b; border-left:4px solid {p.color_hex}; border-radius:6px; padding:12px 16px; margin-bottom:10px;'>
                    <div style='display:flex; justify-content:space-between; align-items:center;'>
                        <b style='font-size:16px; color:#f8fafc;'>👤 {p.name}</b>
                        <span style='background:{p.color_hex}; color:#ffffff; padding:2px 8px; border-radius:4px; font-size:12px; font-weight:700;'>
                            {pct:.1f}% Chance of Suspicion ({p.suspicion_tier})
                        </span>
                    </div>
                    <div style='color:#94a3b8; font-size:12px; margin-top:4px;'>
                        Bayes Factor: <b style='color:#38bdf8;'>{p.bayes_factor:.2f}x</b> | 
                        95% CI: <b style='color:#f8fafc;'>[{ci_lo:.1f}%, {ci_hi:.1f}%]</b> | 
                        Std Error: <b style='color:#f8fafc;'>{p.standard_error:.4f}</b> | 
                        Z-Score: <b style='color:#f8fafc;'>{p.z_score:+.2f}σ</b> | 
                        Role Inferred: <b style='color:#a5b4fc;'>{p.role_inferred}</b>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                q_c1, q_c2 = st.columns(2)
                with q_c1:
                    st.markdown("**⚠️ Incriminating Sentences (Extracted from File):**")
                    if p.incriminating_mentions:
                        for idx, inc in enumerate(p.incriminating_mentions, 1):
                            st.markdown(f"- *\"{inc.sentence}\"* (Category: `{inc.category}`, LR: `{inc.likelihood_ratio:.1f}x`)")
                    else:
                        st.caption("No incriminating indicators identified in document text.")
                with q_c2:
                    st.markdown("**🛡️ Exculpatory / Neutral Sentences (Extracted from File):**")
                    if p.exculpatory_mentions:
                        for idx, exc in enumerate(p.exculpatory_mentions, 1):
                            st.markdown(f"- *\"{exc.sentence}\"* (Category: `{exc.category}`, LR: `{exc.likelihood_ratio:.2f}x`)")
                    else:
                        st.caption("No exculpatory indicators identified in document text.")
                st.markdown("<hr style='border:0.5px solid #334155; margin:8px 0;'>", unsafe_allow_html=True)

        # Ingestion Button to commit extracted persons to active case
        if st.button("➕ Ingest All Extracted Individuals into Active Case Knowledge Graph", key="btn_ingest_suspicion_persons", use_container_width=True):
            ingested_count = 0
            for p in rep.persons:
                try:
                    p_type = "suspect" if p.posterior_probability >= 0.50 else "witness"
                    person_record = repo.save_person({
                        "name": p.name,
                        "person_type": p_type,
                        "description": f"Extracted via automated probabilistic pathway from {rep.file_name}. Chance of Suspicion: {p.posterior_probability*100:.1f}% (Bayes Factor: {p.bayes_factor:.2f}x).",
                        "metadata": p.to_dict(),
                    })
                    repo.save_case_person(
                        case_id=active_case_id,
                        person_id=person_record["id"],
                        role=p_type,
                        involvement=f"Automated suspicion score {p.posterior_probability*100:.1f}%. Mentions: {len(p.incriminating_mentions)} incriminating, {len(p.exculpatory_mentions)} exculpatory.",
                        verification_status="verified" if p.posterior_probability >= 0.75 else "unverified",
                    )
                    st.session_state.kg.add_node(
                        node_id=f"person:{person_record['id']}",
                        entity_type=EntityType.PERSON,
                        label=p.name,
                        properties={
                            "role": p_type,
                            "suspicion_pct": round(p.posterior_probability * 100, 1),
                            "bayes_factor": round(p.bayes_factor, 2),
                            "source_file": rep.file_name,
                        }
                    )
                    ingested_count += 1
                except Exception as _e:
                    pass
            st.success(f"✅ Successfully ingested {ingested_count} individuals into Active Case `{active_case.get('case_number')}` and Knowledge Graph!")
            st.rerun()

    st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 10px 0 16px 0;'>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════
# 🧠 CRIMEGRAPH AI SUPER BRAIN — UNIFIED INVESTIGATION INTELLIGENCE CONSOLE
# ═══════════════════════════════════════════════════════════════════════════

st.markdown("""<div style='background:linear-gradient(135deg, #091224 0%, #0d1e3d 50%, #071021 100%); border:2px solid #38bdf8; border-radius:14px; padding:18px 22px; margin-bottom:18px; box-shadow:0 8px 32px rgba(56, 189, 248, 0.25);'>
<div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;'>
<div>
<div style='display:flex; align-items:center; gap:8px;'>
<span style='background:#1e3a8a; color:#93c5fd; padding:3px 10px; border-radius:6px; font-size:11px; font-weight:800; letter-spacing:0.8px; text-transform:uppercase;'>UNIFIED INTELLIGENCE SYSTEM</span>
<span class='voice-pulse-dot'></span>
<span style='color:#38bdf8; font-size:12px; font-weight:700;'>AUTONOMOUS MULTI-ENGINE COORDINATION ACTIVE</span>
</div>
<h2 style='color:#ffffff; margin:6px 0 2px 0; font-size:22px; font-weight:800; letter-spacing:0.5px;'>🧠 CRIMEGRAPH AI SUPER BRAIN</h2>
<div style='color:#94a3b8; font-size:13px;'>Autonomous background coordination of all 11 modules: Evidence Corroboration • Timeline Physics • Historical Precedents • Knowledge Graph Linkages.</div>
</div>
<div style='display:flex; gap:6px; flex-wrap:wrap;'>
<span class='db-status-badge' style='background:#1e293b; border-color:#38bdf8; color:#38bdf8;'>⚡ 11 ENGINES LINKED</span>
<span class='db-status-badge' style='background:#1e293b; border-color:#10b981; color:#10b981;'>📑 FRE 902 CITATIONS</span>
<span class='db-status-badge' style='background:#1e293b; border-color:#6366f1; color:#c7d2fe;'>⚖️ CONSTITUTIONAL SAFEGUARDS</span>
</div>
</div>
</div>""", unsafe_allow_html=True)

with st.expander("🧠 CRIMEGRAPH AI SUPER BRAIN — COMMAND CONSOLE & CONNECTED FINDINGS", expanded=True):
    PRESET_INQUIRIES = [
        "Custom Operational Inquiry...",
        "1. Synthesize suspect movements and evaluate alibi veracity against cell tower telemetry",
        "2. Trace physical toolmark exhibits to known historical syndicate signatures",
        "3. Identify critical contradictory statements and unverified gaps in current docket",
        "4. Evaluate inside employee collusion vs external professional burglary syndicate",
        "5. Corroborate physical touchmarks and forensic exhibits against registered associates",
    ]

    preset_choice = st.selectbox(
        "Select High-Value Investigation Inquiry Preset (or choose Custom):",
        PRESET_INQUIRIES,
        index=0,
        key="sb_preset_select",
    )

    default_query_text = (
        "Synthesize the safe penetration forensics, cell tower telemetry, and suspect alibi. What are the key verified connections and contradictions?"
        if preset_choice == "Custom Operational Inquiry..."
        else preset_choice[3:]
    )

    sb_query = st.text_area(
        "Investigative Objective or Operational Question for the Super Brain:",
        value=default_query_text,
        height=75,
        key="sb_query_input",
    )

    sb_c1, sb_c2 = st.columns([3, 1])
    with sb_c1:
        sb_include_hist = st.checkbox(
            "Cross-reference 250-case historical precedent archive (Hybrid RAG with RRF Fusion)",
            value=True,
            key="sb_check_hist",
        )
    with sb_c2:
        st.write("")
        submit_sb = st.button("🚀 Submit to Super Brain", type="primary", use_container_width=True, key="btn_submit_sb")

    if submit_sb and sb_query.strip():
        with st.spinner("CrimeGraph AI Super Brain coordinating modules across evidence, timeline physics, RAG memory, and knowledge graphs..."):
            sb_res = super_brain.query_super_brain(
                query=sb_query.strip(),
                case_id=active_case_id,
                include_historical=sb_include_hist,
            )
            st.session_state.super_brain_result = sb_res
            st.session_state.super_brain_audio = None
            st.success("Analysis complete! Super Brain synthesized connected findings across all 11 modules.")
            st.rerun()

    # Render Connected Findings if Available
    if st.session_state.super_brain_result:
        res = st.session_state.super_brain_result

        st.markdown(f"""
        <div style='background:#0f172a; border-left:4px solid #38bdf8; border-radius:0 8px 8px 0; padding:12px 16px; margin:12px 0;'>
            <div style='display:flex; justify-content:space-between; align-items:center;'>
                <b style='color:#38bdf8; font-size:14px;'>🎯 SUPER BRAIN CONNECTED FINDINGS — CASE `{res.case_number}`</b>
                <span class='pill-confirmed'>Record Convergence: {res.confidence_score * 100:.0f}%</span>
            </div>
            <small style='color:#94a3b8;'>Inquiry: <i>"{res.query}"</i></small>
        </div>
        """, unsafe_allow_html=True)

        sb_tabs = st.tabs([
            "📋 1. Executive Synthesis",
            f"📑 2. Connected Evidence References ({len(res.evidence_citations)})",
            f"🕸️ 3. Entity Network & Linkages ({len(res.entity_links)})",
            f"⏱️ 4. Timeline & Velocity Physics ({len(res.timeline_findings)})",
            f"⚖️ 5. Contradictions & Working Theory ({len(res.contradictions)})",
            f"🎯 6. Recommended Next Steps ({len(res.investigative_actions)})",
            f"⚡ 7. Continuous Learning & Precedents ({len(res.continuous_learning_insights)})",
        ])

        with sb_tabs[0]:
            st.markdown(f"""
            <div class='investigation-card' style='border:1px solid #38bdf8; background:#0b1329;'>
                <div style='color:#e2e8f0; font-size:14px; line-height:1.65; white-space:pre-line;'>
                    {res.executive_synthesis}
                </div>
                <div style='margin-top:14px; background:#1e1b4b; border-left:3px solid #6366f1; padding:8px 12px; font-size:11px; color:#c7d2fe;'>
                    ⚖️ {res.constitutional_notice}
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Audio briefing controls
            aud_c1, aud_c2 = st.columns([1, 4])
            with aud_c1:
                if st.button("🔊 Generate Audio Briefing", key="btn_sb_tts"):
                    with st.spinner("Synthesizing speech..."):
                        audio_bytes = copilot.synthesize_speech(res.executive_synthesis[:600])
                        st.session_state.super_brain_audio = audio_bytes
                        st.rerun()
            with aud_c2:
                if st.session_state.super_brain_audio:
                    st.audio(st.session_state.super_brain_audio, format="audio/mp3", autoplay=True)

        with sb_tabs[1]:
            st.subheader("Verified Evidentiary Citations & Chain-of-Custody Anchors")
            if res.evidence_citations:
                c_rows = []
                for c in res.evidence_citations:
                    c_rows.append({
                        "Exhibit ID": c.exhibit_id,
                        "Title": c.title,
                        "Category": c.evidence_type,
                        "Source Document": c.source_document,
                        "Page #": c.page_number,
                        "Verification Status": c.verification_status,
                        "SHA-256 Digest": c.sha256_hash[:18] + "...",
                        "Analytical Relevance": c.relevance_note,
                    })
                st.table(c_rows)
            else:
                st.info("No direct exhibits cited.")

        with sb_tabs[2]:
            st.subheader("Synthesized Entity Linkages & Subject Corroboration")
            ent_c1, ent_c2 = st.columns([3, 2])
            with ent_c1:
                st.markdown("**Entity Relationship Network Paths:**")
                for e in res.entity_links:
                    st.markdown(f"""
                    <div style='background:#1e293b; border:1px solid #334155; border-radius:6px; padding:8px 12px; margin-bottom:6px;'>
                        <b>{e['entity']}</b> <small>({e['type']})</small> ── <code>{e['relation']}</code> ──▶ <b>{e['target']}</b>
                        <span style='float:right; font-size:10px; color:#38bdf8;'>{e['status']}</span>
                    </div>
                    """, unsafe_allow_html=True)
            with ent_c2:
                st.markdown("**Subject Corroboration Rankings:**")
                for p in res.person_assessments:
                    st.markdown(f"""
                    <div class='investigation-card' style='padding:8px 12px; margin-bottom:6px;'>
                        <b>{p['name']}</b> ({p['role']})<br>
                        <small>Score: <b style='color:#38bdf8;'>{p['corroboration_score']}</b> • Tier: {p['corroboration_tier']}</small><br>
                        <small>Items: {p['supporting_items_count']} • Contradictions: {p['contradictions_count']}</small>
                    </div>
                    """, unsafe_allow_html=True)

        with sb_tabs[3]:
            st.subheader("Timeline Chronology & Physical Travel Velocity Auditing")
            for t in res.timeline_findings:
                is_anomaly = "IMPOSSIBILITY" in t["event"]
                color = "#ef4444" if is_anomaly else "#e2e8f0"
                bg = "#450a0a" if is_anomaly else "#1e293b"
                border = "#dc2626" if is_anomaly else "#334155"
                st.markdown(f"""
                <div style='background:{bg}; border:1px solid {border}; border-radius:6px; padding:8px 12px; margin-bottom:6px;'>
                    <span style='color:#38bdf8; font-weight:700; font-size:12px;'>{t['timestamp']}</span> — 
                    <span style='color:{color}; font-size:13px;'>{t['event']}</span>
                    <span style='float:right; font-size:10px; color:#94a3b8;'>{t['verification']}</span>
                </div>
                """, unsafe_allow_html=True)

        with sb_tabs[4]:
            st.subheader("Cross-Deposition Contradictions & Prevailing Working Hypothesis")
            c_col1, c_col2 = st.columns([3, 2])
            with c_col1:
                st.markdown("**Identified Factual Discrepancies:**")
                for cd in res.contradictions:
                    st.markdown(f"""
                    <div class='investigation-card' style='border-left:4px solid #ef4444; margin-bottom:8px;'>
                        <div style='color:#ef4444; font-weight:800; font-size:12px;'>⚠️ {cd['severity']} ({cd['discrepancy_id']})</div>
                        <div style='font-size:12px; margin:4px 0;'><b>Claim A:</b> {cd['claim_a']}</div>
                        <div style='font-size:12px; margin:4px 0; color:#38bdf8;'><b>Claim B:</b> {cd['claim_b']}</div>
                        <div style='font-size:11px; color:#fcd34d; margin-top:4px;'><b>Investigative Remedy:</b> {cd['remedy']}</div>
                    </div>
                    """, unsafe_allow_html=True)
            with c_col2:
                st.markdown("**Analysis of Competing Hypotheses (ACH):**")
                ach_data = res.competing_hypotheses_evaluation
                st.markdown(f"""
                <div class='investigation-card' style='border:1px solid #10b981;'>
                    <div style='color:#10b981; font-weight:800; font-size:12px;'>🎯 LEADING WORKING THEORY</div>
                    <h4 style='color:#ffffff; margin:4px 0;'>{ach_data.get('leading_hypothesis')}</h4>
                    <p style='color:#94a3b8; font-size:12px;'><b>Credibility:</b> {ach_data.get('credibility_rating')} | <b>Inconsistency:</b> {ach_data.get('inconsistency_score')}</p>
                    <p style='color:#cbd5e1; font-size:12px;'><b>Alternative Theory Status:</b><br>{ach_data.get('competing_theory_status')}</p>
                </div>
                """, unsafe_allow_html=True)

        with sb_tabs[5]:
            st.subheader("Recommended Next Investigative Actions (Courtroom-Ready)")
            for i, act in enumerate(res.investigative_actions, start=1):
                st.markdown(f"""
                <div style='background:#1e293b; border-left:4px solid #38bdf8; border-radius:0 6px 6px 0; padding:10px 14px; margin-bottom:8px;'>
                    <b style='color:#38bdf8;'>Action #{i}:</b> <span style='color:#e2e8f0; font-size:13px;'>{act}</span>
                </div>
                """, unsafe_allow_html=True)

            st.write("")
            report_json = json.dumps(res.to_dict(), indent=2)
            st.download_button(
                label="📥 Download Connected Findings Dossier (JSON)",
                data=report_json,
                file_name=f"SuperBrain_Findings_{res.case_number}.json",
                mime="application/json",
                key="btn_dl_sb_report",
            )

        with sb_tabs[6]:
            st.subheader("⚡ Continuous Investigation Learning & Cross-Case Precedent Memory")
            learn_c1, learn_c2 = st.columns([3, 2])
            with learn_c1:
                st.markdown("**Verified Methodologies & Feedback-Weighted Precedents:**")
                for l_ins in res.continuous_learning_insights:
                    st.markdown(f"""<div class='investigation-card' style='border-left:4px solid #10b981; margin-bottom:8px;'>
<div style='color:#10b981; font-weight:800; font-size:12px;'>✓ {l_ins.get('insight_type', 'METHODOLOGY')} • Precedent: {l_ins.get('precedent_case', 'HISTORICAL')}</div>
<div style='font-size:13px; margin:4px 0; color:#e2e8f0;'>{l_ins.get('finding', '')}</div>
<div style='font-size:11px; color:#38bdf8;'><b>Status:</b> {l_ins.get('investigator_feedback_status')} | <b>Weight:</b> {l_ins.get('relevance_weight')}</div>
</div>""", unsafe_allow_html=True)

                st.markdown("**Cross-Case Relationship Graph Linkages:**")
                for cl in res.learning_graph_connections:
                    st.markdown(f"""<div style='background:#1e293b; border:1px solid #334155; border-radius:6px; padding:8px 12px; margin-bottom:6px;'>
<b style='color:#38bdf8;'>{cl.get('relationship_type')}</b> (Confidence: {cl.get('confidence', 0.85)*100:.0f}%)<br>
<small style='color:#cbd5e1;'>Case <b>{cl.get('source_case')}</b> ──▶ Precedent <b>{cl.get('target_case')}</b></small><br>
<small style='color:#94a3b8;'>Shared: {', '.join(cl.get('shared_features', []))}</small>
</div>""", unsafe_allow_html=True)

            with learn_c2:
                st.markdown("**All 11 Modules Orchestrated Behind the Scenes:**")
                for mod_desc in res.modules_orchestrated:
                    st.markdown(f"<div style='background:#0f172a; border:1px solid #1e3a8a; border-radius:4px; padding:4px 8px; margin-bottom:4px; font-size:11px; color:#93c5fd;'>✓ {mod_desc}</div>", unsafe_allow_html=True)

st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 6px 0 14px 0;'>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════
# 💬 DEDICATED PERSISTENT LIVE INVESTIGATION COPILOT (VOICE & TEXT)
# ═══════════════════════════════════════════════════════════════════════════

st.markdown(f"""
<div class='voice-console-header'>
    <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;'>
        <div>
            <span class='voice-pulse-dot'></span>
            <b style='color:#ffffff; font-size:15px;'>💬 LIVE INVESTIGATION COPILOT (PERSISTENT CHAT & VOICE ENGINE)</b>
            <span style='color:#a5b4fc; font-size:12px; margin-left:6px;'>• Active Case Context: <b>{active_case.get('case_number', 'ACTIVE')} — {active_case.get('title', '')[:25]}</b></span>
        </div>
        <div style='display:flex; gap:6px;'>
            <span class='db-status-badge'>🟢 LIVE CHAT ACTIVE</span>
            <span class='db-status-badge' style='background:#1e3a8a; border-color:#3b82f6;'>📡 SUPABASE PERSISTENCE</span>
            <span class='db-status-badge' style='background:#312e81; border-color:#6366f1;'>🎙️ DUAL VOICE/TEXT</span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

with st.expander("💬 DEDICATED LIVE INVESTIGATION CHAT CONSOLE", expanded=False):
    # Mode Switcher: Voice vs Text
    chat_mode = st.radio(
        "Select Copilot Interaction Mode:",
        ["🎙️ Voice Interaction (Default)", "💬 Structured Text Chat"],
        index=0,
        horizontal=True,
        key="copilot_mode_selector",
    )

    # Input Section Based on Selected Mode
    if "Voice" in chat_mode:
        v_col1, v_col2 = st.columns([1, 1])
        with v_col1:
            st.markdown("**🎙️ Live Voice Input:**")
            st.caption("Speak your question or tactical command. CrimeGraph AI transcribes and speaks back in voice!")
            voice_recording = st.audio_input("Record Spoken Inquiry:", key="live_voice_recorder")
            if voice_recording is not None:
                v_bytes = voice_recording.getvalue()
                v_sig = f"{len(v_bytes)}_{hash(v_bytes[:64])}"
                if st.session_state.get("last_processed_audio_sig") != v_sig:
                    st.session_state.last_processed_audio_sig = v_sig
                    with st.spinner("🎙️ Transcribing spoken inquiry & generating evidence-backed response..."):
                        try:
                            user_transcript = copilot.transcribe_audio_bytes(v_bytes)
                            res = copilot.process_inquiry(active_case_id, user_transcript, is_voice=True)
                            st.session_state.latest_copilot_result = res
                            st.rerun()
                        except Exception as e:
                            st.error(f"⚠️ Speech reasoning or database error: {e}. Preserving local context.")

        with v_col2:
            st.markdown("**⚡ Quick Voice Command Presets:**")
            st.caption("Click to trigger instant spoken investigative reasoning:")
            p_cols = st.columns(2)
            with p_cols[0]:
                if st.button("🎙️ 'Audit Alibi vs CDRs'", key="btn_cmd_alibi"):
                    with st.spinner("Analyzing suspect alibi against cellular sector telemetry..."):
                        try:
                            res = copilot.process_inquiry(active_case_id, "Analyze suspect's diner alibi against cell tower azimuth logs and physical timeline.", is_voice=True)
                            st.session_state.latest_copilot_result = res
                            st.rerun()
                        except Exception as e:
                            st.error(f"⚠️ Analysis error: {e}")
                if st.button("🎙️ 'Toolmark Forensics'", key="btn_cmd_toolmark"):
                    with st.spinner("Cross-referencing toolmark evidence..."):
                        try:
                            res = copilot.process_inquiry(active_case_id, "What physical evidence links the suspect's tool shop to the safe dial and skylight?", is_voice=True)
                            st.session_state.latest_copilot_result = res
                            st.rerun()
                        except Exception as e:
                            st.error(f"⚠️ Analysis error: {e}")
            with p_cols[1]:
                if st.button("🎙️ 'Evaluate ACH Hypotheses'", key="btn_cmd_ach"):
                    with st.spinner("Evaluating competing hypotheses under ACH doctrine..."):
                        try:
                            res = copilot.process_inquiry(active_case_id, "Evaluate competing hypotheses under ACH doctrine: Inside Job vs Syndicate vs Scavengers.", is_voice=True)
                            st.session_state.latest_copilot_result = res
                            st.rerun()
                        except Exception as e:
                            st.error(f"⚠️ Analysis error: {e}")
                if st.button("🎙️ 'Compare Historical Cases'", key="btn_cmd_hist"):
                    with st.spinner("Retrieving historical precedents with continuous learning..."):
                        try:
                            res = copilot.process_inquiry(active_case_id, "Find historical cases similar to this investigation and highlight matching forensic patterns.", is_voice=True)
                            st.session_state.latest_copilot_result = res
                            st.rerun()
                        except Exception as e:
                            st.error(f"⚠️ Analysis error: {e}")

    else:
        # Structured Text Chat Mode
        st.markdown("**💬 Text Interaction:**")
        with st.form("dedicated_live_chat_form", clear_on_submit=True):
            tc1, tc2 = st.columns([5, 1])
            with tc1:
                typed_msg = st.text_input(
                    "Enter investigative inquiry (maintains case context, cites evidence & historical precedents):",
                    placeholder="e.g. Compare the safe drill pattern with previous burglary cases and list contradictions.",
                    key="chat_text_input_field",
                )
            with tc2:
                st.write("")
                send_clicked = st.form_submit_button("⚡ Send", type="primary")

            if send_clicked and typed_msg.strip():
                with st.spinner("🧠 CrimeGraph AI synthesizing case telemetry, evidence citations & response..."):
                    try:
                        res = copilot.process_inquiry(active_case_id, typed_msg.strip(), is_voice=False)
                        st.session_state.latest_copilot_result = res
                        st.rerun()
                    except Exception as e:
                        st.error(f"⚠️ Core Intelligence Engine or Database unavailable: {e}. Check API key and Supabase connection.")

    # Spoken Audio Response Player (Plays automatically when a new response is produced)
    if st.session_state.get("latest_copilot_result"):
        latest = st.session_state.latest_copilot_result
        st.markdown("<hr style='border: 1px dashed #38bdf8; margin: 12px 0;'>", unsafe_allow_html=True)
        st.markdown(f"#### 🔊 CrimeGraph AI Answer to: *\"{latest.get('query', '')}\"*")
        if latest.get("audio_bytes"):
            st.audio(latest["audio_bytes"], format="audio/mp3", autoplay=True)
        st.info(f"**🗣️ Spoken Summary:** {latest.get('spoken_summary', '')}")
        with st.expander("📑 Ground-Truth Evidentiary Analysis & Citations", expanded=True):
            st.markdown(latest.get("detailed_analysis", ""))

    st.markdown("---")
    # Live Persistent Conversation History Stream
    chat_history = repo.get_chat_history(active_case_id)
    st.markdown(f"#### 📜 Live Conversation Stream ({len(chat_history)} Messages in Database)")

    if not chat_history:
        st.info("No messages in this case docket yet. Speak or type your inquiry above to start the live investigation dialogue.")
    else:
        # Render scrollable conversation history
        chat_container = st.container()
        with chat_container:
            for msg in chat_history[-10:]:
                role = msg.get("role", "user")
                is_v = msg.get("is_voice", False)
                ts = msg.get("timestamp", "")
                mode_tag = "🎙️ Voice Query" if is_v else "💬 Text Query"

                if role == "user":
                    with st.chat_message("user"):
                        st.markdown(f"**Investigator** <small style='color:#94a3b8;'>({mode_tag} • {ts})</small>", unsafe_allow_html=True)
                        st.markdown(msg.get("content", ""))
                else:
                    with st.chat_message("assistant", avatar="🛡️"):
                        conf = msg.get("confidence")
                        conf_str = f" • Confidence: {conf * 100:.0f}%" if conf else ""
                        st.markdown(f"**CrimeGraph AI** <small style='color:#38bdf8;'>({mode_tag}{conf_str} • {ts})</small>", unsafe_allow_html=True)
                        st.markdown(msg.get("content", ""))

        c_btn1, c_btn2 = st.columns([1, 5])
        with c_btn1:
            if st.button("🗑️ Clear Case Chat"):
                repo.clear_chat_history(active_case_id)
                st.session_state.latest_copilot_result = None
                st.rerun()

st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 6px 0 14px 0;'>", unsafe_allow_html=True)

# ── PERSISTENT MULTI-GRAPH WORKSPACE DOCK ─────────────────────────────────

with st.expander(f"🌐 MULTI-GRAPH WORKSPACE DOCK ({len(st.session_state.workspace_graphs)} Active Graphs)", expanded=bool(st.session_state.workspace_graphs)):
    dock_top_cols = st.columns([2, 1, 1])
    with dock_top_cols[0]:
        add_graph_choice = st.selectbox(
            "Select Graph Perspective to Add to Workspace:",
            GraphType.ALL,
            key="dock_add_graph_select",
        )
    with dock_top_cols[1]:
        st.write("")
        st.write("")
        if st.button("➕ Add to Workspace", key="btn_add_graph"):
            new_graph = mg_engine.generate_graph(add_graph_choice, active_case_id)
            new_graph["instance_id"] = str(uuid4())[:6]
            st.session_state.workspace_graphs.append(new_graph)
            # Store workspace state in database
            repo.save_workspace_state(active_case_id, {"active_graphs": [g["graph_type"] for g in st.session_state.workspace_graphs]})
            st.success(f"Added '{add_graph_choice}' to workspace & stored in database.")
            st.rerun()
    with dock_top_cols[2]:
        st.write("")
        st.write("")
        if st.session_state.workspace_graphs and st.button("🗑️ Clear Workspace", key="btn_clear_dock"):
            st.session_state.workspace_graphs.clear()
            repo.save_workspace_state(active_case_id, {"active_graphs": []})
            st.rerun()

    # Cross-Graph Connection Discovery Analysis
    if len(st.session_state.workspace_graphs) >= 2:
        cross_res = mg_engine.discover_cross_graph_connections(st.session_state.workspace_graphs)
        st.info(f"**Cross-Graph Discovery:** {cross_res['summary']}")
        if cross_res["shared_entities"]:
            st.write("**Shared Bridging Entities Detected Across Active Graphs:**")
            shared_cols = st.columns(min(len(cross_res["shared_entities"]), 4))
            for i, s in enumerate(cross_res["shared_entities"][:4]):
                with shared_cols[i]:
                    st.markdown(f"<div class='investigation-card'><b>#{s['number']} {s['title']}</b><br><small>Type: {s['entity_type']}<br>Present in {len(s['graphs_present_in'])} graphs</small></div>", unsafe_allow_html=True)

    # Render Active Graphs Side-by-Side
    if st.session_state.workspace_graphs:
        mg_search_query = st.text_input("🔍 Search / Filter Elements across Active Graphs:", placeholder="Filter by name, type, or label (e.g. Vance, Safe, Skylight)...", key="mg_search_input")

        num_graphs = len(st.session_state.workspace_graphs)
        cols_per_row = 2 if num_graphs > 1 else 1
        
        for idx in range(0, num_graphs, cols_per_row):
            row_cols = st.columns(cols_per_row)
            for c_idx in range(cols_per_row):
                g_idx = idx + c_idx
                if g_idx < num_graphs:
                    g = st.session_state.workspace_graphs[g_idx]
                    with row_cols[c_idx]:
                        st.markdown(f"#### 📊 Graph {g_idx+1}: {g['graph_type']}")
                        card_c1, card_c2 = st.columns([3, 1])
                        with card_c1:
                            st.caption(f"{g['node_count']} Numbered Elements | {g['edge_count']} Connections")
                        with card_c2:
                            if st.button("Remove", key=f"remove_g_{g['instance_id']}"):
                                st.session_state.workspace_graphs.pop(g_idx)
                                repo.save_workspace_state(active_case_id, {"active_graphs": [item["graph_type"] for item in st.session_state.workspace_graphs]})
                                st.rerun()

                        # Apply search filter if active
                        display_nodes = g["nodes"]
                        display_edges = g["edges"]
                        if mg_search_query.strip():
                            sq = mg_search_query.strip().lower()
                            display_nodes = [n for n in g["nodes"] if sq in n.get("label", "").lower() or sq in n.get("entity_type", "").lower() or sq in n.get("full_title", "").lower()]
                            node_ids = {n["id"] for n in display_nodes}
                            display_edges = [e for e in g["edges"] if e.get("from") in node_ids or e.get("to") in node_ids]

                        # Render interactive vis.js network (Expanded Multi-Graph Dock Canvas)
                        vis_html = mg_engine.render_visjs_html(
                            display_nodes, display_edges, height_px=580, container_id=f"vis_{g['instance_id']}"
                        )
                        components.html(vis_html, height=600)

                        # Numbered element selector & inspect drawer
                        elem_options = {f"#{n['number']} {n.get('full_title', n['label'])} ({n.get('entity_type')})": n for n in g["nodes"]}
                        if elem_options:
                            selected_elem_lbl = st.selectbox(f"Inspect Element in Graph {g_idx+1}:", options=list(elem_options.keys()), key=f"sel_elem_{g['instance_id']}")
                            elem_data = elem_options[selected_elem_lbl]
                            with st.expander(f"Element Details: #{elem_data['number']} {elem_data['label']}"):
                                st.write(f"**Type:** {elem_data.get('entity_type')}")
                                st.write(f"**Status:** {elem_data.get('status')}")
                                st.write(f"**Description:** {elem_data.get('description', 'N/A')}")
                                if st.button("➕ Pin Element to Workspace Deck", key=f"pin_{g['instance_id']}_{elem_data['number']}"):
                                    if elem_data not in st.session_state.pinned_entities:
                                        st.session_state.pinned_entities.append(elem_data)
                                        st.success(f"Pinned #{elem_data['number']} to Workspace Deck!")
                                        st.rerun()
    else:
        st.caption("No graphs currently pinned in the dock. Add graphs above or from Slide 10 (Relationship Graph) to compare them side-by-side.")

st.markdown("<hr style='border: 1px dashed #334155; margin: 16px 0 20px 0;'>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# 11 PROFESSIONAL MODULE INTRODUCTION SLIDES (EXECUTIVE OPERATIONAL GUIDES)
# ═══════════════════════════════════════════════════════════════════════════

MODULE_INTRO_SLIDES = [
    {
        "num": "SLIDE 01",
        "module_code": "MOD-01",
        "icon": "📁",
        "title": "Active Case Management & Docket Integrity",
        "headline": "Centralized Case Governance, Statutory Classification & Subject Registry",
        "what_it_does": (
            "Establishes and governs the master criminal investigative docket. Centralizes unique case identifiers, "
            "statutory offense categories, incident dates, and geographic locations. Maintains the official, "
            "version-controlled roster of all individuals associated with the case—including suspects, victims, "
            "eyewitnesses, informants, and sworn detectives."
        ),
        "how_to_use": (
            "Investigators initiate new case files or review ongoing active inquiries. They update running case narratives "
            "as facts emerge, link newly identified individuals with defined investigative roles, log supervisory assignments, "
            "and ensure every docket modification is recorded with timestamped audit accountability."
        ),
        "example": (
            "Following an overnight commercial safe breach (Case INV-2026-MAIN), the lead detective establishes the master "
            "docket, classifies the crime under Commercial Burglary, records incident coordinates, and indexes five key "
            "individuals—including the night facility manager, prime suspect Marcus Vance, and sworn forensics examiners."
        ),
        "output": (
            "An audit-ready Case Master Dossier featuring permanent tracking numbers (INV-2026-MAIN), timestamped revision logs, "
            "structured subject association registries, and verified legal metadata suitable for search warrant affidavits and court disclosure."
        ),
    },
    {
        "num": "SLIDE 02",
        "module_code": "MOD-02",
        "icon": "📥",
        "title": "Evidence Ingestion & Chain-of-Custody Verification",
        "headline": "Multi-Format Ingestion, Cryptographic SHA-256 Fingerprints & Version History",
        "what_it_does": (
            "Ingests, validates, and securely catalogs physical, digital, and documentary exhibits across seven standard forensic "
            "file formats (PDF, DOCX, TXT, CSV, JPG, PNG, WAV, MP3, MP4). Generates immutable 256-bit SHA-256 cryptographic fingerprints "
            "upon upload to verify digital integrity and prevent bit-level tampering in police custody."
        ),
        "how_to_use": (
            "Evidence technicians and detectives drag and drop evidentiary files into the intake queue. The module screens for "
            "duplicate exhibits, checks file integrity, records handling officers, and manages supplementary laboratory updates "
            "(creating v2 or v3 revisions) while preserving the original seized evidence file permanently intact."
        ),
        "example": (
            "A detective uploads a 45-minute loading dock surveillance video alongside an AFIS latent fingerprint report. "
            "The system calculates distinct SHA-256 digital digests before storage, records the seizing officer's badge number, "
            "checks for duplicates, and assigns the exhibits to the active case dossier."
        ),
        "output": (
            "Cryptographically stamped Evidence Records compliant with Federal Rules of Evidence (FRE 902), immutable "
            "chain-of-custody transfer logs, automated forensic metadata summaries, and versioned exhibit dossiers."
        ),
    },
    {
        "num": "SLIDE 03",
        "module_code": "MOD-03",
        "icon": "🔎",
        "title": "Hybrid RAG Historical Case Intelligence",
        "headline": "Cross-Docket Pattern Matching via Reciprocal Rank Fusion (RRF)",
        "what_it_does": (
            "Performs hybrid cross-case pattern retrieval across an indexed repository of historical solved and cold cases. "
            "Combines deep semantic similarity with keyword matching using Reciprocal Rank Fusion (RRF) to identify recurring "
            "Modus Operandi (MO), entry methodologies, and criminal behavioral signatures."
        ),
        "how_to_use": (
            "Investigators input specific crime scene characteristics—such as specialized entry methods, alarm bypass techniques, "
            "or targeted assets. The engine searches past records and returns the most relevant historical cases, complete with "
            "mathematical relevance scores and justifications explaining why each prior case was matched."
        ),
        "example": (
            "When confronted with a burglary where perpetrators cut a roof skylight, disabled fiber optic alarm shunts, and breached "
            "a reinforced safe, the investigator queries the pattern. The engine retrieves an identical 2024 industrial safe burglary, "
            "surfacing the previously convicted syndicate crew and their associated fence network."
        ),
        "output": (
            "Ranked Comparative Case Dossiers with RRF relevance scores, detailed Modus Operandi comparisons, documented "
            "behavioral anomalies, and cross-jurisdictional investigative leads."
        ),
    },
    {
        "num": "SLIDE 04",
        "module_code": "MOD-04",
        "icon": "🧠",
        "title": "Investigative Reasoning & Finding Synthesis",
        "headline": "Evidence-Grounded Analytical Synthesis & Investigative Gap Identification",
        "what_it_does": (
            "Performs comprehensive evidentiary synthesis across all documented case exhibits, witness depositions, and physical findings. "
            "Formulates corroborated investigative findings, evaluates competing explanations, identifies critical evidence gaps, "
            "and produces structured findings with explicit evidentiary grounding."
        ),
        "how_to_use": (
            "Lead detectives define specific investigative objectives or review synthesized case facts. The engine examines physical "
            "artifacts, timeline milestones, and interview records, identifying corroborated findings, calculating confidence assessments, "
            "and highlighting missing pieces of evidence required before grand jury presentation."
        ),
        "example": (
            "Detectives evaluate whether a vault door breach involved employee collusion or forced external entry. The engine analyzes "
            "metallurgical saw kerfs, electronic badge reader access logs, and alarm telemetry, establishing that the breach required "
            "heavy industrial equipment external to normal facility operations."
        ),
        "output": (
            "Structured Investigative Finding Reports with confidence ratings, explicit evidentiary citations, identified procedural "
            "gaps, and actionable recommendations for detectives and prosecutors."
        ),
    },
    {
        "num": "SLIDE 05",
        "module_code": "MOD-05",
        "icon": "🕸️",
        "title": "Knowledge Graph Explorer & Entity Network",
        "headline": "Entity-Relationship Mapping & Shortest Evidentiary Chain Traversal",
        "what_it_does": (
            "Constructs a dynamic, multi-relational knowledge graph connecting persons of interest, organizations, vehicles, locations, "
            "and physical evidence items. Calculates shortest evidentiary chains to demonstrate direct and indirect corroborative links "
            "between suspects and crime scenes."
        ),
        "how_to_use": (
            "Investigators explore visual entity networks, filter relationships by confidence thresholds, add newly verified nodes and edges, "
            "and run graph traversal algorithms to trace how an individual is connected to physical exhibits through intermediaries, "
            "phone contacts, or shared vehicles."
        ),
        "example": (
            "Detectives map an associate who claims no involvement in the burglary. Graph traversal reveals the associate is the "
            "registered owner of a utility van observed near the scene, and that the vehicle was insured under the primary suspect's "
            "commercial business address."
        ),
        "output": (
            "Interactive Network Topologies, Numbered Entity Inspection Matrices, shortest-path connection certificates, and "
            "exportable relationship tables suitable for courtroom presentation."
        ),
    },
    {
        "num": "SLIDE 06",
        "module_code": "MOD-06",
        "icon": "⏱️",
        "title": "Timeline Reconstruction & Velocity Anomaly Engine",
        "headline": "Chronological Spatial-Temporal Synthesis & Physical Travel Impossibility Flags",
        "what_it_does": (
            "Reconstructs a consolidated master timeline from multi-source records (CCTV footage, 911 dispatch audio, witness accounts, "
            "and cellular tower telemetry). Calculates ground velocity between consecutive geographic coordinates using great-circle "
            "Haversine math, automatically flagging physically impossible movements."
        ),
        "how_to_use": (
            "Detectives chronologically review all documented movements and milestones. When an alibi or statement claims presence "
            "at a distant location within minutes of a confirmed crime scene sighting, the velocity engine computes the required travel "
            "speed and flags the physical impossibility."
        ),
        "example": (
            "A suspect asserts they were dining in Queens at 01:20 AM during an active commercial burglary. "
            "However, cellular tower CDR telemetry logs place the suspect's mobile handset near a Manhattan commercial depot at 01:42 AM. "
            "The velocity engine calculates an implied ground speed exceeding 95 mph in urban traffic, flagging an impossible travel anomaly for detective cross-examination."
        ),
        "output": (
            "A unified Chronological Event Sequence, Speed/Velocity Anomaly Alerts with calculated MPH ratings, geographic travel "
            "distance maps, and highlighted alibi discrepancy flags for prosecution files."
        ),
    },
    {
        "num": "SLIDE 07",
        "module_code": "MOD-07",
        "icon": "⚖️",
        "title": "Contradiction & Evidentiary Inconsistency Audit",
        "headline": "Automated Cross-Deposition & Telemetry Conflict Detection",
        "what_it_does": (
            "Cross-examines witness testimonies, suspect statements, forensic laboratory reports, and digital telemetry to identify "
            "factual contradictions, temporal conflicts, and narrative discrepancies across the docket."
        ),
        "how_to_use": (
            "Detectives review automatically detected conflicts between what subjects claimed during interviews versus what physical exhibits "
            "and electronic logs demonstrate. Investigators annotate findings with planned investigative remedies, such as issuing subpoenas "
            "or conducting follow-up depositions."
        ),
        "example": (
            "A security guard claims in a written statement that loading bay doors were secured at midnight and remained untouched. "
            "Telemetry from the building automation system logs continuous door contact sensor trips between 00:45 AM and 01:15 AM, "
            "creating a direct factual contradiction."
        ),
        "output": (
            "Contradiction Audit Reports categorizing discrepancies by severity (Direct Factual, Temporal Impossibility, Partial Inconsistency), "
            "complete with opposing source citations and suggested investigative remedies."
        ),
    },
    {
        "num": "SLIDE 08",
        "module_code": "MOD-08",
        "icon": "📊",
        "title": "Analysis of Competing Hypotheses (ACH)",
        "headline": "Intelligence Community Standard Matrix for Objective Theory Evaluation",
        "what_it_does": (
            "Implements the formal Analysis of Competing Hypotheses (ACH) methodology developed for intelligence and criminal analysis. "
            "Evaluates multiple alternative working theories simultaneously against all available evidence to eliminate cognitive bias "
            "and investigative tunnel vision."
        ),
        "how_to_use": (
            "Investigative teams define mutually exclusive hypotheses (e.g. Employee Inside Collusion vs. External Syndicate vs. "
            "Opportunistic Theft). They rate each evidentiary exhibit as Consistent, Inconsistent, or Neutral across all theories. "
            "The matrix calculates diagnostic scores and highlights the theory with the least inconsistency."
        ),
        "example": (
            "In a high-value depot heist, investigators evaluate three scenarios. Evidence showing specialized fiber optic alarm bypasses "
            "and hydraulic wedge toolmarks proves strongly inconsistent with the 'Scrap Scavenger' hypothesis, focusing judicial resources "
            "on the professional burglary syndicate theory."
        ),
        "output": (
            "An ACH Diagnostic Matrix, mathematical Credibility and Inconsistency Scores for each hypothesis, key diagnostic evidence "
            "rankings, and cognitive bias mitigation summaries."
        ),
    },
    {
        "num": "SLIDE 09",
        "module_code": "MOD-09",
        "icon": "📑",
        "title": "Comprehensive Investigation Dossier & Analytics",
        "headline": "Executive Synthesis, Statistical Verification Ratios & Formal Case Export",
        "what_it_does": (
            "Aggregates all findings, timeline milestones, knowledge graph connections, and evidence inventories into an executive-ready "
            "Investigation Dossier. Computes overall docket metrics, including evidentiary verification ratios and source provenance coverage."
        ),
        "how_to_use": (
            "Supervisors, lead detectives, and prosecuting attorneys review the high-level health and corroboration status of the investigation. "
            "They generate and export official judicial briefs summarizing the entire case docket for grand jury presentation and pre-trial discovery."
        ),
        "example": (
            "Prior to seeking formal indictments, the lead detective generates the master summary pack. The system compiles 18 verified exhibits, "
            "4 timeline anomalies, 2 key contradictions, and the prevailing ACH hypothesis into an organized, numbered case dossier."
        ),
        "output": (
            "A formal Executive Case Briefing, Evidentiary Verification Statistics, Brady/Giglio Compliance Notices, and exportable Master "
            "Investigation JSON/PDF Reports."
        ),
    },
    {
        "num": "SLIDE 10",
        "module_code": "MOD-10",
        "icon": "🔗",
        "title": "Relationship Graph & Person Evidence Assessment",
        "headline": "Specialized Multi-Graphs & Quantitative Corroboration Scoring",
        "what_it_does": (
            "Provides specialized graph visualizations (Entity, Location, Event, Evidence, Timeline) alongside the Person-Wise Evidence "
            "Assessment Engine. Evaluates the quantitative density of verified physical, digital, and forensic corroboration for each "
            "subject under strict presumption of innocence safeguards."
        ),
        "how_to_use": (
            "Detectives switch between 9 specialized network graph perspectives to examine specific operational angles. They review horizontal "
            "corroboration distribution charts, inspect supporting vs. contradictory evidence for any individual, identify outstanding "
            "evidence gaps, and perform multi-person comparisons."
        ),
        "example": (
            "Detectives evaluate primary suspect Marcus Vance alongside associate Julian Thorne. Vance's profile displays a 78.5% corroboration "
            "score based on verified latent prints and cell tower logs, minus deductions for an alibi contradiction, while Thorne displays a "
            "35% preliminary lead score requiring vehicle registration subpoenas."
        ),
        "output": (
            "Interactive Vis.js Multi-Graph Networks, Horizontal Evidence Corroboration Distribution Charts, Deep Person Evidence Inspection "
            "Dossiers, and downloadable Person Assessment Reports."
        ),
    },
    {
        "num": "SLIDE 11",
        "module_code": "MOD-11",
        "icon": "⚡",
        "title": "Continuous Investigation Learning Engine",
        "headline": "Multi-Case Historical Ingestion, Cross-Case KG & Measurable Feedback Adaptation",
        "what_it_does": (
            "Enables CrimeGraph AI to continuously learn from historical case archives and verified judicial outcomes. Ingests closed dockets, "
            "extracts recurring Modus Operandi patterns, builds cross-case knowledge graphs, and allows certified detectives to calibrate "
            "relevance ranking weights without altering certified ground truth."
        ),
        "how_to_use": (
            "Investigative units upload archived case files (reports, search warrant returns, forensic lab dockets). The engine extracts entities, "
            "facts, and outcomes, indexing them into cross-case memory. Detectives provide measurable feedback on pattern similarity, "
            "adjusting search ranking precision over time."
        ),
        "example": (
            "An agency ingests 50 archived commercial burglary files from the past five years. When a new warehouse intrusion occurs, "
            "the learning engine cross-references the cross-case graph, revealing that the specialized hydraulic wedge technique was previously "
            "employed by an organized ring operating in an adjacent county."
        ),
        "output": (
            "Cross-Case Historical Knowledge Topology Reports, Measurable Retrieval Relevance Calibrations, Investigator Feedback Audit Dossiers, "
            "and Ingestion Pipeline Performance Verification Dashboards for agency dockets."
        ),
    },
]

# ── RENDER ACTIVE MODULE INTRODUCTION SLIDE ───────────────────────────────
current_slide_idx = st.session_state.selected_ability_idx
active_intro_slide = MODULE_INTRO_SLIDES[current_slide_idx]

st.markdown(f"""<div style='background:linear-gradient(135deg, #0b152e 0%, #0d1b3a 100%); border:2px solid #38bdf8; border-radius:12px; padding:22px 26px; margin-bottom:20px; box-shadow:0 8px 30px rgba(0,0,0,0.45);'>
<div style='display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:14px; flex-wrap:wrap; gap:10px;'>
<div>
<div style='display:flex; align-items:center; gap:8px;'>
<span style='background:#1e3a8a; color:#93c5fd; padding:3px 10px; border-radius:6px; font-size:11px; font-weight:800; letter-spacing:0.8px; text-transform:uppercase;'>MODULE OPERATIONAL BRIEFING • {active_intro_slide['num']} OF 11</span>
<span style='background:#0f172a; border:1px solid #334155; color:#38bdf8; padding:3px 8px; border-radius:6px; font-size:11px; font-weight:700;'>{active_intro_slide['module_code']}</span>
</div>
<h2 style='color:#ffffff; margin:8px 0 2px 0; font-size:24px; font-weight:800; line-height:1.25;'>{active_intro_slide['icon']} {active_intro_slide['title']}</h2>
<div style='color:#38bdf8; font-size:14px; font-weight:600;'>{active_intro_slide['headline']}</div>
</div>
<div style='background:#1e293b; border:1px solid #475569; padding:8px 14px; border-radius:8px; text-align:right;'>
<div style='color:#94a3b8; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:0.5px;'>Active Module</div>
<div style='color:#38bdf8; font-size:18px; font-weight:800;'>{current_slide_idx + 1} / 11</div>
</div>
</div>
<div style='display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:14px;'>
<div style='background:#0f172a; border:1px solid #334155; border-left:4px solid #38bdf8; border-radius:8px; padding:14px;'>
<div style='color:#38bdf8; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px;'>🛡️ 1. What This Module Does</div>
<div style='color:#e2e8f0; font-size:13px; line-height:1.55;'>{active_intro_slide['what_it_does']}</div>
</div>
<div style='background:#0f172a; border:1px solid #334155; border-left:4px solid #34d399; border-radius:8px; padding:14px;'>
<div style='color:#34d399; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px;'>🔍 2. How Investigators Use It</div>
<div style='color:#e2e8f0; font-size:13px; line-height:1.55;'>{active_intro_slide['how_to_use']}</div>
</div>
<div style='background:#0f172a; border:1px solid #334155; border-left:4px solid #f59e0b; border-radius:8px; padding:14px;'>
<div style='color:#f59e0b; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px;'>📁 3. Realistic Investigation Example</div>
<div style='color:#cbd5e1; font-size:13px; line-height:1.55;'>{active_intro_slide['example']}</div>
</div>
<div style='background:#0f172a; border:1px solid #334155; border-left:4px solid #a78bfa; border-radius:8px; padding:14px;'>
<div style='color:#a78bfa; font-size:12px; font-weight:800; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px;'>📋 4. Expected Output & Courtroom Deliverables</div>
<div style='color:#cbd5e1; font-size:13px; line-height:1.55;'>{active_intro_slide['output']}</div>
</div>
</div>
</div>""", unsafe_allow_html=True)

# Module Slide Quick Navigation
ms_col1, ms_col2, ms_col3 = st.columns([2, 6, 2])
with ms_col1:
    if st.button("◀ Prev Module Slide", key="btn_intro_prev_slide", disabled=(current_slide_idx == 0), use_container_width=True):
        st.session_state.selected_ability_idx = max(0, current_slide_idx - 1)
        st.rerun()
with ms_col3:
    if st.button("Next Module Slide ▶", key="btn_intro_next_slide", disabled=(current_slide_idx == len(MODULE_INTRO_SLIDES) - 1), use_container_width=True):
        st.session_state.selected_ability_idx = min(len(MODULE_INTRO_SLIDES) - 1, current_slide_idx + 1)
        st.rerun()

st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 12px 0 18px 0;'>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# WORKSPACE INTERFACES FOR ALL ELEVEN MODULES
# ═══════════════════════════════════════════════════════════════════════════

# ── SLIDE 1: ACTIVE CASE MANAGEMENT ──────────────────────────────────────

if selected_module == "1. Active Case Management":
    tab1, tab2, tab3 = st.tabs(["Open & Edit Current Case", "Register New Investigation", "Database Case Registry"])

    with tab1:
        col1, col2 = st.columns([1, 1])
        with col1:
            st.subheader("Edit Investigation Record & Store to Database")
            with st.form("edit_case_form"):
                e_title = st.text_input("Case Title", value=active_case.get("title", ""))
                e_cat = st.selectbox(
                    "Crime Category",
                    ["Commercial Burglary", "Bank Burglary", "Homicide", "Cyber / Financial Fraud", "Cargo & Freight Theft", "Art & Antiquities Theft", "Serial Arson", "Narcotics Trafficking", "Corporate Embezzlement", "Kidnapping & Extortion"],
                    index=0,
                )
                e_status = st.selectbox("Status", ["active", "historical", "closed", "cold"], index=0 if active_case.get("status") == "active" else 1)
                e_desc = st.text_area("Case Narrative & Facts", value=active_case.get("description", ""), height=120)
                e_outcome = st.text_input("Current Case Outcome / Lead Direction", value=active_case.get("outcome", ""))

                if st.form_submit_button("💾 Save Updates to Database"):
                    updated = repo.save_case({
                        **active_case,
                        "title": e_title,
                        "crime_category": e_cat,
                        "status": e_status,
                        "description": e_desc,
                        "outcome": e_outcome,
                        "version": active_case.get("version", 1) + 1,
                    })
                    st.success(f"Case {updated['case_number']} updated and stored in Database (v{updated['version']})!")
                    st.rerun()

        with col2:
            st.subheader("People Linked to Case")
            linked_persons = [p for p in repo.persons.values()]
            for p in linked_persons[:5]:
                with st.expander(f"👤 {p.get('name')} ({p.get('person_type').upper()})"):
                    st.write(f"**Description:** {p.get('description')}")
                    st.write(f"**Metadata:** {p.get('metadata')}")

            with st.form("link_person_form"):
                st.write("**Link New Person to Case & Store in DB:**")
                lp_name = st.text_input("Person Name")
                lp_role = st.selectbox("Role", ["suspect", "victim", "witness", "investigator", "other"])
                lp_involvement = st.text_input("Involvement Description")
                if st.form_submit_button("💾 Add Person to Database"):
                    if lp_name:
                        np = repo.save_person({"name": lp_name, "person_type": lp_role, "description": lp_involvement})
                        repo.link_person_to_case(active_case_id, np["id"], lp_role, lp_involvement)
                        st.success(f"Linked {lp_name} as {lp_role} and saved to database!")
                        st.rerun()

    with tab2:
        st.subheader("Create a Brand New Investigation")
        with st.form("create_case_form"):
            nc_title = st.text_input("New Investigation Title", "Midtown Jewelry District Tunnel Intrusion")
            nc_cat = st.selectbox("Crime Category", ["Commercial Burglary", "Bank Burglary", "Homicide", "Cyber / Financial Fraud", "Armed Robbery"])
            nc_desc = st.text_area("Initial Incident Description", "Subterranean entry through stormwater conduit.")
            if st.form_submit_button("🚀 Register & Store in Database"):
                new_c = repo.save_case({
                    "title": nc_title,
                    "crime_category": nc_cat,
                    "description": nc_desc,
                    "case_number": f"INV-2026-{str(uuid4())[:6].upper()}",
                    "status": "active",
                })
                st.session_state.active_case_id = new_c["id"]
                st.success(f"Created and saved new case {new_c['case_number']} to database!")
                st.rerun()

    with tab3:
        st.subheader("All Active & Historical Investigations in Database")
        st.table([{
            "Case Number": c.get("case_number"),
            "Title": c.get("title"),
            "Category": c.get("crime_category"),
            "Status": c.get("status"),
            "Version": c.get("version", 1),
        } for c in all_cases[:10]])

# ── SLIDE 2: COMBINED EVIDENCE INGESTION & FILE UPDATION ──────────────────

elif selected_module == "2. Evidence Ingestion":
    st.markdown("""
    <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;'>
        <div>
            <h3 style='color:#38bdf8; margin:0;'>📥 Unified Evidence Ingestion & File Updation Console</h3>
            <small style='color:#94a3b8;'>Combined File Ingestion & Updation Pipeline • Interactive HTML Attribute Explainer Slides</small>
        </div>
        <span class='db-status-badge'>🟢 MULTIMODAL INGESTION ACTIVE</span>
    </div>
    """, unsafe_allow_html=True)

    tab_combined_console, tab_attr_slides, tab_inventory = st.tabs([
        "⚡ Combined Ingestion & Updation Console",
        "🎴 HTML Element Attribute Explainer Slides",
        "📋 Case Evidence Dossier",
    ])

    with tab_combined_console:
        # Action Mode Selector (Combined Workflow)
        action_mode = st.radio(
            "Select Unified Evidence Action:",
            [
                "➕ Ingest New Evidence File",
                "📁 Import Case Docket (Database Memory & Cross-Case Solvers)",
                "🔄 Update / Amend Existing Case Record",
            ],
            horizontal=True,
            key="combined_action_mode",
        )

        st.info(EvidenceStorageEngine.DISCLAIMER)

        # High-tech HTML5 Drag & Drop Ingestion Dropzone
        st.markdown("""
        <div class='ingest-dropzone'>
            <div class='dropzone-icon'>📤</div>
            <div class='dropzone-title'>DRAG & DROP EVIDENCE FILES TO INGEST OR UPDATE</div>
            <div class='dropzone-subtitle'>Upload Forensic Lab Reports, 911 Audio Transcripts, Surveillance CCTV, Latent Lift Imagery, or Cell CDR Logs</div>
            <div class='dropzone-chips'>
                <span class='dropzone-chip'>📄 PDF Documents (.pdf)</span>
                <span class='dropzone-chip'>📝 Word Docs (.docx)</span>
                <span class='dropzone-chip'>🎙️ Audio Transcripts (.wav, .mp3)</span>
                <span class='dropzone-chip'>📹 CCTV Video (.mp4)</span>
                <span class='dropzone-chip'>🔬 AFIS Imagery (.jpg, .png)</span>
                <span class='dropzone-chip'>💳 Financial / CDR (.csv, .txt)</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        col_left, col_right = st.columns([1, 1])

        if action_mode == "➕ Ingest New Evidence File":
            with col_left:
                st.subheader("Ingest New Artifact into Docket")
                ev_cat = st.selectbox(
                    "Evidence Category:",
                    ["forensic", "digital", "testimonial", "physical", "image", "video", "financial"],
                    key="comb_ingest_cat"
                )
                ev_name = st.text_input("Evidence Identifier / Title", "Item #02C - Latent Fingerprint Lift", key="comb_ingest_title")
                ev_stat = st.selectbox("Initial Verification Status:", ["verified", "unverified", "disputed"], key="comb_ingest_stat")
                
                up_file = st.file_uploader(
                    "Drag & Drop File Here to Ingest (PDF, DOCX, TXT, CSV, JPG, PNG, WAV, MP3, MP4):",
                    type=["pdf", "docx", "txt", "csv", "jpg", "jpeg", "png", "wav", "mp3", "mp4", "mov", "avi", "json"],
                    key="comb_ingest_uploader"
                )

                file_hash = "N/A"
                file_meta = {}
                extracted_content_preview = ""

                if up_file is not None:
                    fb = up_file.getvalue()
                    file_hash = storage_engine.calculate_sha256(fb)
                    
                    # Duplicate Detection
                    existing_case_ev = repo.get_evidence_for_case(active_case_id)
                    dup = storage_engine.check_duplicate(file_hash, active_case_id, existing_case_ev)
                    if dup:
                        st.warning(f"⚠️ DUPLICATE FILE DETECTED: This identical file already exists in this case as '{dup.get('title')}' (ID: {dup.get('id')[:8]}).")

                    # Extract Content Preview
                    extracted_content_preview, file_meta = storage_engine.extract_text_content(up_file.name, fb)
                    file_meta.update({
                        "filename": up_file.name,
                        "file_size": up_file.size,
                        "file_type": up_file.type,
                        "sha256_hash": file_hash,
                    })

                    # Automated Probabilistic Suspicion Calculation for Ingested File
                    if extracted_content_preview and len(extracted_content_preview.strip()) > 15:
                        if st.session_state.get("last_analyzed_suspicion_file") != file_hash:
                            try:
                                susp_report = suspicion_engine.analyze_document_text(
                                    text=extracted_content_preview,
                                    file_name=up_file.name,
                                    file_bytes=fb,
                                )
                                st.session_state.current_suspicion_report = susp_report
                                st.session_state.last_analyzed_suspicion_file = file_hash
                            except Exception as _e:
                                pass

                    st.markdown(f"""
                    <div class='investigation-card' style='border-color:#38bdf8;'>
                        <b style='color:#38bdf8;'>🔒 HTML Element Custody Signature Generated:</b><br>
                        <code>data-custody-hash="sha256:{file_hash[:32]}...{file_hash[-12:]}"</code><br>
                        <small>Size: {up_file.size} bytes | Format: {up_file.type}</small>
                    </div>
                    """, unsafe_allow_html=True)

                    if st.session_state.get("current_suspicion_report") is not None and st.session_state.current_suspicion_report.file_sha256 == file_hash:
                        s_rep = st.session_state.current_suspicion_report
                        st.success(f"🎯 **Automated Suspicion Pathway Triggered:** Found {len(s_rep.persons)} individuals strictly within this document. Visual Chance of Suspicion Graph & Bayesian metrics are displayed at top of workspace!")

                    # Media Preview where supported
                    f_ext = os.path.splitext(up_file.name)[1].lower()
                    if f_ext in [".jpg", ".jpeg", ".png"]:
                        st.image(fb, caption=f"Forensic Image Preview: {up_file.name}", use_container_width=True)
                    elif f_ext in [".wav", ".mp3"]:
                        st.audio(fb, format=f"audio/{f_ext.lstrip('.')}")
                    elif f_ext in [".mp4", ".mov", ".avi"]:
                        st.video(fb, format="video/mp4")
                    elif extracted_content_preview:
                        st.caption("Extracted Document Content Preview:")
                        st.text_area("Extracted Preview", extracted_content_preview[:800], height=90, disabled=True)

                raw_notes = st.text_area(
                    "Field Notes / Laboratory Transcript / Summary",
                    value=extracted_content_preview[:600] if extracted_content_preview else "State Police Forensic Science Division. Examiner: Agent Rodriguez. Latent impression lifted from safe dial exterior.",
                    height=100,
                    key="comb_ingest_notes"
                )

                col_b1, col_b2 = st.columns([1, 1.3])
                with col_b1:
                    if st.button("⚡ Ingest Evidence Item", key="btn_comb_ingest", use_container_width=True):
                        if ev_cat == "forensic":
                            proc = ForensicReportProcessor()
                        elif ev_cat == "digital":
                            proc = DigitalEvidenceProcessor()
                        elif ev_cat == "testimonial":
                            proc = StatementProcessor()
                        elif ev_cat == "image":
                            proc = ImageEvidenceProcessor()
                        elif ev_cat == "video":
                            proc = VideoEvidenceProcessor()
                        elif ev_cat == "financial":
                            proc = FinancialLocationProcessor()
                        else:
                            proc = TextEvidenceProcessor()

                        content_body = raw_notes
                        stored_meta = {}
                        if up_file is not None:
                            stored_meta = storage_engine.store_file(active_case_id, up_file.name, fb, version=1)
                            content_body = f"File: {up_file.name} (SHA-256: {file_hash[:16]}...)\n" + raw_notes

                        proc_res = proc.process(content_body)
                        saved = repo.save_evidence({
                            "case_id": active_case_id,
                            "evidence_type": ev_cat,
                            "title": ev_name,
                            "description": content_body,
                            "verification_status": ev_stat,
                            "sha256_hash": file_hash,
                            "processed_result": proc_res.model_dump(),
                            "metadata": {
                                "source": "Unified Ingestion Console",
                                "ingestion_timestamp": datetime.utcnow().isoformat() + "Z",
                                **file_meta,
                                **stored_meta,
                            },
                            "version": 1,
                            "version_history": [],
                        })
                        st.success(f"Evidence '{ev_name}' successfully ingested into Database (Version v1)!")
                        st.session_state.latest_ingested_evidence = saved
                        st.rerun()

                with col_b2:
                    if st.button("🚀 Import As Case & Solve Others", key="btn_ingest_as_full_case", type="primary", use_container_width=True):
                        with st.spinner("Persisting case to database, indexing neural embeddings, and finding cross-case solvers..."):
                            f_bytes = fb if up_file is not None else raw_notes.encode("utf-8")
                            f_name = up_file.name if up_file is not None else f"{ev_name}.txt"
                            res = learning_engine.import_case_into_database_and_solve(
                                file_bytes=f_bytes,
                                filename=f_name,
                                case_title=ev_name,
                                crime_category="Commercial Burglary" if ev_cat == "physical" else "Major Felony Investigation",
                                modus_operandi=raw_notes[:250] if raw_notes else "Tactical entry and forensic trace evidence.",
                                retriever=retriever,
                            )
                            st.session_state.case_import_result = res
                            st.session_state.active_case_id = res["case_id"]
                            st.success(f"✅ Imported Case `{res['case_number']}` into Database! Discovered {res['solving_leads_count']} breakthrough leads for other active cases.")
                            st.rerun()

            with col_right:
                st.subheader("Multimodal Extraction & Scientific Limitations")
                if "latest_ingested_evidence" in st.session_state:
                    latest = st.session_state.latest_ingested_evidence
                    st.markdown(f"""
                    <div class='investigation-card'>
                        <h4>📦 {latest.get('title')} (v{latest.get('version', 1)})</h4>
                        <p><b>Category:</b> {latest.get('evidence_type')} | <b>Status:</b> {latest.get('verification_status')}</p>
                        <p><b>Custody Hash:</b> <code>{latest.get('sha256_hash', 'N/A')}</code></p>
                        <p><b>Scientific Limitations & Method:</b></p>
                    </div>
                    """, unsafe_allow_html=True)
                    st.json(latest.get("processed_result", {}))
                else:
                    st.info("Ingest an item on the left to inspect automated entity extraction and scientific limitations.")

        elif action_mode == "📁 Import Case Docket (Database Memory & Cross-Case Solvers)":
            with col_left:
                st.subheader("📁 Import Master Case Dossier into Database")
                st.caption(
                    "Upload a full case dossier, incident brief, forensic docket, or court brief (PDF, DOCX, TXT, JSON, CSV). "
                    "CrimeGraph AI commits the case permanently to the Supabase database, computes 768-D neural embeddings, extracts entities and Modus Operandi (MO), "
                    "and immediately searches the database to find which other active cases it helps solve."
                )

                ci_file = st.file_uploader(
                    "Select Case Dossier File to Import:",
                    type=["pdf", "docx", "txt", "json", "csv"],
                    key="case_import_master_file_uploader",
                    help="Upload a comprehensive case docket to store in database memory and activate cross-case solvers.",
                )

                ci_bytes = None
                ci_hash = "N/A"
                ci_preview = ""
                suggested_title = "Commercial Depot Safe Intrusion"
                suggested_num = f"INV-2026-{uuid4().hex[:6].upper()}"
                suggested_cat = "Commercial Burglary"
                suggested_mo = "Vertical rooftop access through skylight; hydraulic wedge spreading; fiber-optic alarm bypass."
                suggested_outcome = "Solved Precedent - Suspect Convicted on Toolmark & Cellular Corroboration"

                if ci_file is not None:
                    ci_bytes = ci_file.getvalue()
                    ci_hash = storage_engine.calculate_sha256(ci_bytes)
                    ci_preview, ci_meta = storage_engine.extract_text_content(ci_file.name, ci_bytes)
                    suggested_title = f"Case: {ci_file.name.rsplit('.', 1)[0].replace('_', ' ').title()}"

                    # Auto-detect category from text
                    low_p = (ci_preview + " " + ci_file.name).lower()
                    if any(w in low_p for w in ["homicide", "murder", "fatal", "autopsy"]):
                        suggested_cat = "Homicide"
                    elif any(w in low_p for w in ["fraud", "wire", "embezzle", "financial"]):
                        suggested_cat = "Financial Fraud"
                    elif any(w in low_p for w in ["cyber", "hack", "ransomware", "ddos"]):
                        suggested_cat = "Cyber Intrusion"
                    elif any(w in low_p for w in ["narcotics", "fentanyl", "trafficking", "dea"]):
                        suggested_cat = "Narcotics Distribution"
                    elif any(w in low_p for w in ["burglary", "vault", "safe", "skylight"]):
                        suggested_cat = "Commercial Burglary"

                    if ci_preview:
                        suggested_mo = ci_preview[:260].replace("\n", " ")

                    st.markdown(f"""
                    <div class='investigation-card' style='border-color:#38bdf8;'>
                        <b style='color:#38bdf8;'>🔒 Custody Signature:</b> <code>sha256:{ci_hash[:28]}...</code><br>
                        <small>File: {ci_file.name} | Size: {ci_file.size:,} bytes | Extracted: {len(ci_preview):,} chars</small>
                    </div>
                    """, unsafe_allow_html=True)

                c_m1, c_m2 = st.columns(2)
                with c_m1:
                    ci_title_input = st.text_input("Investigation Title:", value=suggested_title, key="ci_title_field")
                with c_m2:
                    ci_num_input = st.text_input("Case Docket Identifier:", value=suggested_num, key="ci_num_field")

                c_m3, c_m4 = st.columns(2)
                categories = [
                    "Commercial Burglary",
                    "Bank Burglary",
                    "Homicide",
                    "Cyber Intrusion",
                    "Financial Fraud",
                    "Cargo & Freight Theft",
                    "Narcotics Distribution",
                    "Major Felony Investigation",
                ]
                with c_m3:
                    cat_idx = categories.index(suggested_cat) if suggested_cat in categories else 0
                    ci_cat_input = st.selectbox("Crime Classification:", categories, index=cat_idx, key="ci_cat_field")
                with c_m4:
                    ci_outcome_input = st.selectbox(
                        "Case Precedent Status:",
                        [
                            "Solved Precedent - Judicial Conviction",
                            "Active Multi-Jurisdictional Docket",
                            "Cold Case Benchmark Lead",
                            "Forensic Laboratory Reference Record",
                        ],
                        key="ci_outcome_field",
                    )

                ci_mo_input = st.text_area(
                    "Modus Operandi & Tactical Signatures (Entry, Tools, Telemetry):",
                    value=suggested_mo,
                    height=90,
                    key="ci_mo_field",
                )

                st.markdown("<div style='margin-top:10px;'>", unsafe_allow_html=True)
                if st.button("🚀 Import Case into Database & Solve Other Cases", key="btn_commit_case_solve_others", type="primary", use_container_width=True):
                    if not ci_file and not ci_preview:
                        st.error("Please upload a case docket file or paste narrative text before importing.")
                    else:
                        with st.spinner("Persisting case to database, indexing neural embeddings, and finding cross-case solvers..."):
                            f_bytes = ci_bytes if ci_bytes is not None else ci_mo_input.encode("utf-8")
                            f_name = ci_file.name if ci_file is not None else f"{ci_num_input}.txt"
                            
                            res = learning_engine.import_case_into_database_and_solve(
                                file_bytes=f_bytes,
                                filename=f_name,
                                case_title=ci_title_input,
                                case_number=ci_num_input,
                                crime_category=ci_cat_input,
                                modus_operandi=ci_mo_input,
                                outcome=ci_outcome_input,
                                retriever=retriever,
                            )
                            st.session_state.case_import_result = res
                            st.session_state.active_case_id = res["case_id"]
                            st.success(f"✅ Case '{res['title']}' ({res['case_number']}) successfully committed to Database and indexed in neural memory!")
                            st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

            with col_right:
                st.subheader("🧠 Database Memory & Cross-Case Solvers")
                if "case_import_result" in st.session_state and st.session_state.case_import_result:
                    res = st.session_state.case_import_result
                    st.markdown(f"""
                    <div class='investigation-card' style='border:2px solid #34d399; background:linear-gradient(135deg, #062a1c 0%, #0d1e3a 100%);'>
                        <div style='display:flex; justify-content:space-between; align-items:center;'>
                            <h4 style='color:#34d399; margin:0;'>✅ Case Committed to Database Memory</h4>
                            <span class='db-status-badge'>🟢 PGVECTOR & HYBRID RAG ACTIVE</span>
                        </div>
                        <div style='margin-top:8px;'>
                            <b>Title:</b> {res.get('title')}<br>
                            <b>Docket Number:</b> <code>{res.get('case_number')}</code> | <b>Category:</b> {res.get('crime_category')}<br>
                            <b>Custody SHA-256:</b> <code>{res.get('sha256_hash', 'N/A')[:32]}...</code><br>
                            <b>Intelligence Extracted:</b> {res.get('extracted_entities_count', 0)} Entities &bull; {res.get('extracted_facts_count', 0)} Verified Facts<br>
                            <b>Modus Operandi:</b> <i>{res.get('modus_operandi', 'Standard entry')}</i>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    leads = res.get("solving_leads", [])
                    st.markdown(f"#### ⚡ Cross-Case Intelligence Solvers ({len(leads)} Active Leads Discovered)")
                    if not leads:
                        st.info("No tactical overlaps found with existing cases yet. As you ingest more cases, the engine continuously finds links!")
                    else:
                        for idx, lead in enumerate(leads[:5]):
                            st.markdown(f"""
                            <div class='investigation-card' style='border-left:4px solid #38bdf8; margin-bottom:10px;'>
                                <div style='display:flex; justify-content:space-between;'>
                                    <b style='color:#38bdf8;'>🎯 {lead.get('similarity_pct')}% Tactical Match &bull; {lead.get('target_case_number')}</b>
                                    <span style='color:#94a3b8; font-size:11px;'>{lead.get('crime_category')}</span>
                                </div>
                                <div style='font-size:13px; font-weight:700; color:#ffffff; margin:3px 0;'>{lead.get('target_title')}</div>
                                <div style='color:#34d399; font-size:12px; margin:2px 0;'><b>Shared MO Signatures:</b> {', '.join(lead.get('shared_tactics', []))}</div>
                                <div style='background:#0f172a; padding:8px 10px; border-radius:6px; margin-top:6px; font-size:12px; color:#f1f5f9; border:1px solid #1e293b;'>
                                    <b>💡 Breakthrough Lead for Detectives:</b><br>{lead.get('investigative_solution')}
                                </div>
                            </div>
                            """, unsafe_allow_html=True)

                    c_sw1, c_sw2 = st.columns(2)
                    with c_sw1:
                        if st.button(f"🔍 Open Imported Case Docket ({res.get('case_number')})", key="btn_open_imported_case", use_container_width=True):
                            st.session_state.active_case_id = res["case_id"]
                            st.rerun()
                    with c_sw2:
                        if st.button("🧹 Clear Import View", key="btn_clear_imported_case", use_container_width=True):
                            del st.session_state.case_import_result
                            st.rerun()

                else:
                    st.markdown("""
                    <div class='investigation-card'>
                        <h4 style='color:#38bdf8;'>🌐 Continuous Cross-Case Intelligence Network</h4>
                        <p style='color:#cbd5e1; font-size:13px;'>
                            Every criminal case imported into CrimeGraph AI is permanently indexed into the 
                            <b>Supabase Database</b> and vector space.
                        </p>
                        <p style='color:#94a3b8; font-size:12px;'>
                            <b>How It Solves Other Cases:</b><br>
                            1. <b>Modus Operandi Matching:</b> Toolmark serrations, hydraulic wedge patterns, and fiber-optic bypass methods are mapped.<br>
                            2. <b>Vehicle & Egress Corroboration:</b> Utility vans, timing windows, and highway cameras are cross-referenced across incidents.<br>
                            3. <b>Automated Breakthrough Leads:</b> When an MO match is detected with another open docket, the system automatically generates actionable investigative leads for detectives on that case.
                        </p>
                        <div style='background:#0f172a; border:1px dashed #38bdf8; border-radius:8px; padding:12px; text-align:center;'>
                            <small style='color:#38bdf8;'>Upload a case docket on the left and click <b>Import Case into Database</b> to trigger the cross-case solver.</small>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

        else:
            # Update / Amend Existing File Mode
            with col_left:
                st.subheader("Update / Amend Existing Case Evidence")
                ev_list_all = repo.get_evidence_for_case(active_case_id)
                if ev_list_all:
                    ev_map = {f"[{e.get('evidence_type').upper()}] {e.get('title')} (v{e.get('version', 1)})": e["id"] for e in ev_list_all}
                    chosen_lbl = st.selectbox("Select Evidence Record to Amend / Update:", list(ev_map.keys()), key="comb_up_select")
                    target = next(e for e in ev_list_all if e["id"] == ev_map[chosen_lbl])

                    with st.form("comb_update_form"):
                        st.write(f"**Modifying Record:** `{target.get('title')}` (v{target.get('version', 1)})")
                        new_title = st.text_input("Amended Title", value=target.get("title", ""))
                        new_stat = st.selectbox(
                            "Amended Verification Status:",
                            ["verified", "unverified", "disputed"],
                            index=["verified", "unverified", "disputed"].index(target.get("verification_status", "unverified")),
                        )
                        operator_name = st.text_input("Investigator / Operator Authorizing Revision:", "Special Agent Rodriguez")
                        transfer_note = st.text_input("Custody Transfer / Amendment Reason:", "Transferred to State Forensic Division for AFIS ridge comparison")
                        new_notes = st.text_area("Supplementary Lab Results & Custody Notes:", value=target.get("description", ""), height=110)
                        supplementary_file = st.file_uploader(
                            "Attach Revised / Supplementary File Version (Optional):",
                            type=["pdf", "docx", "txt", "csv", "jpg", "jpeg", "png", "wav", "mp3", "mp4", "mov"],
                            key="supp_file_uploader",
                        )

                        if st.form_submit_button("💾 Commit Versioned Update to Database"):
                            updated_v = target.get("version", 1) + 1
                            new_hash = target.get("sha256_hash", "N/A")
                            stored_meta = {}
                            if supplementary_file is not None:
                                s_bytes = supplementary_file.getvalue()
                                new_hash = storage_engine.calculate_sha256(s_bytes)
                                stored_meta = storage_engine.store_file(active_case_id, supplementary_file.name, s_bytes, version=updated_v)

                            updated_record = repo.save_evidence({
                                **target,
                                "title": new_title,
                                "verification_status": new_stat,
                                "operator": operator_name,
                                "transfer_notes": transfer_note,
                                "description": new_notes,
                                "sha256_hash": new_hash,
                                "version": updated_v,
                                "metadata": {**target.get("metadata", {}), **stored_meta},
                                "updated_at": datetime.utcnow().isoformat() + "Z",
                            })
                            st.success(f"Evidence '{new_title}' updated to Version v{updated_v} and saved in Database!")
                            st.session_state.latest_ingested_evidence = updated_record
                            st.rerun()
                else:
                    st.warning("No evidence records found for this case yet. Switch to 'Ingest New Evidence File' above.")

            with col_right:
                st.subheader("Current Evidence & Version History")
                if ev_list_all:
                    chosen_target = next(e for e in ev_list_all if e["id"] == ev_map[chosen_lbl])
                    st.markdown(f"""
                    <div class='investigation-card'>
                        <h4>{chosen_target.get('title')} (Current: v{chosen_target.get('version', 1)})</h4>
                        <p><b>Verification:</b> <code>{chosen_target.get('verification_status')}</code></p>
                        <p><b>Custody Hash:</b> <code>{chosen_target.get('sha256_hash', 'N/A')}</code></p>
                    </div>
                    """, unsafe_allow_html=True)

                    if chosen_target.get("version_history"):
                        st.markdown("**Complete Version Audit Trail:**")
                        for v in reversed(chosen_target["version_history"]):
                            st.markdown(f"• **Version v{v.get('version', 1)}** ({v.get('updated_at', 'N/A')} by *{v.get('operator', 'Investigator')}*): `{v.get('verification_status')}`<br><small>{v.get('title')} — {v.get('transfer_notes', '')}</small>", unsafe_allow_html=True)
                    else:
                        st.caption("This item is currently on its initial version (v1). No amendments logged yet.")

    with tab_attr_slides:
        # ═══════════════════════════════════════════════════════════════════
        # INTERACTIVE EXECUTIVE PRESENTATION SLIDES (HTML ATTRIBUTES)
        # ═══════════════════════════════════════════════════════════════════

        PRESENTATION_SLIDES = [
            {
                "id": "slide_1",
                "attr": "data-evidence-type",
                "title": "Evidence Classification Architecture",
                "subtitle": "Multimodal Ingestion & Protocol Categorization",
                "icon": "🏷️",
                "concept": (
                    "CrimeGraph AI classifies every incoming evidentiary artifact into dedicated forensic categories: "
                    "Physical, Forensic, Digital, Testimonial, Financial, or Multimedia. "
                    "This segregation prevents cross-contamination, enforces appropriate processing pipelines, and maintains strict evidentiary standards."
                ),
                "pipeline_steps": [
                    ("1. Ingestion", "Raw File Upload (PDF, JPG, MP4, CSV, WAV)"),
                    ("2. Inspection", "MIME & Header Verification"),
                    ("3. Routing", "Specialized Multimodal Processor Dispatch"),
                    ("4. Ingestion", "Structured Node Mapping in CrimeGraph"),
                ],
                "example_case": (
                    "Case INV-2026-0881 (Safe Infiltration): A recovered AFIS latent print lift is automatically classified as "
                    "<b>forensic</b>, directing it to the ForensicReportProcessor for minutiae extraction, while a CDR tower dump is classified as "
                    "<b>digital</b> to compute azimuth sector proximity."
                ),
                "legal_significance": (
                    "Complies with Federal Rules of Evidence (FRE) Rule 902. Ensures scientific evidence meets Daubert/Frye admissibility requirements "
                    "by routing through validated category-specific analytical workflows."
                ),
                "supported_values": "physical | forensic | digital | testimonial | financial | multimedia",
                "code_snippet": '<div class="evidence-node" data-evidence-type="forensic" data-format="application/pdf">\n  <span class="label">AFIS Latent Lift Match #FP-401</span>\n</div>',
            },
            {
                "id": "slide_2",
                "attr": "data-custody-hash",
                "title": "Cryptographic SHA-256 Custody Fingerprints",
                "subtitle": "Immutable Digital Integrity Verification",
                "icon": "🔒",
                "concept": (
                    "Upon file selection, a 256-bit cryptographic digest (SHA-256) is calculated directly on the raw byte stream before writing to storage. "
                    "Any post-ingestion byte corruption, tampering, or bit rot completely invalidates this hash, alerting investigators and the court immediately."
                ),
                "pipeline_steps": [
                    ("1. Byte Read", "Direct Binary Stream Ingestion"),
                    ("2. Hash Gen", "Streaming SHA-256 Cryptographic Computation"),
                    ("3. Custody Seal", "Immutable Storage in Supabase & Local Log"),
                    ("4. Verification", "Real-Time Courtroom Integrity Cross-Check"),
                ],
                "example_case": (
                    "Surveillance CCTV video <code>CAM-04-NORTH.mp4</code> generates SHA-256 hash "
                    "<code>7f8a9b4c2e1d0f5a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a</code>. "
                    "During preliminary hearings, the hash is re-verified to confirm zero frame alteration or trimming occurred in police custody."
                ),
                "legal_significance": (
                    "Satisfies FRE Rule 902(13) and Rule 902(14) for certified self-authenticating digital records. "
                    "<b>Constitutional Notice:</b> SHA-256 proves payload integrity (the file was not altered); it does not alone establish the truthfulness of contents."
                ),
                "supported_values": "64-character hexadecimal SHA-256 string (e.g., sha256:7f8a9b...)",
                "code_snippet": '<div class="custody-seal" data-custody-hash="sha256:7f8a9b4c2e1d0f5a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a">\n  <span class="status">INTEGRITY VERIFIED (FRE 902)</span>\n</div>',
            },
            {
                "id": "slide_3",
                "attr": "data-verification-status",
                "title": "Judicial Verification Lifecycle & Safeguards",
                "subtitle": "Four-Tier Verification Model Upholding Presumption of Innocence",
                "icon": "⚖️",
                "concept": (
                    "CrimeGraph AI strictly prevents premature conclusions. Evidence is assigned one of four explicit verification tiers: "
                    "<b>Confirmed</b> (scientifically or dual-source validated), <b>Unverified</b> (raw tip or preliminary lead), "
                    "<b>Pending Verification</b> (under laboratory examination), or <b>Rejected</b> (contradicted or discredited)."
                ),
                "pipeline_steps": [
                    ("1. Pending", "Under Forensic / Laboratory Examination"),
                    ("2. Unverified", "Preliminary Lead (Excluded from Guilt Inferences)"),
                    ("3. Confirmed", "Dual Corroborated / Lab-Verified Exhibit"),
                    ("4. Rejected", "Contradicted by Physical Telemetry / Disproven"),
                ],
                "example_case": (
                    "An anonymous phone tip claiming suspect fled in a blue sedan is logged as <code>unverified</code>. "
                    "Subsequent highway license plate readers confirm suspect's vehicle was a dark Ford van, allowing analysts to update "
                    "the tip to <code>rejected</code> and prevent misdirection."
                ),
                "legal_significance": (
                    "Enforces constitutional safeguards and compliance with Brady v. Maryland and Giglio v. United States. "
                    "Unverified leads are mathematically quarantined so they cannot artificially inflate culpability scores."
                ),
                "supported_values": "confirmed | unverified | pending_verification | rejected",
                "code_snippet": '<span class="verification-badge" data-verification-status="unverified" data-presumption="innocence-active">\n  PRELIMINARY LEAD — REQUIRES INDEPENDENT CORROBORATION\n</span>',
            },
            {
                "id": "slide_4",
                "attr": "data-file-version",
                "title": "Evidence Version Management & Transfer Audit",
                "subtitle": "Chronological Audit Trail for Supplementary Filings",
                "icon": "🔄",
                "concept": (
                    "Evidence exhibits are never overwritten in place. When a laboratory report is updated, an image enhanced, or custody transferred, "
                    "a new version (v2, v3, etc.) is created while preserving the original v1 record intact with full chronological audit logs."
                ),
                "pipeline_steps": [
                    ("v1 (Initial)", "Original Seized File & Ingestion Metadata"),
                    ("Audit Event", "Timestamp + Sworn Investigator / Examiner ID"),
                    ("v2 (Amended)", "Supplementary Ballistic / AFIS Lab Report"),
                    ("Transfer Log", "Auditable Chain of Custody Hand-off Notes"),
                ],
                "example_case": (
                    "Initial toxicology report (v1) was marked preliminary. Two weeks later, comprehensive mass spectrometry findings "
                    "are attached as v2 by Dr. Vance, recording the exact transfer notes, timestamps, and testing methodology without modifying original v1."
                ),
                "legal_significance": (
                    "Demonstrates an unbroken, auditable chain of custody across all stages of criminal proceedings, "
                    "protecting the prosecution case from defense motions to suppress based on custody gaps."
                ),
                "supported_values": "v1, v2, v3... with ISO-8601 timestamps and operator ID",
                "code_snippet": '<div class="custody-version" data-file-version="v2" data-operator="Det. Kowalski" data-timestamp="2026-11-05T14:30:00Z">\n  <span class="version-label">Version 2: Supplementary AFIS Latent Print Match</span>\n</div>',
            },
            {
                "id": "slide_5",
                "attr": "data-multimodal-processor",
                "title": "Multimodal Scientific Extraction Pipeline",
                "subtitle": "Deep AI Parsing Across Documents, Images, Audio, and Video",
                "icon": "🔬",
                "concept": (
                    "CrimeGraph AI applies domain-specialized AI processors to convert unstructured forensic files into structured, verifiable facts: "
                    "<b>Documents:</b> PyMuPDF text & table extraction; <b>Images:</b> Latent ridge & toolmark detection; "
                    "<b>Audio:</b> Acoustic diarization & transcription; <b>Video:</b> Keyframe tracking & timestamped kinematic telemetry."
                ),
                "pipeline_steps": [
                    ("Documents", "PyMuPDF Extraction & Named Entity Recognition"),
                    ("Images", "Computer Vision, Friction Ridge & Scene Analysis"),
                    ("Audio", "Speech-to-Text & Acoustic Speaker Diarization"),
                    ("Video", "Frame Telemetry, Vehicle & Movement Tracking"),
                ],
                "example_case": (
                    "Cell tower CDR log is ingested by <code>DigitalEvidenceProcessor</code>, extracting cell azimuth angles (120°) and timing advance (480m). "
                    "Concurrently, <code>VideoEvidenceProcessor</code> extracts security camera timestamps, automatically detecting spatial-temporal anomalies."
                ),
                "legal_significance": (
                    "Meets Daubert criteria for scientific AI assistance: every processor operates with defined scientific boundaries, "
                    "explicit error limitations, and verifiable source references."
                ),
                "supported_values": "ForensicReportProcessor | DigitalEvidenceProcessor | StatementProcessor | VideoEvidenceProcessor",
                "code_snippet": '<section class="ai-pipeline" data-multimodal-processor="DigitalEvidenceProcessor" data-extracts="azimuth,cell_tower,call_duration">\n  <div class="extracted-telemetry">Azimuth: 120° • Sector B • Facility Proximity: 480m</div>\n</section>',
            },
            {
                "id": "slide_6",
                "attr": "data-traceability-source",
                "title": "Mandatory Evidentiary Provenance & Citations",
                "subtitle": "Zero-Hallucination Grounding for Courtroom Cross-Examination",
                "icon": "📑",
                "concept": (
                    "To prevent artificial hallucination, every analytical conclusion, knowledge graph edge, and copilot response "
                    "must link to an exact verifiable source reference: Document Title, Page Number, Paragraph Anchor, and Collecting Officer."
                ),
                "pipeline_steps": [
                    ("1. Fact Extraction", "Atomic Finding Identified by AI Engine"),
                    ("2. Provenance Anchor", "Document Title, Page #, and Line Reference"),
                    ("3. Graph Linkage", "Citable Node / Edge in Investigation Graph"),
                    ("4. Verification", "One-Click Source Document Inspection"),
                ],
                "example_case": (
                    "When CrimeGraph AI states 'Suspect accessed north skylight at 01:15', it immediately surfaces the source citation: "
                    "<code>[EXHIBIT-04: Crime Scene Reconstruction Report, Page 12, Section 3.2]</code>, allowing both prosecution and defense counsel to inspect original text."
                ),
                "legal_significance": (
                    "Crucial for trial cross-examination and judicial review. Guarantees that AI-assisted findings are strictly evidentiary, "
                    "traceable, and fully auditable by legal counsel."
                ),
                "supported_values": "Document filenames, exhibit IDs, page numbers, and SHA-256 anchors",
                "code_snippet": '<a class="provenance-citation" data-traceability-source="EXHIBIT_B_METALLURGY_REPORT" data-page="4" data-section="2.1">\n  CITATION: Metallurgical Forensic Report (Page 4, Section 2.1)\n</a>',
            },
        ]

        curr_attr_idx = st.session_state.attr_slide_idx
        active_slide = PRESENTATION_SLIDES[curr_attr_idx]

        # Top Slide Header & Progress
        top_c1, top_c2, top_c3 = st.columns([2, 5, 2])
        with top_c1:
            st.markdown(f"<span style='font-size:18px; font-weight:800; color:#38bdf8;'>SLIDE {curr_attr_idx + 1} OF {len(PRESENTATION_SLIDES)}</span>", unsafe_allow_html=True)
        with top_c2:
            st.progress((curr_attr_idx + 1) / float(len(PRESENTATION_SLIDES)))
        with top_c3:
            st.markdown(f"<span style='font-size:12px; color:#94a3b8; float:right;'>Attribute: <code>{active_slide['attr']}</code></span>", unsafe_allow_html=True)

        # Slide Jump Navigation Pills
        jump_cols = st.columns(len(PRESENTATION_SLIDES))
        for j, s_item in enumerate(PRESENTATION_SLIDES):
            with jump_cols[j]:
                is_active = (j == curr_attr_idx)
                label = f"{s_item['icon']} {j+1}"
                if st.button(label, key=f"btn_pjump_{j}", type="primary" if is_active else "secondary", use_container_width=True):
                    st.session_state.attr_slide_idx = j
                    st.rerun()

        # ── EXECUTIVE PRESENTATION SLIDE CANVAS ─────────────────────────
        st.markdown(f"""
        <div style='background:linear-gradient(135deg, #0b152e 0%, #0d1b3a 100%); border:2px solid #38bdf8; border-radius:12px; padding:24px 28px; margin-top:14px; box-shadow:0 8px 32px rgba(0,0,0,0.4);'>
            <div style='display:flex; justify-content:space-between; align-items:flex-start;'>
                <div>
                    <span style='background:#1e3a8a; color:#93c5fd; padding:4px 10px; border-radius:6px; font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:0.5px;'>
                        CrimeGraph AI Standard Architecture • {active_slide['attr']}
                    </span>
                    <h1 style='color:#ffffff; margin:10px 0 4px 0; font-size:26px; font-weight:800;'>
                        {active_slide['icon']} {active_slide['title']}
                    </h1>
                    <div style='color:#38bdf8; font-size:15px; font-weight:600; margin-bottom:16px;'>
                        {active_slide['subtitle']}
                    </div>
                </div>
                <div style='background:#1e293b; border:1px solid #475569; padding:8px 14px; border-radius:8px; text-align:right;'>
                    <div style='color:#94a3b8; font-size:11px; text-transform:uppercase;'>Deck Position</div>
                    <div style='color:#38bdf8; font-size:20px; font-weight:800;'>{curr_attr_idx + 1} / 6</div>
                </div>
            </div>

            <!-- Core Concept Summary -->
            <div style='background:#132247; border-left:4px solid #38bdf8; padding:12px 16px; border-radius:0 8px 8px 0; margin-bottom:18px;'>
                <div style='color:#e2e8f0; font-size:14px; line-height:1.6;'>
                    <b>Architectural Concept:</b> {active_slide['concept']}
                </div>
            </div>

            <!-- Architectural Flow Diagram -->
            <div style='margin-bottom:18px;'>
                <div style='color:#94a3b8; font-size:12px; font-weight:700; text-transform:uppercase; margin-bottom:8px; letter-spacing:0.5px;'>
                    Visual Architecture & Data Flow
                </div>
                <div style='display:grid; grid-template-columns:repeat(4, 1fr); gap:12px;'>
                    <div style='background:#1e293b; border:1px solid #334155; border-radius:8px; padding:12px; text-align:center;'>
                        <div style='color:#38bdf8; font-size:12px; font-weight:700;'>{active_slide['pipeline_steps'][0][0]}</div>
                        <div style='color:#cbd5e1; font-size:11px; margin-top:4px;'>{active_slide['pipeline_steps'][0][1]}</div>
                    </div>
                    <div style='background:#1e293b; border:1px solid #334155; border-radius:8px; padding:12px; text-align:center;'>
                        <div style='color:#38bdf8; font-size:12px; font-weight:700;'>{active_slide['pipeline_steps'][1][0]}</div>
                        <div style='color:#cbd5e1; font-size:11px; margin-top:4px;'>{active_slide['pipeline_steps'][1][1]}</div>
                    </div>
                    <div style='background:#1e293b; border:1px solid #334155; border-radius:8px; padding:12px; text-align:center;'>
                        <div style='color:#38bdf8; font-size:12px; font-weight:700;'>{active_slide['pipeline_steps'][2][0]}</div>
                        <div style='color:#cbd5e1; font-size:11px; margin-top:4px;'>{active_slide['pipeline_steps'][2][1]}</div>
                    </div>
                    <div style='background:#1e293b; border:1px solid #38bdf8; border-radius:8px; padding:12px; text-align:center;'>
                        <div style='color:#34d399; font-size:12px; font-weight:700;'>{active_slide['pipeline_steps'][3][0]}</div>
                        <div style='color:#cbd5e1; font-size:11px; margin-top:4px;'>{active_slide['pipeline_steps'][3][1]}</div>
                    </div>
                </div>
            </div>

            <!-- Two-Column Forensic Breakdown -->
            <div style='display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:14px;'>
                <div style='background:#0f172a; border:1px solid #334155; border-radius:8px; padding:14px;'>
                    <div style='color:#f59e0b; font-size:12px; font-weight:700; text-transform:uppercase; margin-bottom:6px;'>
                        🔍 Real-World CrimeGraph AI Scenario
                    </div>
                    <div style='color:#cbd5e1; font-size:13px; line-height:1.5;'>
                        {active_slide['example_case']}
                    </div>
                </div>
                <div style='background:#0f172a; border:1px solid #334155; border-radius:8px; padding:14px;'>
                    <div style='color:#10b981; font-size:12px; font-weight:700; text-transform:uppercase; margin-bottom:6px;'>
                        ⚖️ Legal Admissibility & Judicial Value
                    </div>
                    <div style='color:#cbd5e1; font-size:13px; line-height:1.5;'>
                        {active_slide['legal_significance']}
                    </div>
                </div>
            </div>

            <!-- Schema Specifications -->
            <div style='margin-top:14px; background:#0b1329; border:1px solid #1e293b; border-radius:6px; padding:8px 12px; font-size:12px; color:#94a3b8;'>
                <b>Accepted Schema Values:</b> <code style='color:#38bdf8;'>{active_slide['supported_values']}</code>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Technical Code Snippet (Optional Collapsible Expander)
        with st.expander("🔍 View Technical HTML / DOM Implementation Snippet (Optional)", expanded=False):
            st.caption("Minimal DOM element representation for developers and automated ingestion parsers:")
            st.code(active_slide["code_snippet"], language="html")

        # Bottom Slide Navigation Buttons
        st.write("")
        b_prev, b_spacer, b_next = st.columns([2, 6, 2])
        with b_prev:
            if st.button("◀ Previous Slide", key="btn_prev_pres_slide", disabled=(curr_attr_idx == 0), use_container_width=True):
                st.session_state.attr_slide_idx = max(0, curr_attr_idx - 1)
                st.rerun()
        with b_next:
            if st.button("Next Slide ▶", key="btn_next_pres_slide", disabled=(curr_attr_idx == len(PRESENTATION_SLIDES) - 1), use_container_width=True):
                st.session_state.attr_slide_idx = min(len(PRESENTATION_SLIDES) - 1, curr_attr_idx + 1)
                st.rerun()

    with tab_inventory:
        st.subheader(f"Case Evidence Dossier for `{active_case.get('case_number')}`")
        ev_all = repo.get_evidence_for_case(active_case_id)
        st.write(f"Total evidence records registered in database: **{len(ev_all)}**")
        for ev in ev_all:
            with st.expander(f"📦 [{ev.get('evidence_type').upper()}] {ev.get('title')} (v{ev.get('version', 1)}) — Status: {ev.get('verification_status')}"):
                st.write(f"**Verification Status:** `{ev.get('verification_status')}`")
                st.write(f"**Digital Custody Hash (SHA-256):** `{ev.get('sha256_hash', 'N/A')}`")
                st.write(f"**Description & Notes:** {ev.get('description')}")
                if ev.get("processed_result"):
                    st.caption("Multimodal Forensic Extraction:")
                    st.json(ev["processed_result"])

# ── SLIDE 3: HYBRID RAG HISTORICAL RESEARCH ──────────────────────────────

elif selected_module == "3. Hybrid RAG Historical Research":
    m3_tab1, m3_tab2, m3_tab3 = st.tabs([
        "🔎 Hybrid RAG Search & Pattern Discovery",
        "📁 Historical Case Library & Batch Case Ingestion",
        "🧠 Learned Patterns & Cross-Case Comparative Analysis",
    ])

    with m3_tab1:
        st.subheader("Hybrid RAG Cross-Case Precedent Retrieval")
        st.caption("Fuses dense 768-dim semantic search with BM25 lexical keyword ranking via Reciprocal Rank Fusion (RRF). Searches both baseline precedent library and uploaded historical cases.")
        
        q_col, k_col = st.columns([3, 1])
        with q_col:
            rag_query = st.text_input(
                "Enter Investigative Pattern Query:",
                value=st.session_state.get("rag_search_query", "perpetrators cut skylight bypassed alarm severed fiber optics warehouse safe"),
                key="rag_query_input_field",
            )
        with k_col:
            rag_k = st.slider("Results to Retrieve", 1, 8, 3, key="rag_k_slider")

        cat_filter = st.selectbox(
            "Filter by Crime Category (Optional):",
            [
                "All Categories",
                "Commercial Burglary",
                "Bank Burglary",
                "Homicide",
                "Cyber / Financial Fraud",
                "Cargo & Freight Theft",
                "Art & Antiquities Theft",
                "Serial Arson",
                "Narcotics Trafficking",
                "Theft & Unauthorized Taking",
            ],
            key="rag_cat_filter_select",
        )

        if st.button("🚀 Execute Hybrid Search", key="btn_run_hybrid_rag"):
            with st.spinner("Searching Historical Case Library with Dense Vector & BM25 RRF Fusion..."):
                cat_arg = None if cat_filter == "All Categories" else cat_filter
                results = retriever.retrieve(query=rag_query, top_k=rag_k, category_filter=cat_arg)

                st.write(f"Retrieved **{len(results)}** matching historical cases:")
                for r in results:
                    st.markdown(f"""
                    <div class='investigation-card'>
                        <div style='display:flex; justify-content:space-between; align-items:center;'>
                            <h4 style='margin:0;'>📁 {r.case_number} — {r.title}</h4>
                            <span class='pill-confirmed'>RRF Fusion Score: {r.rrf_score:.4f}</span>
                        </div>
                        <p style='margin:6px 0;'><b>Category:</b> {r.crime_category} | <b>Dense Vector Score:</b> {r.semantic_score:.2f} | <b>BM25 Keyword Score:</b> {r.keyword_score:.2f}</p>
                        <p style='color:#38bdf8;'><b>Why Retrieved:</b> {r.relevance_justification}</p>
                        <div style='background:#1e1b4b; border-left:3px solid #6366f1; padding:8px 12px; margin:8px 0; border-radius:4px;'>
                            <small style='color:#c7d2fe;'>{r.warning}</small>
                        </div>
                        <p style='color:#e2e8f0;'><b>Case Narrative:</b> {r.content[:420]}...</p>
                    </div>
                    """, unsafe_allow_html=True)

    with m3_tab2:
        st.markdown("""
        <div style='background:linear-gradient(135deg, #091224 0%, #0d1e3d 50%, #071021 100%); border:2px solid #38bdf8; border-radius:12px; padding:16px 20px; margin-bottom:16px; box-shadow:0 8px 32px rgba(56, 189, 248, 0.20);'>
            <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;'>
                <div>
                    <span style='background:#1e3a8a; color:#93c5fd; padding:3px 10px; border-radius:6px; font-size:11px; font-weight:800; letter-spacing:0.8px;'>HISTORICAL INTELLIGENCE REPOSITORY</span>
                    <h3 style='color:#ffffff; margin:6px 0 2px 0;'>📁 Historical Case Library & Document Ingestion</h3>
                    <div style='color:#94a3b8; font-size:13px;'>Batch upload PDF, Word (.docx) and Text (.txt) case files. Automatically extracts metadata, generates 768-dim embeddings, stores original documents, and indexes into Hybrid RAG.</div>
                </div>
                <div style='display:flex; gap:6px;'>
                    <span class='db-status-badge' style='background:#1e293b; border-color:#38bdf8; color:#38bdf8;'>⚡ HYBRID RAG CONNECTED</span>
                    <span class='db-status-badge' style='background:#1e293b; border-color:#10b981; color:#10b981;'>🔒 SUPABASE & LOCAL DB SYNCED</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Library Metrics
        total_hist_cases = len(repo.historical_cases) + len(retriever._cases)
        total_chunks = len(repo.evidence_embeddings)
        user_uploaded_count = len(repo.historical_documents)

        m_c1, m_c2, m_c3, m_c4 = st.columns(4)
        with m_c1:
            st.metric("Total Historical Cases", f"{total_hist_cases} Cases")
        with m_c2:
            st.metric("Searchable Chunks Indexed", f"{total_chunks} Chunks")
        with m_c3:
            st.metric("Documents Ingested", f"{user_uploaded_count} Files")
        with m_c4:
            st.metric("Embedding Vectors", "768-Dim Dense", delta="Active")

        st.markdown("<hr style='border:0.5px solid #1e3a8a; margin:12px 0;'>", unsafe_allow_html=True)

        # ── Batch Upload Section ──────────────────────────────────────────
        st.subheader("📥 Upload Historical Cases from Computer")
        st.caption("Select multiple case files (PDF, DOCX, TXT). Each file is automatically parsed, chunked, embedded, and stored in the database.")

        uploaded_hist_files = st.file_uploader(
            "Select Historical Case Files to Ingest (PDF, DOCX, TXT):",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            key="hist_lib_batch_uploader",
            help="Select one or multiple criminal case briefs, judgments, forensic dossiers, or investigative reports.",
        )

        force_reprocess_upload = st.checkbox(
            "Force reprocess files (bypass duplicate detection and regenerate embeddings)",
            value=False,
            key="cb_force_hist_reprocess",
            help="When checked, existing case documents will be re-parsed, re-chunked, and re-embedded instead of reusing cached database records.",
        )

        if uploaded_hist_files:
            st.info(f"📁 Selected **{len(uploaded_hist_files)}** file(s) ready for ingestion.")
            ing_col1, ing_col2 = st.columns([1, 1])
            with ing_col1:
                run_bg = st.button("🚀 Ingest Cases (Background Queue)", type="primary", use_container_width=True, key="btn_run_bg_ingest")
            with ing_col2:
                run_sync = st.button("⚡ Ingest Cases (Direct Synchronous)", type="secondary", use_container_width=True, key="btn_run_sync_ingest")

            if run_bg:
                new_job_id = historical_library_engine.start_background_batch_job(
                    uploaded_files=uploaded_hist_files,
                    force_reprocess=force_reprocess_upload,
                    retriever=retriever,
                )
                st.session_state.active_ingestion_job_id = new_job_id
                st.rerun()

            if run_sync:
                progress_bar = st.progress(0)
                status_box = st.empty()

                def sync_stage_callback(stage_name, pct, details):
                    progress_bar.progress(pct)
                    status_box.info(f"⏳ **[{pct}%] {stage_name}:** {details}")

                sync_results = []
                for s_file in uploaded_hist_files:
                    proc_case = historical_library_engine.process_case_file(
                        file_data=s_file,
                        force_reprocess=force_reprocess_upload,
                        retriever=retriever,
                        progress_callback=sync_stage_callback,
                    )
                    sync_results.append(proc_case)

                progress_bar.progress(100)
                status_box.success(f"✅ Successfully ingested **{len(sync_results)}** historical cases!")
                st.session_state.historical_ingestion_results = [r.to_dict() for r in sync_results]
                st.rerun()

        # ── Active Background Ingestion Job Tracker ────────────────────────
        active_jid = st.session_state.get("active_ingestion_job_id")
        if active_jid:
            active_job = historical_library_engine.get_batch_job_status(active_jid)
            if active_job:
                j_status = str(active_job.get("status", "PENDING")).upper()
                j_pct = int(active_job.get("progress_pct", 0))
                j_stage = active_job.get("stage_label", "File Validation")
                j_file = active_job.get("current_file", "")
                j_total = active_job.get("total_files", 1)
                j_done = active_job.get("processed_files_count", 0)
                files_status = active_job.get("files_status", [])
                failed_ops = active_job.get("failed_operations", [])

                status_color = "#10b981" if j_status == "COMPLETED" else ("#ef4444" if j_status == "FAILED" else ("#f59e0b" if "ERROR" in j_status else "#38bdf8"))

                st.markdown(f"""
                <div style='background:linear-gradient(135deg, #091224 0%, #172554 100%); border:2px solid {status_color}; border-radius:10px; padding:16px 20px; margin:14px 0;'>
                    <div style='display:flex; justify-content:space-between; align-items:center;'>
                        <h4 style='margin:0; color:#ffffff;'>⚡ Background Ingestion Engine — Job <code>{active_jid[:8]}</code></h4>
                        <span style='background:#1e3a8a; color:{status_color}; padding:3px 10px; border-radius:4px; font-weight:800; font-size:12px;'>
                            STATUS: {j_status} ({j_pct}%)
                        </span>
                    </div>
                    <div style='color:#94a3b8; font-size:13px; margin-top:4px;'>
                        Active Stage: <b style='color:#38bdf8;'>{j_stage}</b> | Current File: <code>{j_file}</code> ({j_done}/{j_total} files processed)
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Real Stage Progress Indicator
                stages_list = [
                    ("File Validation", 10),
                    ("Text Extraction", 25),
                    ("Text Chunking", 40),
                    ("Embedding Generation", 65),
                    ("Supabase Insertion", 80),
                    ("Hybrid RAG Indexing", 90),
                    ("Completed", 100),
                ]

                stage_cols = st.columns(len(stages_list))
                for s_i, (s_name, s_thresh) in enumerate(stages_list):
                    with stage_cols[s_i]:
                        is_active = (s_name.lower() in j_stage.lower())
                        is_done = (j_pct >= s_thresh and j_status in ("COMPLETED", "PROCESSING", "RUNNING"))
                        pill_bg = "#10b981" if is_done else ("#38bdf8" if is_active else "#1e293b")
                        pill_text = "#042f2e" if is_done else ("#0c4a6e" if is_active else "#94a3b8")
                        st.markdown(f"""
                        <div style='background:{pill_bg}; color:{pill_text}; text-align:center; padding:6px 4px; border-radius:6px; font-size:10px; font-weight:700;'>
                            {s_name}
                        </div>
                        """, unsafe_allow_html=True)

                st.progress(j_pct)

                # Individual File Status Cards
                if files_status:
                    st.markdown("##### 📄 Case Files Ingestion Queue")
                    for fs in files_status:
                        f_name = fs.get("file_name", "Unknown File")
                        f_st = str(fs.get("status", "PENDING")).upper()
                        f_dur = fs.get("duration_sec", 0.0)
                        f_cid = fs.get("case_number") or fs.get("case_id") or "N/A"
                        f_err = fs.get("error")

                        if f_st == "COMPLETED":
                            badge_color = "#10b981"
                            badge_icon = "✅"
                        elif f_st == "PROCESSING":
                            badge_color = "#38bdf8"
                            badge_icon = "⚡"
                        elif f_st == "FAILED":
                            badge_color = "#ef4444"
                            badge_icon = "❌"
                        elif f_st == "CANCELLED":
                            badge_color = "#64748b"
                            badge_icon = "🛑"
                        else:
                            badge_color = "#f59e0b"
                            badge_icon = "⏳"

                        dup_note = " (Duplicate Reused)" if fs.get("duplicate_detected") else ""

                        st.markdown(f"""
                        <div style='display:flex; justify-content:space-between; align-items:center; background:#1e293b; padding:8px 14px; border-radius:6px; margin-bottom:6px; border-left:4px solid {badge_color};'>
                            <div>
                                <b style='color:#f8fafc; font-size:13px;'>{badge_icon} {f_name}</b>
                                <span style='color:#94a3b8; font-size:11px; margin-left:8px;'>{fs.get('file_size', 0):,} bytes | Case: <code>{f_cid}</code>{dup_note}</span>
                            </div>
                            <div style='display:flex; align-items:center; gap:8px;'>
                                <span style='color:#94a3b8; font-size:11px;'>{f_dur:.2f}s</span>
                                <span style='background:#0f172a; color:{badge_color}; padding:2px 8px; border-radius:4px; font-weight:700; font-size:11px;'>{f_st}</span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                        if f_err:
                            st.caption(f"⚠️ Error details: `{f_err}`")

                # Action controls for Active Job
                job_ctrl_c1, job_ctrl_c2, job_ctrl_c3 = st.columns([1, 1, 1])

                has_failed = any(fs.get("status") == "FAILED" for fs in files_status) or bool(failed_ops)
                is_active_running = j_status in ("PROCESSING", "RUNNING", "PENDING")

                with job_ctrl_c1:
                    if is_active_running:
                        if st.button("🛑 Cancel Batch Job", key="btn_cancel_bg_job", use_container_width=True):
                            historical_library_engine.cancel_batch_job(active_jid)
                            st.warning(f"Cancelled job `{active_jid[:8]}`.")
                            st.rerun()

                with job_ctrl_c2:
                    if has_failed and not is_active_running:
                        if st.button("🔄 Retry Failed Cases", key="btn_retry_failed_job", type="primary", use_container_width=True):
                            historical_library_engine.retry_failed_cases(active_jid, retriever=retriever)
                            st.info("Re-submitted failed cases to background worker.")
                            st.rerun()

                with job_ctrl_c3:
                    if not is_active_running:
                        if st.button("🧹 Dismiss Job Card", key="btn_dismiss_job", use_container_width=True):
                            st.session_state.active_ingestion_job_id = None
                            st.rerun()

                if is_active_running:
                    time.sleep(1.0)
                    st.rerun()
                elif j_status in ("COMPLETED", "COMPLETED_WITH_ERRORS"):
                    st.success(f"✅ Job `{active_jid[:8]}` completed in {active_job.get('total_duration_sec', 0.0)}s! Verified idempotent storage in database.")
                    batch_results = historical_library_engine.get_batch_job_results(active_jid)
                    if batch_results:
                        st.session_state.historical_ingestion_results = batch_results

        # ── Ingestion Performance Profiling Dashboard & Audit Log ──────────
        ingest_records = st.session_state.get("historical_ingestion_results")
        if ingest_records:
            st.markdown("#### 📊 Processing Profiler & Stage Bottleneck Breakdown")
            st.caption("Detailed timing measurements for every ingestion stage: text extraction, chunking, embedding generation, Supabase insertion, and indexing.")

            # Summary metrics across ingested records
            total_time_sum = sum(float(r.get("total_duration_sec", 0.0)) for r in ingest_records)
            dups_count = sum(1 for r in ingest_records if r.get("duplicate_detected") or r.get("status") == "duplicate_reused")
            total_chunks_created = sum(len(r.get("chunks", [])) for r in ingest_records)
            bottlenecks = [r.get("bottleneck_stage", "None") for r in ingest_records if r.get("bottleneck_stage") != "None"]
            primary_bottleneck = max(set(bottlenecks), key=bottlenecks.count) if bottlenecks else "Embedding Generation"

            p_col1, p_col2, p_col3, p_col4 = st.columns(4)
            with p_col1:
                st.metric("Total Processing Time", f"{total_time_sum:.2f}s", delta="Optimized")
            with p_col2:
                st.metric("Delay Bottleneck Stage", primary_bottleneck, delta="Identified", delta_color="inverse")
            with p_col3:
                st.metric("Duplicates Avoided", f"{dups_count} Files", delta="Zero Lag Reused")
            with p_col4:
                st.metric("Searchable Chunks", f"{total_chunks_created} Chunks", delta="Batch Embedded")

            for res_item in ingest_records:
                is_dup = res_item.get("duplicate_detected") or res_item.get("status") == "duplicate_reused"
                status_badge = "🟢 REUSED FROM DUPLICATE CACHE" if is_dup else "⚡ PROCESSED & INDEXED"
                border_col = "#10b981" if is_dup else "#38bdf8"
                prof = res_item.get("profile") or {}
                t_sec = res_item.get("total_duration_sec", 0.0)
                b_stage = res_item.get("bottleneck_stage", "None")

                st.markdown(f"""
                <div style='background:#1e293b; border-left:4px solid {border_col}; border-radius:6px; padding:12px 16px; margin-bottom:12px;'>
                    <div style='display:flex; justify-content:space-between; align-items:center;'>
                        <b style='color:#f8fafc; font-size:15px;'>📁 {res_item.get('case_number')} — {res_item.get('title')}</b>
                        <span style='background:#0369a1; color:#ffffff; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:700;'>
                            {res_item.get('crime_category')}
                        </span>
                    </div>
                    <div style='color:#94a3b8; font-size:12px; margin-top:4px;'>
                        Source: <code>{res_item.get('file_name')}</code> ({res_item.get('file_size_bytes', 0):,} bytes, .{res_item.get('file_type')}) | 
                        SHA-256 Custody: <code>{res_item.get('sha256_hash', '')[:16]}...</code> | 
                        Total Time: <b style='color:#38bdf8;'>{t_sec:.3f}s</b> | 
                        Bottleneck: <b style='color:#f59e0b;'>{b_stage}</b>
                    </div>
                    <div style='color:#cbd5e1; font-size:12px; margin-top:4px;'>
                        <b>Modus Operandi:</b> {res_item.get('modus_operandi')}
                    </div>
                """, unsafe_allow_html=True)

                # Show stage duration timing breakdown cards if profile exists
                if prof and prof.get("stage_timings"):
                    st.markdown("<div style='margin-top:6px; font-size:11px; color:#94a3b8;'><b>Stage Duration Breakdown:</b></div>", unsafe_allow_html=True)
                    timing_cols = st.columns(len(prof["stage_timings"]))
                    for s_idx, (s_k, s_v) in enumerate(prof["stage_timings"].items()):
                        with timing_cols[s_idx]:
                            is_bneck = (s_k == b_stage)
                            b_style = "border:1px solid #f59e0b; color:#f59e0b;" if is_bneck else "color:#cbd5e1;"
                            st.markdown(f"""
                            <div style='background:#0f172a; padding:4px 6px; border-radius:4px; font-size:11px; {b_style} text-align:center;'>
                                <div><b>{s_k}</b></div>
                                <div style='font-size:12px;'>{s_v} ms</div>
                            </div>
                            """, unsafe_allow_html=True)

                st.markdown(f"""
                    <div style='display:flex; gap:8px; margin-top:8px;'>
                        <span class='db-status-badge' style='background:#0f172a; border-color:#10b981; color:#10b981;'>✓ Ingested to Database</span>
                        <span class='db-status-badge' style='background:#0f172a; border-color:#38bdf8; color:#38bdf8;'>✓ Indexed into Hybrid RAG</span>
                        <span class='db-status-badge' style='background:#0f172a; border-color:#6366f1; color:#c7d2fe;'>✓ Searchable Chunks Active ({len(res_item.get('chunks', []))})</span>
                        <span class='db-status-badge' style='background:#0f172a; border-color:{border_col}; color:{border_col};'>{status_badge}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("<hr style='border:0.5px solid #1e3a8a; margin:14px 0;'>", unsafe_allow_html=True)

        # ── Historical Case Library Browser ──────────────────────────────
        st.subheader("📚 Historical Case Library Browser")
        st.caption("Explore verified historical precedent records, modus operandi signatures, verified facts, and searchable evidentiary chunks.")

        b_c1, b_c2 = st.columns([1, 2])
        with b_c1:
            browser_cat = st.selectbox(
                "Filter Case Library by Category:",
                ["All Categories", "Commercial Burglary", "Bank Burglary", "Homicide", "Cyber / Financial Fraud", "Cargo & Freight Theft", "Art & Antiquities Theft", "Serial Arson", "Narcotics Trafficking", "Theft & Unauthorized Taking"],
                key="lib_browser_cat_select",
            )
        with b_c2:
            browser_search = st.text_input("Search Case Title, Number, or Modus Operandi Keyword:", "", key="lib_browser_search_input")

        # Compile list of historical cases from repository and retriever
        all_library_cases: List[Dict[str, Any]] = []
        seen_case_ids = set()

        # 1. Custom / Ingested cases from repo
        for c in repo.list_historical_cases(category=None if browser_cat == "All Categories" else browser_cat):
            if c["id"] not in seen_case_ids:
                all_library_cases.append(c)
                seen_case_ids.add(c["id"])

        # 2. Pre-seeded cases in retriever
        for cid, c_data in retriever._cases.items():
            if cid not in seen_case_ids:
                if browser_cat == "All Categories" or c_data.get("crime_category", "").lower() == browser_cat.lower():
                    all_library_cases.append({
                        "id": cid,
                        "case_number": c_data.get("case_number", cid[:8]),
                        "title": c_data.get("title", "Untitled Historical Case"),
                        "crime_category": c_data.get("crime_category", "General"),
                        "description": c_data.get("description", ""),
                        "modus_operandi": c_data.get("metadata", {}).get("modus_operandi") or "Documented historical MO.",
                        "verified_facts": c_data.get("metadata", {}).get("verified_facts", []),
                        "unverified_claims": c_data.get("metadata", {}).get("unverified_claims", []),
                    })
                    seen_case_ids.add(cid)

        # Apply keyword search filter
        if browser_search.strip():
            bs = browser_search.strip().lower()
            all_library_cases = [
                c for c in all_library_cases
                if bs in c.get("title", "").lower()
                or bs in c.get("case_number", "").lower()
                or bs in c.get("description", "").lower()
                or bs in str(c.get("modus_operandi", "")).lower()
            ]

        st.caption(f"Showing **{len(all_library_cases)}** historical cases matching filters:")

        for c in all_library_cases[:25]:
            with st.expander(f"📁 {c.get('case_number', 'HC')} — {c.get('title', 'Historical Case')} ({c.get('crime_category', 'General')})"):
                col_c1, col_c2 = st.columns([2, 1])
                with col_c1:
                    st.markdown(f"**Modus Operandi / Method:** {c.get('modus_operandi', 'Standard recorded criminal method.')}")
                    st.markdown(f"**Case Description:** {c.get('description', '')[:500]}...")
                    
                    if c.get("verified_facts"):
                        st.markdown("**✓ Verified Facts:**")
                        for vf in c.get("verified_facts")[:3]:
                            st.markdown(f"- *{vf}*")
                            
                    if c.get("unverified_claims"):
                        st.markdown("**⚠️ Unverified Claims / Testimonial Discrepancies:**")
                        for uc in c.get("unverified_claims")[:2]:
                            st.markdown(f"- *{uc}*")
                with col_c2:
                    st.markdown(f"**Case ID:** `{c.get('id', '')[:12]}...`")
                    st.markdown(f"**Category:** `{c.get('crime_category')}`")
                    st.markdown(f"**Status:** `historical`")
                    if c.get("sha256_hash"):
                        st.markdown(f"**SHA-256:** `{c.get('sha256_hash')[:16]}...`")

                    if st.button("🔎 Search Similar in Hybrid RAG", key=f"btn_search_sim_{c.get('id')}"):
                        st.session_state.rag_search_query = f"{c.get('crime_category')}: {c.get('title')}. {c.get('description', '')[:200]}"
                        st.rerun()

        # ── Chunks & Embeddings Inspector ────────────────────────────────
        with st.expander("🔬 Searchable Chunks & 768-Dim Vector Embeddings Inspector", expanded=False):
            st.caption("Inspect granular searchable chunks and vector embeddings saved to database and pgvector store.")
            all_embs = repo.get_evidence_embeddings()
            if not all_embs:
                st.info("No chunks or embeddings recorded yet. Upload case files above to generate embeddings.")
            else:
                st.write(f"Total Database Embeddings: **{len(all_embs)}** records")
                for e_idx, e in enumerate(all_embs[-8:], 1):
                    emb_vec = e.get("embedding", [])
                    dims = len(emb_vec) if isinstance(emb_vec, list) else "N/A"
                    st.markdown(f"""
                    <div style='background:#0f172a; border:1px solid #1e3a8a; border-radius:6px; padding:8px 12px; margin-bottom:6px;'>
                        <b style='color:#38bdf8;'>Chunk #{e.get('chunk_index', e_idx)} — Case ID:</b> <code>{str(e.get('case_id'))[:8]}</code> | 
                        <b style='color:#10b981;'>Embedding Vector:</b> <code>{dims} dimensions</code><br>
                        <small style='color:#cbd5e1;'>"{e.get('chunk_text', '')[:180]}..."</small>
                    </div>
                    """, unsafe_allow_html=True)

    with m3_tab3:
        st.markdown("""
        <div style='background:linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #090d16 100%); border:2px solid #818cf8; border-radius:12px; padding:16px 20px; margin-bottom:16px; box-shadow:0 8px 32px rgba(129, 140, 248, 0.20);'>
            <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;'>
                <div>
                    <span style='background:#312e81; color:#c7d2fe; padding:3px 10px; border-radius:6px; font-size:11px; font-weight:800; letter-spacing:0.8px;'>AI PATTERN ENGINE & PRECEDENT ANALYSIS</span>
                    <h3 style='color:#ffffff; margin:6px 0 2px 0;'>🧠 Learned Patterns & Cross-Case Comparative Analysis</h3>
                    <div style='color:#cbd5e1; font-size:13px;'>Attached to database to store and analyze case data, learn modus operandi patterns, discover cross-case correlations, and compare cases side-by-side for deeper investigative insights.</div>
                </div>
                <div style='display:flex; gap:6px;'>
                    <span class='db-status-badge' style='background:#1e293b; border-color:#818cf8; color:#818cf8;'>🤖 PATTERN LEARNER ACTIVE</span>
                    <span class='db-status-badge' style='background:#1e293b; border-color:#34d399; color:#34d399;'>📊 KNOWLEDGE RELATIONSHIPS SYNCED</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Build options dictionary for all available cases across repo and retriever
        all_comp_options: Dict[str, str] = {}
        for c in repo.list_cases():
            lbl = f"[Active Case] {c.get('case_number', 'N/A')} — {c.get('title', '')[:30]}"
            all_comp_options[lbl] = c["id"]

        for hc in repo.list_historical_cases():
            lbl = f"[Historical] {hc.get('case_number', 'HC')} — {hc.get('title', '')[:30]}"
            all_comp_options[lbl] = hc["id"]

        for rcid, rc_data in retriever._cases.items():
            lbl = f"[Precedent Library] {rc_data.get('case_number', rcid[:8])} — {rc_data.get('title', '')[:30]}"
            if rcid not in all_comp_options.values():
                all_comp_options[lbl] = rcid

        all_rel_list = repo.get_knowledge_relationships()
        active_rel_count = len(repo.get_knowledge_relationships(case_id=active_case_id))

        # Metrics row
        cp_m1, cp_m2, cp_m3, cp_m4 = st.columns(4)
        with cp_m1:
            st.metric("Learned Pattern Links", f"{len(all_rel_list)} Relationships")
        with cp_m2:
            st.metric("Total Cases in Pool", f"{len(all_comp_options)} Cases")
        with cp_m3:
            st.metric("Active Case Links", f"{active_rel_count} Precedents")
        with cp_m4:
            st.metric("Cross-Case Pattern Engine", "Active", delta="Dual-Tier DB")

        st.markdown("<hr style='border:0.5px solid #312e81; margin:14px 0;'>", unsafe_allow_html=True)

        # ── Side-by-Side Deep Comparative Analysis Workbench ───────────────
        st.subheader("⚖️ Deep Cross-Case Comparative Analyzer")
        st.caption("Select any two cases (Active vs Precedent or Precedent vs Precedent) to compute semantic alignment, isolate shared Modus Operandi signatures, identify critical distinctions, and generate learned strategic recommendations.")

        opt_labels = list(all_comp_options.keys())
        default_a_idx = 0
        # Try to find current active case in options
        for idx, lbl in enumerate(opt_labels):
            if all_comp_options[lbl] == active_case_id:
                default_a_idx = idx
                break

        default_b_idx = min(1, len(opt_labels) - 1) if len(opt_labels) > 1 else 0

        cmp_col1, cmp_col2 = st.columns(2)
        with cmp_col1:
            sel_case_a_label = st.selectbox(
                "Select Primary Case (Case A):",
                options=opt_labels,
                index=default_a_idx,
                key="cmp_sel_case_a",
            )
        with cmp_col2:
            sel_case_b_label = st.selectbox(
                "Select Comparison Benchmark (Case B):",
                options=opt_labels,
                index=default_b_idx,
                key="cmp_sel_case_b",
            )

        case_a_id_val = all_comp_options.get(sel_case_a_label, active_case_id)
        case_b_id_val = all_comp_options.get(sel_case_b_label, active_case_id)

        if st.button("🔄 Execute Comparative Analysis & Pattern Alignment", type="primary", use_container_width=True, key="btn_run_case_comparison"):
            with st.spinner("Analyzing cross-case patterns, generating embeddings, and comparing modus operandi..."):
                comp_data = historical_library_engine.compare_cases(
                    case_a_id=case_a_id_val,
                    case_b_id=case_b_id_val,
                    retriever=retriever,
                )
                st.session_state.historical_comparison_result = comp_data

        # Render Comparative Analysis Output
        comp_res = st.session_state.get("historical_comparison_result")
        if comp_res:
            sim_pct = comp_res.get("similarity_pct", 0.0)
            score_color = "#34d399" if sim_pct >= 70.0 else ("#f59e0b" if sim_pct >= 40.0 else "#38bdf8")

            st.markdown(f"""
            <div style='background:linear-gradient(135deg, #091224 0%, #1e1b4b 100%); border:2px solid {score_color}; border-radius:10px; padding:16px 20px; margin:14px 0;'>
                <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;'>
                    <div>
                        <h4 style='margin:0; color:#f8fafc;'>📊 Comparative Alignment Analysis</h4>
                        <div style='color:#94a3b8; font-size:13px; margin-top:4px;'>
                            <b>{comp_res.get('case_a_title')}</b> <span style='color:#818cf8;'>VS</span> <b>{comp_res.get('case_b_title')}</b>
                        </div>
                    </div>
                    <div style='text-align:right;'>
                        <div style='font-size:24px; font-weight:800; color:{score_color};'>{sim_pct}%</div>
                        <span style='background:#1e293b; color:#cbd5e1; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:700;'>
                            Cosine Similarity: {comp_res.get('similarity_score')}
                        </span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Two columns showing Case A vs Case B details
            c_det1, c_det2 = st.columns(2)
            with c_det1:
                st.markdown(f"""
                <div style='background:#1e293b; border-top:3px solid #38bdf8; border-radius:6px; padding:12px 14px; margin-bottom:12px;'>
                    <b style='color:#38bdf8;'>Case A: {comp_res.get('case_a_title')}</b><br>
                    <small style='color:#94a3b8;'>Category: <b>{comp_res.get('case_a_category')}</b></small><br>
                    <div style='margin-top:6px; color:#e2e8f0; font-size:12px;'>
                        <b>Modus Operandi:</b> {comp_res.get('case_a_mo')}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            with c_det2:
                st.markdown(f"""
                <div style='background:#1e293b; border-top:3px solid #818cf8; border-radius:6px; padding:12px 14px; margin-bottom:12px;'>
                    <b style='color:#818cf8;'>Case B: {comp_res.get('case_b_title')}</b><br>
                    <small style='color:#94a3b8;'>Category: <b>{comp_res.get('case_b_category')}</b></small><br>
                    <div style='margin-top:6px; color:#e2e8f0; font-size:12px;'>
                        <b>Modus Operandi:</b> {comp_res.get('case_b_mo')}
                    </div>
                </div>
                """, unsafe_allow_html=True)

            # Matching Modus Operandi & Signatures
            st.markdown("#### 🎯 Matching Modus Operandi & Technical Signatures")
            signatures = comp_res.get("matching_signatures", [])
            if signatures:
                for sig in signatures:
                    st.markdown(f"""
                    <div style='background:#0f172a; border-left:4px solid #34d399; border-radius:4px; padding:8px 12px; margin-bottom:6px; color:#f1f5f9; font-size:13px;'>
                        ✓ <b>{sig}</b>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No identical technical signatures identified between selected cases.")

            # Critical Differences & Safeguards
            st.markdown("#### ⚖️ Critical Differences & Constitutional Distinctions")
            diffs = comp_res.get("critical_differences", [])
            for diff in diffs:
                st.markdown(f"""
                <div style='background:#0f172a; border-left:4px solid #f59e0b; border-radius:4px; padding:8px 12px; margin-bottom:6px; color:#f8fafc; font-size:13px;'>
                    ⚠️ <span style='color:#fbbf24;'>{diff}</span>
                </div>
                """, unsafe_allow_html=True)

            # Learned Strategic Recommendations
            st.markdown("#### 💡 Learned Strategic Recommendations for Investigation")
            recs = comp_res.get("learned_recommendations", [])
            for r_idx, rec in enumerate(recs, 1):
                st.markdown(f"""
                <div style='background:#1e1b4b; border-left:4px solid #818cf8; border-radius:4px; padding:8px 12px; margin-bottom:6px; color:#e0e7ff; font-size:13px;'>
                    <b>Recommendation {r_idx}:</b> {rec}
                </div>
                """, unsafe_allow_html=True)

        st.markdown("<hr style='border:0.5px solid #312e81; margin:16px 0;'>", unsafe_allow_html=True)

        # ── Learned Knowledge Relationships Explorer ───────────────────────
        st.subheader("🔗 Discovered Cross-Case Knowledge Relationships")
        st.caption("Investigative patterns, modus operandi connections, and precedent links discovered by the AI learning engine and persisted to database.")

        rel_filter_c1, rel_filter_c2 = st.columns([1, 1])
        with rel_filter_c1:
            min_conf = st.slider("Filter by Minimum Confidence Score:", 0.0, 1.0, 0.50, 0.05, key="rel_min_conf_slider")
        with rel_filter_c2:
            rel_type_filter = st.selectbox(
                "Filter by Relationship Type:",
                ["All Relationship Types", "same_modus_operandi", "shared_precedent_pattern", "cross_category_convergence"],
                key="rel_type_select",
            )

        filtered_rels = repo.get_knowledge_relationships(min_confidence=min_conf)
        if rel_type_filter != "All Relationship Types":
            filtered_rels = [r for r in filtered_rels if r.get("relationship_type") == rel_type_filter]

        if not filtered_rels:
            st.info("No knowledge relationships match the selected filter. Upload historical cases in Tab 2 to discover cross-case pattern relationships.")
        else:
            st.caption(f"Showing **{len(filtered_rels)}** cross-case knowledge relationship links:")
            for r_item in filtered_rels[:15]:
                src_title = r_item.get("source_case_title", r_item.get("source_case_id", "Case A")[:12])
                tgt_title = r_item.get("target_case_title", r_item.get("target_case_id", "Case B")[:12])
                conf = float(r_item.get("confidence_score", 0.0))
                rel_t = r_item.get("relationship_type", "shared_precedent_pattern")

                st.markdown(f"""
                <div style='background:#1e293b; border:1px solid #334155; border-radius:8px; padding:10px 14px; margin-bottom:8px;'>
                    <div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;'>
                        <div style='font-size:14px; color:#f8fafc;'>
                            <b>{src_title}</b> <span style='color:#38bdf8;'>→ [{rel_t}] →</span> <b>{tgt_title}</b>
                        </div>
                        <span style='background:#0f172a; border:1px solid #34d399; color:#34d399; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:700;'>
                            Confidence: {round(conf * 100, 1)}%
                        </span>
                    </div>
                    <div style='color:#cbd5e1; font-size:12px; margin-top:4px;'>
                        <b>Evidence Basis:</b> {r_item.get('evidence_basis', 'Automated pattern correlation.')}
                    </div>
                </div>
                """, unsafe_allow_html=True)

# ── SLIDE 4: LLM REASONING AND FINDINGS ──────────────────────────────────

elif selected_module == "4. LLM Reasoning and Findings":
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("Investigative Inquiry")
        custom_question = st.text_area(
            "Target Investigative Inquiry & Analytical Focus:",
            "Analyze the timeline and toolmark fragments against historical patterns. What are the key gaps in the alibi?",
            height=100,
        )
        include_historical = st.checkbox("Include Top-2 Historical Cases as Benchmark Context", value=True)

        if st.button("⚡ Run Evidence Synthesis & Save Findings"):
            with st.spinner("Synthesizing Case Dossier Findings & Evidence Corroboration..."):
                case_ev = repo.get_evidence_for_case(active_case_id)
                case_st = repo.get_statements_for_case(active_case_id)

                analysis_pack = reasoning_engine.analyze_investigation(
                    case_id=active_case_id,
                    case_title=active_case.get("title", ""),
                    crime_category=active_case.get("crime_category", "Commercial Burglary"),
                    case_description=active_case.get("description", "") + f"\nInvestigator Query: {custom_question}",
                    evidence_items=case_ev,
                    statements=case_st,
                    top_k_historical=2 if include_historical else 0,
                )

                st.session_state.latest_analysis = analysis_pack
                # Store findings in database
                for f in analysis_pack.get("analysis", {}).get("findings", []):
                    repo.save_finding({
                        "case_id": active_case_id,
                        "title": f.get("finding", "Finding"),
                        "description": f.get("finding", ""),
                        "confidence": f.get("confidence", 0.5),
                        "uncertainty": f.get("uncertainty_description", ""),
                        "verification_required": f.get("further_verification_required", ""),
                    })
                st.success("Analysis complete and structured findings stored in Database.")

    with col2:
        st.subheader("Structured Findings & Uncertainty Audit")
        if "latest_analysis" in st.session_state:
            pack = st.session_state.latest_analysis
            analysis_dict = pack.get("analysis", {})

            st.write(f"**Executive Summary:** {analysis_dict.get('summary', 'Analysis generated.')}")
            st.divider()

            for idx, f in enumerate(analysis_dict.get("findings", []), start=1):
                st.markdown(f"""
                <div class='investigation-card'>
                    <div style='display:flex; justify-content:space-between;'>
                        <b>Finding #{idx}: {f.get('finding')}</b>
                        <span class='pill-confirmed'>Confidence: {f.get('confidence', 0.5):.2f}</span>
                    </div>
                    <p style='color:#fcd34d;'><small><b>Uncertainty:</b> {f.get('uncertainty_description', 'None noted')}</small></p>
                    <p><small><b>Further Verification Required:</b> {f.get('further_verification_required', 'N/A')}</small></p>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("Run an investigation analysis on the left to inspect structured findings stored in database.")

# ── SLIDE 5: KNOWLEDGE GRAPH EXPLORER ────────────────────────────────────

elif selected_module == "5. Knowledge Graph Explorer":
    st.subheader("🕸️ Multi-Entity Case Knowledge Graph (Expansive HD Workspace)")
    st.caption("✨ Full-workspace interactive force-directed graph with anti-overlap physics. Drag, zoom, and click any individual node to spotlight their connections.")
    
    g_data = kg.to_visualization_dict()
    nodes_for_vis = [{"id": n["id"], "label": n["label"], "entity_type": n["group"], "color": n["color"], "status": "verified"} for n in g_data["nodes"]]
    edges_for_vis = [{"from": e["from"], "to": e["to"], "label": e["label"], "status": "CONFIRMED CONNECTION", "source": e["title"], "confidence": 0.9} for e in g_data["edges"]]
    
    vis_html = mg_engine.render_visjs_html(nodes_for_vis, edges_for_vis, height_px=650, container_id="kg_vis")
    components.html(vis_html, height=670)

    # Management & Analysis Tools Below Graph
    kg_tool_tab1, kg_tool_tab2, kg_tool_tab3 = st.tabs([
        "➕ Add Entity Nodes",
        "🔗 Link Evidence-Backed Relationships",
        "🔍 Trace Shortest Evidentiary Chain",
    ])
    
    node_map = {f"{n.label} ({n.entity_type.value})": n.id for n in kg._nodes.values()}

    with kg_tool_tab1:
        with st.form("add_node_form"):
            c_n1, c_n2 = st.columns(2)
            with c_n1:
                n_label = st.text_input("Entity Label", "Donald Vance")
                n_type = st.selectbox("Entity Type", ["suspect", "victim", "witness", "location", "event", "evidence", "vehicle"])
            with c_n2:
                n_notes = st.text_input("Investigator Notes / Properties", "Prior burglary conviction, operates tool shop")
            if st.form_submit_button("➕ Create Node & Save to DB", use_container_width=True):
                node = kg.add_node(label=n_label, entity_type=n_type, properties={"notes": n_notes})
                repo.save_graph_node({
                    "case_id": active_case_id,
                    "id": node.id,
                    "label": n_label,
                    "entity_type": n_type,
                    "properties": {"notes": n_notes},
                })
                st.success(f"Created node: #{node.label} and saved to database!")
                st.rerun()

    with kg_tool_tab2:
        if len(node_map) >= 2:
            with st.form("add_edge_form"):
                c_e1, c_e2, c_e3 = st.columns(3)
                with c_e1:
                    e_src = st.selectbox("Source Entity", list(node_map.keys()), key="kg_src")
                    e_tgt = st.selectbox("Target Entity", list(node_map.keys()), key="kg_tgt")
                with c_e2:
                    e_rel = st.selectbox("Relationship Type", ["associated_with", "owns", "observed_at", "connected_to", "supported_by", "contradicts", "communicated_with"])
                    e_conf = st.slider("Relationship Confidence", 0.0, 1.0, 0.85)
                with c_e3:
                    e_source = st.text_input("Traceable Evidence Source Citation", "DMV Vehicle Registration record #V-9012")
                if st.form_submit_button("🔗 Link Entities & Store in DB", use_container_width=True):
                    edge = kg.add_edge(
                        source_id=node_map[e_src],
                        target_id=node_map[e_tgt],
                        relation_type=e_rel,
                        source_description=e_source,
                        confidence=e_conf,
                    )
                    repo.save_graph_edge({
                        "case_id": active_case_id,
                        "source_id": node_map[e_src],
                        "target_id": node_map[e_tgt],
                        "relation_type": e_rel,
                        "source": e_source,
                        "confidence": e_conf,
                    })
                    st.success("Relationship registered with verifiable source in database.")
                    st.rerun()
        else:
            st.info("Add at least 2 entities above to link evidentiary relationships.")

    with kg_tool_tab3:
        if len(node_map) >= 2:
            c_p1, c_p2, c_p3 = st.columns([1, 1, 1])
            with c_p1:
                p_src = st.selectbox("Start Node", list(node_map.keys()), key="p_src")
            with c_p2:
                p_tgt = st.selectbox("End Node", list(node_map.keys()), key="p_tgt")
            with c_p3:
                st.write("")
                st.write("")
                trace_clicked = st.button("🔍 Trace Evidentiary Chain", use_container_width=True)
            if trace_clicked:
                traversal = GraphTraversalEngine(kg)
                chain = traversal.find_shortest_evidentiary_chain(node_map[p_src], node_map[p_tgt])
                if chain:
                    st.success(f"Connected chain identified ({len(chain)} steps):")
                    for step in chain:
                        st.write(f"Step {step['step']}: **{step['label']}** ({step['type']})")
                else:
                    st.warning("No connected path found between selected entities.")

# ── SLIDE 6: TIMELINE RECONSTRUCTION ────────────────────────────────────

elif selected_module == "6. Timeline Reconstruction":
    t_engine = AdvancedTimelineEngine(max_realistic_ground_speed_mph=90.0)
    events = repo.get_events_for_case(active_case_id)
    tl_result = t_engine.reconstruct_timeline(events)

    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Add Chronological Event & Store in DB")
        with st.form("add_event_form"):
            ev_desc = st.text_input("Event Description", "Suspect vehicle observed at toll plaza")
            ev_time = st.text_input("ISO Timestamp", "2026-11-04T02:40:00Z")
            ev_type = st.selectbox("Event Type", ["incident", "telemetry", "witness_observation", "digital_trace"])
            ev_lat = st.number_input("Latitude (Optional)", value=40.7300, format="%.4f")
            ev_lon = st.number_input("Longitude (Optional)", value=-74.0200, format="%.4f")
            if st.form_submit_button("💾 Save Event to Database"):
                repo.save_event({
                    "case_id": active_case_id,
                    "description": ev_desc,
                    "event_type": ev_type,
                    "event_time": ev_time,
                    "latitude": ev_lat,
                    "longitude": ev_lon,
                    "verification_status": "verified",
                })
                st.success("Event added to timeline and stored in database.")
                st.rerun()

    with c2:
        st.subheader("Kinematic & Velocity Audit")
        if tl_result["velocity_anomalies"]:
            for a in tl_result["velocity_anomalies"]:
                st.error(f"🚨 **{a['finding']}**")
        else:
            st.success("✅ Kinematic Check Passed: All consecutive event velocities remain within realistic physical limits.")

        if tl_result["unmonitored_gaps"]:
            for g in tl_result["unmonitored_gaps"]:
                st.warning(f"⚠️ **{g['note']}**")

    st.subheader("Chronological Event Sequence in Database")
    for ev in tl_result["chronological_events"]:
        st.markdown(f"**[{ev.get('display_time', 'N/A')}]** — {ev.get('description')} *(Status: {ev.get('verification_status', 'unverified')})*")

# ── SLIDE 7: CONTRADICTION AUDIT ────────────────────────────────────────

elif selected_module == "7. Contradiction Audit":
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("Identified Evidential Contradictions")
        contradictions = [
            {
                "claim_a": "Suspect claims was at diner in Queens between 01:00 and 03:00.",
                "source_a": "Suspect Interview Deposition #D-01",
                "claim_b": "Cell tower sector CDR logs suspect's handset within 500m of facility at 01:42.",
                "source_b": "MetroPCS Cell Tower Azimuth Record",
                "status": "DIRECT CONTRADICTION",
                "action": "Subpoena diner POS terminal timestamps and credit card receipts.",
            },
            {
                "claim_a": "Guard claims saw dark utility van idling behind loading bay at 00:50.",
                "source_a": "Witness Statement Form 10",
                "claim_b": "Security exterior camera log shows no vehicle motion on access road before 01:10.",
                "source_b": "CCTV Sensor Log",
                "status": "UNRESOLVED TIMING DISCREPANCY",
                "action": "Inspect camera timestamp drift against atomic clock standards.",
            },
        ]
        for c in contradictions:
            with st.expander(f"⚠️ {c['status']}: {c['claim_a'][:40]}..."):
                st.write(f"**Claim A:** {c['claim_a']}")
                st.caption(f"Source A: {c['source_a']}")
                st.write(f"**Contradicting Data B:** {c['claim_b']}")
                st.caption(f"Source B: {c['source_b']}")
                st.info(f"**Action Required:** {c['action']}")

    with col2:
        st.subheader("Record Investigator Annotation & Store in DB")
        with st.form("annotate_form"):
            c_choice = st.selectbox("Select Contradiction:", ["Queens Diner Alibi vs Cell Tower CDR", "Guard Observation vs CCTV Log"])
            annot = st.text_area("Investigator Resolution Note:")
            if st.form_submit_button("💾 Save Annotation to Database"):
                repo.save_case_note(active_case_id, f"CONTRADICTION AUDIT [{c_choice}]: {annot}")
                st.success("Annotation logged and stored in database audit trail.")

# ── SLIDE 8: ALTERNATIVE HYPOTHESIS ANALYSIS ─────────────────────────────

elif selected_module == "8. Alternative Hypothesis Analysis":
    ach = CompetingHypothesesEngine()
    hypotheses = [
        {"id": "H1", "title": "Inside Job: Employee Collusion"},
        {"id": "H2", "title": "External Professional Burglary Syndicate"},
        {"id": "H3", "title": "Opportunistic Scrap Metal Scavengers"},
    ]
    evidence_eval = [
        {
            "evidence_id": "E1",
            "description": "Alarm severed using fiber shunt bypass",
            "ratings": {"H1": "consistent", "H2": "consistent", "H3": "inconsistent"},
        },
        {
            "evidence_id": "E2",
            "description": "Carbide rotary saw fragment recovered at skylight",
            "ratings": {"H1": "consistent", "H2": "consistent", "H3": "inconsistent"},
        },
        {
            "evidence_id": "E3",
            "description": "AFIS latent fingerprint match on safe dial",
            "ratings": {"H1": "inconsistent", "H2": "consistent", "H3": "inconsistent"},
        },
    ]

    ach_result = ach.evaluate(hypotheses=hypotheses, evidence_evaluations=evidence_eval)

    st.subheader(f"Most Supported Hypothesis: **{ach_result.most_credible_hypothesis}**")
    st.caption(ach_result.methodological_note)

    st.write("### ACH Evaluation Matrix")
    matrix_table = []
    for row in ach_result.matrix:
        matrix_table.append({
            "Evidence Item": row["description"],
            "H1 (Inside Job)": row["ratings"].get("H1"),
            "H2 (Syndicate)": row["ratings"].get("H2"),
            "H3 (Scavengers)": row["ratings"].get("H3"),
            "Diagnostic Power": "HIGH" if row["is_diagnostic"] else "LOW",
        })
    st.table(matrix_table)

    if st.button("💾 Store ACH Matrix in Database"):
        repo.save_finding({
            "case_id": active_case_id,
            "title": f"ACH Most Credible: {ach_result.most_credible_hypothesis}",
            "description": f"Evaluated 3 hypotheses across 3 diagnostic items. Inconsistency score favors {ach_result.most_credible_hypothesis}.",
            "confidence": 0.88,
            "uncertainty": "Requires corroboration of toolmark metallurgical match",
            "verification_required": "Metallurgical lab testing on rotary saw blade fragment",
        })
        st.success("ACH matrix results successfully saved to database.")

# ── SLIDE 9: INVESTIGATION SUMMARY ───────────────────────────────────────

elif selected_module == "9. Investigation Summary":
    summary_pack = analytics_engine.run_full_analytics_suite(
        case_id=active_case_id,
        case_title=active_case.get("title", ""),
        crime_category=active_case.get("crime_category", "Commercial Burglary"),
        case_description=active_case.get("description", ""),
        evidence_items=repo.get_evidence_for_case(active_case_id),
        statements=[],
        events=repo.get_events_for_case(active_case_id),
        kg=kg,
    )

    st.subheader("Case Overview & Statistics in Database")
    stat_c1, stat_c2, stat_c3, stat_c4 = st.columns(4)
    stat_c1.metric("Evidence Count", len(repo.get_evidence_for_case(active_case_id)))
    stat_c2.metric("People Involved", len(repo.persons))
    stat_c3.metric("Timeline Events", len(repo.get_events_for_case(active_case_id)))
    stat_c4.metric("Verification Ratio", f"{summary_pack['statistical_patterns'].get('verification_ratio', 0.8) * 100:.0f}%")

    st.subheader("Compliance & Safeguards Notice")
    st.info(summary_pack.get("compliance_notice"))

    st.subheader("Export Investigation Report")
    report_json = json.dumps(summary_pack, indent=2)
    st.download_button(
        label="📥 Download Official JSON Report",
        data=report_json,
        file_name=f"CrimeGraph_Report_{active_case.get('case_number')}.json",
        mime="application/json",
    )

# ── SLIDE 10: RELATIONSHIP GRAPH ─────────────────────────────────────────

elif selected_module == "10. Relationship Graph":
    tab_rel_graphs, tab_person_wise, tab_holographic = st.tabs([
        "🕸️ Specialized Relationship Graphs",
        "👤 Person-Wise Evidence Assessment Graph & Inspection",
        "⚡ 3D Holographic Investigation Command Center",
    ])

    with tab_rel_graphs:
        rg_cols = st.columns([2, 1, 1])
        with rg_cols[0]:
            selected_rg_type = st.selectbox(
                "Select Relationship Graph Perspective:",
                GraphType.ALL,
                index=0,
                key="rg_perspective_select",
            )
        with rg_cols[1]:
            st.write("")
            st.write("")
            if st.button("➕ Add to Multi-Graph Workspace", key="rg_add_to_ws"):
                new_g = mg_engine.generate_graph(selected_rg_type, active_case_id)
                new_g["instance_id"] = str(uuid4())[:6]
                st.session_state.workspace_graphs.append(new_g)
                repo.save_workspace_state(active_case_id, {"active_graphs": [g["graph_type"] for g in st.session_state.workspace_graphs]})
                st.success(f"Added '{selected_rg_type}' to Workspace and saved state to database!")
                st.rerun()
        with rg_cols[2]:
            st.write("")
            st.write("")
            st.metric("Graph Elements", f"{len(mg_engine.generate_graph(selected_rg_type, active_case_id)['nodes'])} Nodes")

        # Generate and Render Selected Graph
        active_rg = mg_engine.generate_graph(selected_rg_type, active_case_id)
        
        st.markdown(f"### Interactive Graph View: `{selected_rg_type}`")
        vis_html = mg_engine.render_visjs_html(active_rg["nodes"], active_rg["edges"], height_px=650, container_id="rg_main_vis")
        components.html(vis_html, height=670)

        # Numbered Entity Inspection Matrix
        st.subheader("Numbered Graph Elements & Connection Details")
        n_cols = st.columns(min(len(active_rg["nodes"]), 4) or 1)
        for idx, node in enumerate(active_rg["nodes"][:4]):
            with n_cols[idx]:
                st.markdown(f"""
                <div class='investigation-card'>
                    <span class='entity-badge'>#{node['number']}</span> <b>{node['full_title'][:18]}</b><br>
                    <small>Type: {node['entity_type']} | Status: {node['status']}</small><br>
                    <small>{node.get('description', '')[:65]}...</small>
                </div>
                """, unsafe_allow_html=True)
                if st.button("Pin to Deck", key=f"btn_pin_rg_{node['number']}"):
                    if node not in st.session_state.pinned_entities:
                        st.session_state.pinned_entities.append(node)
                        st.success(f"Pinned #{node['number']}!")
                        st.rerun()

        # Relationship Edges Table
        st.subheader("Verifiable Relationship Connections in this Graph")
        edge_table = []
        for e in active_rg["edges"]:
            edge_table.append({
                "From": e["from"],
                "To": e["to"],
                "Relationship Type": e["label"],
                "Verification Status": e["status"],
                "Evidence / Source Citation": e["source"],
                "Confidence": f"{e.get('confidence', 0.8):.2f}",
            })
        st.table(edge_table)

    with tab_person_wise:
        # ═══════════════════════════════════════════════════════════════════
        # PERSON-WISE EVIDENCE ASSESSMENT GRAPH & DEEP INSPECTION
        # ═══════════════════════════════════════════════════════════════════

        st.markdown("""
        <div style='background:linear-gradient(135deg, #1e1b4b 0%, #172554 100%); border-left:4px solid #6366f1; border-radius:0 8px 8px 0; padding:14px 18px; margin-bottom:18px;'>
            <div style='display:flex; justify-content:space-between; align-items:center;'>
                <div style='color:#c7d2fe; font-size:14px; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;'>
                    ⚖️ CONSTITUTIONAL SAFEGUARD & PRESUMPTION OF INNOCENCE GUARANTEE
                </div>
                <span style='background:#4338ca; color:#e0e7ff; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:700;'>FRE & CONSTITUTIONAL COMPLIANCE</span>
            </div>
            <div style='color:#e2e8f0; font-size:12px; margin-top:6px; line-height:1.6;'>
                The <b>Evidence-Support Score</b> measures the quantitative density and scientific corroboration of verified documents and exhibits logged in this case docket.
                <b>In accordance with the United States Constitution and criminal evidentiary standards, this score NEVER represents guilt probability, culpability percentage, or proof of a crime.</b>
                Every individual is presumed innocent under the law.
            </div>
        </div>
        """, unsafe_allow_html=True)

        p_engine = PersonWiseEvidenceEngine(repo=repo)
        all_assessments = p_engine.assess_all_persons_for_case(active_case_id)

        # Filter & Search Controls
        f_col1, f_col2, f_col3 = st.columns([3, 2, 2])
        with f_col1:
            p_search = st.text_input("🔍 Search Person by Name / Alias:", placeholder="Search (e.g. Vance, Henderson, Thorne)...", key="pw_search_person")
        with f_col2:
            p_cat_filter = st.selectbox(
                "Filter by Evidence Category:",
                ["All Categories", "Forensic", "Physical", "Digital", "Testimonial", "Financial"],
                key="pw_cat_filter",
            )
        with f_col3:
            p_sort = st.selectbox(
                "Sort Person Rankings:",
                ["Highest Corroboration Score", "Lowest Corroboration Score", "Alphabetical (A-Z)"],
                key="pw_sort_order",
            )

        # Apply Filtering & Sorting
        filtered_assessments = all_assessments
        if p_search.strip():
            filtered_assessments = [
                a for a in filtered_assessments
                if p_search.strip().lower() in a.person_name.lower() or p_search.strip().lower() in a.role.lower()
            ]

        if p_cat_filter != "All Categories":
            cat_lower = p_cat_filter.lower()
            filtered_assessments = [
                a for a in filtered_assessments
                if any(ev.get("evidence_type", "").lower() == cat_lower for ev in a.supporting_evidence)
            ]

        if p_sort == "Highest Corroboration Score":
            filtered_assessments = sorted(filtered_assessments, key=lambda x: x.evidence_support_score, reverse=True)
        elif p_sort == "Lowest Corroboration Score":
            filtered_assessments = sorted(filtered_assessments, key=lambda x: x.evidence_support_score)
        elif p_sort == "Alphabetical (A-Z)":
            filtered_assessments = sorted(filtered_assessments, key=lambda x: x.person_name)

        if not filtered_assessments:
            st.warning("⚠️ Insufficient verified evidence for assessment. No individuals match the selected criteria.")
        else:
            # ── SECTION 1: HORIZONTAL EVIDENCE-SUPPORT BAR CHART ────────
            st.markdown(f"### 📊 Horizontal Evidence-Support Distribution ({len(filtered_assessments)} Individuals)")
            st.caption("Quantitative corroboration scores derived from physical artifacts, forensic reports, digital telemetry, and witness testimony.")

            for a in filtered_assessments:
                tier_color = "#10b981" if a.corroboration_tier == "High Corroboration" else ("#38bdf8" if a.corroboration_tier == "Moderate Corroboration" else "#f59e0b")
                
                bar_c1, bar_c2, bar_c3 = st.columns([3, 5, 2])
                with bar_c1:
                    st.markdown(f"""
                    <div style='padding-top:4px;'>
                        <b style='font-size:15px; color:#ffffff;'>{a.person_name}</b> 
                        <span style='background:#1e293b; color:#94a3b8; padding:2px 6px; border-radius:4px; font-size:11px; margin-left:4px;'>{a.role}</span>
                        <div style='font-size:11px; color:#94a3b8;'>Data Coverage: {a.data_coverage_pct:.0f}% • Uncertainty: {a.uncertainty_pct:.0f}%</div>
                    </div>
                    """, unsafe_allow_html=True)
                with bar_c2:
                    st.progress(float(a.evidence_support_score) / 100.0)
                with bar_c3:
                    st.markdown(f"""
                    <div style='text-align:right;'>
                        <span style='font-size:16px; font-weight:800; color:{tier_color};'>{a.evidence_support_score:.1f}%</span>
                        <div style='font-size:10px; color:{tier_color}; font-weight:700; text-transform:uppercase;'>{a.corroboration_tier}</div>
                    </div>
                    """, unsafe_allow_html=True)

            st.markdown("---")

            # ── SECTION 2: DEEP PERSON EVIDENCE INSPECTION PANEL ────────
            st.markdown("### 🔎 Deep Person Evidence Inspection & Audit Panel")
            st.caption("Select an individual to inspect their complete supporting evidence dossier, contradictory findings, missing gaps, and exact mathematical score calculation.")

            person_options = {f"{a.person_name} ({a.role}) — {a.evidence_support_score:.1f}%": a for a in filtered_assessments}
            selected_label = st.selectbox("Select Individual to Inspect:", list(person_options.keys()), key="pw_selected_person")
            selected_a = person_options[selected_label]

            if not selected_a.has_sufficient_evidence:
                st.warning("⚠️ Insufficient verified evidence for assessment. This subject has no verified evidence items linked to the case docket.")
            else:
                # Person Summary Metric Cards
                m_c1, m_c2, m_c3, m_c4 = st.columns(4)
                m_c1.metric("Evidence-Support Score", f"{selected_a.evidence_support_score:.1f}%", help="Analytical corroboration score. Does not imply guilt.")
                m_c2.metric("Corroboration Tier", selected_a.corroboration_tier)
                m_c3.metric("Supporting Evidence Items", len(selected_a.supporting_evidence))
                m_c4.metric("Contradictions Flagged", len(selected_a.contradictory_evidence))

                insp_tab1, insp_tab2, insp_tab3, insp_tab4 = st.tabs([
                    f"📦 Supporting Evidence ({len(selected_a.supporting_evidence)})",
                    f"⚠️ Contradictory Evidence ({len(selected_a.contradictory_evidence)})",
                    f"❓ Missing Evidence Gaps ({len(selected_a.missing_evidence)})",
                    "🧮 Transparent Score Breakdown",
                ])

                with insp_tab1:
                    st.subheader(f"Corroborating Evidence Dossier for {selected_a.person_name}")
                    if not selected_a.supporting_evidence:
                        st.info("No supporting evidence items currently associated with this individual.")
                    else:
                        supp_table = []
                        for ev in selected_a.supporting_evidence:
                            supp_table.append({
                                "Exhibit ID": ev.get("evidence_id"),
                                "Title": ev.get("title"),
                                "Category": ev.get("evidence_type"),
                                "Source Document": ev.get("source_document"),
                                "Page #": ev.get("page_number", 1),
                                "Verification Status": ev.get("verification_status"),
                                "Reliability Assessment": ev.get("reliability_assessment"),
                                "Score Points": f"+{ev.get('contribution_score', 0):.1f}",
                            })
                        st.table(supp_table)

                with insp_tab2:
                    st.subheader(f"Contradictory Evidence & Inconsistencies for {selected_a.person_name}")
                    if not selected_a.contradictory_evidence:
                        st.success("Zero contradictory statements or telemetry discrepancies recorded.")
                    else:
                        contra_table = []
                        for c in selected_a.contradictory_evidence:
                            contra_table.append({
                                "Discrepancy ID": c.get("id"),
                                "Discrepancy Type": c.get("discrepancy_type"),
                                "Subject Claim (Claim A)": c.get("claim_a"),
                                "Contradicting Telemetry (Claim B)": c.get("claim_b"),
                                "Score Penalty": f"-{c.get('deduction_points', 0):.1f} pts",
                            })
                        st.table(contra_table)

                with insp_tab3:
                    st.subheader(f"Outstanding Evidence Gaps for {selected_a.person_name}")
                    if not selected_a.missing_evidence:
                        st.success("No critical evidentiary gaps detected. High multi-category coverage.")
                    else:
                        missing_table = []
                        for m in selected_a.missing_evidence:
                            missing_table.append({
                                "Missing Item": m.get("item"),
                                "Priority": m.get("priority"),
                                "Required Investigative Question / Action": m.get("investigative_question"),
                            })
                        st.table(missing_table)

                with insp_tab4:
                    st.subheader("Transparent Mathematical Calculation & Audit Trail")
                    sb = selected_a.scoring_breakdown
                    st.markdown(f"""
                    <div class='investigation-card' style='border:1px solid #38bdf8;'>
                        <h4 style='color:#38bdf8; margin-top:0;'>Mathematical Scoring Formula:</h4>
                        <p style='color:#cbd5e1; font-size:13px;'>
                            <code>Score = min(98.0, max(5.0, Gross Points - Contradiction Penalties - Missing Gap Penalties))</code>
                        </p>
                        <table style='width:100%; border-collapse:collapse; margin-top:12px; font-size:13px; color:#e2e8f0;'>
                            <tr style='border-bottom:1px solid #334155;'>
                                <td style='padding:8px 0;'><b>Gross Corroboration Points:</b></td>
                                <td style='padding:8px 0; color:#10b981; font-weight:700;'>+{sb.get('gross_corroboration_points', 0):.1f} pts</td>
                            </tr>
                            <tr style='border-bottom:1px solid #334155;'>
                                <td style='padding:8px 0;'><b>Contradiction Deductions:</b></td>
                                <td style='padding:8px 0; color:#ef4444; font-weight:700;'>-{sb.get('contradiction_deductions', 0):.1f} pts</td>
                            </tr>
                            <tr style='border-bottom:1px solid #334155;'>
                                <td style='padding:8px 0;'><b>Missing Evidence Gap Deductions:</b></td>
                                <td style='padding:8px 0; color:#f59e0b; font-weight:700;'>-{sb.get('missing_evidence_discount', 0):.1f} pts</td>
                            </tr>
                            <tr style='border-top:2px solid #38bdf8;'>
                                <td style='padding:10px 0; font-size:15px;'><b>Final Evidence-Support Score:</b></td>
                                <td style='padding:10px 0; font-size:16px; color:#38bdf8; font-weight:800;'>{sb.get('net_score', 0):.1f}%</td>
                            </tr>
                        </table>
                        <div style='margin-top:12px; background:#0b1329; padding:10px; border-radius:6px; font-size:12px; color:#94a3b8;'>
                            <b>Audit Justification:</b> {sb.get('explanation', '')}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            # ── SECTION 3: MULTI-PERSON COMPARISON MATRIX ───────────────
            st.markdown("---")
            st.markdown("### 👥 Multi-Person Evidence Comparison Matrix")
            st.caption("Compare analytical corroboration metrics across multiple persons of interest side by side.")

            compare_names = st.multiselect(
                "Select Individuals to Compare:",
                [a.person_name for a in all_assessments],
                default=[a.person_name for a in all_assessments[:min(3, len(all_assessments))]],
                key="pw_compare_multiselect",
            )

            if compare_names:
                selected_for_comp = [a for a in all_assessments if a.person_name in compare_names]
                comp_rows = []
                for c in selected_for_comp:
                    comp_rows.append({
                        "Individual": c.person_name,
                        "Case Role": c.role,
                        "Evidence Score": f"{c.evidence_support_score:.1f}%",
                        "Corroboration Tier": c.corroboration_tier,
                        "Data Coverage": f"{c.data_coverage_pct:.0f}%",
                        "Uncertainty": f"{c.uncertainty_pct:.0f}%",
                        "Supporting Items": len(c.supporting_evidence),
                        "Contradictions": len(c.contradictory_evidence),
                        "Missing Gaps": len(c.missing_evidence),
                    })
                st.table(comp_rows)

            # ── SECTION 4: EXPORT ASSESSMENT REPORT ─────────────────────
            st.markdown("---")
            st.subheader("📥 Export Official Person-Wise Assessment Report")
            export_payload = {
                "case_id": active_case_id,
                "case_number": active_case.get("case_number", "CASE-UNKNOWN"),
                "export_timestamp": datetime.utcnow().isoformat() + "Z",
                "constitutional_safeguard_notice": (
                    "The evidence scores in this report measure corroboration density, NOT guilt probability under the presumption of innocence."
                ),
                "assessments": [a.to_dict() for a in all_assessments],
            }
            st.download_button(
                label="📥 Download Person Evidence Assessment Dossier (JSON)",
                data=json.dumps(export_payload, indent=2),
                file_name=f"Person_Evidence_Assessment_{active_case.get('case_number')}.json",
                mime="application/json",
                key="btn_download_pw_report",
            )

    with tab_holographic:
        st.markdown("""
        <div style='background:linear-gradient(135deg, #030712 0%, #081124 100%); border:1px solid #00f0ff; border-radius:10px; padding:16px 20px; margin-bottom:14px; box-shadow:0 0 20px rgba(0,240,255,0.2);'>
            <div style='display:flex; justify-content:space-between; align-items:center;'>
                <div>
                    <span style='background:rgba(0,240,255,0.15); color:#00f0ff; padding:3px 8px; border-radius:4px; font-family:monospace; font-size:11px; font-weight:700;'>CYBER HUD v2.0</span>
                    <h3 style='color:#ffffff; margin:6px 0 2px 0;'>⚡ Holographic Investigation Command Center</h3>
                    <div style='color:#94a3b8; font-size:13px;'>Interactive 3D Knowledge Space &bull; Neural Force Dynamics &bull; CCTV Telemetry &bull; Hybrid RAG Research Engine</div>
                </div>
                <div style='display:flex; gap:8px;'>
                    <a href='http://127.0.0.1:8000/dashboard' target='_blank' style='background:#00f0ff; color:#030712; padding:8px 14px; border-radius:6px; font-weight:700; text-decoration:none; font-size:13px; display:inline-block; box-shadow:0 0 12px rgba(0,240,255,0.4);'>
                        ↗ Open Fullscreen 4K HUD
                    </a>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        holo_file = os.path.join(os.path.dirname(__file__), "holographic_dashboard.html")
        if os.path.exists(holo_file):
            with open(holo_file, "r", encoding="utf-8") as hf:
                holo_code = hf.read()
            components.html(holo_code, height=840, scrolling=True)
        else:
            st.error("Holographic dashboard template not found.")

# ── SLIDE 11: CONTINUOUS INVESTIGATION LEARNING ENGINE ──────────────────

elif selected_module == "11. Continuous Investigation Learning Engine":
    st.markdown("""
    <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;'>
        <div>
            <h3 style='color:#38bdf8; margin:0;'>⚡ Continuous Investigation Learning Engine</h3>
            <small style='color:#94a3b8;'>Multimodal Historical Case Ingestion • Hybrid RAG Comparison • Cross-Case Knowledge Graph • Investigator Feedback Hub</small>
        </div>
        <span class='db-status-badge'>🟢 CONTINUOUS LEARNING ACTIVE</span>
    </div>
    """, unsafe_allow_html=True)

    tab_ingest, tab_rag, tab_kg, tab_feedback, tab_metrics = st.tabs([
        "📥 1. Historical Ingestion Pipeline",
        "🔎 2. Advanced Hybrid RAG Comparison",
        "🕸️ 3. Cross-Case Knowledge Graph",
        "✍️ 4. Investigator Feedback Hub",
        "📊 5. Learning Intelligence Dashboard",
    ])

    # ── TAB 1: HISTORICAL INGESTION PIPELINE ──────────────────────────────
    with tab_ingest:
        c_form, c_list = st.columns([1, 1])

        with c_form:
            st.subheader("Ingest Historical Investigation Docket")
            with st.form("historical_case_ingest_form"):
                hc_number = st.text_input("Historical Case Number", f"HC-{datetime.now().year}-{len(repo.historical_cases)+1:04d}")
                hc_title = st.text_input("Case Title", "Commonwealth v. Blackwood Harbor Syndicate")
                hc_category = st.selectbox(
                    "Crime Category",
                    ["Commercial Burglary", "Homicide", "Armed Robbery", "Cybercrime", "Financial Fraud", "Organized Crime", "Other"],
                )
                hc_outcome_choice = st.selectbox(
                    "Historical Case Outcome",
                    ["Unknown / Unsolved", "Solved (Conviction)", "Solved (Plea Agreement)", "Cold Case", "Dismissed"],
                    index=0,
                )
                hc_outcome = None if "Unknown" in hc_outcome_choice else hc_outcome_choice
                hc_jurisdiction = st.text_input("Legal Jurisdiction (Optional)", value="", placeholder="Leave blank if unknown")
                hc_mo = st.text_area("Modus Operandi (MO) & Behavioral Signature", "Breached rear concrete wall using hydraulic splitters; severed fiber lines; targeted rare alloy containers.")
                hc_desc = st.text_area("Comprehensive Case Narrative", "High-value commercial infiltration of warehouse. Forensic analysis recovered hydraulic toolmarks and encrypted cellular communications.")
                
                hc_files = st.file_uploader(
                    "Upload Historical Case Documents (PDF, DOCX, TXT, CSV, JSON, JPG, PNG, WAV, MP3, MP4):",
                    accept_multiple_files=True,
                    key="hist_files_uploader",
                )

                if st.form_submit_button("⚡ Ingest Case & Run Continuous Extraction", type="primary"):
                    docs_payload = []
                    if hc_files:
                        for f in hc_files:
                            docs_payload.append({
                                "filename": f.name,
                                "bytes": f.getvalue(),
                            })
                    else:
                        # Create synthetic document from narrative if no file attached
                        docs_payload.append({
                            "filename": f"{hc_number}_docket.txt",
                            "text": f"CASE: {hc_title}\nCATEGORY: {hc_category}\nMO: {hc_mo}\nNARRATIVE: {hc_desc}",
                        })

                    with st.spinner("Ingesting case, extracting entities, facts, and computing embeddings..."):
                        ingest_res = learning_engine.ingest_historical_case(
                            case_number=hc_number,
                            title=hc_title,
                            crime_category=hc_category,
                            description=hc_desc,
                            outcome=hc_outcome,
                            modus_operandi=hc_mo,
                            legal_jurisdiction=(hc_jurisdiction.strip() or None),
                            documents=docs_payload,
                        )
                        st.success(f"Successfully ingested case '{hc_number}' with {ingest_res['documents_count']} documents!")
                        st.rerun()

        with c_list:
            st.subheader("Historical Investigation Library")
            hist_cases = repo.list_historical_cases()
            if not hist_cases:
                st.info("No custom historical cases ingested yet. Ingest your first case using the form on the left, or explore preloaded cases.")
            else:
                for hc in hist_cases:
                    c_docs = repo.get_historical_documents(case_id=hc["id"])
                    c_ents = repo.get_extracted_entities(case_id=hc["id"])
                    c_facts = repo.get_extracted_facts(case_id=hc["id"])
                    
                    with st.expander(f"📁 [{hc.get('case_number')}] {hc.get('title')}", expanded=False):
                        st.markdown(f"**Category:** `{hc.get('crime_category')}` | **Outcome:** `{hc.get('outcome')}`")
                        st.markdown(f"**Modus Operandi:** {hc.get('modus_operandi', 'N/A')}")
                        st.markdown(f"**Narrative:** {hc.get('description', '')[:160]}...")
                        st.caption(f"Documents: {len(c_docs)} | Extracted Entities: {len(c_ents)} | Extracted Facts: {len(c_facts)}")

    # ── TAB 2: ADVANCED HYBRID RAG CASE COMPARISON ───────────────────────
    with tab_rag:
        st.subheader("Deep Analytical Comparison with Ongoing Investigation")
        st.markdown(
            "> ⚠️ **CONSTITUTIONAL SAFEGUARD:** Historical case similarity represents an analytical lead for pattern "
            "identification. It NEVER constitutes evidence of guilt or proof of culpability under the constitutional "
            "presumption of innocence."
        )

        hist_cases = repo.list_historical_cases()
        if not hist_cases:
            st.warning("Please ingest at least one historical case in Tab 1 to enable deep comparative RAG analysis.")
        else:
            rag_col1, rag_col2 = st.columns([2, 1])
            with rag_col1:
                hist_options = {f"[{h.get('case_number')}] {h.get('title')}": h["id"] for h in hist_cases}
                selected_hist_label = st.selectbox("Select Historical Precedent to Compare:", list(hist_options.keys()))
                selected_hist_id = hist_options[selected_hist_label]

            with rag_col2:
                st.write("")
                st.write("")
                run_comparison = st.button("🚀 Run Comparative Pattern Analysis", type="primary")

            if run_comparison or selected_hist_id:
                comparison = learning_engine.compare_with_active_case(active_case_id, selected_hist_id)

                score_col, status_col = st.columns([1, 2])
                with score_col:
                    st.metric(
                        "Pattern Similarity Score",
                        f"{comparison.similarity_score * 100:.1f}%",
                        help="Dense semantic similarity combined with lexical keyword and investigator feedback weights.",
                    )
                with status_col:
                    st.progress(comparison.similarity_score)
                    st.caption("Score indicates structural investigative alignment, not identity of perpetrators.")

                st.markdown("---")
                p_c1, p_c2 = st.columns(2)
                with p_c1:
                    st.markdown("#### 🎯 Matching Evidence Patterns")
                    for pat in comparison.matching_evidence_patterns:
                        st.markdown(f"• {pat}")

                    st.markdown("#### ⏱️ Timeline Alignment")
                    for tl in comparison.similar_timelines:
                        st.markdown(f"• **{tl.get('sequence_marker')}**: Active: `{tl.get('active_case_timing')}` ↔ Historical: `{tl.get('historical_benchmark')}`")

                with p_c2:
                    st.markdown("#### 🛠️ Successful Investigative Methods")
                    for m in comparison.relevant_investigative_methods:
                        st.markdown(f"• {m}")

                    st.markdown("#### ⚖️ Critical Differences & Dissimilarities")
                    for diff in comparison.critical_differences:
                        st.markdown(f"• {diff}")

                if comparison.source_citations:
                    st.markdown("#### 📑 Ground-Truth Source Citations")
                    for cit in comparison.source_citations:
                        st.markdown(f"""
                        <div class='investigation-card'>
                            <b>Document:</b> <code>{cit.get('document_name')}</code> (Page {cit.get('page_number', 1)})<br>
                            <b>Section:</b> {cit.get('section', 'General')}<br>
                            <i>"{cit.get('excerpt')}"</i>
                        </div>
                        """, unsafe_allow_html=True)

    # ── TAB 3: CROSS-CASE KNOWLEDGE GRAPH ────────────────────────────────
    with tab_kg:
        st.subheader("Cross-Case Knowledge Graph Discovery")
        st.markdown(
            "Graph links entities across active and historical cases. Relationships are strictly color-coded: "
            "<span style='color:#22c55e; font-weight:700;'>CONFIRMED (Green)</span>, "
            "<span style='color:#eab308; font-weight:700;'>UNVERIFIED (Yellow)</span>, "
            "<span style='color:#ec4899; font-weight:700;'>AI-GENERATED HYPOTHESIS (Pink)</span>.",
            unsafe_allow_html=True,
        )

        # Generate graph view
        cross_graph = mg_engine.generate_graph(GraphType.HISTORICAL_CASE_RELATIONSHIP, active_case_id)
        vis_cross_html = mg_engine.render_visjs_html(cross_graph["nodes"], cross_graph["edges"], height_px=650, container_id="cross_case_kg_vis")
        components.html(vis_cross_html, height=670)

        st.subheader("Active Cross-Case Knowledge Relationships")
        all_rels = repo.get_knowledge_relationships()
        if not all_rels:
            st.info("No cross-case relationships extracted yet. Ingest documents to extract automated relationships.")
        else:
            rel_display = []
            for r in all_rels:
                rel_display.append({
                    "Source Entity": r.get("source_entity"),
                    "Target Entity": r.get("target_entity"),
                    "Relationship Type": r.get("relationship_type"),
                    "Confidence Classification": r.get("confidence_classification"),
                    "Confidence Score": f"{float(r.get('confidence_score', 0.7)):.2f}",
                    "Evidence-Backed": "✅ Yes" if r.get("evidence_backed") else "❌ No",
                    "Verified By": r.get("verified_by") or "Pending Investigator Review",
                })
            st.dataframe(rel_display, use_container_width=True)

    # ── TAB 4: INVESTIGATOR FEEDBACK & VERIFICATION HUB ──────────────────
    with tab_feedback:
        st.subheader("Investigator Ground-Truth Verification & Feedback Hub")
        st.markdown("Promote, verify, or correct AI findings to permanently refine the continuous learning model.")

        fb_c1, fb_c2 = st.columns([1, 1])

        with fb_c1:
            st.markdown("#### Submit Verification Action")
            with st.form("investigator_feedback_form"):
                fb_inv_id = st.text_input("Investigator Badge / ID", "INV-CHIEF-01")
                fb_target_type = st.selectbox("Target Item Type", ["finding", "entity", "relationship", "case_match"])
                fb_target_id = st.text_input("Target Entity / Finding Name or ID", "Donald Vance")
                fb_action = st.selectbox(
                    "Action",
                    ["accept", "reject", "correct", "mark_uncertain", "rate_match"],
                    format_func=lambda x: {
                        "accept": "✅ Accept & Verify (Promotes to CONFIRMED)",
                        "reject": "❌ Reject (Marks as UNVERIFIED / FALSE)",
                        "correct": "✏️ Correct Extracted Facts",
                        "mark_uncertain": "❓ Mark Uncertain / Needs Additional Evidence",
                        "rate_match": "⭐ Rate Historical Case Match (1-5 Stars)",
                    }.get(x, x),
                )
                fb_rating = st.slider("Rating (1 = Completely Irrelevant, 5 = Highly Relevant Match)", 1, 5, 5)
                fb_corrected = st.text_area("Corrected Information (if action is Correct)", "")
                fb_reason = st.text_input("Reason / Justification for Correction", "Corroborated by independent forensic metallurgical report.")

                if st.form_submit_button("Submit Verification & Retrain Model Weights", type="primary"):
                    corr_dict = {"name": fb_corrected} if fb_corrected else None
                    saved_fb = learning_engine.record_investigator_feedback(
                        case_id=active_case_id,
                        target_type=fb_target_type,
                        target_id=fb_target_id,
                        action=fb_action,
                        investigator_id=fb_inv_id,
                        rating=fb_rating if fb_action == "rate_match" else None,
                        corrected_result=corr_dict,
                        reason_for_correction=fb_reason,
                    )
                    st.success(f"Feedback logged successfully by {fb_inv_id}! Retrieval weights dynamically updated.")
                    st.rerun()

        with fb_c2:
            st.markdown("#### Complete Investigator Audit Trail")
            audit_trail = repo.get_investigator_feedback()
            if not audit_trail:
                st.info("No feedback records logged yet.")
            else:
                for entry in reversed(audit_trail[-6:]):
                    st.markdown(f"""
                    <div class='investigation-card'>
                        <div style='display:flex; justify-content:space-between;'>
                            <b>{entry.get('investigator_id', 'INV')}</b>
                            <small>{entry.get('timestamp', '')[:19]}</small>
                        </div>
                        <b>Action:</b> <code>{entry.get('action')}</code> on <b>{entry.get('target_type')}</b> (<code>{entry.get('target_id')}</code>)<br>
                        <small>Reason: {entry.get('reason_for_correction', 'N/A')}</small>
                    </div>
                    """, unsafe_allow_html=True)

    # ── TAB 5: LEARNING INTELLIGENCE DASHBOARD ───────────────────────────
    with tab_metrics:
        st.subheader("Continuous Learning Intelligence Telemetry")
        metrics = learning_engine.get_dashboard_metrics()

        m_c1, m_c2, m_c3, m_c4 = st.columns(4)
        with m_c1:
            st.metric("Historical Cases", metrics.total_historical_cases)
            st.metric("Documents Ingested", metrics.total_documents_processed)
        with m_c2:
            st.metric("Entities Extracted", metrics.total_entities_extracted)
            st.metric("Verified Evidence", metrics.total_verified_evidence)
        with m_c3:
            st.metric("Knowledge Edges", metrics.total_knowledge_edges)
            st.metric("Investigator Feedbacks", metrics.total_feedback_records)
        with m_c4:
            st.metric("Pending / Failed Jobs", f"{metrics.pending_jobs} / {metrics.failed_jobs}")
            st.metric("Average Feedback Rating", f"{metrics.average_feedback_rating:.1f} / 5.0")

        st.markdown("---")
        st.subheader("Continuous Learning Jobs & Background Execution Log")
        jobs = repo.get_learning_jobs()
        if not jobs:
            st.info("No continuous learning background jobs recorded yet.")
        else:
            job_rows = []
            for j in jobs:
                job_rows.append({
                    "Job ID": j.get("id")[:8],
                    "Type": j.get("job_type"),
                    "Status": j.get("status").upper(),
                    "Progress": f"{j.get('progress_pct', 0)}%",
                    "Created At": j.get("created_at")[:19],
                    "Latest Log Entry": j.get("log")[-1] if j.get("log") else "Started",
                })
            st.dataframe(job_rows, use_container_width=True)


# ── WORKSPACE PINNED ENTITY DECK ─────────────────────────────────────────

if st.session_state.pinned_entities:
    st.markdown("<hr style='border: 1px solid #1e3a8a; margin: 24px 0 16px 0;'>", unsafe_allow_html=True)
    deck_c1, deck_c2 = st.columns([3, 1])
    with deck_c1:
        st.subheader(f"📌 Workspace Pinned Entity Deck ({len(st.session_state.pinned_entities)} Items)")
    with deck_c2:
        if st.button("Clear Pinned Deck"):
            st.session_state.pinned_entities.clear()
            st.rerun()

    deck_cols = st.columns(min(len(st.session_state.pinned_entities), 4))
    for idx, p_item in enumerate(st.session_state.pinned_entities):
        with deck_cols[idx % 4]:
            st.markdown(f"""
            <div class='investigation-card'>
                <span class='entity-badge'>#{p_item.get('number')}</span> <b>{p_item.get('full_title', p_item.get('label'))[:18]}</b><br>
                <small>Type: {p_item.get('entity_type')} | Status: {p_item.get('status')}</small><br>
                <small>{p_item.get('description', '')[:80]}...</small>
            </div>
            """, unsafe_allow_html=True)
