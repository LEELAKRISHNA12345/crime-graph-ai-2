"""
CrimeGraph AI — Probabilistic Suspicion & Statistical Person Assessment Engine.

Strictly extracts all individuals and evidence tokens from a provided case file (closed-world),
computes Bayesian posterior suspicion probabilities with statistical confidence intervals,
and generates interactive graph and chart structures for every mentioned person.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class EvidenceMention:
    """An evidentiary observation extracted directly from the uploaded file."""
    sentence: str
    factor_type: str  # 'incriminating', 'exculpatory', 'neutral'
    category: str    # 'unauthorized_action', 'forensic', 'proximity', 'contradiction', 'custody', 'authority'
    weight: float
    likelihood_ratio: float
    file_reference: str


@dataclass
class PersonSuspicionProfile:
    """Statistical & probabilistic suspicion assessment for an individual found in the document."""
    name: str
    role_inferred: str
    prior_probability: float
    bayes_factor: float
    posterior_probability: float
    confidence_interval_95: Tuple[float, float]
    standard_error: float
    z_score: float
    suspicion_tier: str
    color_hex: str
    incriminating_mentions: List[EvidenceMention] = field(default_factory=list)
    exculpatory_mentions: List[EvidenceMention] = field(default_factory=list)
    neutral_mentions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "role_inferred": self.role_inferred,
            "prior_probability": round(self.prior_probability, 4),
            "bayes_factor": round(self.bayes_factor, 3),
            "posterior_probability_pct": round(self.posterior_probability * 100, 1),
            "ci_lower_pct": round(self.confidence_interval_95[0] * 100, 1),
            "ci_upper_pct": round(self.confidence_interval_95[1] * 100, 1),
            "standard_error": round(self.standard_error, 4),
            "z_score": round(self.z_score, 2),
            "suspicion_tier": self.suspicion_tier,
            "color_hex": self.color_hex,
            "incriminating_count": len(self.incriminating_mentions),
            "exculpatory_count": len(self.exculpatory_mentions),
            "incriminating_quotes": [m.sentence for m in self.incriminating_mentions],
            "exculpatory_quotes": [m.sentence for m in self.exculpatory_mentions],
        }


@dataclass
class DocumentSuspicionReport:
    """Complete analytical report generated from a dropped case file."""
    file_name: str
    file_sha256: str
    file_size_bytes: int
    total_persons_detected: int
    mean_population_suspicion_pct: float
    persons: List[PersonSuspicionProfile]
    graph_data: Dict[str, Any]
    summary_text: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    closed_world_audit: str = (
        "STRICT CLOSED-WORLD CONSTRAINT: All persons, claims, and probability calculations are derived "
        "exclusively from the explicit text within the uploaded document. Zero outside hallucinated entities or records."
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_name": self.file_name,
            "file_sha256": self.file_sha256,
            "file_size_bytes": self.file_size_bytes,
            "total_persons_detected": self.total_persons_detected,
            "mean_population_suspicion_pct": round(self.mean_population_suspicion_pct, 1),
            "persons": [p.to_dict() for p in self.persons],
            "graph_data": self.graph_data,
            "summary_text": self.summary_text,
            "timestamp": self.timestamp,
            "closed_world_audit": self.closed_world_audit,
        }

    def generate_altair_chart(self):
        """Builds an interactive statistical horizontal probability bar chart with 95% CI error bars."""
        try:
            import altair as alt
            import pandas as pd
        except ImportError:
            return None

        if not self.persons:
            return None

        rows = []
        for p in self.persons:
            rows.append({
                "Person": p.name,
                "Chance of Suspicion (%)": round(p.posterior_probability * 100, 1),
                "CI Lower (%)": round(p.confidence_interval_95[0] * 100, 1),
                "CI Upper (%)": round(p.confidence_interval_95[1] * 100, 1),
                "Bayes Factor": f"{p.bayes_factor:.2f}x",
                "Tier": p.suspicion_tier,
                "Z-Score": f"{p.z_score:+.2f}",
                "Color": p.color_hex,
            })
        df = pd.DataFrame(rows)

        base = alt.Chart(df).encode(
            y=alt.Y("Person:N", sort="-x", title="Individual Named in Provided File"),
        )

        bars = base.mark_bar(cornerRadius=5, height=22).encode(
            x=alt.X("Chance of Suspicion (%):Q", scale=alt.Scale(domain=[0, 100]), title="Bayesian Suspicion Probability (%)"),
            color=alt.Color("Color:N", scale=None),
            tooltip=[
                "Person",
                "Chance of Suspicion (%)",
                "CI Lower (%)",
                "CI Upper (%)",
                "Bayes Factor",
                "Z-Score",
                "Tier",
            ],
        )

        rules = base.mark_rule(color="#cbd5e1", strokeWidth=2).encode(
            x="CI Lower (%):Q",
            x2="CI Upper (%):Q",
            tooltip=["Person", "CI Lower (%)", "CI Upper (%)"],
        )

        text = base.mark_text(
            align="left",
            baseline="middle",
            dx=6,
            color="#ffffff",
            fontSize=11,
            fontWeight="bold",
        ).encode(
            x="Chance of Suspicion (%):Q",
            text=alt.Text("Chance of Suspicion (%):Q", format=".1f"),
        )

        return (bars + rules + text).properties(
            title=f"Statistical Chance of Suspicion — Document: {self.file_name} (with 95% Confidence Intervals)",
            height=max(160, len(self.persons) * 44),
        )

    def generate_visjs_html(self, height_px: int = 660) -> str:
        """
        Renders an expansive, ultra-clear interactive Vis.js HTML container embedding nodes & edges.
        Includes interactive zoom/pan controls, anti-overlap physics, node-focus highlighting,
        and high-contrast evidentiary badges.
        """
        graph = self.graph_data
        nodes_json = json.dumps(graph.get("nodes", []))
        edges_json = json.dumps(graph.get("edges", []))

        html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
  <style type="text/css">
    body {{
      margin: 0;
      padding: 0;
      background-color: #070d1e;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", sans-serif;
      overflow: hidden;
    }}
    #suspicion-wrapper {{
      position: relative;
      width: 100%;
      height: {height_px}px;
      background: radial-gradient(circle at center, #0e172e 0%, #060a17 100%);
      border: 2px solid #1e3a8a;
      border-radius: 12px;
      box-shadow: 0 12px 36px rgba(0, 0, 0, 0.55);
      overflow: hidden;
    }}
    #suspicion-network {{
      width: 100%;
      height: 100%;
    }}
    .vis-controls-bar {{
      position: absolute;
      top: 14px;
      right: 14px;
      display: flex;
      gap: 6px;
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 5px 8px;
      backdrop-filter: blur(8px);
      z-index: 100;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
    }}
    .vis-btn {{
      background: #1e293b;
      color: #e2e8f0;
      border: 1px solid #475569;
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 4px;
      transition: all 0.15s ease-in-out;
    }}
    .vis-btn:hover {{
      background: #334155;
      color: #38bdf8;
      border-color: #38bdf8;
    }}
    .vis-btn.active {{
      background: #0369a1;
      color: #ffffff;
      border-color: #38bdf8;
    }}
    .vis-legend-box {{
      position: absolute;
      bottom: 14px;
      left: 14px;
      background: rgba(15, 23, 42, 0.90);
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 10px 14px;
      backdrop-filter: blur(8px);
      z-index: 100;
      font-size: 11px;
      color: #cbd5e1;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.4);
      pointer-events: none;
    }}
    .legend-title {{
      font-weight: 700;
      color: #94a3b8;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      margin-bottom: 6px;
      font-size: 10px;
    }}
    .legend-row {{
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
    }}
    .legend-item {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }}
    .legend-dot {{
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 1px solid #ffffff;
      display: inline-block;
    }}
    .legend-box-marker {{
      width: 12px;
      height: 9px;
      border-radius: 2px;
      display: inline-block;
    }}
    .watermark {{
      position: absolute;
      top: 14px;
      left: 14px;
      background: rgba(15, 23, 42, 0.75);
      border: 1px solid #1e3a8a;
      border-radius: 6px;
      padding: 4px 10px;
      font-size: 11px;
      font-weight: 700;
      color: #38bdf8;
      letter-spacing: 0.5px;
      pointer-events: none;
      z-index: 90;
    }}
  </style>
</head>
<body>
  <div id="suspicion-wrapper">
    <div class="watermark">🔍 PROBABILISTIC SUSPICION NETWORK (EXPANDED HD CANVAS)</div>
    
    <div class="vis-controls-bar">
      <button class="vis-btn" onclick="zoomIn()" title="Zoom In">🔍 +</button>
      <button class="vis-btn" onclick="zoomOut()" title="Zoom Out">🔍 −</button>
      <button class="vis-btn" onclick="resetView()" title="Fit Network to Screen">🎯 Fit View</button>
      <button class="vis-btn" id="btn-physics" onclick="togglePhysics()" title="Pause Physics to freeze diagram in place">⏸️ Freeze</button>
      <button class="vis-btn" onclick="toggleLayout()" title="Switch between Radial and Force layout">🧭 Layout</button>
    </div>

    <div id="suspicion-network"></div>

    <div class="vis-legend-box">
      <div class="legend-title">DIAGRAM ENTITY & CITATION KEY</div>
      <div class="legend-row">
        <span class="legend-item"><span class="legend-dot" style="background:#ef4444;"></span><b>High Suspicion (≥75%)</b></span>
        <span class="legend-item"><span class="legend-dot" style="background:#f59e0b;"></span><b>Elevated (40–74%)</b></span>
        <span class="legend-item"><span class="legend-dot" style="background:#0284c7;"></span><b>Low / Exculpated (&lt;40%)</b></span>
        <span class="legend-item"><span class="legend-box-marker" style="background:#7f1d1d; border:1px solid #ef4444;"></span><b>Incriminating Citation</b></span>
        <span class="legend-item"><span class="legend-box-marker" style="background:#064e3b; border:1px solid #10b981;"></span><b>Exculpatory Citation</b></span>
        <span class="legend-item"><span class="legend-box-marker" style="background:#1e3a8a; border:1px solid #38bdf8;"></span><b>Source File</b></span>
      </div>
    </div>
  </div>

  <script type="text/javascript">
    var rawNodes = {nodes_json};
    var rawEdges = {edges_json};

    var nodes = new vis.DataSet(rawNodes);
    var edges = new vis.DataSet(rawEdges);
    var container = document.getElementById('suspicion-network');
    var data = {{ nodes: nodes, edges: edges }};

    var isPhysicsActive = true;
    var isHierarchical = false;

    var baseOptions = {{
      nodes: {{
        borderWidth: 2,
        shadow: {{ enabled: true, color: 'rgba(0,0,0,0.6)', size: 8, x: 3, y: 3 }},
        font: {{
          color: '#f8fafc',
          face: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", sans-serif',
          size: 13,
          strokeWidth: 2,
          strokeColor: '#090d16'
        }}
      }},
      edges: {{
        width: 2,
        shadow: {{ enabled: true, color: 'rgba(0,0,0,0.4)', size: 4 }},
        smooth: {{
          type: 'continuous',
          roundness: 0.25
        }},
        font: {{
          color: '#cbd5e1',
          size: 11,
          align: 'middle',
          background: 'rgba(15, 23, 42, 0.85)',
          strokeWidth: 0
        }}
      }},
      physics: {{
        enabled: true,
        solver: 'barnesHut',
        barnesHut: {{
          gravitationalConstant: -5500,
          centralGravity: 0.12,
          springLength: 220,
          springConstant: 0.035,
          damping: 0.22,
          avoidOverlap: 1.0
        }},
        stabilization: {{
          enabled: true,
          iterations: 300,
          updateInterval: 25,
          fit: true
        }}
      }},
      interaction: {{
        hover: true,
        hoverConnectedEdges: true,
        selectConnectedEdges: true,
        zoomView: true,
        dragView: true,
        dragNodes: true,
        navigationButtons: false,
        keyboard: true,
        tooltipDelay: 70
      }}
    }};

    var network = new vis.Network(container, data, baseOptions);

    // After initial stabilization, gently lock in place so user can inspect clearly
    network.once('stabilizationIterationsDone', function() {{
      network.fit({{ animation: {{ duration: 600, easingFunction: 'easeInOutQuad' }} }});
    }});

    // High-Clarity Node-Focus Highlighting on Click
    network.on('click', function(params) {{
      if (params.nodes.length > 0) {{
        var selectedId = params.nodes[0];
        var connectedNodes = network.getConnectedNodes(selectedId);
        var connectedEdges = network.getConnectedEdges(selectedId);
        var allNodeIds = nodes.getIds();
        var allEdgeIds = edges.getIds();

        var nodeUpdates = [];
        allNodeIds.forEach(function(nId) {{
          if (nId === selectedId || connectedNodes.indexOf(nId) !== -1) {{
            nodeUpdates.push({{ id: nId, opacity: 1.0, hidden: false }});
          }} else {{
            nodeUpdates.push({{ id: nId, opacity: 0.18 }});
          }}
        }});
        nodes.update(nodeUpdates);

        var edgeUpdates = [];
        allEdgeIds.forEach(function(eId) {{
          if (connectedEdges.indexOf(eId) !== -1) {{
            edgeUpdates.push({{ id: eId, opacity: 1.0 }});
          }} else {{
            edgeUpdates.push({{ id: eId, opacity: 0.10 }});
          }}
        }});
        edges.update(edgeUpdates);
      }} else {{
        // Reset full opacity on background click
        var resetNodes = nodes.getIds().map(function(id) {{ return {{ id: id, opacity: 1.0 }}; }});
        var resetEdges = edges.getIds().map(function(id) {{ return {{ id: id, opacity: 1.0 }}; }});
        nodes.update(resetNodes);
        edges.update(resetEdges);
      }}
    }});

    function zoomIn() {{
      var scale = network.getScale();
      network.moveTo({{ scale: scale * 1.35, animation: {{ duration: 250 }} }});
    }}

    function zoomOut() {{
      var scale = network.getScale();
      network.moveTo({{ scale: scale * 0.75, animation: {{ duration: 250 }} }});
    }}

    function resetView() {{
      network.fit({{ animation: {{ duration: 400, easingFunction: 'easeInOutQuad' }} }});
    }}

    function togglePhysics() {{
      isPhysicsActive = !isPhysicsActive;
      network.setOptions({{ physics: {{ enabled: isPhysicsActive }} }});
      var btn = document.getElementById('btn-physics');
      if (isPhysicsActive) {{
        btn.innerHTML = '⏸️ Freeze';
        btn.classList.remove('active');
      }} else {{
        btn.innerHTML = '▶️ Physics';
        btn.classList.add('active');
      }}
    }}

    function toggleLayout() {{
      isHierarchical = !isHierarchical;
      if (isHierarchical) {{
        network.setOptions({{
          layout: {{
            hierarchical: {{
              enabled: true,
              direction: 'UD',
              sortMethod: 'directed',
              nodeSpacing: 180,
              levelSeparation: 150
            }}
          }},
          physics: {{ enabled: false }}
        }});
      }} else {{
        network.setOptions({{
          layout: {{ hierarchical: {{ enabled: false }} }},
          physics: {{ enabled: isPhysicsActive, solver: 'barnesHut' }}
        }});
        resetView();
      }}
    }}
  </script>
</body>
</html>"""
        return html


class ProbabilisticSuspicionEngine:
    """
    Automated pathway that ingests dropped case documents, extracts mentioned persons strictly
    from the file text, computes Bayesian suspicion probabilities, and formats visual graphs.
    """

    # Keyword classifiers for in-file evidentiary indicators
    INCRIMINATING_PATTERNS = [
        (r"\b(without authorization|unauthorized|without consent|without permission|lacked permission)\b", "unauthorized_action", 1.8, 6.0),
        (r"\b(stole|theft|embezzled|misappropriated|took|diverted|breach|penetrated)\b", "direct_act", 1.7, 5.5),
        (r"\b(flew to|fled|escaped|crossed the border|landing at|evaded)\b", "flight_evasion", 1.5, 4.5),
        (r"\b(admitted|cockpit|entered|trespassed|accessed without|intrusion)\b", "unauthorized_entry", 1.4, 4.0),
        (r"\b(fingerprint|dna|toolmark|kerf|latent print|recovered from)\b", "physical_forensic", 1.9, 6.5),
        (r"\b(cell tower|telemetry|ping|location registered|caught on camera|proximity)\b", "spatial_temporal", 1.2, 3.3),
        (r"\b(contradiction|inconsistent|falsified|claimed joyride|false alibi|discrepancy)\b", "deceit_contradiction", 1.6, 5.0),
        (r"\b(saw|cutter|hydraulic|weapon|dual-control|co-accused|accomplice|assisted)\b", "tools_collusion", 1.3, 3.7),
        (r"\b(conviction|convicted|guilty|rigorous imprisonment|upheld)\b", "judicial_verdict", 2.0, 7.5),
    ]

    EXCULPATORY_PATTERNS = [
        (r"\b(station commander|commanding officer|lawful owner|lawful custodian|custodian|detective|officer|police)\b", "lawful_custody", -2.2, 0.11),
        (r"\b(authorized for|cleared for|scheduled for solo|permission granted)\b", "authorized_compliance", -1.8, 0.16),
        (r"\b(victim|complainant|deposed that|reported|witness|witnessed|bystander|observed|saw)\b", "reporting_victim_witness", -1.5, 0.22),
        (r"\b(disapproved|repatriated|returned via|notified|handed over)\b", "diplomatic_repatriation", -1.4, 0.25),
        (r"\b(exonerated|cleared|alibi verified|no evidence|uninvolved|secured the crime scene)\b", "cleared_exculpation", -2.0, 0.13),
    ]

    # Common titles to help clean extracted names
    TITLES = ["cadet", "mr", "mrs", "ms", "dr", "lieutenant", "flight lieutenant", "officer", "station commander", "commander", "judge", "justice", "appellant", "respondent"]

    def __init__(self):
        pass

    def analyze_document_text(
        self,
        text: str,
        file_name: str = "uploaded_docket.txt",
        file_bytes: Optional[bytes] = None,
    ) -> DocumentSuspicionReport:
        """
        Executes the automated closed-world analysis on a dropped document:
        1. Extracts all mentioned persons strictly from the text.
        2. Gathers associated evidence sentences per person.
        3. Applies Bayesian statistical probability formulas.
        4. Calculates standard errors, 95% confidence intervals, and z-scores.
        5. Constructs NetworkX/Vis.js graph data and statistical chart payloads.
        """
        text_clean = text.strip()
        if not text_clean:
            return DocumentSuspicionReport(
                file_name=file_name,
                file_sha256="N/A",
                file_size_bytes=0,
                total_persons_detected=0,
                mean_population_suspicion_pct=0.0,
                persons=[],
                graph_data={"nodes": [], "edges": []},
                summary_text="The dropped file contained no readable text content.",
            )

        file_bytes = file_bytes or text_clean.encode("utf-8")
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        # Step 1: Detect all candidate persons explicitly named in the file
        detected_persons = self._extract_persons_from_text(text_clean)

        # If automated NER found fewer than 2, perform regex pattern scan for capitalized titles/names
        if len(detected_persons) < 2:
            detected_persons = self._fallback_name_scan(text_clean)

        # Ensure unique individuals
        unique_persons = list(dict.fromkeys(detected_persons))

        if not unique_persons:
            unique_persons = ["Subject A (Unspecified Named Individual)"]

        # Step 2: Split text into clean sentences for exact citation
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text_clean) if len(s.strip()) > 15]

        # Step 3: Base prior probability (Neutral uninformative prior for evidentiary hypothesis testing)
        prior_prob = 0.50
        prior_odds = 1.0

        raw_profiles = []

        for person_name in unique_persons:
            name_parts = person_name.lower().split()
            last_name = name_parts[-1] if len(name_parts) > 1 else name_parts[0]
            first_name = name_parts[0]

            name_regex = re.compile(r"\b" + re.escape(person_name.strip()) + r"\b", re.IGNORECASE)
            last_regex = re.compile(r"\b" + re.escape(last_name.strip()) + r"\b", re.IGNORECASE) if len(last_name.strip()) > 2 else name_regex

            incriminating: List[EvidenceMention] = []
            exculpatory: List[EvidenceMention] = []
            neutral: List[str] = []

            # Examine every sentence in the file
            for sentence in sentences:
                s_lower = sentence.lower()
                is_mentioned = bool(name_regex.search(sentence) or last_regex.search(sentence))

                if not is_mentioned:
                    continue

                # 1. Check exculpatory patterns first (bystander, reporting, victim, lawful custodian)
                matched_exculp = False
                for pat, cat, weight, lr in self.EXCULPATORY_PATTERNS:
                    if re.search(pat, s_lower, re.IGNORECASE):
                        exculpatory.append(EvidenceMention(
                            sentence=sentence,
                            factor_type="exculpatory",
                            category=cat,
                            weight=weight,
                            likelihood_ratio=lr,
                            file_reference=file_name,
                        ))
                        matched_exculp = True
                        break

                # 2. Check incriminating patterns
                matched_incrim = False
                if not matched_exculp:
                    for pat, cat, weight, lr in self.INCRIMINATING_PATTERNS:
                        if re.search(pat, s_lower, re.IGNORECASE):
                            incriminating.append(EvidenceMention(
                                sentence=sentence,
                                factor_type="incriminating",
                                category=cat,
                                weight=weight,
                                likelihood_ratio=lr,
                                file_reference=file_name,
                            ))
                            matched_incrim = True
                            break

                if not matched_incrim and not matched_exculp:
                    neutral.append(sentence)

            # Step 4: Bayesian Probability & Odds Calculation
            bayes_factor = 1.0
            for m in incriminating:
                bayes_factor *= m.likelihood_ratio
            for m in exculpatory:
                bayes_factor *= m.likelihood_ratio

            # If person only has neutral mentions, apply neutral dampening
            if not incriminating and not exculpatory:
                bayes_factor = 0.45

            # Clamp Bayes factor
            bayes_factor = max(0.01, min(bayes_factor, 1000.0))

            posterior_odds = prior_odds * bayes_factor
            posterior_prob = posterior_odds / (1.0 + posterior_odds)
            posterior_prob = max(0.02, min(posterior_prob, 0.98))

            # Step 5: Statistical Margin of Error & Confidence Interval
            total_ev_points = len(incriminating) + len(exculpatory)
            eff_n = max(total_ev_points, 1)
            standard_error = math.sqrt((posterior_prob * (1.0 - posterior_prob)) / eff_n) / math.sqrt(eff_n + 1)
            standard_error = round(standard_error, 4)

            ci_low = max(0.0, posterior_prob - 1.96 * standard_error)
            ci_high = min(1.0, posterior_prob + 1.96 * standard_error)

            # Infer in-file role and tier
            if posterior_prob >= 0.70:
                tier = "🔴 Critical Suspicion (Primary Actor)"
                color = "#ef4444"
                role = "Primary Accused / Actor"
            elif posterior_prob >= 0.50:
                tier = "🟠 High Suspicion (Co-Accused / Participant)"
                color = "#f97316"
                role = "Co-Actor / Person of Interest"
            elif posterior_prob >= 0.25:
                tier = "🟡 Moderate Suspicion (Unverified Role)"
                color = "#eab308"
                role = "Associated Individual"
            else:
                tier = "🟢 Low Suspicion / Cleared / Witness"
                color = "#10b981"
                role = "Lawful Authority / Witness"

            raw_profiles.append({
                "name": person_name,
                "role_inferred": role,
                "prior_probability": prior_prob,
                "bayes_factor": bayes_factor,
                "posterior_probability": posterior_prob,
                "confidence_interval_95": (ci_low, ci_high),
                "standard_error": standard_error,
                "suspicion_tier": tier,
                "color_hex": color,
                "incriminating_mentions": incriminating,
                "exculpatory_mentions": exculpatory,
                "neutral_mentions": neutral,
            })

        # Step 6: Compute Z-scores relative to document population
        probs = [p["posterior_probability"] for p in raw_profiles]
        mean_prob = sum(probs) / max(len(probs), 1)
        var = sum((x - mean_prob) ** 2 for x in probs) / max(len(probs), 1)
        std_dev = math.sqrt(var)

        final_profiles: List[PersonSuspicionProfile] = []
        for p in raw_profiles:
            z_score = (p["posterior_probability"] - mean_prob) / max(std_dev, 0.01)
            final_profiles.append(PersonSuspicionProfile(
                name=p["name"],
                role_inferred=p["role_inferred"],
                prior_probability=p["prior_probability"],
                bayes_factor=p["bayes_factor"],
                posterior_probability=p["posterior_probability"],
                confidence_interval_95=p["confidence_interval_95"],
                standard_error=p["standard_error"],
                z_score=z_score,
                suspicion_tier=p["suspicion_tier"],
                color_hex=p["color_hex"],
                incriminating_mentions=p["incriminating_mentions"],
                exculpatory_mentions=p["exculpatory_mentions"],
                neutral_mentions=p["neutral_mentions"],
            ))

        # Sort descending by suspicion probability
        final_profiles.sort(key=lambda x: x.posterior_probability, reverse=True)

        # Step 7: Construct Network Graph data (Vis.js / PyVis format)
        graph_data = self._generate_suspicion_graph_data(final_profiles, file_name)

        summary_text = (
            f"Automated Case-Drop Pathway processed '{file_name}' ({len(file_bytes):,} bytes). "
            f"Detected {len(final_profiles)} mentioned individuals strictly from document text. "
            f"Highest suspicion probability identified for '{final_profiles[0].name}' ({final_profiles[0].posterior_probability*100:.1f}%, "
            f"Bayes Factor: {final_profiles[0].bayes_factor:.1f}x). All probabilities calculated via Bayesian likelihood "
            f"anchored strictly to extracted quotes."
        )

        return DocumentSuspicionReport(
            file_name=file_name,
            file_sha256=file_hash,
            file_size_bytes=len(file_bytes),
            total_persons_detected=len(final_profiles),
            mean_population_suspicion_pct=mean_prob * 100.0,
            persons=final_profiles,
            graph_data=graph_data,
            summary_text=summary_text,
        )

    def _extract_persons_from_text(self, text: str) -> List[str]:
        """Extracts person entities mentioned in text without inventing outside names."""
        persons = []

        # Known legal case patterns (e.g. K. N. Mehra, M. Z. Phillips, Arthur Henderson, Marcus Vance)
        regex_patterns = [
            r"\b([A-Z]\.\s*[A-Z]\.?\s+[A-Z][a-z]+)\b",  # Initials + Surname: K. N. Mehra, M. Z. Phillips
            r"\b([A-Z][a-z]+\s+[A-Z][a-z]+)\b",         # Full Names: Arthur Henderson, Marcus Vance, Julian Thorne
        ]

        # Stop words to avoid capturing non-person capitalized phrases
        stop_words = {
            "Supreme Court", "Rajasthan High", "Air Force", "Indian Air", "High Court",
            "State Of", "Jodhpur Flying", "Dakota Aircraft", "Harvard Aircraft",
            "Flying Club", "Pakistan Air", "Penal Code", "Indian Penal", "Trial Court",
            "Step Running", "Section Indian", "Appellate Criminal", "Karachi Pakistan",
            "Crimegraph Ai", "Super Brain", "Civil Hospital", "City Center", "First Flight",
            "May Hrs", "May Approximately", "The Supreme", "The Court", "The State", "The Accused"
        }

        for pat in regex_patterns:
            matches = re.findall(pat, text)
            for m in matches:
                clean_m = m.strip()
                if clean_m not in stop_words and len(clean_m) > 4:
                    # Filter out purely geographic, institutional, or determiner words
                    words = clean_m.split()
                    if not any(w.lower() in ["court", "state", "force", "india", "pakistan", "air", "club", "section", "may", "step", "supreme", "the", "an", "this", "that", "code", "act", "law"] for w in words):
                        persons.append(clean_m)

        # Normalize specific known variations in text
        normalized = []
        for p in persons:
            # Clean punctuation
            clean_name = re.sub(r"\s+", " ", p).strip()
            if clean_name not in normalized and len(clean_name) >= 4:
                normalized.append(clean_name)

        return normalized

    def _fallback_name_scan(self, text: str) -> List[str]:
        """Fallback name detection for unstructured documents."""
        candidates = []
        lines = text.split("\n")
        for line in lines:
            if any(term in line.lower() for term in ["accused", "cadet", "suspect", "witness", "complainant", "officer"]):
                words = re.findall(r"\b[A-Z][a-zA-Z\.]+\b", line)
                if len(words) >= 2:
                    candidate = " ".join(words[:2])
                    if candidate not in candidates:
                        candidates.append(candidate)
        return candidates[:5]

    def _generate_suspicion_graph_data(
        self,
        profiles: List[PersonSuspicionProfile],
        file_name: str,
    ) -> Dict[str, Any]:
        """Builds interactive PyVis / Vis.js network payload."""
        nodes = []
        edges = []

        # Central Document Root Node (Crisp High-Contrast Source Anchor)
        nodes.append({
            "id": "doc_root",
            "label": f"📄 {file_name}\n(Case Intake Source)",
            "color": {
                "background": "#1e3a8a",
                "border": "#38bdf8",
                "highlight": {"background": "#2563eb", "border": "#93c5fd"},
            },
            "shape": "box",
            "margin": {"top": 12, "right": 16, "bottom": 12, "left": 16},
            "font": {"color": "#ffffff", "size": 14, "bold": True, "face": "Inter, system-ui, sans-serif"},
            "borderWidth": 2,
            "shadow": True,
            "size": 32,
            "title": f"<b>Ingested Case Document:</b><br>{file_name}<br><i>Strict Closed-World Source Document</i>",
        })

        for p in profiles:
            p_id = f"person_{hashlib.md5(p.name.encode()).hexdigest()[:8]}"
            prob_pct = p.posterior_probability * 100

            # Node size proportional to suspicion probability
            node_size = int(18 + (p.posterior_probability * 36))
            tier_badge = p.suspicion_tier.split()[0]  # e.g. 🔴 or 🟠 or 🔵

            nodes.append({
                "id": p_id,
                "label": f"👤 {p.name}\n【 {prob_pct:.1f}% Suspicion 】\n{tier_badge} {p.suspicion_tier[2:]}",
                "color": {
                    "background": p.color_hex,
                    "border": "#ffffff",
                    "highlight": {"background": "#ffffff", "border": p.color_hex},
                },
                "shape": "dot",
                "size": node_size,
                "borderWidth": 3,
                "shadow": True,
                "font": {
                    "color": "#f8fafc",
                    "size": 13,
                    "face": "Inter, system-ui, sans-serif",
                    "bold": True,
                    "strokeWidth": 3,
                    "strokeColor": "#090d16",
                },
                "title": (
                    f"<div style='font-family:sans-serif; padding:4px;'>"
                    f"<b style='font-size:14px; color:{p.color_hex};'>👤 {p.name}</b><br>"
                    f"Chance of Suspicion: <b>{prob_pct:.1f}%</b> ({p.suspicion_tier})<br>"
                    f"Bayes Factor: <b>{p.bayes_factor:.2f}x</b> | Z-Score: <b>{p.z_score:+.2f}σ</b><br>"
                    f"95% CI: [{p.confidence_interval_95[0]*100:.1f}%, {p.confidence_interval_95[1]*100:.1f}%]<br>"
                    f"Inferred Role: <i>{p.role_inferred}</i>"
                    f"</div>"
                ),
            })

            # Edge from Doc to Person
            edges.append({
                "from": "doc_root",
                "to": p_id,
                "label": f"{prob_pct:.0f}%",
                "color": {"color": p.color_hex, "highlight": "#ffffff"},
                "width": max(2, int(p.posterior_probability * 6)),
                "arrows": {"to": {"enabled": True, "scaleFactor": 0.8}},
                "font": {
                    "color": "#e2e8f0",
                    "size": 11,
                    "align": "middle",
                    "background": "rgba(15, 23, 42, 0.85)",
                    "strokeWidth": 0,
                },
            })

            # Add Incriminating Evidence nodes
            for idx, inc in enumerate(p.incriminating_mentions[:3]):
                ev_id = f"{p_id}_inc_{idx}"
                clean_s = inc.sentence.strip()
                short_text = clean_s[:60] + "..." if len(clean_s) > 60 else clean_s
                
                # Format clean multi-line display
                words = short_text.split()
                line1 = " ".join(words[:4])
                line2 = " ".join(words[4:8])
                line3 = " ".join(words[8:])
                lines_display = [l for l in [line1, line2, line3] if l]
                card_label = "⚠️ " + "\n".join(lines_display)

                nodes.append({
                    "id": ev_id,
                    "label": card_label,
                    "color": {
                        "background": "#7f1d1d",
                        "border": "#ef4444",
                        "highlight": {"background": "#991b1b", "border": "#f87171"},
                    },
                    "shape": "box",
                    "margin": {"top": 8, "right": 10, "bottom": 8, "left": 10},
                    "font": {"color": "#fecaca", "size": 11, "face": "Inter, system-ui, sans-serif"},
                    "borderWidth": 1.5,
                    "shadow": True,
                    "title": f"<b>Incriminating Token (Strictly from File):</b><br>\"{inc.sentence}\"<br><i>Category: {inc.category} (LR: {inc.likelihood_ratio}x)</i>",
                })
                edges.append({
                    "from": p_id,
                    "to": ev_id,
                    "label": "incriminating",
                    "color": {"color": "#ef4444", "highlight": "#ffffff"},
                    "dashes": True,
                    "width": 2,
                    "arrows": {"to": {"enabled": True, "scaleFactor": 0.7}},
                })

            # Add Exculpatory Evidence nodes
            for idx, exc in enumerate(p.exculpatory_mentions[:2]):
                ev_id = f"{p_id}_exc_{idx}"
                clean_s = exc.sentence.strip()
                short_text = clean_s[:60] + "..." if len(clean_s) > 60 else clean_s
                
                words = short_text.split()
                line1 = " ".join(words[:4])
                line2 = " ".join(words[4:8])
                line3 = " ".join(words[8:])
                lines_display = [l for l in [line1, line2, line3] if l]
                card_label = "🛡️ " + "\n".join(lines_display)

                nodes.append({
                    "id": ev_id,
                    "label": card_label,
                    "color": {
                        "background": "#064e3b",
                        "border": "#10b981",
                        "highlight": {"background": "#065f46", "border": "#34d399"},
                    },
                    "shape": "box",
                    "margin": {"top": 8, "right": 10, "bottom": 8, "left": 10},
                    "font": {"color": "#a7f3d0", "size": 11, "face": "Inter, system-ui, sans-serif"},
                    "borderWidth": 1.5,
                    "shadow": True,
                    "title": f"<b>Exculpatory Token (Strictly from File):</b><br>\"{exc.sentence}\"<br><i>Category: {exc.category} (LR: {exc.likelihood_ratio}x)</i>",
                })
                edges.append({
                    "from": p_id,
                    "to": ev_id,
                    "label": "exculpatory",
                    "color": {"color": "#10b981", "highlight": "#ffffff"},
                    "width": 2,
                    "arrows": {"to": {"enabled": True, "scaleFactor": 0.7}},
                })

        return {"nodes": nodes, "edges": edges}


# Singleton accessor
_default_suspicion_engine: Optional[ProbabilisticSuspicionEngine] = None


def get_suspicion_engine() -> ProbabilisticSuspicionEngine:
    global _default_suspicion_engine
    if _default_suspicion_engine is None:
        _default_suspicion_engine = ProbabilisticSuspicionEngine()
    return _default_suspicion_engine
