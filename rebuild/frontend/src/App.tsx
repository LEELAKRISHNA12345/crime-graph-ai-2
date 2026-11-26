import React, { useState, useEffect } from 'react';
import { Case, CaseStatistics, EntityNode } from './types/investigation';

export default function App() {
  const [systemHealth, setSystemHealth] = useState<any>(null);
  const [activeCase, setActiveCase] = useState<Case | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    fetch('/api/v2/health')
      .then((res) => res.json())
      .then((data) => {
        setSystemHealth(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error('Failed to connect to CrimeGraph backend:', err);
        setLoading(false);
      });
  }, []);

  return (
    <div className="flex flex-col h-screen w-screen bg-[#070b14] text-slate-100 font-sans overflow-hidden">
      {/* Top Navigation Bar */}
      <header className="h-14 border-b border-[#1c315c] bg-[#0b1324] px-4 flex items-center justify-between shrink-0">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-gradient-to-tr from-cyan-600 to-blue-500 flex items-center justify-center font-bold text-navy-950 text-base shadow-lg shadow-cyan-500/20">
            CG
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-semibold tracking-wide text-sm text-cyan-400">CRIMEGRAPH AI</span>
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#142240] text-cyan-300 border border-[#1c315c]">v2.0 REBUILD</span>
            </div>
            <div className="text-[11px] text-slate-400">Multimodal Investigation Intelligence Platform</div>
          </div>
        </div>

        {/* Center Investigator Badge */}
        <div className="hidden md:flex items-center space-x-4 text-xs text-slate-300">
          <span className="flex items-center space-x-1.5 bg-[#0f1a30] px-2.5 py-1 rounded border border-[#1c315c]">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span>CID Terminal Active</span>
          </span>
          <span className="text-slate-400">Lead Investigator: <strong className="text-slate-200">Det. Vance (INV-7492)</strong></span>
        </div>

        {/* Health Diagnostic Indicator */}
        <div className="flex items-center space-x-3 text-xs">
          <div className="flex items-center space-x-1.5">
            <span className={`w-2 h-2 rounded-full ${systemHealth?.status === 'healthy' ? 'bg-emerald-400' : 'bg-amber-400'}`} />
            <span className="text-slate-300 font-mono text-[11px]">
              {systemHealth ? systemHealth.status.toUpperCase() : 'CONNECTING...'}
            </span>
          </div>
        </div>
      </header>

      {/* Main 3-Panel Workspace */}
      <div className="flex flex-1 overflow-hidden">
        {/* LEFT PANEL: Case Navigation & Evidence Files */}
        <aside className="w-80 border-r border-[#1c315c] bg-[#0b1324]/80 flex flex-col shrink-0">
          <div className="p-3 border-b border-[#1c315c] flex items-center justify-between">
            <h2 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">Module 1 & 2: Case & Evidence</h2>
            <button className="text-[11px] bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-300 border border-cyan-500/40 px-2 py-0.5 rounded transition">
              + New Case
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-3">
            <div className="p-3 rounded bg-[#0f1a30] border border-[#1c315c]">
              <div className="text-[11px] text-cyan-400 font-mono">CASE-2026-0881</div>
              <div className="text-xs font-medium text-slate-200 mt-0.5">The Obsidian Harbor Heist</div>
              <div className="text-[11px] text-slate-400 mt-1">Status: <span className="text-emerald-400 font-semibold">ACTIVE</span></div>
            </div>
            <div className="text-xs text-slate-400 text-center py-6 border border-dashed border-[#1c315c] rounded">
              Ready for Evidence Ingestion & Uploads
            </div>
          </div>
        </aside>

        {/* CENTRAL PANEL: Large Relationship Graph, Timeline & Intelligence */}
        <main className="flex-1 flex flex-col bg-[#070b14] overflow-hidden">
          {/* Action Toolbar with ANALYZE CASE button */}
          <div className="h-12 border-b border-[#1c315c] bg-[#0b1324]/50 px-4 flex items-center justify-between shrink-0">
            <div className="flex items-center space-x-2">
              <button className="px-3 py-1 rounded bg-cyan-500 text-navy-950 font-semibold text-xs shadow-md shadow-cyan-500/20 hover:bg-cyan-400 transition flex items-center space-x-1.5">
                <span>⚡</span>
                <span>ANALYZE CASE</span>
              </button>
              <div className="h-4 w-[1px] bg-[#1c315c] mx-2"></div>
              <span className="text-xs text-slate-400">Super Brain Orchestrator: Standby</span>
            </div>
            <div className="flex items-center space-x-1 text-xs">
              <button className="px-2.5 py-1 rounded bg-[#0f1a30] text-cyan-300 border border-[#1c315c]">Graph</button>
              <button className="px-2.5 py-1 rounded text-slate-400 hover:text-slate-200">Timeline</button>
              <button className="px-2.5 py-1 rounded text-slate-400 hover:text-slate-200">Contradictions</button>
              <button className="px-2.5 py-1 rounded text-slate-400 hover:text-slate-200">Statistics</button>
            </div>
          </div>

          {/* Graph Viewport Area */}
          <div className="flex-1 relative flex items-center justify-center p-4">
            <div className="text-center space-y-2">
              <div className="text-sm font-medium text-slate-300">Cytoscape.js Evidentiary Relationship Graph</div>
              <div className="text-xs text-slate-500 max-w-md">
                Neo4j synchronized graph engine initialized. Nodes and evidence-backed relationships will render upon Case Analysis.
              </div>
            </div>
          </div>
        </main>

        {/* RIGHT PANEL: Selected Entity / Evidence Inspector */}
        <aside className="w-80 border-l border-[#1c315c] bg-[#0b1324]/80 flex flex-col shrink-0">
          <div className="p-3 border-b border-[#1c315c]">
            <h2 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">Evidentiary Inspector</h2>
          </div>
          <div className="flex-1 p-3 text-xs text-slate-400 flex items-center justify-center text-center">
            Select an entity or evidentiary connection in the graph to inspect supporting citations and verification status.
          </div>
        </aside>
      </div>
    </div>
  );
}
