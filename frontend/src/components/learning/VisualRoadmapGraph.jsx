import React, { useState, useMemo } from "react";
import {
  CheckCircle2,
  Circle,
  Clock,
  AlertTriangle,
  Lock,
  ArrowDown,
  GitBranch,
  ListChecks,
  ChevronRight,
  FolderGit2,
  PlayCircle,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Search,
  ExternalLink,
  X,
} from "lucide-react";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Progress } from "../ui/Progress";

const NODE_STATE_META = {
  COMPLETED: {
    label: "Completed",
    icon: CheckCircle2,
    cardCls: "border-emerald-500/50 bg-emerald-500/8",
    badgeCls: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
    iconCls: "text-emerald-600 dark:text-emerald-400",
  },
  "NEEDS REVISION": {
    label: "Needs Revision",
    icon: AlertTriangle,
    cardCls: "border-rose-500/50 bg-rose-500/8",
    badgeCls: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30",
    iconCls: "text-rose-600 dark:text-rose-400",
  },
  "IN PROGRESS": {
    label: "In Progress",
    icon: PlayCircle,
    cardCls: "border-primary-500/60 bg-primary-500/10",
    badgeCls: "bg-primary-500/15 text-primary-700 dark:text-primary-300 border-primary-500/30",
    iconCls: "text-primary-600 dark:text-primary-400",
  },
  AVAILABLE: {
    label: "Available",
    icon: Circle,
    cardCls: "border-cyan-500/40 bg-surface hover:border-primary-500",
    badgeCls: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border-cyan-500/30",
    iconCls: "text-cyan-600 dark:text-cyan-400",
  },
  "NOT STARTED": {
    label: "Not Started",
    icon: Lock,
    cardCls: "border-border bg-surface-2/50 opacity-85 hover:opacity-100",
    badgeCls: "bg-surface-2 text-text-muted border-border",
    iconCls: "text-text-muted",
  },
};

export default function VisualRoadmapGraph({ paths = [], onSelectTopic, onNavigateRoute }) {
  const [selectedPathId, setSelectedPathId] = useState(paths[0]?.pathId || "path-sql-complete-roadmap");
  const [viewMode, setViewMode] = useState("visual"); // "visual" | "curriculum"
  const [nodeSearch, setNodeSearch] = useState("");
  const [zoom, setZoom] = useState(1);
  const [panX, setPanX] = useState(0);
  const [selectedNode, setSelectedNode] = useState(null);

  const activePath = paths.find((p) => p.pathId === selectedPathId) || paths[0];
  const searchQ = nodeSearch.trim().toLowerCase();
  const visibleModules = useMemo(() => {
    const mods = activePath?.modules || [];
    if (!searchQ) return mods;
    return mods
      .map((m) => ({
        ...m,
        topics: (m.topics || []).filter(
          (t) =>
            (t.title || "").toLowerCase().includes(searchQ) ||
            (t.summary || "").toLowerCase().includes(searchQ)
        ),
      }))
      .filter((m) => m.topics.length > 0);
  }, [activePath, searchQ]);

  if (!activePath) return null;

  const titleById = {};
  (activePath.modules || []).forEach((m) =>
    (m.topics || []).forEach((t) => {
      titleById[t.topicId] = t.title;
    })
  );

  const handleFitReset = () => {
    setZoom(1);
    setPanX(0);
  };

  return (
    <div className="space-y-5">
      {/* Roadmap Selector & Mode Toggle */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 bg-surface border border-border rounded-xl p-4 shadow-soft">
        <div className="flex flex-wrap gap-2">
          {paths.map((p) => (
            <button
              key={p.pathId}
              type="button"
              onClick={() => setSelectedPathId(p.pathId)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer ${
                activePath.pathId === p.pathId
                  ? "bg-primary-600 text-white border-primary-600"
                  : "bg-surface-2 text-text-secondary border-border hover:text-text-primary"
              }`}
            >
              {p.title}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1 bg-bg-base p-1 rounded-xl border border-border self-start shrink-0" role="group" aria-label="Roadmap Display Mode">
          <button
            type="button"
            onClick={() => setViewMode("visual")}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
              viewMode === "visual"
                ? "bg-primary-600 text-white"
                : "text-text-secondary hover:text-text-primary"
            }`}
          >
            <GitBranch className="w-3.5 h-3.5" />
            Visual Roadmap
          </button>
          <button
            type="button"
            onClick={() => setViewMode("curriculum")}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
              viewMode === "curriculum"
                ? "bg-primary-600 text-white"
                : "text-text-secondary hover:text-text-primary"
            }`}
          >
            <ListChecks className="w-3.5 h-3.5" />
            Structured Curriculum
          </button>
        </div>
      </div>

      {/* Roadmap Overview Header */}
      <div className="bg-surface border border-border rounded-xl p-5 space-y-4 shadow-soft">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge className="bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/30">
                {activePath.category}
              </Badge>
              <Badge className="bg-surface-2 text-text-secondary border-border">
                {activePath.level}
              </Badge>
              <span className="inline-flex items-center gap-1 text-xs text-text-muted">
                <Clock className="w-3.5 h-3.5" /> ~{activePath.estimatedHours} hrs (Estimate)
              </span>
            </div>
            <h2 className="text-xl font-bold text-text-primary">{activePath.title}</h2>
            <p className="text-sm text-text-secondary max-w-3xl">{activePath.summary}</p>
          </div>

          <div className="min-w-[180px] space-y-1.5 bg-surface-2/60 p-3 rounded-xl border border-border">
            <div className="flex items-center justify-between text-xs">
              <span className="text-text-muted font-medium">Completion</span>
              <span className="font-bold text-primary-600 dark:text-primary-400">
                {activePath.completedTopics}/{activePath.totalTopics} ({activePath.completionPercentage}%)
              </span>
            </div>
            <Progress value={activePath.completionPercentage} className="h-2" />
          </div>
        </div>

        {/* Status Legend & Projects */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-border/70 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            {["AVAILABLE", "IN PROGRESS", "COMPLETED", "NEEDS REVISION", "NOT STARTED"].map((st) => {
              const meta = NODE_STATE_META[st];
              return (
                <span key={st} className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${meta.badgeCls}`}>
                  {meta.label}
                </span>
              );
            })}
          </div>
          {Array.isArray(activePath.projects) && activePath.projects.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-text-secondary">
              <FolderGit2 className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400" />
              <span className="font-semibold">Projects:</span>
              <span>{activePath.projects.join(" · ")}</span>
            </div>
          )}
        </div>
      </div>

      {/* Search, Zoom & Pan Toolbar for Visual Mode */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-surface border border-border rounded-xl px-4 py-2.5">
        <div className="relative w-full sm:w-64">
          <Search className="w-3.5 h-3.5 text-text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={nodeSearch}
            onChange={(e) => setNodeSearch(e.target.value)}
            placeholder="Search nodes in roadmap..."
            aria-label="Search nodes in roadmap"
            className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-border bg-bg-base text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500/40"
          />
        </div>

        {viewMode === "visual" && (
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setPanX((p) => Math.max(-120, p - 40))}
              className="px-2 py-1 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-[11px] font-mono text-text-primary cursor-pointer"
              aria-label="Pan canvas left"
            >
              &larr; Pan
            </button>
            <button
              type="button"
              onClick={() => setPanX((p) => Math.min(120, p + 40))}
              className="px-2 py-1 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-[11px] font-mono text-text-primary cursor-pointer"
              aria-label="Pan canvas right"
            >
              Pan &rarr;
            </button>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(0.8, Number((z - 0.1).toFixed(2))))}
              aria-label="Zoom out roadmap"
              className="p-1.5 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-text-primary cursor-pointer"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <span className="text-[11px] font-mono font-bold text-text-muted w-11 text-center">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(1.2, Number((z + 0.1).toFixed(2))))}
              aria-label="Zoom in roadmap"
              className="p-1.5 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-text-primary cursor-pointer"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={handleFitReset}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-[11px] font-semibold text-text-primary cursor-pointer"
            >
              <Maximize2 className="w-3 h-3" /> Fit View
            </button>
          </div>
        )}
      </div>

      {/* Selected Node Details Inspector */}
      {selectedNode && (
        <div
          data-testid="roadmap-selected-node-inspector"
          className="bg-surface border-2 border-primary-500/45 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-sm"
        >
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
              <span className="font-bold uppercase text-primary-600 dark:text-primary-400">
                Selected Node
              </span>
              <span className="px-2 py-0.5 rounded-full bg-surface-2 border border-border text-text-secondary">
                {selectedNode.nodeStatus || "AVAILABLE"}
              </span>
              <span className="text-text-muted">{selectedNode.difficulty}</span>
            </div>
            <h3 className="text-base font-bold text-text-primary">{selectedNode.title}</h3>
            {selectedNode.summary && (
              <p className="text-xs text-text-secondary max-w-2xl">{selectedNode.summary}</p>
            )}
            {(selectedNode.prerequisites || []).length > 0 && (
              <p className="text-[11px] font-mono text-text-muted">
                Requires: {(selectedNode.prerequisites || []).map((pid) => titleById[pid] || pid).join(", ")}
              </p>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <Button
              size="sm"
              onClick={() => onSelectTopic(selectedNode.topicId)}
              rightIcon={<ExternalLink className="w-3.5 h-3.5" />}
            >
              Open Visual Lesson
            </Button>
            <button
              type="button"
              onClick={() => setSelectedNode(null)}
              aria-label="Close selected node inspector"
              className="p-2 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-text-secondary cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Mode 1: Connected Visual Roadmap */}
      {viewMode === "visual" ? (
        <div className="overflow-hidden rounded-2xl border border-border bg-visual-grid p-3 sm:p-4" aria-label="Visual Prerequisite Roadmap">
          <div
            className="space-y-3 transition-transform duration-200 origin-top"
            style={{ transform: `translateX(${panX}px) scale(${zoom})` }}
          >
          {visibleModules.map((mod, mIdx) => (
            <React.Fragment key={mod.moduleId}>
              <div className="bg-surface border border-border rounded-xl p-4 sm:p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
                      Stage {mIdx + 1}
                    </span>
                    <h3 className="text-base font-bold text-text-primary">{mod.title}</h3>
                    <p className="text-xs text-text-secondary">{mod.description}</p>
                  </div>
                  <span className="text-xs font-mono text-text-muted shrink-0">
                    {mod.completedCount}/{mod.totalCount} Completed
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {(mod.topics || []).map((node) => {
                    const stKey = node.nodeStatus || (node.completed ? "COMPLETED" : "AVAILABLE");
                    const meta = NODE_STATE_META[stKey] || NODE_STATE_META.AVAILABLE;
                    const Icon = meta.icon;
                    const prereqTitles = (node.prerequisites || [])
                      .map((pid) => titleById[pid] || pid)
                      .slice(0, 2);
                    const isSelected = selectedNode?.topicId === node.topicId;

                    return (
                      <div
                        key={node.topicId}
                        className={`p-3.5 rounded-xl border text-left transition-all flex flex-col justify-between gap-2.5 ${meta.cardCls} ${
                          isSelected ? "ring-2 ring-primary-500" : ""
                        }`}
                      >
                        <button
                          type="button"
                          data-testid={`roadmap-node-${node.topicId}`}
                          onClick={() => setSelectedNode(node)}
                          onDoubleClick={() => onSelectTopic(node.topicId)}
                          className="space-y-1.5 text-left cursor-pointer w-full"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold ${meta.badgeCls}`}>
                              <Icon className={`w-3 h-3 ${meta.iconCls}`} />
                              {meta.label}
                            </span>
                            <span className="text-[10px] font-mono text-text-muted">{node.difficulty}</span>
                          </div>
                          <h4 className="text-sm font-bold text-text-primary leading-snug">{node.title}</h4>
                          {node.summary && (
                            <p className="text-xs text-text-secondary line-clamp-2">{node.summary}</p>
                          )}
                        </button>

                        <div className="pt-2 border-t border-border/60 flex items-center justify-between gap-2 text-[11px]">
                          <span className="text-text-muted truncate">
                            {prereqTitles.length > 0 ? `Prereq: ${prereqTitles.join(", ")}` : "Entry Node (No Prereqs)"}
                          </span>
                          <button
                            type="button"
                            onClick={() => onSelectTopic(node.topicId)}
                            className="inline-flex items-center gap-0.5 font-bold text-primary-600 dark:text-primary-400 hover:underline shrink-0 cursor-pointer"
                          >
                            <span>Study</span>
                            <ChevronRight className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {mIdx < visibleModules.length - 1 && (
                <div className="flex flex-col items-center py-0.5" aria-hidden="true">
                  <svg width="24" height="28" viewBox="0 0 24 28" className="text-primary-600 dark:text-primary-400">
                    <line x1="12" y1="0" x2="12" y2="20" stroke="currentColor" strokeWidth="2" strokeDasharray="3 3" />
                    <path d="M7 16 L12 22 L17 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                  </svg>
                </div>
              )}
            </React.Fragment>
          ))}
          {visibleModules.length === 0 && (
            <div className="p-8 text-center text-xs text-text-muted">No nodes matched "{nodeSearch}".</div>
          )}
          </div>
        </div>
      ) : (
        /* Mode 2: Structured Curriculum Mode */
        <div className="space-y-4">
          {visibleModules.map((mod) => (
            <div key={mod.moduleId} className="bg-surface rounded-xl border border-border p-4 sm:p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h4 className="font-bold text-text-primary">{mod.title}</h4>
                  <p className="text-xs text-text-secondary">{mod.description}</p>
                </div>
                <span className="text-xs font-medium text-text-muted">
                  {mod.completedCount}/{mod.totalCount} done
                </span>
              </div>

              <div className="space-y-2">
                {(mod.topics || []).map((t, tIdx) => {
                  const stKey = t.nodeStatus || (t.completed ? "COMPLETED" : "AVAILABLE");
                  const meta = NODE_STATE_META[stKey] || NODE_STATE_META.AVAILABLE;
                  return (
                    <button
                      key={t.topicId}
                      type="button"
                      onClick={() => onSelectTopic(t.topicId)}
                      className="w-full flex items-center justify-between p-3 rounded-lg border border-border bg-surface-2/40 hover:border-primary-500/60 text-left transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="w-6 h-6 rounded-full bg-surface border border-border flex items-center justify-center text-xs font-mono font-bold text-text-secondary shrink-0">
                          {tIdx + 1}
                        </span>
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-text-primary truncate">{t.title}</div>
                          <div className="text-xs text-text-muted">{t.difficulty} • {t.duration}</div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${meta.badgeCls}`}>
                          {meta.label}
                        </span>
                        <ChevronRight className="w-4 h-4 text-text-secondary" />
                      </div>
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap gap-2 pt-2">
                {mod.practiceTarget && (
                  <Button size="sm" variant="outline" onClick={() => onNavigateRoute(mod.practiceTarget.route)}>
                    {mod.practiceTarget.label}
                  </Button>
                )}
                {mod.assessment && (
                  <Button size="sm" variant="outline" onClick={() => onNavigateRoute(mod.assessment.route)}>
                    {mod.assessment.label}
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
