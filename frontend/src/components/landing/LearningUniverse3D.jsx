import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Award,
  Code2,
  Compass,
  Cpu,
  Database,
  Eye,
  GitBranch,
  Globe,
  Layers,
  Monitor,
} from "lucide-react";
import codingPreviewImg from "../../assets/landing/product-coding-arena.webp";
import sqlPreviewImg from "../../assets/landing/product-learning-sql.webp";
import dsaPreviewImg from "../../assets/landing/product-learning-dsa.webp";
import dlPreviewImg from "../../assets/landing/product-learning-dl.webp";
import resumePreviewImg from "../../assets/landing/product-resume-analyzer.webp";
import dashboardPreviewImg from "../../assets/landing/product-dashboard-journey.webp";

const DOMAIN_MODULES = [
  {
    id: "prog",
    label: "Programming",
    sub: "Python · Java · C++ · JS",
    objectDesc: "Code Editor, Memory Frames & Execution Trace",
    previewImg: codingPreviewImg,
    previewW: 720,
    previewH: 950,
    previewAlt: "InterviewPilot AI Coding Arena Execution Flow showing pointer steps and Python reference trace",
    route: "/learning",
    color: "#D94A2B",
    icon: Code2,
    highlights: ["Syntax & Memory Models", "Step-by-Step Control Flow", "STL & Runtime Internals"],
  },
  {
    id: "sql",
    label: "Databases & SQL",
    sub: "10-Level SQLite Studio",
    objectDesc: "Relational Tables, Row Filtering & SQLite Query Output",
    previewImg: sqlPreviewImg,
    previewW: 960,
    previewH: 610,
    previewAlt: "InterviewPilot AI SQL Learning Studio showing source table, query predicate filter, and live output snapshot",
    route: "/learning/sql-l1-fundamentals",
    color: "#0F766E",
    icon: Database,
    highlights: ["Normalized Schema Joins", "Isolated SQLite Execution", "Indexing & Transactions"],
  },
  {
    id: "dsa",
    label: "DSA Visualizers",
    sub: "Trees · Sorting · Graphs · DP",
    objectDesc: "Binary Tree Diagram, Custom Inputs & Reference Trace",
    previewImg: dsaPreviewImg,
    previewW: 960,
    previewH: 610,
    previewAlt: "InterviewPilot AI Binary Search Tree visualizer showing step-by-step branch comparison",
    route: "/practice",
    color: "#D97706",
    icon: GitBranch,
    highlights: ["Deterministic Step Playback", "Custom Input & Target Trace", "Multi-Language Line Sync"],
  },
  {
    id: "web",
    label: "Web & DevOps",
    sub: "React · FastAPI · Docker · CI/CD",
    objectDesc: "Placement Command Center & Full-Stack Telemetry",
    previewImg: dashboardPreviewImg,
    previewW: 960,
    previewH: 360,
    previewAlt: "InterviewPilot AI Placement Command Center dashboard showing coding, aptitude, and resume readiness cards",
    route: "/learning/devops-docker-cicd",
    color: "#2563EB",
    icon: Globe,
    highlights: ["Request Lifecycle Tracing", "Git Branching & Docker", "CI/CD Health & Deploys"],
  },
  {
    id: "ai",
    label: "AI, ML & Agents",
    sub: "ML · Neural Nets · LLMs · RAG",
    objectDesc: "Neural Network Forward/Backprop Interactive Workspace",
    previewImg: dlPreviewImg,
    previewW: 960,
    previewH: 610,
    previewAlt: "InterviewPilot AI Neural Networks workspace showing multi-layer architecture and step explanation",
    route: "/learning/ai-agents-tool-use",
    color: "#C83E21",
    icon: Cpu,
    highlights: ["Forward & Backprop Flow", "Decision Boundaries", "Tool-Using Agent Loops"],
  },
  {
    id: "place",
    label: "Placement & ATS",
    sub: "Resume · Mock Drives · Company Prep",
    objectDesc: "Evidence-Backed Resume Extraction & ATS Verification",
    previewImg: resumePreviewImg,
    previewW: 960,
    previewH: 610,
    previewAlt: "InterviewPilot AI Resume Analyzer showing categorized verified skills and work experience extraction",
    route: "/resume",
    color: "#059669",
    icon: Award,
    highlights: ["Role Keyword Alignment", "Human-Approved ATS Diffs", "Company Pattern Roadmaps"],
  },
];

function DomainTechnicalSchematic({ domain }) {
  if (domain.id === "sql") {
    return (
      <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
          <span>SQL RELATIONAL SCHEMA &amp; FILTER TRACE</span>
          <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-semibold">
            INNER JOIN + WHERE
          </span>
        </div>
        <svg viewBox="0 0 640 250" className="w-full h-auto" role="img" aria-label="Relational SQL schema diagram joining students and submissions tables into filtered query output">
          {/* Students Table */}
          <rect x="20" y="20" width="180" height="115" rx="10" className="fill-surface-2 stroke-border" strokeWidth="1.5" />
          <rect x="20" y="20" width="180" height="30" rx="10" fill="#0F766E" />
          <text x="34" y="40" fill="#FFFFFF" fontSize="13" fontWeight="700" fontFamily="monospace">students</text>
          <text x="34" y="70" className="fill-text-primary" fontSize="12" fontFamily="monospace">PK  id (INT)</text>
          <text x="34" y="92" className="fill-text-secondary" fontSize="12" fontFamily="monospace">    name (TEXT)</text>
          <text x="34" y="114" className="fill-text-secondary" fontSize="12" fontFamily="monospace">    gpa (REAL)</text>

          {/* Submissions Table */}
          <rect x="235" y="20" width="190" height="115" rx="10" className="fill-surface-2 stroke-border" strokeWidth="1.5" />
          <rect x="235" y="20" width="190" height="30" rx="10" fill="#1E293B" />
          <text x="249" y="40" fill="#FFFFFF" fontSize="13" fontWeight="700" fontFamily="monospace">submissions</text>
          <text x="249" y="70" className="fill-text-primary" fontSize="12" fontFamily="monospace">FK  student_id</text>
          <text x="249" y="92" className="fill-text-secondary" fontSize="12" fontFamily="monospace">    problem_id</text>
          <text x="249" y="114" className="fill-text-secondary" fontSize="12" fontFamily="monospace">    status</text>

          {/* Join connector */}
          <path d="M 200 66 L 235 66" stroke="#C83E21" strokeWidth="2.5" strokeDasharray="4 2" />
          <circle cx="200" cy="66" r="4" fill="#C83E21" />
          <circle cx="235" cy="66" r="4" fill="#C83E21" />

          {/* Arrow to Query Result */}
          <path d="M 425 78 L 465 78" stroke="#0F766E" strokeWidth="2.5" />
          <polygon points="465,73 475,78 465,83" fill="#0F766E" />

          {/* Output Projection */}
          <rect x="478" y="20" width="145" height="115" rx="10" className="fill-emerald-500/10 stroke-emerald-500/40" strokeWidth="1.5" />
          <text x="492" y="44" fill="#059669" fontSize="12" fontWeight="700" fontFamily="monospace">RESULT SET</text>
          <text x="492" y="72" className="fill-text-primary" fontSize="12" fontFamily="monospace">Aarav  | 9.1</text>
          <text x="492" y="94" className="fill-text-primary" fontSize="12" fontFamily="monospace">Kabir  | 9.5</text>
          <text x="492" y="116" className="fill-text-muted" fontSize="11" fontFamily="monospace">2 rows matched</text>

          {/* SQL Statement Strip */}
          <rect x="20" y="162" width="603" height="62" rx="10" fill="#11151E" />
          <text x="36" y="189" fill="#F06A4E" fontSize="11.5" fontFamily="monospace">
            SELECT s.name, s.gpa FROM students s JOIN submissions sub ON s.id = sub.student_id
          </text>
          <text x="36" y="209" fill="#34D399" fontSize="11.5" fontFamily="monospace">
            WHERE s.gpa &gt;= 8.5 AND sub.status = 'Accepted';
          </text>
        </svg>
      </div>
    );
  }

  if (domain.id === "dsa") {
    return (
      <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
          <span>BINARY SEARCH TREE · SEARCH PATH TRACE (target = 64)</span>
          <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-400 font-semibold">
            O(log n) · 3 steps
          </span>
        </div>
        <svg viewBox="0 0 640 245" className="w-full h-auto" role="img" aria-label="Binary Search Tree diagram tracing path 50 to 72 to 64">
          <line x1="320" y1="45" x2="180" y2="110" className="stroke-border" strokeWidth="2" />
          <line x1="320" y1="45" x2="460" y2="110" stroke="#C83E21" strokeWidth="3" />
          <line x1="180" y1="110" x2="110" y2="185" className="stroke-border" strokeWidth="2" />
          <line x1="180" y1="110" x2="250" y2="185" className="stroke-border" strokeWidth="2" />
          <line x1="460" y1="110" x2="390" y2="185" stroke="#059669" strokeWidth="3" />
          <line x1="460" y1="110" x2="530" y2="185" className="stroke-border" strokeWidth="2" />

          {[
            { x: 320, y: 45, v: "50", active: true, color: "#C83E21" },
            { x: 180, y: 110, v: "28", active: false },
            { x: 460, y: 110, v: "72", active: true, color: "#C83E21" },
            { x: 110, y: 185, v: "14", active: false },
            { x: 250, y: 185, v: "36", active: false },
            { x: 390, y: 185, v: "64", active: true, color: "#059669" },
            { x: 530, y: 185, v: "88", active: false },
          ].map((n) => (
            <g key={n.v}>
              <circle
                cx={n.x}
                cy={n.y}
                r="24"
                fill={n.active ? n.color : "var(--bg-surface-2, #1e293b)"}
                stroke={n.active ? "#FFFFFF" : "var(--border, #475569)"}
                strokeWidth="2"
              />
              <text
                x={n.x}
                y={n.y + 5}
                textAnchor="middle"
                fill={n.active ? "#FFFFFF" : "var(--text-primary, #94a3b8)"}
                fontSize="14"
                fontWeight="700"
                fontFamily="monospace"
              >
                {n.v}
              </text>
            </g>
          ))}
        </svg>
      </div>
    );
  }

  if (domain.id === "prog") {
    return (
      <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
          <span>CALL STACK &amp; POINTER EXECUTION FRAME</span>
          <span className="px-2 py-0.5 rounded bg-primary-500/15 text-primary-600 dark:text-primary-400 font-semibold">
            Step 2 / 4
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono">
          <div className="rounded-xl bg-[#11151E] text-slate-200 p-4 space-y-1.5">
            <div className="text-slate-400 text-[10px]">EXECUTION LINE</div>
            <div>def two_sum(nums, target):</div>
            <div className="pl-3 text-slate-400">seen = &#123;&#125;</div>
            <div className="pl-3 bg-[#C83E21]/25 border-l-2 border-[#F06A4E] px-2 py-0.5 text-white">
              → for i, x in enumerate(nums):
            </div>
            <div className="pl-6 text-emerald-400">if target - x in seen:</div>
            <div className="pl-9 text-slate-300">return [seen[target - x], i]</div>
          </div>
          <div className="rounded-xl bg-surface-2 border border-border p-4 space-y-2.5">
            <div className="text-text-muted text-[10px] font-bold">MEMORY VARIABLES</div>
            <div className="flex justify-between p-2 rounded bg-surface border border-border">
              <span className="text-text-secondary">target</span>
              <span className="font-bold text-text-primary">9</span>
            </div>
            <div className="flex justify-between p-2 rounded bg-surface border border-border">
              <span className="text-text-secondary">i / nums[i]</span>
              <span className="font-bold text-primary-600 dark:text-primary-400">1 / 7</span>
            </div>
            <div className="flex justify-between p-2 rounded bg-surface border border-border">
              <span className="text-text-secondary">seen map</span>
              <span className="font-bold text-emerald-600 dark:text-emerald-400">&#123;2: 0&#125;</span>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (domain.id === "web") {
    return (
      <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
          <span>FULL-STACK REQUEST &amp; CONTAINER DEPLOYMENT FLOW</span>
          <span className="px-2 py-0.5 rounded bg-blue-500/15 text-blue-600 dark:text-blue-400 font-semibold">
            CI/CD Verified
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          {[
            { step: "01", title: "React SPA", sub: "Vite + Proxy", color: "#2563EB" },
            { step: "02", title: "FastAPI API", sub: "Auth + RBAC", color: "#0F766E" },
            { step: "03", title: "MongoDB Atlas", sub: "Indexed Collections", color: "#059669" },
            { step: "04", title: "Docker CI/CD", sub: "Health Checked", color: "#C83E21" },
          ].map((node) => (
            <div key={node.step} className="rounded-xl border border-border bg-surface-2 p-3.5 space-y-1.5">
              <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded text-white inline-block" style={{ backgroundColor: node.color }}>
                {node.step}
              </span>
              <div className="font-bold text-text-primary">{node.title}</div>
              <div className="text-[11px] text-text-secondary">{node.sub}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (domain.id === "ai") {
    return (
      <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
          <span>NEURAL FORWARD PASS &amp; RAG RETRIEVAL FLOW</span>
          <span className="px-2 py-0.5 rounded bg-primary-500/15 text-primary-600 dark:text-primary-400 font-semibold">
            2 → 3 → 1 Layers
          </span>
        </div>
        <svg viewBox="0 0 600 210" className="w-full h-auto" role="img" aria-label="Multi-layer neural network forward pass diagram">
          {[65, 145].map((y1) =>
            [45, 105, 165].map((y2) => (
              <line key={`${y1}-${y2}`} x1="120" y1={y1} x2="300" y2={y2} className="stroke-border" strokeWidth="2" />
            ))
          )}
          {[45, 105, 165].map((y2) => (
            <line key={`out-${y2}`} x1="300" y1={y2} x2="480" y2="105" stroke="#C83E21" strokeWidth="2.5" />
          ))}
          {[65, 145].map((y, i) => (
            <circle key={i} cx="120" cy={y} r="18" fill="#0F766E" />
          ))}
          {[45, 105, 165].map((y, i) => (
            <circle key={i} cx="300" cy={y} r="18" fill="#C83E21" />
          ))}
          <circle cx="480" cy="105" r="22" fill="#059669" />
          <text x="120" y="195" textAnchor="middle" className="fill-text-muted" fontSize="11" fontFamily="monospace">Input X</text>
          <text x="300" y="198" textAnchor="middle" className="fill-text-muted" fontSize="11" fontFamily="monospace">Hidden W·X+b</text>
          <text x="480" y="195" textAnchor="middle" className="fill-text-muted" fontSize="11" fontFamily="monospace">Prediction ŷ</text>
        </svg>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-border bg-surface p-5 space-y-4" data-testid="domain-interactive-schematic">
      <div className="flex items-center justify-between text-xs font-mono text-text-muted border-b border-border pb-2.5">
        <span>ATS EVIDENCE EXTRACTION &amp; READINESS PIPELINE</span>
        <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-semibold">
          Zero Fabricated Metrics
        </span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
        {[
          { title: "1. Parse Sections", desc: "Education, Projects, Skills & Experience without silent guessing" },
          { title: "2. Align Role", desc: "Compare against target engineering competencies & gaps" },
          { title: "3. Human Review", desc: "Accept, edit or reject suggestions before versioning PDF/DOCX" },
        ].map((step) => (
          <div key={step.title} className="rounded-xl border border-border bg-surface-2 p-3.5 space-y-1.5">
            <div className="font-bold text-primary-600 dark:text-primary-400">{step.title}</div>
            <p className="text-[11px] text-text-secondary leading-relaxed">{step.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Interactive Domain Ecosystem showcasing authentic Product Previews by default,
 * paired with bespoke domain-specific technical schematics and accessible card views.
 */
export default function LearningUniverse3D() {
  const navigate = useNavigate();
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [viewMode, setViewMode] = useState("product"); // "product" | "interactive" | "static"

  const activeNode = DOMAIN_MODULES[selectedIdx] || DOMAIN_MODULES[0];
  const ActiveIcon = activeNode.icon;

  const staticFallbackView = (
    <div
      data-testid="universe-static-fallback"
      className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-2"
    >
      {DOMAIN_MODULES.map((node, idx) => {
        const Icon = node.icon;
        return (
          <button
            key={node.id}
            type="button"
            onClick={() => setSelectedIdx(idx)}
            className={`p-3.5 rounded-2xl border text-left transition-colors cursor-pointer ${
              idx === selectedIdx
                ? "bg-primary-600 text-white border-primary-600"
                : "bg-surface border-border hover:border-primary-500/50 text-text-primary"
            }`}
          >
            <div className="flex items-center gap-2">
              <Icon className="w-4 h-4 shrink-0" />
              <div className="text-xs font-bold">{node.label}</div>
            </div>
            <div className={`text-[11px] mt-1 ${idx === selectedIdx ? "text-white/85" : "text-text-muted"}`}>
              {node.objectDesc}
            </div>
          </button>
        );
      })}
    </div>
  );

  return (
    <section
      id="ecosystem"
      aria-label="InterviewPilot Technical Domain Ecosystem"
      data-testid="learning-universe-3d"
      className="py-16 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto"
    >
      <div className="rounded-3xl border border-border bg-surface shadow-sm overflow-hidden">
        <div className="px-6 py-4 bg-surface-2 border-b border-border flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 flex items-center gap-1.5">
              <Compass className="w-3.5 h-3.5" /> Interactive Product &amp; Domain Explorer
            </span>
            <h2 className="text-xl sm:text-2xl font-extrabold text-text-primary mt-0.5 font-display">
              See Real InterviewPilot AI Workspaces by Domain
            </h2>
          </div>

          <div className="inline-flex p-0.5 rounded-xl border border-border bg-bg-base text-xs font-semibold">
            <button
              type="button"
              onClick={() => setViewMode("product")}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg cursor-pointer transition-colors ${
                viewMode === "product" ? "bg-primary-600 text-white" : "text-text-secondary hover:text-text-primary"
              }`}
            >
              <Monitor className="w-3.5 h-3.5" />
              <span>Product Preview</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("interactive")}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg cursor-pointer transition-colors ${
                viewMode === "interactive" ? "bg-primary-600 text-white" : "text-text-secondary hover:text-text-primary"
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              <span>Interactive Visual</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("static")}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg cursor-pointer transition-colors ${
                viewMode === "static" ? "bg-primary-600 text-white" : "text-text-secondary hover:text-text-primary"
              }`}
            >
              <Eye className="w-3.5 h-3.5" />
              <span>Static Card View</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12">
          {/* Authentic App Screenshot OR Domain-Specific Technical Schematic OR Static Cards */}
          <div className="lg:col-span-7 bg-visual-grid bg-bg-base/75 border-b lg:border-b-0 lg:border-r border-border flex flex-col justify-center min-h-[340px] relative p-4 sm:p-5">
            {viewMode === "product" ? (
              <div className="rounded-2xl border border-border bg-[#0E1014] shadow-lg overflow-hidden" data-testid="domain-product-preview">
                <div className="px-3.5 py-2 bg-[#171B22] border-b border-white/10 flex items-center justify-between text-[10px] font-mono text-slate-300">
                  <span>Actual App UI · {activeNode.label}</span>
                  <span className="px-2 py-0.5 rounded bg-primary-500/20 text-primary-300 border border-primary-500/30 font-semibold">
                    Product Preview
                  </span>
                </div>
                <img
                  key={activeNode.id}
                  src={activeNode.previewImg}
                  alt={activeNode.previewAlt}
                  width={activeNode.previewW}
                  height={activeNode.previewH}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-[270px] sm:h-[310px] object-cover object-top block"
                />
              </div>
            ) : viewMode === "interactive" ? (
              <DomainTechnicalSchematic domain={activeNode} />
            ) : (
              staticFallbackView
            )}
          </div>

          {/* Domain Selection & Navigation Panel */}
          <div className="lg:col-span-5 p-5 sm:p-6 flex flex-col justify-between gap-4 bg-surface">
            <div className="space-y-3">
              <div className="text-xs font-mono uppercase tracking-wider text-text-muted">
                Select Technical Domain
              </div>
              <div className="grid grid-cols-2 gap-2">
                {DOMAIN_MODULES.map((node, idx) => {
                  const Icon = node.icon;
                  const isSel = idx === selectedIdx;
                  return (
                    <button
                      key={node.id}
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      className={`px-3 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer flex items-center gap-2 text-left ${
                        isSel
                          ? "bg-primary-600 text-white border-primary-600"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-border-strong"
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5 shrink-0" />
                      <span className="truncate">{node.label}</span>
                    </button>
                  );
                })}
              </div>

              <div className="p-4 rounded-2xl bg-surface-2 border border-border space-y-2 mt-2">
                <div className="flex items-center gap-2">
                  <div
                    className="w-7 h-7 rounded-lg flex items-center justify-center text-white shrink-0"
                    style={{ backgroundColor: activeNode.color }}
                  >
                    <ActiveIcon className="w-3.5 h-3.5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-text-primary leading-tight">{activeNode.label}</h3>
                    <p className="text-[11px] font-mono text-text-muted">{activeNode.sub}</p>
                  </div>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed">
                  {activeNode.objectDesc} — connected directly into interactive visualizers, practice labs, and diagnostic quizzes.
                </p>
                <ul className="space-y-1 pt-1 border-t border-border/60">
                  {activeNode.highlights.map((h) => (
                    <li key={h} className="text-[11px] text-text-secondary flex items-center gap-1.5">
                      <span className="w-1.5 h-1.5 rounded-full bg-primary-500 shrink-0" />
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <button
              type="button"
              onClick={() => navigate(activeNode.route)}
              className="w-full py-2.5 px-4 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>Explore {activeNode.label}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
