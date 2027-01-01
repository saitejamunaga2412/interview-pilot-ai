import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Cpu, Layers, RotateCcw, SkipBack, SkipForward } from "lucide-react";
import {
  DSA_ALGORITHMS,
  generateAlgorithmTrace,
  resolveAlgorithmKey,
} from "../learning/dsaTraceEngine";
import { DSAVisualizerStage } from "../learning/DSAVisualizerEngine";

function extractSampleInput(testCaseInput = "") {
  const raw = String(testCaseInput || "").trim();
  if (!raw) return { arrStr: "", targetStr: "" };
  const nums = raw.match(/-?\d+/g) || [];
  if (nums.length >= 3) {
    return {
      arrStr: nums.slice(0, Math.min(nums.length - 1, 8)).join(", "),
      targetStr: nums[nums.length - 1],
    };
  }
  return { arrStr: nums.join(", "), targetStr: "" };
}

/**
 * Interactive Execution Flow & Memory Inspector for Coding Arena.
 * Enhances problem understanding without altering Monaco or Judge0 run/submit workflows.
 */
export default function CodingExecutionFlowPanel({ problem, language = "python", executionOutput = null }) {
  const algoKey = useMemo(() => {
    const patternTitle = problem?.pattern?.name || "";
    const probTitle = problem?.title || "";
    return resolveAlgorithmKey(`${patternTitle} ${probTitle}`, probTitle);
  }, [problem?.pattern?.name, problem?.title]);

  const algoMeta = useMemo(
    () => DSA_ALGORITHMS.find((a) => a.id === algoKey) || DSA_ALGORITHMS[0],
    [algoKey]
  );

  const sampleParsed = useMemo(
    () => extractSampleInput(problem?.testCases?.[0]?.input),
    [problem?.testCases]
  );

  const [customInput, setCustomInput] = useState(
    () => sampleParsed.arrStr || algoMeta.defaultInput
  );
  const [customTarget, setCustomTarget] = useState(
    () => sampleParsed.targetStr || algoMeta.defaultTarget
  );
  const [appliedInput, setAppliedInput] = useState(
    () => sampleParsed.arrStr || algoMeta.defaultInput
  );
  const [appliedTarget, setAppliedTarget] = useState(
    () => sampleParsed.targetStr || algoMeta.defaultTarget
  );
  const [codeLang, setCodeLang] = useState(
    ["python", "javascript", "java", "cpp"].includes(language) ? language : "python"
  );
  const [stepIdx, setStepIdx] = useState(0);

  const steps = useMemo(
    () => generateAlgorithmTrace(algoMeta.id, appliedInput, appliedTarget),
    [algoMeta.id, appliedInput, appliedTarget]
  );

  const activeStep = steps[Math.min(stepIdx, steps.length - 1)] || steps[0];

  const memorySummary = useMemo(() => {
    const vis = activeStep?.visual || {};
    const heapSize = Array.isArray(vis.items)
      ? `${vis.items.length} elements`
      : Array.isArray(vis.nodes)
        ? `${vis.nodes.length} nodes`
        : Array.isArray(vis.dp)
          ? `${vis.dp.length} DP slots`
          : "O(1) Aux";
    const pointerList = Object.entries(vis.pointers || {})
      .map(([k, v]) => `${k}=${v}`)
      .join(" · ");
    return {
      stackFrame: `${algoMeta.id}(...)`,
      pointers: pointerList || (vis.activeId !== undefined ? `curr=#${vis.activeId}` : "linear scan"),
      heapAlloc: heapSize,
      targetVal: appliedTarget || "N/A",
    };
  }, [activeStep, algoMeta.id, appliedTarget]);

  return (
    <div className="space-y-4" data-testid="coding-execution-flow-panel">
      {/* Header & Pattern Binding */}
      <div className="p-3.5 rounded-xl bg-surface-2 border border-border flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5" /> Interactive Execution &amp; Memory Trace
          </span>
          <h3 className="text-sm font-bold text-text-primary mt-0.5">
            {problem?.pattern?.name ? `${problem.pattern.name} · ` : ""}{algoMeta.label}
          </h3>
        </div>
        {executionOutput && (
          <span
            className={`text-[10px] font-mono px-2.5 py-1 rounded-full border font-semibold ${
              executionOutput.success
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300"
                : "bg-amber-500/10 border-amber-500/30 text-amber-700 dark:text-amber-300"
            }`}
          >
            Last Run: {executionOutput.status || "Completed"}
          </span>
        )}
      </div>

      {/* Live Stack & Heap Memory Frame Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {[
          { k: "Call Stack Frame", v: memorySummary.stackFrame },
          { k: "Active Pointers", v: memorySummary.pointers },
          { k: "Heap / Working Mem", v: memorySummary.heapAlloc },
          { k: "Expected Space", v: problem?.optimalSolution?.spaceComplexity || algoMeta.space },
        ].map((cell) => (
          <div key={cell.k} className="p-2.5 rounded-xl border border-border bg-bg-base">
            <div className="text-[9px] font-mono uppercase tracking-wider text-text-muted">{cell.k}</div>
            <div className="text-xs font-mono font-bold text-text-primary mt-0.5 truncate">{cell.v}</div>
          </div>
        ))}
      </div>

      {/* Deterministic Step Visualizer Stage */}
      <DSAVisualizerStage
        stepData={activeStep}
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

      {/* Step Explanation + Controls */}
      <motion.div
        key={stepIdx}
        initial={{ opacity: 0.75, y: 3 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.16 }}
        className="p-3.5 rounded-xl border border-border bg-surface-2 space-y-2.5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-xs font-bold text-text-primary flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5 text-primary-500" />
            <span>Step {stepIdx + 1} / {steps.length}: {activeStep?.title}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setStepIdx(0)}
              aria-label="Reset execution trace"
              className="p-1.5 rounded-lg border border-border bg-surface hover:bg-surface-hover text-text-secondary cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              disabled={stepIdx <= 0}
              onClick={() => setStepIdx((s) => Math.max(0, s - 1))}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-border bg-surface disabled:opacity-45 text-xs font-semibold cursor-pointer"
            >
              <SkipBack className="w-3 h-3" /> Prev
            </button>
            <button
              type="button"
              disabled={stepIdx >= steps.length - 1}
              onClick={() => setStepIdx((s) => Math.min(steps.length - 1, s + 1))}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary-600 text-white disabled:opacity-45 text-xs font-semibold cursor-pointer"
            >
              Next <SkipForward className="w-3 h-3" />
            </button>
          </div>
        </div>
        <p className="text-xs text-text-secondary leading-relaxed">{activeStep?.what}</p>
        <div className="text-[11px] font-mono text-emerald-700 dark:text-emerald-300">
          State Expected: {activeStep?.expected}
        </div>
      </motion.div>
    </div>
  );
}
