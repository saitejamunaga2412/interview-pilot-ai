import React, { useState, useEffect, useCallback, useMemo, Suspense, lazy } from "react";
import { useNavigate, Link } from "react-router-dom";
import {
  Sparkles,
  Target,
  Award,
  TrendingUp,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Code2,
  Brain,
  Bot,
  FileText,
  Building2,
  Compass,
  Clock,
  RefreshCw,
  ChevronRight,
  Flame,
  ShieldCheck,
  BookOpen,
  ExternalLink,
  ClipboardCheck,
  History,
  Layers,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
} from "recharts";
import { useAuth } from "../../hooks/useAuth";
import api from "../../services/api";
import { Card, CardHeader, CardTitle, CardContent } from "../../components/ui/Card";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";
import { Progress } from "../../components/ui/Progress";
import { Skeleton, SkeletonText } from "../../components/ui/Skeleton";
import { ErrorState } from "../../components/ui/States";
import { ChartTooltip } from "../../components/ui/ChartContainer";
import ReadinessReportModal from "../../components/dashboard/ReadinessReportModal";
import { EmptyDiagnosticIllustration } from "../../components/illustrations/PlacementIllustrations";
import { cn } from "../../utils/cn";

const PlacementJourney3DWidget = lazy(() =>
  import("../../components/dashboard/PlacementJourney3DWidget")
);

function ReadinessRing({ score, hasActivity, status }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const clamped = hasActivity ? Math.max(0, Math.min(100, Number(score) || 0)) : 0;
  const dashOffset = circumference - (clamped / 100) * circumference;

  const strokeColor = !hasActivity
    ? "var(--border-strong, #64748b)"
    : clamped >= 75
      ? "#10b981"
      : clamped >= 45
        ? "#f59e0b"
        : "#C83E21";

  return (
    <div className="relative w-36 h-36 mx-auto flex items-center justify-center">
      <svg viewBox="0 0 128 128" className="w-full h-full -rotate-90" aria-hidden="true">
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="none"
          className="stroke-surface-2"
          strokeWidth="10"
        />
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={hasActivity ? dashOffset : circumference * 0.92}
          style={{ transition: "stroke-dashoffset 0.6s ease" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-2">
        {hasActivity ? (
          <>
            <span className="text-3xl font-extrabold font-display text-text-primary leading-none">
              {clamped}%
            </span>
            <span className="text-[10px] font-semibold uppercase tracking-wide text-text-muted mt-1">
              {status === "READY"
                ? "Ready"
                : status === "NEARLY READY"
                  ? "Nearly Ready"
                  : "Calibrating"}
            </span>
          </>
        ) : (
          <>
            <span className="text-xs font-bold text-amber-600 dark:text-amber-400 leading-tight">
              Baseline Pending
            </span>
            <span className="text-[10px] text-text-muted mt-1">Awaiting Check</span>
          </>
        )}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();

  // Core Intelligence State
  const [globalData, setGlobalData] = useState(null);
  const [dailyPlan, setDailyPlan] = useState(null);
  const [unresolvedMistakes, setUnresolvedMistakes] = useState([]);
  const [codingSubmissions, setCodingSubmissions] = useState([]);
  const [assessmentHistory, setAssessmentHistory] = useState([]);
  const [learningDashboard, setLearningDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  // Recent Activity Filter Tab
  const [activityTab, setActivityTab] = useState("overview"); // "overview" | "coding_learning" | "assessments"
  const [isReportOpen, setIsReportOpen] = useState(false);

  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    const name = user?.name ? user.name.split(" ")[0] : "Candidate";
    if (hour < 12) return `Good morning, ${name}`;
    if (hour < 17) return `Good afternoon, ${name}`;
    return `Good evening, ${name}`;
  }, [user?.name]);

  const fetchDashboardData = useCallback(async (isManualRefresh = false) => {
    if (isManualRefresh) setRefreshing(true);
    else setLoading(true);
    setError(null);

    try {
      const [globalRes, planRes, mistakesRes, subsRes, histRes, learnRes] =
        await Promise.allSettled([
          api.get("/dashboard/global"),
          api.get("/dashboard/daily-plan"),
          api.get("/mistakes?limit=6&status=unresolved"),
          api.get("/coding/submissions"),
          api.get("/assessment/history"),
          api.get("/learning/dashboard"),
        ]);

      if (globalRes.status === "fulfilled" && globalRes.value?.data?.data) {
        setGlobalData(globalRes.value.data.data);
      } else {
        setGlobalData((prev) => {
          if (!prev) setError("Unable to load placement telemetry. Please retry.");
          return prev;
        });
      }

      if (planRes.status === "fulfilled" && planRes.value?.data?.data) {
        setDailyPlan(planRes.value.data.data);
      }

      if (mistakesRes.status === "fulfilled" && mistakesRes.value?.data?.data) {
        const list = mistakesRes.value.data.data.mistakes || mistakesRes.value.data.data || [];
        setUnresolvedMistakes(Array.isArray(list) ? list : []);
      }

      if (subsRes.status === "fulfilled" && subsRes.value?.data?.data) {
        const subs = subsRes.value.data.data.submissions || subsRes.value.data.data || [];
        setCodingSubmissions(Array.isArray(subs) ? subs : []);
      }

      if (histRes.status === "fulfilled" && histRes.value?.data?.data) {
        const hist = histRes.value.data.data;
        setAssessmentHistory(Array.isArray(hist) ? hist : hist.attempts || []);
      }

      if (learnRes.status === "fulfilled" && learnRes.value?.data?.data) {
        setLearningDashboard(learnRes.value.data.data);
      }
    } catch (err) {
      console.error("Dashboard load error:", err);
      setError(err?.message || "Failed to load placement dashboard.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  const targetRole = useMemo(() => {
    return (
      user?.career?.targetRole ||
      user?.targetRole ||
      dailyPlan?.targetRole ||
      "Software Engineer"
    );
  }, [user, dailyPlan]);

  const targetCompanies = useMemo(() => {
    const fromUser = user?.career?.targetCompanies || user?.targetCompanies;
    if (Array.isArray(fromUser) && fromUser.length > 0) return fromUser;
    return ["Google", "Amazon", "TCS"];
  }, [user]);

  const readinessReport = globalData?.readinessReport || {};
  const hasActivity = Boolean(
    readinessReport?.hasActivity ||
      (globalData?.codingStats?.problemsSolved || 0) > 0 ||
      (globalData?.recentInterviews?.length || 0) > 0 ||
      (readinessReport?.overallReadiness || 0) > 0
  );

  const readinessScore = hasActivity
    ? readinessReport?.overallReadiness ?? globalData?.placementReadinessScore ?? 0
    : 0;

  const readinessStatus = hasActivity
    ? readinessReport?.readinessStatus ||
      (readinessScore >= 80
        ? "READY"
        : readinessScore >= 60
          ? "NEARLY READY"
          : "NEEDS MORE PRACTICE")
    : "BASELINE PENDING";

  const learningTopics = useMemo(
    () => (Array.isArray(learningDashboard?.topics) ? learningDashboard.topics : []),
    [learningDashboard]
  );

  const recentLearningTopics = useMemo(
    () =>
      learningTopics.filter(
        (t) => t.status === "completed" || t.status === "in_progress" || t.status === "needs_revision"
      ),
    [learningTopics]
  );

  const resumeUploaded = Boolean(
    globalData?.profile?.career?.resumeUrl ||
      globalData?.profile?.resumeUrl ||
      globalData?.profile?.resumeData ||
      user?.career?.resumeUrl ||
      user?.resumeUrl
  );

  const resumeDim = useMemo(
    () =>
      (readinessReport?.dimensions || []).find((d) =>
        String(d?.name || "").toLowerCase().includes("resume")
      ),
    [readinessReport]
  );

  const currentStageInfo = useMemo(() => {
    const completedLessons = globalData?.learningStats?.completedTopics || 0;
    const problemsSolved = globalData?.codingStats?.problemsSolved || 0;
    const interviewsCount = globalData?.recentInterviews?.length || 0;
    const activeMistakes =
      globalData?.improvementTracking?.activeMistakes || unresolvedMistakes.length;

    if (assessmentHistory.length === 0 && !hasActivity) {
      return { step: "01 · Assess", label: "Baseline Calibration", route: "/assessment" };
    }
    if (completedLessons === 0) {
      return { step: "02 · Learn", label: "Core Technical Foundations", route: "/learning" };
    }
    if (problemsSolved === 0 && (globalData?.aptitudeStats?.questionsSolved || 0) === 0) {
      return { step: "03 · Practise", label: "Coding & Aptitude Drills", route: "/arena" };
    }
    if (interviewsCount === 0) {
      return { step: "04 · Evaluate", label: "Mock Interview Calibration", route: "/interview" };
    }
    if (!resumeUploaded || activeMistakes > 0) {
      return {
        step: "05 · Improve",
        label: activeMistakes > 0 ? "Mistake Remediation" : "Resume ATS Verification",
        route: activeMistakes > 0 ? "/mistakes" : "/resume",
      };
    }
    return { step: "06 · Track", label: "Readiness Optimization", route: "/history" };
  }, [assessmentHistory.length, hasActivity, globalData, unresolvedMistakes.length, resumeUploaded]);

  // Dominant single primary CTA + clear short button label (never truncates)
  const nextBestAction = useMemo(() => {
    if (dailyPlan?.priorityTask) {
      const rawAction = dailyPlan.priorityTask.action || dailyPlan.priorityTask.title || "Start Next Task";
      const conciseLabel =
        rawAction.length > 26
          ? rawAction.toLowerCase().includes("diagnostic")
            ? "Start Diagnostic"
            : rawAction.toLowerCase().includes("coding")
              ? "Solve Coding Challenge"
              : rawAction.toLowerCase().includes("mock") || rawAction.toLowerCase().includes("simulation")
                ? "Start Mock Interview"
                : rawAction.split(" ").slice(0, 3).join(" ")
          : rawAction;

      return {
        title: dailyPlan.priorityTask.title,
        why: dailyPlan.priorityTask.why,
        action: conciseLabel,
        path: dailyPlan.priorityTask.path || "/arena",
        estimated: dailyPlan.priorityTask.estimated || null,
        badge: dailyPlan.priorityTask.badge || "Recommended Next Step",
      };
    }

    if (unresolvedMistakes.length > 0 && unresolvedMistakes[0].attemptCount >= 2) {
      return {
        title: `Remediate ${unresolvedMistakes[0].topic || "Recurring"} Errors`,
        why: `Resolve ${unresolvedMistakes[0].attemptCount} failed attempts logged in Mistake Book.`,
        action: "Review Mistake Book",
        path: "/mistakes",
        estimated: null,
        badge: "Priority Remediation",
      };
    }

    if (!hasActivity) {
      return {
        title: "Complete Initial Placement Diagnostic",
        why: `Calibrate your baseline across Coding, Aptitude, and CS fundamentals for ${targetRole}.`,
        action: "Start Diagnostic",
        path: "/assessment",
        estimated: null,
        badge: "Baseline Calibration",
      };
    }

    if ((globalData?.codingStats?.problemsSolved || 0) === 0) {
      return {
        title: "Solve Your First Problem in Coding Arena",
        why: `Coding accounts for 30% of your placement readiness for ${targetRole}.`,
        action: "Open Coding Arena",
        path: "/arena",
        estimated: null,
        badge: "Coding Practice",
      };
    }

    if ((globalData?.recentInterviews?.length || 0) === 0) {
      return {
        title: `Complete ${targetRole} Technical Mock`,
        why: "Assess real-time technical framing and structured communication.",
        action: "Start Mock Interview",
        path: "/interview",
        estimated: null,
        badge: "Interview Studio",
      };
    }

    return {
      title: `Practise ${targetCompanies[0]} Target Patterns`,
      why: `High-frequency technical round preparation for ${targetCompanies[0]}.`,
      action: "Open Company Prep",
      path: `/company/${encodeURIComponent(targetCompanies[0])}`,
      estimated: null,
      badge: "Company Preparation",
    };
  }, [dailyPlan, unresolvedMistakes, hasActivity, globalData, targetRole, targetCompanies]);

  const previousActivity = useMemo(() => {
    const lastLearn = globalData?.learningStats?.lastVisitedLearning;
    if (lastLearn?.topicId && lastLearn?.title) {
      return {
        label: `Resume topic: ${lastLearn.title}`,
        path: `/learning/${lastLearn.topicId}`,
      };
    }
    if (codingSubmissions.length > 0) {
      const sub = codingSubmissions[0];
      return {
        label: `Last coding: ${sub.problemTitle || sub.language || "Challenge"} (${sub.status || "Attempted"})`,
        path: sub.problemId ? `/arena/${sub.problemId}` : "/arena",
      };
    }
    if (assessmentHistory.length > 0) {
      const att = assessmentHistory[0];
      return {
        label: `Last assessment: ${att.title || att.assessmentType || "Placement Diagnostic"}`,
        path: "/assessments",
      };
    }
    return null;
  }, [globalData, codingSubmissions, assessmentHistory]);

  // Verified 5-dimension cards (Coding, Aptitude, Learning, Resume, Interview)
  const dimensionMeters = useMemo(() => {
    const dims = Array.isArray(readinessReport?.dimensions) ? readinessReport.dimensions : [];
    const findDim = (kw) => dims.find((d) => String(d?.name || "").toLowerCase().includes(kw));

    const codingDim = findDim("coding");
    const aptDim = findDim("aptitude");
    const csDim = findDim("cs") || findDim("fundamental");
    const intDim = findDim("interview");

    const completedTopics = globalData?.learningStats?.completedTopics || 0;
    const totalTopics =
      globalData?.learningStats?.totalTopics || learningDashboard?.progress?.total || 0;
    const problemsAccepted = globalData?.codingStats?.problemsSolved || 0;
    const aptCount = globalData?.aptitudeStats?.questionsSolved || 0;
    const aptAcc = globalData?.aptitudeStats?.accuracy || 0;
    const interviewsCount = globalData?.recentInterviews?.length || 0;

    return [
      {
        id: "coding",
        title: "Coding Progress",
        weight: "30% weight",
        value:
          codingSubmissions.length > 0 || problemsAccepted > 0
            ? `${codingDim?.score ?? 0}%`
            : "Baseline Pending",
        detail: `${problemsAccepted} accepted (${codingSubmissions.length} submissions)`,
        progress: codingDim?.score ?? 0,
        measured: Boolean(codingSubmissions.length > 0 || problemsAccepted > 0),
        source: "submissions",
        path: "/arena",
        icon: Code2,
      },
      {
        id: "aptitude",
        title: "Aptitude & Reasoning",
        weight: "20% weight",
        value: aptCount > 0 ? `${aptAcc || aptDim?.score || 0}%` : "Baseline Pending",
        detail: aptCount > 0 ? `${aptCount} attempt(s) logged` : "No aptitude tests taken yet",
        progress: aptCount > 0 ? aptAcc || aptDim?.score || 0 : 0,
        measured: aptCount > 0,
        source: "assessmentattempts",
        path: "/aptitude",
        icon: Brain,
      },
      {
        id: "learning",
        title: "Technical Learning",
        weight: "20% weight",
        value:
          completedTopics > 0
            ? `${Math.min(100, Math.round((completedTopics / Math.max(1, totalTopics)) * 100))}%`
            : "Baseline Pending",
        detail: `${completedTopics}/${totalTopics || "—"} lessons completed`,
        progress:
          completedTopics > 0
            ? Math.min(100, Math.round((completedTopics / Math.max(1, totalTopics)) * 100))
            : csDim?.score || 0,
        measured: completedTopics > 0,
        source: "learningprogresses",
        path: "/learning",
        icon: BookOpen,
      },
      {
        id: "resume",
        title: "Resume Readiness",
        weight: "10% weight",
        value:
          resumeDim?.metricType === "measured"
            ? `${resumeDim.score}%`
            : resumeUploaded
              ? "Scan Needed"
              : "Baseline Pending",
        detail:
          resumeDim?.metricType === "measured"
            ? "ATS scan verified"
            : resumeUploaded
              ? "Resume uploaded · run ATS check"
              : "Upload PDF or DOCX resume",
        progress: resumeDim?.metricType === "measured" ? resumeDim.score : resumeUploaded ? 45 : 0,
        measured: resumeDim?.metricType === "measured",
        source: "resumeanalyses",
        path: "/resume",
        icon: FileText,
      },
      {
        id: "interview",
        title: "Interview Preparation",
        weight: "20% weight",
        value: interviewsCount > 0 ? `${intDim?.score ?? 0}%` : "Baseline Pending",
        detail:
          interviewsCount > 0
            ? `${interviewsCount} mock session(s) completed`
            : "No mock interviews recorded",
        progress: intDim?.score ?? 0,
        measured: interviewsCount > 0,
        source: "interviewsessions",
        path: "/interview",
        icon: Bot,
      },
    ];
  }, [
    readinessReport,
    globalData,
    learningDashboard,
    codingSubmissions.length,
    resumeDim,
    resumeUploaded,
  ]);

  // Personalized Daily Tasks (no fake estimates; completed tasks accurately reflected)
  const dailyWorkspaceTasks = useMemo(() => {
    const nextLearningTopic =
      learningTopics.find((t) => t.status === "in_progress") ||
      learningTopics.find((t) => t.status === "needs_revision") ||
      learningTopics.find((t) => t.status !== "completed");

    const triadLearn = dailyPlan?.dailyTriad?.learn;
    const triadPractise = dailyPlan?.dailyTriad?.practise;
    const learnedCount = globalData?.learningStats?.completedTopics || 0;
    const solvedCodingCount = globalData?.codingStats?.problemsSolved || 0;
    const aptSolvedCount = globalData?.aptitudeStats?.questionsSolved || 0;
    const interviewsCount = globalData?.recentInterviews?.length || 0;
    const resumeScore = resumeDim?.score || 0;
    const resumeMeasured = resumeDim?.metricType === "measured";

    const triadLearnCompleted = Boolean(
      triadLearn?.topicId &&
        learningTopics.some((t) => t.topicId === triadLearn.topicId && t.status === "completed")
    );

    const tasks = [];

    if (assessmentHistory.length === 0 && !hasActivity) {
      tasks.push({
        id: "diagnostic",
        category: "Diagnostic",
        title: "Complete Placement Diagnostic Baseline",
        detail: `Establish initial verified proficiency across core CS & DSA for ${targetRole}.`,
        estimated: dailyPlan?.priorityTask?.estimated || null,
        completed: false,
        statusLabel: "Recommended",
        actionLabel: "Start Diagnostic",
        path: "/assessment",
      });
    }

    tasks.push({
      id: "learn",
      category: "Learning",
      title:
        !triadLearnCompleted && triadLearn?.title
          ? triadLearn.title
          : nextLearningTopic?.title || `Continue ${targetRole} Track`,
      detail:
        !triadLearnCompleted && triadLearn?.why
          ? triadLearn.why
          : nextLearningTopic
            ? `${learnedCount} lesson(s) completed so far. Continue with this module next.`
            : "All listed curriculum modules are marked completed.",
      estimated: !triadLearnCompleted && triadLearn?.estimatedMinutes ? `${triadLearn.estimatedMinutes} min` : null,
      completed: Boolean(!nextLearningTopic && learnedCount > 0),
      statusLabel: !nextLearningTopic && learnedCount > 0 ? "Completed" : nextLearningTopic?.status === "in_progress" ? "In Progress" : "Recommended",
      actionLabel: nextLearningTopic?.status === "in_progress" ? "Resume Lesson" : "Study Topic",
      path:
        !triadLearnCompleted && triadLearn?.route
          ? triadLearn.route
          : nextLearningTopic?.topicId
            ? `/learning/${nextLearningTopic.topicId}`
            : "/learning",
    });

    tasks.push({
      id: "coding",
      category: "Coding Practice",
      title:
        triadPractise?.title ||
        `Practise DSA Problem (${dailyPlan?.preferredLanguage || "Python"})`,
      detail:
        solvedCodingCount > 0
          ? `${solvedCodingCount} coding challenge(s) accepted. Maintain consistency in target patterns.`
          : "Solve your first curated coding challenge inside the Arena.",
      estimated: triadPractise?.estimatedMinutes ? `${triadPractise.estimatedMinutes} min` : null,
      completed: false,
      statusLabel: solvedCodingCount > 0 ? "Active" : "Pending",
      actionLabel: "Open Arena",
      path: triadPractise?.route || "/arena",
    });

    tasks.push({
      id: "aptitude",
      category: "Aptitude",
      title: "Practise Quantitative & Logical Reasoning",
      detail:
        aptSolvedCount > 0
          ? `${aptSolvedCount} evaluation(s) completed (${globalData?.aptitudeStats?.accuracy || 0}% avg accuracy).`
          : "Attempt a quantitative reasoning set for company screening readiness.",
      estimated: null,
      completed: aptSolvedCount >= 3,
      statusLabel: aptSolvedCount >= 3 ? "Completed" : aptSolvedCount > 0 ? "In Progress" : "Pending",
      actionLabel: "Practise Aptitude",
      path: "/aptitude",
    });

    if (!resumeUploaded || !resumeMeasured || resumeScore < 75) {
      tasks.push({
        id: "resume",
        category: "Resume",
        title: !resumeUploaded
          ? "Upload Resume for ATS Analysis"
          : !resumeMeasured
            ? "Run Resume ATS Scan"
            : "Improve Resume Highlights",
        detail: !resumeUploaded
          ? "Upload a PDF or DOCX resume to evaluate role alignment."
          : !resumeMeasured
            ? "Resume uploaded — run the ATS scanner to check extracted skills."
            : `Latest ATS score: ${resumeScore}%. Review AI suggestions grounded in your actual work.`,
        estimated: null,
        completed: false,
        statusLabel: "Action Needed",
        actionLabel: !resumeUploaded ? "Upload Resume" : "Open Resume Lab",
        path: !resumeUploaded ? "/resume" : "/resume?view=improve",
      });
    } else {
      tasks.push({
        id: "resume",
        category: "Resume",
        title: "Resume ATS Benchmark Verified",
        detail: `Verified ATS compatibility score of ${resumeScore}%.`,
        estimated: null,
        completed: true,
        statusLabel: "Completed",
        actionLabel: "View Analysis",
        path: "/resume?view=analysis",
      });
    }

    tasks.push({
      id: "interview",
      category: "Mock Interview",
      title:
        interviewsCount > 0
          ? `${targetRole} Follow-Up Mock Interview`
          : `${targetRole} Screening Mock Interview`,
      detail:
        interviewsCount > 0
          ? `${interviewsCount} mock session(s) evaluated.`
          : "Rehearse technical explanations and get rubric feedback.",
      estimated: null,
      completed: false,
      statusLabel: interviewsCount > 0 ? "Active" : "Optional",
      actionLabel: "Start Mock",
      path: "/interview",
    });

    return tasks;
  }, [
    learningTopics,
    dailyPlan,
    globalData,
    targetRole,
    resumeUploaded,
    resumeDim,
    assessmentHistory.length,
    hasActivity,
  ]);

  // Self-reported user skills vs evaluated dimensions (never turned into fake percentages)
  const selfReportedSkills = useMemo(() => {
    const raw =
      user?.career?.skills ||
      user?.placementProfile?.skills ||
      user?.skills ||
      user?.resumeData?.skills ||
      [];
    if (Array.isArray(raw)) {
      return raw
        .map((s) => (typeof s === "object" && s !== null ? s.name || s.skill || "" : String(s)))
        .filter(Boolean);
    }
    if (typeof raw === "string") {
      return raw
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    }
    return [];
  }, [user]);

  const evaluatedDimensions = useMemo(
    () => dimensionMeters.filter((d) => d.measured),
    [dimensionMeters]
  );

  const unevaluatedDimensions = useMemo(
    () => dimensionMeters.filter((d) => !d.measured),
    [dimensionMeters]
  );

  const strongestSkill = useMemo(() => {
    if (evaluatedDimensions.length === 0) return null;
    return [...evaluatedDimensions].sort((a, b) => b.progress - a.progress)[0];
  }, [evaluatedDimensions]);

  const weakestSkill = useMemo(() => {
    if (evaluatedDimensions.length === 0) return null;
    const sorted = [...evaluatedDimensions].sort((a, b) => a.progress - b.progress);
    return sorted[0];
  }, [evaluatedDimensions]);

  const progressChartData = useMemo(() => {
    const combined = [];
    const interviews = globalData?.recentInterviews || [];
    interviews
      .slice()
      .reverse()
      .forEach((s, idx) => {
        if ((s.overallScore || 0) > 0) {
          combined.push({
            label: `Mock ${idx + 1}`,
            score: s.overallScore,
          });
        }
      });
    assessmentHistory
      .slice()
      .reverse()
      .forEach((a, idx) => {
        const sc = Math.round(a.score ?? a.overallScore ?? a.accuracy ?? 0);
        combined.push({
          label: `Test ${idx + 1}`,
          score: sc,
        });
      });
    return combined;
  }, [globalData?.recentInterviews, assessmentHistory]);

  if (loading && !globalData) {
    return (
      <div className="space-y-6 animate-pulse select-none" aria-busy="true" aria-label="Loading dashboard">
        <div className="rounded-2xl border border-border bg-surface p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-2">
            <Skeleton variant="title" className="w-64 h-8" />
            <Skeleton variant="text" className="w-80 h-4" />
          </div>
          <Skeleton variant="button" className="w-40 h-10" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 rounded-2xl border border-border bg-surface p-6 h-56" />
          <div className="lg:col-span-8 rounded-2xl border border-border bg-surface p-6 h-56" />
        </div>
      </div>
    );
  }

  if (error && !globalData) {
    return (
      <div className="py-12">
        <ErrorState
          title="Placement Command Center Unavailable"
          description={error}
          onRetry={() => fetchDashboardData(true)}
        />
      </div>
    );
  }

  const nextLearningToResume =
    globalData?.learningStats?.lastVisitedLearning ||
    learningTopics.find((t) => t.status === "in_progress") ||
    learningTopics.find((t) => t.status !== "completed");

  return (
    <div className="space-y-8 pb-12">
      {/* ======================================================== */}
      {/* SECTION 1: Compact Personalized Welcome Header           */}
      {/* ======================================================== */}
      <section aria-labelledby="overview-heading">
        <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2.5 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-primary-600/12 text-primary-700 dark:text-primary-300 border border-primary-500/25">
                Stage {currentStageInfo.step} · {currentStageInfo.label}
              </span>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-surface-2 text-text-secondary border border-border">
                <Target className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400" />
                <span>{targetRole}</span>
              </span>
              {(globalData?.profile?.streak || 0) > 0 && (
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-surface-2 text-text-secondary border border-border">
                  <Flame className="w-3.5 h-3.5 text-amber-500" />
                  <span>{globalData.profile.streak}-day streak</span>
                </span>
              )}
            </div>

            <h1
              id="overview-heading"
              className="text-2xl sm:text-3xl font-extrabold tracking-tight text-text-primary font-display"
            >
              {greeting}
            </h1>

            <p className="text-sm text-text-secondary leading-relaxed">
              {hasActivity
                ? `Focused on ${currentStageInfo.label.toLowerCase()} for ${targetRole}. Overall readiness is currently ${readinessScore}%.`
                : `Welcome to InterviewPilot AI. Complete your initial diagnostic for ${targetRole} to unlock verified skill tracking.`}
            </p>

            {previousActivity && (
              <div className="pt-0.5 flex flex-wrap items-center gap-2 text-xs text-text-secondary">
                <History className="w-3.5 h-3.5 text-primary-500 shrink-0" />
                <span className="truncate max-w-md">{previousActivity.label}</span>
                <Link
                  to={previousActivity.path}
                  className="font-semibold text-primary-600 dark:text-primary-400 hover:underline inline-flex items-center gap-1 shrink-0"
                >
                  <span>Resume</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            )}
          </div>

          {/* 1 Dominant Primary CTA + Max 2 Secondary Actions (Never Truncated) */}
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate("/learning")}
              leftIcon={<BookOpen className="w-4 h-4" />}
            >
              Continue Learning
            </Button>

            {assessmentHistory.length === 0 && nextBestAction.path !== "/assessment" ? (
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate("/assessment")}
                leftIcon={<ClipboardCheck className="w-4 h-4" />}
              >
                Diagnostic
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                onClick={() => fetchDashboardData(true)}
                isLoading={refreshing}
                aria-label="Refresh placement telemetry"
                leftIcon={<RefreshCw className={cn("w-3.5 h-3.5", refreshing && "animate-spin")} />}
              >
                Refresh
              </Button>
            )}

            <Button
              variant="primary"
              size="sm"
              onClick={() => navigate(nextBestAction.path)}
              rightIcon={<ArrowRight className="w-4 h-4" />}
            >
              {nextBestAction.action}
            </Button>
          </div>
        </div>
      </section>

      {/* ======================================================== */}
      {/* SECTION 2: Placement Readiness Overview (Focal + 5-Grid) */}
      {/* ======================================================== */}
      <section aria-label="Placement Readiness Overview" className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-lg sm:text-xl font-bold font-display text-text-primary">
              Placement Readiness Overview
            </h2>
            <p className="text-xs text-text-secondary">
              Composite score calculated transparently from verified database records.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setIsReportOpen(true)}
            className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline inline-flex items-center gap-1 cursor-pointer"
          >
            <span>Inspect Calculation Formula</span>
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5" data-testid="readiness-overview-grid">
          {/* Left Panel (3 cols): Focal Overall Readiness Ring */}
          <Card className="lg:col-span-3 border border-border bg-surface p-5 flex flex-col justify-between gap-4 shadow-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-text-muted">
                Overall Readiness
              </span>
              <Badge variant={hasActivity ? "primary" : "secondary"} pill={true}>
                {hasActivity ? readinessStatus : "Pending"}
              </Badge>
            </div>

            <ReadinessRing
              score={readinessScore}
              hasActivity={hasActivity}
              status={readinessStatus}
            />

            <div className="space-y-2.5 pt-3 border-t border-border/70">
              <p className="text-xs text-text-secondary leading-relaxed line-clamp-2">
                {readinessReport?.mainBlocker ||
                  "Complete a diagnostic quiz or coding problem to calibrate score."}
              </p>
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => setIsReportOpen(true)}
                rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
              >
                Full Report
              </Button>
            </div>
          </Card>

          {/* Center Panel (6 cols): Unified 5-Dimension Progress Rows (Zero Box Clutter) */}
          <Card className="lg:col-span-6 border border-border bg-surface p-5 shadow-xs flex flex-col justify-between">
            <div className="flex items-center justify-between pb-3 mb-2 border-b border-border/70">
              <div>
                <h3 className="text-sm font-bold text-text-primary">Preparation Dimensions</h3>
                <p className="text-[11px] text-text-muted">
                  Click any dimension to open its workspace
                </p>
              </div>
              <span className="text-[11px] font-mono text-text-muted">Weighted Model</span>
            </div>

            <div className="divide-y divide-border/60">
              {dimensionMeters.map((dim) => {
                const Icon = dim.icon;
                const isPending = dim.value === "Baseline Pending" || dim.value === "Scan Needed";
                return (
                  <Link
                    key={dim.id}
                    to={dim.path}
                    className="group py-2.5 first:pt-1 last:pb-1 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-surface-2/50 -mx-2 px-2 rounded-lg transition-colors"
                  >
                    <div className="flex items-center gap-2.5 min-w-0 sm:w-52 shrink-0">
                      <div className="w-7 h-7 rounded-lg bg-surface-2 border border-border flex items-center justify-center text-primary-600 dark:text-primary-400 shrink-0">
                        <Icon className="w-3.5 h-3.5" />
                      </div>
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block truncate">
                          {dim.title}
                        </span>
                        <span className="text-[10px] text-text-muted block">
                          {dim.weight} · {dim.source}
                        </span>
                      </div>
                    </div>

                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-text-secondary truncate">{dim.detail}</span>
                        <span
                          className={cn(
                            "font-mono font-bold ml-2 shrink-0",
                            isPending
                              ? "text-amber-600 dark:text-amber-400"
                              : "text-text-primary"
                          )}
                        >
                          {dim.value}
                        </span>
                      </div>
                      <Progress
                        value={dim.measured ? dim.progress : 0}
                        max={100}
                        size="xs"
                        colorAuto={dim.measured}
                      />
                    </div>
                  </Link>
                );
              })}
            </div>
          </Card>

          {/* Right Panel (3 cols): Target Companies & Priority Blocker */}
          <Card className="lg:col-span-3 border border-border bg-surface p-5 flex flex-col justify-between gap-4 shadow-xs">
            <div className="space-y-3">
              <div className="flex items-center justify-between pb-2.5 border-b border-border/70">
                <div className="flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                  <h3 className="text-sm font-bold text-text-primary">Target Companies</h3>
                </div>
                <Link
                  to="/profile"
                  className="text-[11px] font-semibold text-primary-600 dark:text-primary-400 hover:underline"
                >
                  Edit
                </Link>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {targetCompanies.slice(0, 4).map((comp) => (
                  <Link
                    key={comp}
                    to={`/company/${encodeURIComponent(comp)}`}
                    className="px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-xs font-semibold text-text-primary hover:border-primary-500/45 transition-colors"
                  >
                    {comp}
                  </Link>
                ))}
              </div>

              <div className="rounded-xl border border-amber-500/25 bg-amber-500/8 p-3 space-y-1">
                <span className="text-[10px] font-semibold uppercase tracking-wide text-amber-600 dark:text-amber-400 block">
                  Priority Focus
                </span>
                <p className="text-xs text-text-secondary leading-relaxed">
                  {nextBestAction.title}
                </p>
              </div>
            </div>

            <Link
              to={`/company/${encodeURIComponent(targetCompanies[0])}`}
              className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline inline-flex items-center justify-between pt-2 border-t border-border/70"
            >
              <span>Open {targetCompanies[0]} Prep</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </Card>
        </div>
      </section>

      {/* ======================================================== */}
      {/* SECTION 3: Personalized 6-Stage Placement Journey        */}
      {/* ======================================================== */}
      <Suspense fallback={null}>
        <PlacementJourney3DWidget
          readinessScore={readinessScore}
          readinessStatus={readinessStatus}
          hasActivity={hasActivity}
          dimensions={readinessReport?.dimensions || []}
          globalData={globalData}
          assessmentHistory={assessmentHistory}
          codingSubmissions={codingSubmissions}
          learningProgress={recentLearningTopics}
          targetRole={targetRole}
          onNavigate={navigate}
        />
      </Suspense>

      {/* ======================================================== */}
      {/* SECTION 4: Today's Preparation Workspace                 */}
      {/* ======================================================== */}
      <section className="space-y-4" data-testid="daily-preparation-workspace">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 pb-2 border-b border-border/70">
          <div>
            <h2 className="text-lg sm:text-xl font-bold font-display text-text-primary">
              Today&apos;s Preparation Workspace
            </h2>
            <p className="text-xs text-text-secondary">
              Personalized action queue generated from your completed modules, submissions, and resume state.
            </p>
          </div>
          {globalData?.improvementTracking?.resolvedMistakes > 0 && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 text-xs font-medium">
              <CheckCircle2 className="w-3.5 h-3.5" />
              {globalData.improvementTracking.resolvedMistakes} mistake(s) resolved
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {dailyWorkspaceTasks.map((task) => (
            <Card
              key={task.id}
              className={cn(
                "p-5 border flex flex-col justify-between gap-4 transition-all",
                task.completed
                  ? "bg-emerald-500/5 border-emerald-500/30"
                  : "border-border hover:border-primary-500/40"
              )}
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-primary-600 dark:text-primary-400">
                    {task.category}
                  </span>
                  <div className="flex items-center gap-2">
                    {task.estimated && (
                      <span className="text-[11px] text-text-muted inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {task.estimated}
                      </span>
                    )}
                    <Badge
                      variant={task.completed ? "success" : "secondary"}
                      pill={true}
                    >
                      {task.statusLabel}
                    </Badge>
                  </div>
                </div>
                <h3 className="text-sm font-bold text-text-primary leading-snug">{task.title}</h3>
                <p className="text-xs text-text-secondary leading-relaxed">{task.detail}</p>
              </div>

              <div className="pt-3 border-t border-border/60 flex items-center justify-between gap-2">
                <span className="text-xs text-text-muted">
                  {task.completed ? "Verified complete" : "Ready when you are"}
                </span>
                <Button
                  size="xs"
                  variant={task.completed ? "outline" : "primary"}
                  onClick={() => navigate(task.path)}
                  rightIcon={<ArrowRight className="w-3 h-3" />}
                >
                  {task.actionLabel}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* ======================================================== */}
      {/* SECTION 5: Learning and Coding Workspace                 */}
      {/* ======================================================== */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-5" aria-label="Learning and Coding Workspace">
        {/* Learning Track Workspace */}
        <Card className="border border-border bg-surface p-6 space-y-4 shadow-xs flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border/70">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                <h2 className="text-base font-bold font-display text-text-primary">
                  Learning Workspace
                </h2>
              </div>
              <Link
                to="/learning"
                className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline"
              >
                Open Learning Hub →
              </Link>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-text-secondary font-medium">Curriculum Progress</span>
                <span className="font-semibold text-text-primary">
                  {globalData?.learningStats?.completedTopics || 0} /{" "}
                  {globalData?.learningStats?.totalTopics || learningDashboard?.progress?.total || "—"}{" "}
                  lessons
                </span>
              </div>
              <Progress
                value={globalData?.learningStats?.completedTopics || 0}
                max={Math.max(
                  1,
                  globalData?.learningStats?.totalTopics || learningDashboard?.progress?.total || 1
                )}
                size="sm"
                colorAuto={true}
              />
            </div>

            {nextLearningToResume && (
              <div className="rounded-xl border border-border bg-surface-2/70 p-4 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <span className="text-[11px] font-semibold text-primary-600 dark:text-primary-400 block">
                    {globalData?.learningStats?.lastVisitedLearning?.topicId
                      ? "Recently Visited Topic"
                      : "Next Recommended Module"}
                  </span>
                  <span className="text-sm font-bold text-text-primary block truncate mt-0.5">
                    {nextLearningToResume.title}
                  </span>
                </div>
                <Button
                  size="xs"
                  variant="primary"
                  onClick={() => navigate(`/learning/${nextLearningToResume.topicId}`)}
                  rightIcon={<ArrowRight className="w-3 h-3" />}
                  className="shrink-0"
                >
                  Open
                </Button>
              </div>
            )}

            {globalData?.learningStats?.sqlCourse && (
              <div className="flex items-center justify-between text-xs px-3 py-2 rounded-lg bg-surface-2/50 border border-border">
                <span className="text-text-secondary">SQL Complete Mastery</span>
                <span className="font-semibold text-text-primary">
                  {globalData.learningStats.sqlCourse.completed} /{" "}
                  {globalData.learningStats.sqlCourse.total} levels (
                  {globalData.learningStats.sqlCourse.percentage}%)
                </span>
              </div>
            )}
          </div>
        </Card>

        {/* Coding Arena Workspace */}
        <Card className="border border-border bg-surface p-6 space-y-4 shadow-xs flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border/70">
              <div className="flex items-center gap-2">
                <Code2 className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                <h2 className="text-base font-bold font-display text-text-primary">
                  Coding Arena Workspace
                </h2>
              </div>
              <Link
                to="/arena"
                className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline"
              >
                Open Arena →
              </Link>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border">
                <span className="text-text-muted block">Problems Accepted</span>
                <span className="text-xl font-extrabold font-display text-text-primary mt-0.5 block">
                  {globalData?.codingStats?.problemsSolved || 0}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border">
                <span className="text-text-muted block">Total Submissions</span>
                <span className="text-xl font-extrabold font-display text-text-primary mt-0.5 block">
                  {codingSubmissions.length}
                </span>
              </div>
            </div>

            {codingSubmissions.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-4 text-center space-y-2">
                <p className="text-xs text-text-secondary">
                  No coding problems attempted yet. Start your first pattern challenge to build problem-solving telemetry.
                </p>
                <Button size="xs" variant="outline" onClick={() => navigate("/arena")}>
                  Solve First Problem
                </Button>
              </div>
            ) : (
              <div className="space-y-2">
                {codingSubmissions.slice(0, 2).map((sub, idx) => (
                  <Link
                    key={sub._id || sub.id || idx}
                    to={sub.problemId ? `/arena/${sub.problemId}` : "/arena"}
                    className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40 transition-colors"
                  >
                    <div className="min-w-0">
                      <span className="text-xs font-bold text-text-primary block truncate">
                        {sub.problemTitle || sub.problemSlug || `Problem ${String(sub.problemId || "").slice(-6)}`}
                      </span>
                      <span className="text-[11px] text-text-muted">
                        {sub.language || "Code"}
                      </span>
                    </div>
                    <Badge variant={sub.status === "Accepted" ? "success" : "danger"} pill={true}>
                      {sub.status || "Attempted"}
                    </Badge>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </Card>
      </section>

      {/* ======================================================== */}
      {/* SECTION 6: Performance & Skill Insights                  */}
      {/* ======================================================== */}
      <section className="space-y-4" aria-label="Performance and Skill Insights">
        <div className="pb-2 border-b border-border/70">
          <h2 className="text-lg sm:text-xl font-bold font-display text-text-primary">
            Performance &amp; Skill Insights
          </h2>
          <p className="text-xs text-text-secondary">
            Strictly separates verified evaluations from self-reported skills and unevaluated domains.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left 7 Cols: Verified Strengths, Weaknesses & Self-Reported Split */}
          <Card className="lg:col-span-7 border border-border bg-surface p-6 space-y-5 shadow-xs">
            {/* A. Evaluated Skills Summary */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-text-primary">
                  Assessment-Verified Dimensions
                </h3>
                <Badge variant="outline" pill={true}>Measured Only</Badge>
              </div>

              {evaluatedDimensions.length === 0 ? (
                <div className="rounded-xl border border-dashed border-border p-4 flex flex-col sm:flex-row items-center gap-4">
                  <EmptyDiagnosticIllustration size={64} className="shrink-0" />
                  <div className="space-y-1 text-center sm:text-left">
                    <p className="text-xs font-bold text-text-primary">No Evaluated Skills Yet</p>
                    <p className="text-xs text-text-secondary">
                      Complete a diagnostic assessment, coding challenge, or mock interview to measure strongest and weakest areas.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    {strongestSkill && (
                      <div className="p-3 rounded-xl bg-emerald-500/8 border border-emerald-500/25">
                        <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 block">
                          Strongest Evaluated Pillar
                        </span>
                        <span className="text-sm font-bold text-text-primary mt-0.5 block">
                          {strongestSkill.title} ({strongestSkill.progress}%)
                        </span>
                      </div>
                    )}
                    {weakestSkill && (
                      <Link
                        to={weakestSkill.path}
                        className="p-3 rounded-xl bg-amber-500/8 border border-amber-500/25 hover:border-amber-500/50 transition-colors"
                      >
                        <span className="text-[11px] font-semibold text-amber-600 dark:text-amber-400 block">
                          Lowest Evaluated / Focus Area
                        </span>
                        <span className="text-sm font-bold text-text-primary mt-0.5 block">
                          {weakestSkill.title} ({weakestSkill.progress}%) →
                        </span>
                      </Link>
                    )}
                  </div>

                  <div className="space-y-2.5 pt-1">
                    {evaluatedDimensions.map((dim) => (
                      <div key={dim.id} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-text-primary">{dim.title}</span>
                          <span className="font-mono font-bold text-text-primary">{dim.progress}%</span>
                        </div>
                        <Progress value={dim.progress} max={100} size="xs" colorAuto={true} />
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* B. Not-Yet-Evaluated & Self-Reported Separation */}
            <div className="pt-4 border-t border-border/70 grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div className="space-y-2">
                <span className="font-semibold text-text-primary block">
                  Not Yet Evaluated ({unevaluatedDimensions.length})
                </span>
                {unevaluatedDimensions.length === 0 ? (
                  <p className="text-text-muted">All 5 placement domains have baseline measurements.</p>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {unevaluatedDimensions.map((d) => (
                      <Link
                        key={d.id}
                        to={d.path}
                        className="px-2 py-1 rounded-md bg-surface-2 border border-border text-text-secondary hover:text-text-primary hover:border-primary-500/40"
                      >
                        {d.title}
                      </Link>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-2">
                <span className="font-semibold text-text-primary block">
                  Self-Reported Profile Skills ({selfReportedSkills.length})
                </span>
                {selfReportedSkills.length === 0 ? (
                  <Link to="/profile" className="text-primary-600 dark:text-primary-400 hover:underline inline-block">
                    Add skills in your profile →
                  </Link>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {selfReportedSkills.slice(0, 6).map((sk) => (
                      <span
                        key={sk}
                        className="px-2 py-1 rounded-md bg-surface-2 border border-border text-text-secondary"
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </Card>

          {/* Right 5 Cols: Historical Trend Chart */}
          <Card className="lg:col-span-5 border border-border bg-surface p-6 space-y-4 shadow-xs flex flex-col justify-between">
            <div className="flex items-center justify-between pb-2 border-b border-border/70">
              <h3 className="text-sm font-bold text-text-primary flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                <span>Assessment &amp; Mock Trend</span>
              </h3>
              <span className="text-xs text-text-muted">{progressChartData.length} session(s)</span>
            </div>

            {progressChartData.length < 2 ? (
              <div className="py-8 text-center space-y-2 my-auto">
                <TrendingUp className="w-7 h-7 text-text-muted mx-auto" />
                <h4 className="text-sm font-bold text-text-primary">Trend Chart Waiting for History</h4>
                <p className="text-xs text-text-secondary max-w-xs mx-auto">
                  Complete at least two diagnostic assessments or mock interviews to plot verified score progression.
                </p>
              </div>
            ) : (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={progressChartData} margin={{ top: 10, right: 10, left: -24, bottom: 0 }}>
                    <XAxis dataKey="label" stroke="var(--text-muted)" fontSize={11} tickLine={false} />
                    <YAxis domain={[0, 100]} stroke="var(--text-muted)" fontSize={11} tickLine={false} />
                    <RechartsTooltip content={<ChartTooltip />} />
                    <Line
                      type="monotone"
                      dataKey="score"
                      name="Score"
                      stroke="#C83E21"
                      strokeWidth={2.5}
                      dot={{ fill: "#C83E21", r: 4 }}
                      activeDot={{ r: 6, fill: "#F06A4E" }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            <div className="pt-3 border-t border-border/60 flex items-center justify-between text-xs text-text-muted">
              <span>Unresolved mistakes: {unresolvedMistakes.length}</span>
              <Link to="/mistakes" className="font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                Mistake Book →
              </Link>
            </div>
          </Card>
        </div>
      </section>

      {/* ======================================================== */}
      {/* SECTION 7: Recent Activity                               */}
      {/* ======================================================== */}
      <section className="space-y-4" data-testid="activity-improvement-section">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-2 border-b border-border/70">
          <div>
            <h2 className="text-lg sm:text-xl font-bold font-display text-text-primary">
              Recent Activity
            </h2>
            <p className="text-xs text-text-secondary">
              Latest completed lessons, coding submissions, assessments, mocks, and resume scans.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-1 p-1 rounded-xl bg-surface-2 border border-border text-xs font-semibold">
            {[
              { id: "overview", label: "Overview" },
              {
                id: "coding_learning",
                label: `Learning & Coding (${recentLearningTopics.length + codingSubmissions.length})`,
              },
              {
                id: "assessments",
                label: `Assessments & Mocks (${assessmentHistory.length + (globalData?.recentInterviews?.length || 0)})`,
              },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActivityTab(tab.id)}
                className={cn(
                  "px-3 py-1.5 rounded-lg transition-colors cursor-pointer",
                  activityTab === tab.id
                    ? "bg-surface text-text-primary shadow-xs font-bold"
                    : "text-text-muted hover:text-text-primary"
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {(activityTab === "overview" || activityTab === "coding_learning") && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-5 border border-border space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-border/60">
                <span className="text-sm font-bold text-text-primary flex items-center gap-2">
                  <BookOpen className="w-4 h-4 text-primary-500" />
                  Recent Learning Activity
                </span>
                <Link to="/learning" className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                  Learning Hub →
                </Link>
              </div>
              {recentLearningTopics.length === 0 ? (
                <p className="text-xs text-text-secondary py-4 text-center">
                  No learning lessons started or completed yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {recentLearningTopics.slice(0, 4).map((topic, idx) => (
                    <Link
                      key={topic.topicId || idx}
                      to={`/learning/${topic.topicId}`}
                      className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40"
                    >
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block truncate">{topic.title}</span>
                        <span className="text-[11px] text-text-muted">{topic.category || "Lesson"}</span>
                      </div>
                      <Badge variant={topic.status === "completed" ? "success" : "warning"} pill={true}>
                        {topic.status === "completed" ? "Completed" : topic.status === "needs_revision" ? "Revision" : "In Progress"}
                      </Badge>
                    </Link>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5 border border-border space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-border/60">
                <span className="text-sm font-bold text-text-primary flex items-center gap-2">
                  <Code2 className="w-4 h-4 text-primary-500" />
                  Coding Submissions
                </span>
                <Link to="/arena" className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                  Coding Arena →
                </Link>
              </div>
              {codingSubmissions.length === 0 ? (
                <p className="text-xs text-text-secondary py-4 text-center">
                  No coding submissions recorded yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {codingSubmissions.slice(0, 4).map((sub, idx) => (
                    <Link
                      key={sub._id || sub.id || idx}
                      to={sub.problemId ? `/arena/${sub.problemId}` : "/arena"}
                      className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40"
                    >
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block truncate">
                          {sub.problemTitle || sub.problemSlug || `Problem ${String(sub.problemId || "").slice(-6)}`}
                        </span>
                        <span className="text-[11px] text-text-muted">{sub.language || "Code"}</span>
                      </div>
                      <Badge variant={sub.status === "Accepted" ? "success" : "danger"} pill={true}>
                        {sub.status || "Attempted"}
                      </Badge>
                    </Link>
                  ))}
                </div>
              )}
            </Card>
          </div>
        )}

        {(activityTab === "overview" || activityTab === "assessments") && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-5 border border-border space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-border/60">
                <span className="text-sm font-bold text-text-primary flex items-center gap-2">
                  <ClipboardCheck className="w-4 h-4 text-primary-500" />
                  Assessments Attempted
                </span>
                <Link to="/assessments" className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                  Assessments →
                </Link>
              </div>
              {assessmentHistory.length === 0 ? (
                <p className="text-xs text-text-secondary py-4 text-center">
                  No assessment attempts recorded yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {assessmentHistory.slice(0, 4).map((att, idx) => (
                    <Link
                      key={att._id || att.id || idx}
                      to="/assessments"
                      className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40"
                    >
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block truncate">
                          {att.title || "Placement Assessment"}
                        </span>
                        <span className="text-[11px] text-text-muted">
                          {att.assessmentType || att.category || "Assessment"}
                        </span>
                      </div>
                      <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-primary-500/15 text-primary-600 dark:text-primary-300 border border-primary-500/25">
                        {Math.round(att.score ?? att.overallScore ?? att.accuracy ?? 0)}%
                      </span>
                    </Link>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-5 border border-border space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-border/60">
                <span className="text-sm font-bold text-text-primary flex items-center gap-2">
                  <Bot className="w-4 h-4 text-primary-500" />
                  Mock Interviews &amp; Resume Scans
                </span>
                <Link to="/resume" className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                  Resume &amp; ATS →
                </Link>
              </div>

              {(!globalData?.recentInterviews || globalData.recentInterviews.length === 0) && !resumeUploaded ? (
                <p className="text-xs text-text-secondary py-4 text-center">
                  No mock interviews or resume scans recorded yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {(globalData?.recentInterviews || []).slice(0, 3).map((session, idx) => (
                    <Link
                      key={session._id || session.id || idx}
                      to={`/history/${session._id || session.id}`}
                      className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40"
                    >
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block truncate">
                          {session.role || targetRole} Mock Interview
                        </span>
                        <span className="text-[11px] text-text-muted">
                          {session.targetCompany || "General Round"}
                        </span>
                      </div>
                      <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-primary-500/15 text-primary-600 dark:text-primary-300 border border-primary-500/25">
                        {session.overallScore || 0}%
                      </span>
                    </Link>
                  ))}

                  {resumeUploaded && (
                    <Link
                      to="/resume?view=analysis"
                      className="flex items-center justify-between p-2.5 rounded-xl bg-surface-2/60 border border-border hover:border-primary-500/40"
                    >
                      <div className="min-w-0">
                        <span className="text-xs font-bold text-text-primary block">
                          Resume Intelligence Status
                        </span>
                        <span className="text-[11px] text-text-muted">
                          {resumeDim?.metricType === "measured"
                            ? "ATS Compatibility Verified"
                            : "PDF uploaded — inspect extracted data"}
                        </span>
                      </div>
                      <Badge variant={resumeDim?.metricType === "measured" ? "success" : "warning"} pill={true}>
                        {resumeDim?.metricType === "measured" ? `${resumeDim.score}%` : "Scan Ready"}
                      </Badge>
                    </Link>
                  )}
                </div>
              )}
            </Card>
          </div>
        )}
      </section>

      <ReadinessReportModal
        isOpen={isReportOpen}
        onClose={() => setIsReportOpen(false)}
        reportData={{
          targetRole,
          overallReadiness: readinessScore,
          readinessStatus,
          dimensions: readinessReport.dimensions || [],
          mainBlocker: readinessReport.mainBlocker || "None detected",
          formulaExplanation:
            "Composite of Coding (30%), Aptitude (20%), Technical Learning (20%), AI Mock Interview (20%), and Resume ATS (10%).",
        }}
      />
    </div>
  );
}
