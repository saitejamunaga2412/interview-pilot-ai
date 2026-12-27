import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Award,
  BookOpen,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  Compass,
  TrendingUp,
  Wrench,
} from "lucide-react";
import { Card, CardContent } from "../ui/Card";
import { Button } from "../ui/Button";
import { cn } from "../../utils/cn";
import journeyIsometricImg from "../../assets/dashboard/placement-journey-isometric.webp";

function StageMiniDiagram({ stageId, progressPct, isCompleted }) {
  if (stageId === "assess") {
    return (
      <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
        <rect x="6" y="8" width="108" height="52" rx="10" className="fill-surface stroke-border" strokeWidth="1.5" />
        <rect x="20" y="38" width="14" height="14" rx="3" className="fill-primary-500/35" />
        <rect x="40" y="28" width="14" height="24" rx="3" className="fill-primary-500/65" />
        <rect x="60" y="20" width="14" height="32" rx="3" className={isCompleted ? "fill-emerald-500" : "fill-primary-600"} />
        <path d="M84 36 L92 44 L106 24" fill="none" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" className={isCompleted ? "stroke-emerald-500" : "stroke-text-muted/50"} />
      </svg>
    );
  }
  if (stageId === "learn") {
    return (
      <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
        <rect x="10" y="10" width="100" height="48" rx="10" className="fill-surface stroke-border" strokeWidth="1.5" />
        <rect x="20" y="19" width="44" height="8" rx="4" className="fill-primary-600" />
        <rect x="20" y="32" width="76" height="6" rx="3" className="fill-text-muted/25" />
        <rect x="20" y="42" width="58" height="6" rx="3" className="fill-text-muted/20" />
        <circle cx="92" cy="23" r="6" className={progressPct > 0 ? "fill-emerald-500" : "fill-border"} />
      </svg>
    );
  }
  if (stageId === "practise") {
    return (
      <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
        <rect x="8" y="8" width="104" height="52" rx="10" className="fill-[#141820] stroke-border" strokeWidth="1.5" />
        <circle cx="20" cy="18" r="2.5" fill="#EF4444" />
        <circle cx="28" cy="18" r="2.5" fill="#F59E0B" />
        <circle cx="36" cy="18" r="2.5" fill="#10B981" />
        <rect x="18" y="27" width="38" height="5" rx="2.5" fill="#F06A4E" />
        <rect x="26" y="36" width="54" height="4" rx="2" fill="#94A3B8" opacity="0.6" />
        <rect x="26" y="44" width="42" height="4" rx="2" fill="#10B981" opacity="0.85" />
      </svg>
    );
  }
  if (stageId === "evaluate") {
    return (
      <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
        <rect x="8" y="8" width="104" height="52" rx="10" className="fill-surface stroke-border" strokeWidth="1.5" />
        <circle cx="34" cy="34" r="14" className="fill-primary-500/15 stroke-primary-500" strokeWidth="2" />
        <circle cx="34" cy="34" r="5" className="fill-primary-600" />
        <rect x="58" y="23" width="42" height="6" rx="3" className="fill-text-muted/30" />
        <rect x="58" y="34" width="34" height="6" rx="3" className="fill-emerald-500/70" />
        <rect x="58" y="45" width="26" height="5" rx="2.5" className="fill-text-muted/20" />
      </svg>
    );
  }
  if (stageId === "improve") {
    return (
      <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
        <rect x="12" y="8" width="44" height="52" rx="8" className="fill-surface stroke-border" strokeWidth="1.5" />
        <rect x="20" y="18" width="28" height="5" rx="2.5" className="fill-primary-600" />
        <rect x="20" y="28" width="24" height="4" rx="2" className="fill-text-muted/30" />
        <rect x="20" y="36" width="28" height="4" rx="2" className="fill-text-muted/25" />
        <path d="M62 34 L74 34" className="stroke-primary-500" strokeWidth="2" strokeLinecap="round" />
        <rect x="78" y="14" width="30" height="40" rx="8" className="fill-emerald-500/12 stroke-emerald-500/60" strokeWidth="1.5" />
        <path d="M87 34 L92 39 L101 28" fill="none" className="stroke-emerald-500" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 120 68" className="w-28 h-16 shrink-0" aria-hidden="true">
      <rect x="8" y="8" width="104" height="52" rx="10" className="fill-surface stroke-border" strokeWidth="1.5" />
      <path
        d="M18 48 L40 38 L62 42 L84 26 L102 18"
        fill="none"
        className="stroke-primary-600"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="102" cy="18" r="4" className="fill-emerald-500" />
    </svg>
  );
}

/**
 * Interactive 6-Stage Personalized Placement Journey (01 Assess -> 06 Track).
 * Horizontal connected roadmap on desktop, compact grid on tablet, vertical timeline on mobile.
 */
export default function PlacementJourney3DWidget({
  readinessScore = 0,
  readinessStatus = "BASELINE PENDING",
  hasActivity = false,
  dimensions = [],
  globalData = null,
  assessmentHistory = [],
  codingSubmissions = [],
  learningProgress = [],
  targetRole = "Software Engineer",
  onNavigate,
}) {
  const stages = useMemo(() => {
    const assessmentsCount = assessmentHistory.length;
    const completedLessons =
      globalData?.learningStats?.completedTopics ??
      learningProgress.filter((l) => l.status === "completed").length ??
      0;
    const totalLessons = globalData?.learningStats?.totalTopics || 0;
    const startedLessons = learningProgress.length;
    const problemsSolved = globalData?.codingStats?.problemsSolved || 0;
    const totalSubmissions = codingSubmissions.length || problemsSolved;
    const aptitudeSolved = globalData?.aptitudeStats?.questionsSolved || 0;
    const interviewsCount = globalData?.recentInterviews?.length || 0;
    const resolvedMistakes = globalData?.improvementTracking?.resolvedMistakes || 0;
    const activeMistakes = globalData?.improvementTracking?.activeMistakes || 0;
    const resumeUploaded = Boolean(
      globalData?.profile?.career?.resumeUrl ||
        globalData?.profile?.resumeUrl ||
        globalData?.profile?.resumeData
    );
    const resumeDim = dimensions.find((d) => String(d?.name || "").toLowerCase().includes("resume"));
    const resumeMeasured = resumeDim && resumeDim.metricType === "measured";

    const rawStages = [
      {
        id: "assess",
        step: "01",
        label: "Assess",
        title: "Baseline & Diagnostic Assessment",
        icon: ClipboardCheck,
        done: assessmentsCount > 0,
        progressPct: assessmentsCount > 0 ? 100 : 0,
        metric: assessmentsCount > 0 ? `${assessmentsCount} Completed` : "Diagnostic Pending",
        source: "assessmentattempts",
        summary:
          assessmentsCount > 0
            ? `${assessmentsCount} diagnostic evaluation(s) logged to calibrate your skill baseline.`
            : "Start with a quick diagnostic check so your skill matrix reflects real measurements.",
        actionLabel: assessmentsCount > 0 ? "Review Assessments" : "Start Diagnostic",
        route: "/assessment",
      },
      {
        id: "learn",
        step: "02",
        label: "Learn",
        title: "Structured Technical Learning",
        icon: BookOpen,
        done: completedLessons > 0,
        progressPct: totalLessons > 0 ? Math.min(100, Math.round((completedLessons / totalLessons) * 100)) : 0,
        metric:
          completedLessons > 0
            ? `${completedLessons}/${totalLessons || completedLessons} Lessons`
            : startedLessons > 0
              ? `${startedLessons} In Progress`
              : "Ready to Begin",
        source: "learningprogresses",
        summary:
          completedLessons > 0
            ? `${completedLessons} technical lesson(s) verified complete across CS, SQL, DSA, and AI tracks.`
            : "Follow guided interactive lessons with visual sandboxes and verified quizzes.",
        actionLabel: completedLessons > 0 ? "Continue Learning" : "Open Learning Hub",
        route: globalData?.learningStats?.lastVisitedLearning?.topicId
          ? `/learning/${globalData.learningStats.lastVisitedLearning.topicId}`
          : "/learning",
      },
      {
        id: "practise",
        step: "03",
        label: "Practise",
        title: "Coding Arena & Aptitude Practice",
        icon: Code2,
        done: problemsSolved > 0 || aptitudeSolved > 0,
        progressPct: Math.min(
          100,
          Math.round((Math.min(problemsSolved, 15) / 15) * 70 + (aptitudeSolved > 0 ? 30 : 0))
        ),
        metric:
          problemsSolved > 0 || aptitudeSolved > 0
            ? `${problemsSolved} Accepted · ${aptitudeSolved} Apt`
            : totalSubmissions > 0
              ? `${totalSubmissions} Attempted`
              : "0 Solved",
        source: "submissions + assessmentattempts",
        summary:
          problemsSolved > 0
            ? `${problemsSolved} accepted coding solution(s) and ${aptitudeSolved} aptitude assessment(s) recorded.`
            : "Sharpen problem-solving speed with curated coding patterns and aptitude sets.",
        actionLabel: "Open Coding Arena",
        route: "/arena",
      },
      {
        id: "evaluate",
        step: "04",
        label: "Evaluate",
        title: "AI Mock Interviews & Simulations",
        icon: Bot,
        done: interviewsCount > 0,
        progressPct: Math.min(100, interviewsCount * 35),
        metric: interviewsCount > 0 ? `${interviewsCount} Completed` : "Not Started",
        source: "interviewsessions",
        summary:
          interviewsCount > 0
            ? `${interviewsCount} role-calibrated interview simulation(s) evaluated.`
            : "Practise structured communication and system design under timed mock conditions.",
        actionLabel: interviewsCount > 0 ? "New Mock Interview" : "Start Mock Interview",
        route: "/interview",
      },
      {
        id: "improve",
        step: "05",
        label: "Improve",
        title: "Resume ATS & Mistake Recovery",
        icon: Wrench,
        done: (resumeMeasured || resumeUploaded) && activeMistakes === 0 && (resolvedMistakes > 0 || resumeMeasured),
        progressPct: resumeMeasured ? 80 : resumeUploaded ? 45 : resolvedMistakes > 0 ? 30 : 0,
        metric: resumeMeasured
          ? `ATS ${resumeDim.score}%`
          : resumeUploaded
            ? "Scan Pending"
            : activeMistakes > 0
              ? `${activeMistakes} Errors Open`
              : "Upload Resume",
        source: "resumeanalyses + mistakes",
        summary: resumeMeasured
          ? `ATS resume scan recorded (${resumeDim.score}%); ${resolvedMistakes} mistake(s) resolved.`
          : resumeUploaded
            ? "Resume file stored. Run an ATS scan and review evidence-backed edits."
            : "Upload your resume for ATS keyword analysis and turn mistakes into revision mastery.",
        actionLabel: resumeUploaded ? "Improve Resume" : "Scan Resume",
        route: activeMistakes > 0 && resumeMeasured ? "/mistakes" : "/resume",
      },
      {
        id: "track",
        step: "06",
        label: "Track",
        title: "Readiness Progression & Company Prep",
        icon: TrendingUp,
        done: hasActivity && readinessScore >= 75,
        progressPct: hasActivity ? readinessScore : 0,
        metric: hasActivity ? `${readinessScore}% Ready` : "Baseline Pending",
        source: "weighted composite",
        summary: hasActivity
          ? `Overall placement readiness composite is ${readinessScore}% (${readinessStatus}).`
          : "Longitudinal readiness tracking activates once your first activity is evaluated.",
        actionLabel: "View Readiness History",
        route: "/history",
      },
    ];

    const firstPendingIdx = rawStages.findIndex((s) => !s.done);
    const activeStageIdx = firstPendingIdx === -1 ? rawStages.length - 1 : firstPendingIdx;

    return rawStages.map((s, idx) => ({
      ...s,
      state: s.done ? "completed" : idx === activeStageIdx ? "current" : "upcoming",
    }));
  }, [
    assessmentHistory,
    codingSubmissions,
    dimensions,
    globalData,
    hasActivity,
    learningProgress,
    readinessScore,
    readinessStatus,
  ]);

  const currentDefaultIdx = useMemo(() => {
    const idx = stages.findIndex((s) => s.state === "current");
    return idx >= 0 ? idx : 0;
  }, [stages]);

  const [selectedIdx, setSelectedIdx] = useState(null);
  const effectiveIdx = selectedIdx !== null ? selectedIdx : currentDefaultIdx;
  const activeStage = stages[effectiveIdx] || stages[0];
  const completedCount = stages.filter((s) => s.state === "completed").length;
  const pipelinePct = Math.max(hasActivity ? 16 : 6, Math.round((completedCount / stages.length) * 100));
  const ActiveIcon = activeStage.icon;

  return (
    <Card
      className="border border-border bg-surface shadow-xs overflow-hidden"
      data-testid="dashboard-placement-journey"
    >
      <CardContent className="p-5 sm:p-6 space-y-5">
        {/* Section Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border/70">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-600 dark:text-primary-400">
                <Compass className="w-4 h-4" />
                <span>Personalized Placement Journey</span>
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-surface-2 border border-border text-text-secondary">
                {targetRole}
              </span>
            </div>
            <h2 className="text-lg sm:text-xl font-bold font-display text-text-primary">
              Six-Stage Career Readiness Roadmap
            </h2>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <div className="text-left sm:text-right">
              <span className="text-[11px] text-text-muted block">Milestones Active</span>
              <span className="text-sm font-bold text-text-primary">
                {completedCount} of {stages.length} stages completed
              </span>
            </div>
            <div className="w-10 h-10 rounded-xl bg-primary-500/12 border border-primary-500/25 flex items-center justify-center text-primary-600 dark:text-primary-400">
              <Award className="w-5 h-5" />
            </div>
          </div>
        </div>

        {/* Continuous Progress Bar */}
        <div className="hidden sm:block h-1.5 w-full rounded-full bg-surface-2 border border-border/50 overflow-hidden">
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${pipelinePct}%` }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="h-full rounded-full bg-gradient-to-r from-primary-600 to-emerald-500"
          />
        </div>

        {/* Desktop (6-col) & Tablet (3-col) Connected Path; Mobile (< sm) Vertical Timeline */}
        <div className="relative pl-6 border-l-2 border-border space-y-2.5 sm:space-y-0 sm:pl-0 sm:border-l-0 sm:grid sm:grid-cols-3 lg:grid-cols-6 sm:gap-2.5">
          {stages.map((stage, idx) => {
            const Icon = stage.icon;
            const isSelected = idx === effectiveIdx;
            const isCompleted = stage.state === "completed";
            const isCurrent = stage.state === "current";
            return (
              <button
                key={stage.id}
                type="button"
                onClick={() => setSelectedIdx(idx)}
                aria-pressed={isSelected}
                data-testid={`journey-stage-${stage.id}`}
                className={cn(
                  "relative w-full rounded-xl border p-3 text-left transition-all cursor-pointer flex sm:flex-col items-center sm:items-stretch justify-between gap-2.5",
                  isSelected
                    ? "bg-primary-600/10 border-primary-600 dark:border-primary-400 shadow-xs"
                    : isCompleted
                      ? "bg-emerald-500/8 border-emerald-500/30 hover:border-emerald-500/55"
                      : isCurrent
                        ? "bg-surface-2 border-primary-500/45 hover:border-primary-500"
                        : "bg-surface-2/55 border-border hover:border-border-strong"
                )}
              >
                {/* Mobile timeline dot indicator */}
                <span
                  aria-hidden="true"
                  className={cn(
                    "sm:hidden absolute -left-[31px] top-1/2 -translate-y-1/2 w-3 h-3 rounded-full border-2 border-surface",
                    isCompleted ? "bg-emerald-500" : isCurrent ? "bg-primary-600" : "bg-border"
                  )}
                />

                <div className="flex items-center justify-between gap-2 sm:w-full">
                  <span className="text-[11px] font-mono font-semibold text-text-muted">
                    {stage.step}
                  </span>
                  {isCompleted ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                  ) : isCurrent ? (
                    <span className="px-1.5 py-0.5 rounded text-[9px] font-semibold uppercase bg-primary-600 text-white">
                      Current
                    </span>
                  ) : (
                    <Icon className="w-4 h-4 text-text-muted shrink-0" />
                  )}
                </div>

                <div className="flex-1 min-w-0 sm:flex-none">
                  <div className="text-sm font-bold text-text-primary">{stage.label}</div>
                  <div className="text-[11px] text-text-secondary truncate mt-0.5">{stage.metric}</div>
                </div>
              </button>
            );
          })}
        </div>

        {/* Selected Stage Inspector Panel */}
        <div
          className="rounded-xl border border-border bg-surface-2/70 p-4 flex flex-col md:flex-row md:items-center justify-between gap-4"
          data-testid="journey-stage-inspector"
        >
          <div className="flex flex-col sm:flex-row sm:items-center gap-4 min-w-0">
            <div className="hidden md:block w-48 rounded-xl overflow-hidden border border-border bg-[#FAF7F2] shadow-xs shrink-0">
              <img
                src={journeyIsometricImg}
                alt="Isometric illustration of the 5-stage placement preparation pathway from diagnostic assessment to readiness"
                width={1120}
                height={630}
                loading="lazy"
                decoding="async"
                className="w-full h-auto block"
              />
            </div>
            <div className="md:hidden">
              <StageMiniDiagram
                stageId={activeStage.id}
                progressPct={activeStage.progressPct}
                isCompleted={activeStage.state === "completed"}
              />
            </div>
            <div className="space-y-1 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-md bg-surface border border-border text-text-primary">
                  <ActiveIcon className="w-3 h-3 text-primary-600 dark:text-primary-400" />
                  Stage {activeStage.step} ·{" "}
                  {activeStage.state === "completed"
                    ? "Completed"
                    : activeStage.state === "current"
                      ? "Current Focus"
                      : "Upcoming"}
                </span>
                <span className="text-[11px] text-text-muted">Source: {activeStage.source}</span>
              </div>
              <h3 className="text-sm sm:text-base font-bold text-text-primary">{activeStage.title}</h3>
              <p className="text-xs text-text-secondary leading-relaxed">{activeStage.summary}</p>
            </div>
          </div>

          <Button
            variant="primary"
            size="sm"
            onClick={() => onNavigate?.(activeStage.route)}
            rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
            className="shrink-0 self-start md:self-center"
          >
            {activeStage.actionLabel}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
