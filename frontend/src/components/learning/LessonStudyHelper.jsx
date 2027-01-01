import React, { useState, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
  BookOpen, Lightbulb, CheckCircle2, AlertTriangle,
  ListChecks, ArrowRight, Eye, EyeOff, Code2, Sparkles
} from "lucide-react";

const TABS = [
  { id: "explain", label: "Concept Guide", icon: BookOpen },
  { id: "hints", label: "Hints", icon: Lightbulb },
  { id: "solution", label: "Step Solution", icon: ListChecks },
  { id: "mistakes", label: "Common Mistakes", icon: AlertTriangle },
  { id: "summary", label: "Recap & Next", icon: CheckCircle2 },
];

/**
 * Deterministic structured study assistant for lessons.
 * Replaces conversational chatbot UI with structured, non-chat learning guidance.
 */
export default function LessonStudyHelper({
  topic,
  topicExtras = {},
  explanationLevel = "beginner",
  sqlQuery = "",
  courseSidebar = null,
}) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState("explain");
  const [hintLevel, setHintLevel] = useState(0);
  const [showSolutionCode, setShowSolutionCode] = useState(false);

  const exercises = useMemo(() => {
    const list = topicExtras?.exercises || topic?.exercises || [];
    return Array.isArray(list) ? list : [];
  }, [topicExtras, topic]);

  const primaryExercise = exercises[0] || null;

  const levelContent = useMemo(() => {
    const lvl = topic?.levels?.[explanationLevel];
    if (typeof lvl === "string" && lvl.trim()) return lvl;
    if (lvl && typeof lvl === "object" && lvl.explanation) return lvl.explanation;
    return (
      topic?.[`${explanationLevel}Explanation`] ||
      topic?.definition ||
      topic?.summary ||
      "Study the core visualization above and trace how each input transforms step by step."
    );
  }, [topic, explanationLevel]);

  const structuredSteps = useMemo(() => {
    if (Array.isArray(topic?.realWorldUseCases) && topic.realWorldUseCases.length > 0 && activeTab === "summary") {
      return topic.realWorldUseCases;
    }
    if (Array.isArray(topicExtras?.steps) && topicExtras.steps.length > 0) {
      return topicExtras.steps;
    }
    const baseSteps = [
      `Identify inputs & constraints: ${topic?.title || "This topic"} operates on structured state transitions.`,
      `Trace execution order: Observe how each step mutates variables, pointers, or rows in sequence.`,
      `Verify boundary cases: Check empty input, single-element input, NULLs, or edge conditions before finalizing.`,
    ];
    if (sqlQuery && sqlQuery.trim()) {
      baseSteps.unshift(`Inspect active query clauses: FROM/JOIN -> WHERE filter -> SELECT/GROUP/ORDER execution order.`);
    }
    return baseSteps;
  }, [topic, topicExtras, sqlQuery, activeTab]);

  const mistakesList = useMemo(() => {
    const list = topic?.commonMistakes || topicExtras?.commonMistakes || [];
    if (Array.isArray(list) && list.length > 0) return list;
    return [
      "Assuming step order without checking boundary conditions or null/empty values.",
      "Modifying shared state prematurely before verifying intermediate output.",
    ];
  }, [topic, topicExtras]);

  const hint1 =
    primaryExercise?.hint ||
    topic?.hint ||
    `Break "${topic?.title || "this concept"}" into: (1) source inputs, (2) transformation rule, and (3) expected shape.`;

  const hint2 =
    primaryExercise?.expectedOutput ||
    topic?.interviewTip ||
    (topic?.expectedSql
      ? "Compare your query columns, row ordering, and filter predicate carefully against the Expected Output task."
      : "Walk through one minimal 3-item example manually using the step controls above.");

  const solutionSnippet =
    topic?.expectedSql ||
    primaryExercise?.solution ||
    topicExtras?.examples?.[0]?.code ||
    topic?.codeExamples?.python ||
    "";

  return (
    <div
      data-testid="lesson-study-helper"
      className="bg-surface border border-border rounded-2xl shadow-sm overflow-hidden"
    >
      {/* Header */}
      <div className="px-5 py-4 bg-surface-2 border-b border-border flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center justify-center w-6 h-6 rounded-md bg-primary-600 text-white text-xs font-bold">
              SG
            </span>
            <h3 className="text-sm font-bold text-text-primary">
              Structured Study Guide — {topic?.title || "Lesson Reference"}
            </h3>
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            Step-by-step hints, verification walkthroughs, and takeaways calibrated for{" "}
            <span className="font-semibold text-primary-600 dark:text-primary-400 uppercase">{explanationLevel}</span> depth.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5" role="tablist" aria-label="Study Guide Sections">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                  active
                    ? "bg-primary-600 text-white shadow-xs"
                    : "bg-surface text-text-secondary border border-border hover:bg-surface-hover hover:text-text-primary"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Deterministic Body */}
      <div className="p-5 sm:p-6 space-y-4">
        {activeTab === "explain" && (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-surface-2 border border-border">
              <div className="text-[11px] font-mono uppercase tracking-wider text-text-muted mb-1">
                Core Idea ({explanationLevel})
              </div>
              <p className="text-sm text-text-primary leading-relaxed whitespace-pre-line">
                {levelContent}
              </p>
            </div>
            {topic?.timeComplexity || topic?.spaceComplexity ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="p-3.5 rounded-xl border border-border bg-surface">
                  <div className="text-[11px] font-mono uppercase text-text-muted">Time Complexity</div>
                  <div className="text-sm font-mono font-bold text-text-primary mt-1">
                    {topic.timeComplexity || "Context dependent"}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl border border-border bg-surface">
                  <div className="text-[11px] font-mono uppercase text-text-muted">Space Complexity</div>
                  <div className="text-sm font-mono font-bold text-text-primary mt-1">
                    {topic.spaceComplexity || "Context dependent"}
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        )}

        {activeTab === "hints" && (
          <div className="space-y-3">
            {primaryExercise?.prompt && (
              <div className="p-3.5 rounded-xl bg-primary-50 dark:bg-primary-900/20 border border-primary-200 dark:border-primary-800">
                <div className="text-[11px] font-mono uppercase font-bold text-primary-700 dark:text-primary-300">
                  Active Practice Focus
                </div>
                <p className="text-sm text-text-primary mt-1">{primaryExercise.prompt}</p>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setHintLevel((prev) => (prev >= 1 ? 0 : 1))}
                className="px-3 py-1.5 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-xs font-semibold text-text-primary cursor-pointer"
              >
                {hintLevel >= 1 ? "Hide Hint 1" : "Reveal Hint 1 (Approach)"}
              </button>
              <button
                type="button"
                onClick={() => setHintLevel((prev) => (prev >= 2 ? 1 : 2))}
                className="px-3 py-1.5 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-xs font-semibold text-text-primary cursor-pointer"
              >
                {hintLevel >= 2 ? "Hide Hint 2" : "Reveal Hint 2 (Edge Check)"}
              </button>
            </div>

            {hintLevel >= 1 && (
              <div className="p-3.5 rounded-xl border border-amber-300 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/30 text-sm text-text-primary">
                <span className="font-bold text-amber-800 dark:text-amber-300">Hint 1: </span>
                {hint1}
              </div>
            )}
            {hintLevel >= 2 && (
              <div className="p-3.5 rounded-xl border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/30 text-sm text-text-primary">
                <span className="font-bold text-emerald-800 dark:text-emerald-300">Hint 2: </span>
                {hint2}
              </div>
            )}
          </div>
        )}

        {activeTab === "solution" && (
          <div className="space-y-4">
            <ol className="space-y-2.5">
              {structuredSteps.map((st, idx) => (
                <li key={idx} className="flex items-start gap-3 p-3 rounded-xl bg-surface-2 border border-border text-sm text-text-primary">
                  <span className="shrink-0 w-6 h-6 rounded-full bg-primary-600 text-white text-xs font-bold flex items-center justify-center">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{typeof st === "string" ? st : st?.description || JSON.stringify(st)}</span>
                </li>
              ))}
            </ol>

            {solutionSnippet && (
              <div className="space-y-2">
                <button
                  type="button"
                  onClick={() => setShowSolutionCode((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-surface hover:bg-surface-hover text-xs font-semibold text-text-primary cursor-pointer"
                >
                  {showSolutionCode ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  <span>{showSolutionCode ? "Hide Reference Solution" : "Reveal Reference Solution"}</span>
                </button>

                {showSolutionCode && (
                  <pre className="p-4 rounded-xl bg-secondary-950 text-secondary-100 border border-border text-xs font-mono overflow-x-auto leading-relaxed">
                    {solutionSnippet}
                  </pre>
                )}
              </div>
            )}
          </div>
        )}

        {activeTab === "mistakes" && (
          <ul className="space-y-2.5">
            {mistakesList.map((m, idx) => (
              <li
                key={idx}
                className="flex items-start gap-2.5 p-3.5 rounded-xl border border-rose-300 dark:border-rose-800/70 bg-rose-50 dark:bg-rose-950/25 text-sm text-text-primary"
              >
                <AlertTriangle className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                <span>{m}</span>
              </li>
            ))}
          </ul>
        )}

        {activeTab === "summary" && (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-surface-2 border border-border">
              <div className="text-[11px] font-mono uppercase tracking-wider text-text-muted mb-1">
                Key Lesson Summary
              </div>
              <p className="text-sm text-text-primary leading-relaxed">
                {topic?.summaryRecap || topic?.summary || topic?.definition || `Complete the practice check below to lock in ${topic?.title || "this concept"}.`}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => navigate(`/arena?topic=${encodeURIComponent(topic?.topicId || "")}`)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold cursor-pointer"
              >
                <Code2 className="w-3.5 h-3.5" />
                <span>Solve Related Coding Problems</span>
              </button>
              {courseSidebar?.nextTopic && (
                <button
                  type="button"
                  onClick={() => navigate(`/learning/${courseSidebar.nextTopic.topicId}`)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-border bg-surface hover:bg-surface-hover text-xs font-bold text-text-primary cursor-pointer"
                >
                  <span>Next: {courseSidebar.nextTopic.title}</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
