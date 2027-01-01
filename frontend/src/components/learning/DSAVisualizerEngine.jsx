import React, { useState, useMemo, Suspense, lazy } from "react";
import { ArrowRight, Code2, Cpu, RefreshCw, Box } from "lucide-react";
import {
  DSA_ALGORITHMS,
  DSA_CODE_SNIPPETS,
  generateAlgorithmTrace,
} from "./dsaTraceEngine";

const DSA3DTopologyView = lazy(() => import("./DSA3DTopologyView"));

const CODE_LANGS = ["python", "javascript", "java", "cpp"];

export function DSAVisualizerStage({ stepData, codeLang, onCodeLangChange, customInput, onCustomInputChange, customTarget, onCustomTargetChange, onApplyInput, algoMeta }) {
  const vis = stepData?.visual || {};
  const langKey = CODE_LANGS.includes(codeLang) ? codeLang : "python";
  const snippetLines = (DSA_CODE_SNIPPETS[algoMeta.id]?.[langKey]) || [];
  const [topology3D, setTopology3D] = useState(false);
  const supportsSpatial3D = vis.kind === "tree" || vis.kind === "graph";

  return (
    <div className="space-y-4 w-full" data-testid="dsa-visualizer-stage">
      {/* Custom Input Controls + Complexity Badges */}
      <div className="p-3 rounded-2xl bg-surface border border-border flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-2">
          <div>
            <label className="block text-[10px] font-mono uppercase text-text-muted mb-1">
              Custom Input
            </label>
            <input
              type="text"
              value={customInput}
              onChange={(e) => onCustomInputChange(e.target.value)}
              aria-label="Custom algorithm input"
              className="px-2.5 py-1.5 rounded-xl border border-border bg-bg-base text-xs font-mono text-text-primary w-44 sm:w-52"
            />
          </div>
          {algoMeta.defaultTarget !== "" && (
            <div>
              <label className="block text-[10px] font-mono uppercase text-text-muted mb-1">
                Target
              </label>
              <input
                type="text"
                value={customTarget}
                onChange={(e) => onCustomTargetChange(e.target.value)}
                aria-label="Algorithm target value"
                className="px-2.5 py-1.5 rounded-xl border border-border bg-bg-base text-xs font-mono text-text-primary w-20"
              />
            </div>
          )}
          <button
            type="button"
            onClick={onApplyInput}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold cursor-pointer"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Trace Input</span>
          </button>
        </div>

        <div className="flex items-center gap-2 text-[11px] font-mono">
          <span className="px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-text-primary">
            Time: <strong className="text-primary-600 dark:text-primary-400">{algoMeta.time}</strong>
          </span>
          <span className="px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-text-primary">
            Space: <strong className="text-secondary-accent">{algoMeta.space}</strong>
          </span>
        </div>
      </div>

      {/* Visual Structure Canvas */}
      <div className="p-4 sm:p-5 rounded-2xl bg-surface border border-border min-h-[195px] flex flex-col items-center justify-center relative">
        {supportsSpatial3D && (
          <div className="w-full flex justify-end mb-2">
            <button
              type="button"
              onClick={() => setTopology3D((v) => !v)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-border bg-surface-2 hover:border-primary-500/50 text-[11px] font-mono font-semibold text-text-primary cursor-pointer"
            >
              <Box className="w-3.5 h-3.5 text-primary-500" />
              <span>{topology3D ? "2D Diagram" : "3D Topology"}</span>
            </button>
          </div>
        )}

        {supportsSpatial3D && topology3D ? (
          <div className="w-full rounded-xl border border-border bg-bg-base/75 overflow-hidden">
            <Suspense fallback={<div className="p-6 text-center text-xs font-mono text-text-muted">Loading 3D Topology...</div>}>
              <DSA3DTopologyView visual={vis} />
            </Suspense>
          </div>
        ) : (
          <>
            {vis.kind === "tree" && (
              <div className="w-full max-w-xl" data-testid="dsa-tree-diagram">
                <svg viewBox="0 0 100 58" className="w-full h-44 sm:h-52 overflow-visible" role="img" aria-label="Binary Search Tree traversal diagram">
                  {(vis.nodes || []).map((node) => {
                    if (node.parent === null || !vis.nodes[node.parent]) return null;
                    const p = vis.nodes[node.parent];
                    const onPath = (vis.visitedIds || []).includes(node.id) && (vis.visitedIds || []).includes(p.id);
                    return (
                      <line
                        key={`e-${node.id}`}
                        x1={p.x}
                        y1={p.y * 0.56 + 6}
                        x2={node.x}
                        y2={node.y * 0.56 + 6}
                        stroke={onPath ? "var(--primary-500)" : "var(--border-strong)"}
                        strokeWidth={onPath ? "1.1" : "0.6"}
                        strokeDasharray={onPath ? undefined : "1.5,1.2"}
                      />
                    );
                  })}
                  {(vis.nodes || []).map((node) => {
                    const isFound = vis.foundId === node.id;
                    const isActive = vis.activeId === node.id;
                    const isVisited = (vis.visitedIds || []).includes(node.id);
                    const cx = node.x;
                    const cy = node.y * 0.56 + 6;
                    const fill = isFound
                      ? "#059669"
                      : isActive
                        ? "#C83E21"
                        : isVisited
                          ? "rgba(15, 118, 110, 0.25)"
                          : "var(--surface-2)";
                    const stroke = isFound
                      ? "#10B981"
                      : isActive
                        ? "#F06A4E"
                        : isVisited
                          ? "#0F766E"
                          : "var(--border-strong)";
                    const txtColor = isFound || isActive ? "#FFFFFF" : "var(--text-primary)";
                    return (
                      <g key={node.id}>
                        <circle cx={cx} cy={cy} r={isActive || isFound ? 5.1 : 4.4} fill={fill} stroke={stroke} strokeWidth="0.9" />
                        <text x={cx} y={cy + 1.3} textAnchor="middle" fontSize="3.4" fontWeight="700" fontFamily="monospace" fill={txtColor}>
                          {node.val}
                        </text>
                      </g>
                    );
                  })}
                </svg>
                <div className="text-center text-[11px] font-mono text-text-muted mt-1">
                  Path Checked: [{(vis.visitedIds || []).map((id) => vis.nodes[id]?.val).join(" -> ") || "root"}]
                </div>
              </div>
            )}

            {vis.kind === "array" && (
          <div className="flex flex-wrap items-end justify-center gap-2 sm:gap-3 py-2">
            {(vis.items || []).map((val, idx) => {
              const isActive = (vis.activeIndices || []).includes(idx);
              const isSwappedOrFound = (vis.swapped || []).includes(idx) || vis.foundIndex === idx;
              const isLocked = (vis.lockedIndices || []).includes(idx);
              const isElim = (vis.eliminated || []).includes(idx);
              const ptrLabels = Object.entries(vis.pointers || {})
                .filter(([, pIdx]) => pIdx === idx)
                .map(([name]) => name);

              return (
                <div key={idx} className="flex flex-col items-center gap-1.5">
                  <div className="h-4 flex items-center gap-1">
                    {ptrLabels.map((lbl) => (
                      <span
                        key={lbl}
                        className="px-1.5 py-0.5 rounded bg-primary-600 text-white text-[9px] font-mono font-bold uppercase"
                      >
                        {lbl}
                      </span>
                    ))}
                  </div>
                  <div
                    className={`w-12 h-12 sm:w-14 sm:h-14 rounded-xl border-2 flex items-center justify-center font-mono font-extrabold text-sm transition-all ${
                      isSwappedOrFound
                        ? "bg-emerald-600 text-white border-emerald-400 scale-105 shadow-md"
                        : isActive
                          ? "bg-primary-600 text-white border-primary-400 scale-105 shadow-md"
                          : isLocked
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/40"
                            : isElim
                              ? "bg-surface-2 text-text-muted border-border opacity-40"
                              : "bg-surface-2 text-text-primary border-border-strong"
                    }`}
                  >
                    {val}
                  </div>
                  <span className="text-[10px] font-mono text-text-muted">[{idx}]</span>
                </div>
              );
            })}
          </div>
        )}

        {(vis.kind === "stack" || vis.kind === "queue") && (
          <div className="space-y-3 text-center w-full">
            <div className="text-[11px] font-mono uppercase text-text-muted">
              {vis.kind === "stack" ? "LIFO Top <- Rightmost Element" : "FIFO Front (Left) -> Rear (Right)"}
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {(vis.items || []).map((val, idx) => (
                <div
                  key={idx}
                  className={`px-4 py-3 rounded-xl border-2 font-mono font-bold text-sm ${
                    val === vis.activeValue
                      ? "bg-primary-600 text-white border-primary-400"
                      : "bg-surface-2 text-text-primary border-border-strong"
                  }`}
                >
                  {val}
                </div>
              ))}
              {vis.poppedValue !== undefined && (
                <span className="px-3 py-1 rounded-full bg-rose-500/15 border border-rose-500/30 text-rose-700 dark:text-rose-300 text-xs font-mono font-bold">
                  Removed: {vis.poppedValue}
                </span>
              )}
            </div>
          </div>
        )}

        {vis.kind === "linked" && (
          <div className="flex flex-wrap items-center justify-center gap-2 py-2">
            {(vis.nodes || []).map((val, idx) => {
              const isCurr = vis.currIndex === idx;
              const isFound = vis.foundIndex === idx;
              return (
                <React.Fragment key={idx}>
                  <div className="flex flex-col items-center gap-1">
                    {isCurr && (
                      <span className="px-1.5 py-0.5 rounded bg-primary-600 text-white text-[9px] font-mono font-bold">
                        curr
                      </span>
                    )}
                    <div
                      className={`px-3.5 py-2.5 rounded-xl border-2 font-mono font-bold text-sm flex items-center gap-2 ${
                        isFound
                          ? "bg-emerald-600 text-white border-emerald-400"
                          : isCurr
                            ? "bg-primary-600 text-white border-primary-400"
                            : "bg-surface-2 text-text-primary border-border-strong"
                      }`}
                    >
                      <span>{val}</span>
                      <span className="text-[10px] opacity-70">| next</span>
                    </div>
                  </div>
                  {idx < vis.nodes.length - 1 ? (
                    <ArrowRight className="w-4 h-4 text-primary-600 dark:text-primary-400 shrink-0" />
                  ) : (
                    <span className="text-xs font-mono text-text-muted ml-1">-&gt; NULL</span>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        )}

        {vis.kind === "dp" && (
          <div className="flex flex-wrap items-center justify-center gap-2 py-2">
            {(vis.dp || []).map((val, idx) => {
              const isTarget = vis.activeIndex === idx;
              const isDep = (vis.deps || []).includes(idx);
              return (
                <div key={idx} className="flex flex-col items-center gap-1">
                  <div
                    className={`w-12 h-12 rounded-xl border-2 flex items-center justify-center font-mono font-bold text-sm ${
                      isTarget
                        ? "bg-primary-600 text-white border-primary-400 scale-105"
                        : isDep
                          ? "bg-amber-500/20 text-amber-800 dark:text-amber-300 border-amber-500/50"
                          : "bg-surface-2 text-text-primary border-border"
                    }`}
                  >
                    {val}
                  </div>
                  <span className="text-[10px] font-mono text-text-muted">dp[{idx}]</span>
                </div>
              );
            })}
          </div>
        )}

        {vis.kind === "graph" && (
          <div className="w-full space-y-3">
            <div className="flex flex-wrap items-center justify-center gap-3">
              {(vis.nodes || []).map((nodeId) => {
                const isCurr = vis.current === nodeId;
                const isVisited = (vis.visited || []).includes(nodeId);
                const inQ = (vis.queue || []).includes(nodeId);
                return (
                  <div key={nodeId} className="flex flex-col items-center gap-1">
                    <div
                      className={`w-12 h-12 rounded-full border-2 flex items-center justify-center font-mono font-bold text-sm transition-all ${
                        isCurr
                          ? "bg-primary-600 text-white border-primary-400 scale-110"
                          : isVisited
                            ? "bg-emerald-600 text-white border-emerald-400"
                            : inQ
                              ? "bg-amber-500/20 text-amber-800 dark:text-amber-200 border-amber-500"
                              : "bg-surface-2 text-text-primary border-border-strong"
                      }`}
                    >
                      {nodeId}
                    </div>
                    <span className="text-[10px] font-mono text-text-muted">
                      {isCurr ? "active" : isVisited ? "visited" : inQ ? "queued" : "unseen"}
                    </span>
                  </div>
                );
              })}
            </div>
            <div className="text-center text-xs font-mono text-text-secondary">
              Queue: [{(vis.queue || []).join(", ") || "empty"}] &nbsp;|&nbsp; Visited: [{(vis.visited || []).join(" -> ") || "none"}]
            </div>
          </div>
        )}
          </>
        )}
      </div>

      {/* Multi-Language Synchronized Code Trace (Display & Trace only) */}
      <div className="rounded-2xl border border-border bg-secondary-950 text-secondary-100 overflow-hidden">
        <div className="px-3.5 py-2 border-b border-border/50 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
          <span className="text-text-muted flex items-center gap-1.5">
            <Code2 className="w-3.5 h-3.5 text-primary-400" />
            Synchronized Reference Trace (Display Only)
          </span>
          <div className="flex items-center gap-1">
            {CODE_LANGS.map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => onCodeLangChange(l)}
                className={`px-2 py-0.5 rounded text-[10px] uppercase font-bold cursor-pointer ${
                  langKey === l ? "bg-primary-600 text-white" : "text-secondary-400 hover:text-white"
                }`}
              >
                {l === "cpp" ? "C++" : l}
              </button>
            ))}
          </div>
        </div>
        <div className="p-3 font-mono text-xs space-y-0.5 overflow-x-auto">
          {snippetLines.map((lineText, idx) => (
            <div
              key={idx}
              className={`px-2 py-0.5 rounded flex items-center gap-3 ${
                stepData.line === idx
                  ? "bg-primary-600/35 text-white border-l-2 border-primary-400 font-semibold"
                  : "text-secondary-300"
              }`}
            >
              <span className="text-[10px] text-secondary-500 w-4 select-none">{idx + 1}</span>
              <span className="whitespace-pre">{lineText}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/**
 * Self-contained standalone DSA Visualizer widget (e.g., for PracticeHub).
 */
export default function DSAVisualizerEngine({ initialAlgorithm = "binary-search" }) {
  const [selectedAlgoId, setSelectedAlgoId] = useState(initialAlgorithm);
  const algoMeta = useMemo(
    () => DSA_ALGORITHMS.find((a) => a.id === selectedAlgoId) || DSA_ALGORITHMS[0],
    [selectedAlgoId]
  );
  const [customInput, setCustomInput] = useState(algoMeta.defaultInput);
  const [customTarget, setCustomTarget] = useState(algoMeta.defaultTarget);
  const [appliedInput, setAppliedInput] = useState(algoMeta.defaultInput);
  const [appliedTarget, setAppliedTarget] = useState(algoMeta.defaultTarget);
  const [stepIdx, setStepIdx] = useState(0);
  const [codeLang, setCodeLang] = useState("python");

  const steps = useMemo(
    () => generateAlgorithmTrace(algoMeta.id, appliedInput, appliedTarget),
    [algoMeta.id, appliedInput, appliedTarget]
  );

  const handleSelectAlgo = (id) => {
    const next = DSA_ALGORITHMS.find((a) => a.id === id) || DSA_ALGORITHMS[0];
    setSelectedAlgoId(next.id);
    setCustomInput(next.defaultInput);
    setCustomTarget(next.defaultTarget);
    setAppliedInput(next.defaultInput);
    setAppliedTarget(next.defaultTarget);
    setStepIdx(0);
  };

  const currentStep = steps[Math.min(stepIdx, steps.length - 1)] || steps[0];

  return (
    <div className="p-4 sm:p-5 rounded-3xl border border-border bg-surface space-y-4 shadow-sm" data-testid="dsa-standalone-lab">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-wider text-primary-600 dark:text-primary-400 font-bold flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5" /> Interactive DSA Visualizer Lab
          </div>
          <h3 className="text-base sm:text-lg font-extrabold text-text-primary mt-0.5">
            {algoMeta.label}
          </h3>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {DSA_ALGORITHMS.map((alg) => (
            <button
              key={alg.id}
              type="button"
              onClick={() => handleSelectAlgo(alg.id)}
              className={`px-2.5 py-1 rounded-xl text-xs font-semibold cursor-pointer border ${
                alg.id === algoMeta.id
                  ? "bg-primary-600 text-white border-primary-600"
                  : "bg-surface-2 text-text-secondary border-border hover:text-text-primary"
              }`}
            >
              {alg.label.split("(")[0].trim()}
            </button>
          ))}
        </div>
      </div>

      <DSAVisualizerStage
        stepData={currentStep}
        codeLang={codeLang}
        onCodeLangChange={setCodeLang}
        customInput={customInput}
        onCustomInputChange={setCustomInput}
        customTarget={customTarget}
        onCustomTargetChange={setCustomTarget}
        onApplyInput={() => {
          setAppliedInput(customInput);
          setAppliedTarget(customTarget);
          setStepIdx(0);
        }}
        algoMeta={algoMeta}
      />

      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border">
        <div className="text-xs text-text-primary">
          <span className="font-bold">{currentStep?.title}:</span>{" "}
          <span className="text-text-secondary">{currentStep?.what}</span>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={stepIdx <= 0}
            onClick={() => setStepIdx((s) => Math.max(0, s - 1))}
            className="px-3 py-1 rounded-lg border border-border bg-surface-2 disabled:opacity-45 text-xs font-semibold cursor-pointer"
          >
            Prev Step
          </button>
          <span className="text-xs font-mono text-text-muted">
            {stepIdx + 1}/{steps.length}
          </span>
          <button
            type="button"
            disabled={stepIdx >= steps.length - 1}
            onClick={() => setStepIdx((s) => Math.min(steps.length - 1, s + 1))}
            className="px-3 py-1 rounded-lg bg-primary-600 text-white disabled:opacity-45 text-xs font-semibold cursor-pointer"
          >
            Next Step
          </button>
        </div>
      </div>
    </div>
  );
}
