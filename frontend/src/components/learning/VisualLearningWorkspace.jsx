import React, { useState, useEffect, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
  Play, Pause, SkipBack, SkipForward, RotateCcw,
  Sun, Moon, Search, CheckCircle2, PanelLeftClose, PanelLeftOpen,
  ArrowLeft, ArrowRight, Sparkles, AlertCircle, Target
} from "lucide-react";
import { useTheme } from "../../contexts/ThemeProvider";

/**
 * Reusable interactive visual learning workbench inspired by Well-Structured Queries & CodeSketch.
 * Coordinates Top Header -> Left Curriculum -> Center Visual Canvas -> Right Step Explanation -> Bottom Controls.
 */
export default function VisualLearningWorkspace({
  courseTitle = "Learning Track",
  moduleTitle = "Core Concept",
  topicTitle = "Lesson",
  courseSidebar = null,
  explanationLevel = "beginner",
  onLevelChange = null,
  steps = [],
  renderVisualStage = null,
  externalStepIndex = null,
  onStepChange = null,
  onResetVisualizer = null,
  lessonProgressPercent = 0,
  isCompleted = false,
  markingComplete = false,
  onMarkComplete = null,
  commonMistakeFallback = "",
  expectedOutputFallback = "",
}) {
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [curriculumSearch, setCurriculumSearch] = useState("");
  const [internalStep, setInternalStep] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

  const safeSteps = useMemo(() => {
    if (Array.isArray(steps) && steps.length > 0) return steps;
    return [
      {
        title: "Concept Overview",
        what: `Observe how inputs flow through ${topicTitle}.`,
        why: "Visualizing intermediate state prevents hidden off-by-one or logical errors.",
        expected: expectedOutputFallback || "Clear state transformation from source data to output.",
        mistake: commonMistakeFallback || "Skipping boundary checks before finalizing output.",
      },
    ];
  }, [steps, topicTitle, expectedOutputFallback, commonMistakeFallback]);

  const currentStep =
    externalStepIndex !== null && externalStepIndex !== undefined
      ? Math.max(0, Math.min(externalStepIndex, safeSteps.length - 1))
      : Math.max(0, Math.min(internalStep, safeSteps.length - 1));

  const setStep = (nextOrUpdater) => {
    const resolved =
      typeof nextOrUpdater === "function" ? nextOrUpdater(currentStep) : nextOrUpdater;
    const bounded = Math.max(0, Math.min(resolved, safeSteps.length - 1));
    setInternalStep(bounded);
    if (onStepChange) onStepChange(bounded);
  };

  // Reset step on topic change
  useEffect(() => {
    setIsPlaying(false);
    setInternalStep(0);
    if (onStepChange) onStepChange(0);
  }, [topicTitle]);

  // Playback timer
  useEffect(() => {
    if (!isPlaying) return undefined;
    if (currentStep >= safeSteps.length - 1) {
      setIsPlaying(false);
      return undefined;
    }
    const intervalMs = Math.max(350, Math.round(1300 / speed));
    const timer = setTimeout(() => {
      setStep((prev) => {
        if (prev + 1 >= safeSteps.length - 1) {
          setIsPlaying(false);
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => clearTimeout(timer);
  }, [isPlaying, currentStep, safeSteps.length, speed]);

  const handleReset = () => {
    setIsPlaying(false);
    setStep(0);
    if (onResetVisualizer) onResetVisualizer();
  };

  const activeStepData = safeSteps[currentStep] || safeSteps[0];

  const filteredModules = useMemo(() => {
    const mods = courseSidebar?.modules || [];
    const q = curriculumSearch.trim().toLowerCase();
    if (!q) return mods;
    return mods
      .map((m) => ({
        ...m,
        topics: (m.topics || []).filter(
          (t) =>
            (t.title || "").toLowerCase().includes(q) ||
            (m.title || "").toLowerCase().includes(q)
        ),
      }))
      .filter((m) => m.topics.length > 0);
  }, [courseSidebar, curriculumSearch]);

  const coursePct = useMemo(() => {
    if (courseSidebar?.totalTopics > 0) {
      return Math.round(((courseSidebar.completedTopics || 0) / courseSidebar.totalTopics) * 100);
    }
    return lessonProgressPercent || 0;
  }, [courseSidebar, lessonProgressPercent]);

  return (
    <section
      data-testid="visual-learning-workspace"
      className="rounded-3xl border border-border bg-surface shadow-sm overflow-hidden"
    >
      {/* TOP WORKBENCH BAR */}
      <div className="px-4 sm:px-6 py-3.5 bg-surface-2 border-b border-border flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          {courseSidebar?.modules?.length > 0 && (
            <button
              type="button"
              onClick={() => setSidebarOpen((v) => !v)}
              aria-label={sidebarOpen ? "Collapse Curriculum Sidebar" : "Expand Curriculum Sidebar"}
              className="p-2 rounded-xl border border-border bg-surface hover:bg-surface-hover text-text-secondary hover:text-text-primary cursor-pointer"
            >
              {sidebarOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
            </button>
          )}
          <div className="min-w-0">
            <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 truncate">
              {courseTitle} &middot; {moduleTitle}
            </div>
            <h2 className="text-base sm:text-lg font-extrabold text-text-primary truncate">
              {topicTitle}
            </h2>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Explanation Level Toggle */}
          {onLevelChange && (
            <div
              className="flex items-center gap-1 bg-surface p-1 rounded-xl border border-border"
              role="group"
              aria-label="Explanation Depth"
            >
              {["beginner", "intermediate", "advanced"].map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => onLevelChange(lvl)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold capitalize transition-colors cursor-pointer ${
                    explanationLevel === lvl
                      ? "bg-primary-600 text-white"
                      : "text-text-secondary hover:text-text-primary"
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>
          )}

          {/* Course Progress Indicator */}
          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-surface border border-border">
            <span className="text-[11px] font-mono text-text-muted">Progress</span>
            <div className="w-20 h-2 rounded-full bg-surface-2 overflow-hidden border border-border">
              <div
                className="h-full bg-primary-600 transition-all duration-300"
                style={{ width: `${coursePct}%` }}
              />
            </div>
            <span className="text-[11px] font-mono font-bold text-text-primary">{coursePct}%</span>
          </div>

          {/* Quick Theme Switcher */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle workspace light or dark theme"
            className="p-2 rounded-xl border border-border bg-surface hover:bg-surface-hover text-text-secondary hover:text-text-primary cursor-pointer"
          >
            {theme === "dark" ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* BODY SPLIT: LEFT CURRICULUM + CENTER VISUAL STAGE + RIGHT STEP EXPLANATION */}
      <div className="grid grid-cols-1 lg:grid-cols-12 min-h-[420px]">
        {/* LEFT PANEL — Curriculum Navigation */}
        {courseSidebar?.modules?.length > 0 && sidebarOpen && (
          <aside
            aria-label="Course Curriculum Navigation"
            className="lg:col-span-3 border-b lg:border-b-0 lg:border-r border-border bg-surface-2/60 p-3.5 flex flex-col gap-3 max-h-[540px]"
          >
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={curriculumSearch}
                onChange={(e) => setCurriculumSearch(e.target.value)}
                placeholder="Filter lessons..."
                aria-label="Filter curriculum lessons"
                className="w-full pl-8 pr-3 py-1.5 rounded-xl border border-border bg-surface text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500/40"
              />
            </div>

            <div className="overflow-y-auto space-y-3 pr-1 flex-1">
              {filteredModules.map((mod) => (
                <div key={mod.moduleId} className="space-y-1">
                  <div className="text-[10px] font-mono font-bold uppercase tracking-wider text-text-muted px-1">
                    {mod.title}
                  </div>
                  <div className="space-y-1">
                    {(mod.topics || []).map((item) => (
                      <button
                        key={item.topicId}
                        type="button"
                        onClick={() => navigate(`/learning/${item.topicId}`)}
                        className={`w-full text-left px-2.5 py-2 rounded-xl text-xs flex items-center justify-between gap-2 transition-colors cursor-pointer ${
                          item.isCurrent
                            ? "bg-primary-600 text-white font-bold shadow-xs"
                            : "text-text-secondary hover:bg-surface hover:text-text-primary"
                        }`}
                      >
                        <span className="truncate">{item.title}</span>
                        {item.completed && (
                          <CheckCircle2
                            className={`w-3.5 h-3.5 shrink-0 ${
                              item.isCurrent ? "text-white" : "text-emerald-600 dark:text-emerald-400"
                            }`}
                          />
                        )}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
              {filteredModules.length === 0 && (
                <p className="text-xs text-text-muted px-2 py-4 text-center">No matching lessons.</p>
              )}
            </div>
          </aside>
        )}

        {/* CENTER PANEL — Main Visual Demonstration Canvas */}
        <div
          className={`${
            courseSidebar?.modules?.length > 0 && sidebarOpen ? "lg:col-span-6" : "lg:col-span-8"
          } bg-visual-grid bg-bg-base/70 p-4 sm:p-6 flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-border`}
        >
          <div className="flex items-center justify-between gap-2 mb-3">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-bold uppercase tracking-wider px-2.5 py-1 rounded-full bg-surface border border-border text-text-secondary">
              <Sparkles className="w-3 h-3 text-primary-600 dark:text-primary-400" />
              Interactive Visual Stage
            </span>
            <span className="text-[11px] font-mono text-text-muted">
              Step {currentStep + 1} / {safeSteps.length}
            </span>
          </div>

          <div className="flex-1 flex flex-col justify-center">
            {renderVisualStage ? renderVisualStage(activeStepData, currentStep, { setStep, isPlaying, speed }) : null}
          </div>
        </div>

        {/* RIGHT PANEL — Structured Step Explanation */}
        <aside
          aria-label="Synchronized Step Explanation"
          className={`${
            courseSidebar?.modules?.length > 0 && sidebarOpen ? "lg:col-span-3" : "lg:col-span-4"
          } bg-surface p-4 sm:p-5 flex flex-col justify-between gap-4`}
        >
          <div className="space-y-3.5">
            <div>
              <div className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
                Step {currentStep + 1} of {safeSteps.length}
              </div>
              <h3 className="text-base font-bold text-text-primary mt-0.5">
                {activeStepData.title || `Phase ${currentStep + 1}`}
              </h3>
            </div>

            <div className="p-3 rounded-xl bg-surface-2 border border-border">
              <div className="text-[10px] font-mono uppercase font-bold text-text-muted mb-1">
                What Happens
              </div>
              <p className="text-xs sm:text-sm text-text-primary leading-relaxed">
                {activeStepData.what || activeStepData.description || "Inspect the state change on the canvas."}
              </p>
            </div>

            {activeStepData.why && (
              <div className="p-3 rounded-xl bg-surface border border-border">
                <div className="text-[10px] font-mono uppercase font-bold text-text-muted mb-1">
                  Why It Matters
                </div>
                <p className="text-xs text-text-secondary leading-relaxed">
                  {activeStepData.why}
                </p>
              </div>
            )}

            {(activeStepData.expected || expectedOutputFallback) && (
              <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/60">
                <div className="text-[10px] font-mono uppercase font-bold text-emerald-700 dark:text-emerald-300 mb-1 flex items-center gap-1">
                  <Target className="w-3 h-3" /> Expected Output
                </div>
                <p className="text-xs text-emerald-950 dark:text-emerald-100 leading-relaxed">
                  {activeStepData.expected || expectedOutputFallback}
                </p>
              </div>
            )}

            {(activeStepData.mistake || commonMistakeFallback) && (
              <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/25 border border-rose-200 dark:border-rose-800/60">
                <div className="text-[10px] font-mono uppercase font-bold text-rose-700 dark:text-rose-300 mb-1 flex items-center gap-1">
                  <AlertCircle className="w-3 h-3" /> Watch Out
                </div>
                <p className="text-xs text-rose-950 dark:text-rose-100 leading-relaxed">
                  {activeStepData.mistake || commonMistakeFallback}
                </p>
              </div>
            )}
          </div>
        </aside>
      </div>

      {/* BOTTOM PLAYBACK + LESSON PROGRESSION CONTROLS */}
      <div className="px-4 sm:px-6 py-3.5 bg-surface-2 border-t border-border flex flex-col md:flex-row md:items-center justify-between gap-3">
        {/* Step Scrub Dots + Playback Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setIsPlaying(false);
              setStep((s) => s - 1);
            }}
            disabled={currentStep <= 0}
            aria-label="Previous step"
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-border bg-surface hover:bg-surface-hover disabled:opacity-45 text-xs font-semibold text-text-primary cursor-pointer disabled:cursor-not-allowed"
          >
            <SkipBack className="w-3.5 h-3.5" />
            <span>Prev</span>
          </button>

          <button
            type="button"
            onClick={() => {
              if (currentStep >= safeSteps.length - 1) setStep(0);
              setIsPlaying((p) => !p);
            }}
            aria-label={isPlaying ? "Pause animation" : "Play animation"}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold cursor-pointer shadow-xs"
          >
            {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            <span>{isPlaying ? "Pause" : "Play"}</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setIsPlaying(false);
              setStep((s) => s + 1);
            }}
            disabled={currentStep >= safeSteps.length - 1}
            aria-label="Next step"
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-border bg-surface hover:bg-surface-hover disabled:opacity-45 text-xs font-semibold text-text-primary cursor-pointer disabled:cursor-not-allowed"
          >
            <span>Next</span>
            <SkipForward className="w-3.5 h-3.5" />
          </button>

          <button
            type="button"
            onClick={handleReset}
            aria-label="Reset visualizer"
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-border bg-surface hover:bg-surface-hover text-xs font-semibold text-text-secondary cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>

          {/* Speed selector */}
          <div className="flex items-center gap-1 bg-surface border border-border rounded-xl px-1.5 py-1 ml-1">
            {[0.75, 1, 1.5, 2].map((spd) => (
              <button
                key={spd}
                type="button"
                onClick={() => setSpeed(spd)}
                className={`px-2 py-0.5 rounded-lg text-[11px] font-mono font-bold cursor-pointer ${
                  speed === spd
                    ? "bg-primary-600 text-white"
                    : "text-text-muted hover:text-text-primary"
                }`}
              >
                {spd}x
              </button>
            ))}
          </div>

          {/* Step Dots */}
          <div className="hidden sm:flex items-center gap-1.5 ml-2" role="group" aria-label="Step Timeline">
            {safeSteps.map((_, idx) => (
              <button
                key={idx}
                type="button"
                aria-label={`Jump to step ${idx + 1}`}
                onClick={() => {
                  setIsPlaying(false);
                  setStep(idx);
                }}
                className={`h-2 rounded-full transition-all cursor-pointer ${
                  idx === currentStep
                    ? "w-6 bg-primary-600"
                    : idx < currentStep
                      ? "w-2 bg-emerald-500"
                      : "w-2 bg-border-strong hover:bg-text-muted"
                }`}
              />
            ))}
          </div>
        </div>

        {/* Lesson Progression Actions */}
        <div className="flex flex-wrap items-center gap-2">
          {courseSidebar?.prevTopic && (
            <button
              type="button"
              onClick={() => navigate(`/learning/${courseSidebar.prevTopic.topicId}`)}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-border bg-surface hover:bg-surface-hover text-xs font-bold text-text-primary cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Prev Lesson</span>
            </button>
          )}

          {onMarkComplete && (
            <button
              type="button"
              onClick={onMarkComplete}
              disabled={markingComplete || isCompleted}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold cursor-pointer transition-colors ${
                isCompleted
                  ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30"
                  : "bg-secondary-900 dark:bg-primary-600 text-white hover:opacity-90"
              }`}
            >
              {isCompleted ? "Completed ✓" : markingComplete ? "Saving..." : "Mark Complete"}
            </button>
          )}

          {courseSidebar?.nextTopic && (
            <button
              type="button"
              onClick={() => navigate(`/learning/${courseSidebar.nextTopic.topicId}`)}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-bold cursor-pointer"
            >
              <span>Next Lesson</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
