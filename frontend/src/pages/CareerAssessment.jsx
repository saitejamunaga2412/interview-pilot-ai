import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Brain, ArrowLeft, RefreshCw, CheckCircle2, AlertTriangle,
  Target, Code2, BookOpen, Layers, ShieldCheck, Compass,
  Sparkles, ExternalLink, ChevronRight, FileText, Award,
  Clock, TrendingUp, CheckCircle, BarChart3
} from "lucide-react";
import API from "../services/api";

export default function CareerAssessment() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [initialChecking, setInitialChecking] = useState(true);
  const [error, setError] = useState(null);
  const [assessmentData, setAssessmentData] = useState(null);

  // Check for existing memory on mount
  useEffect(() => {
    const fetchExistingAssessment = async () => {
      try {
        setInitialChecking(true);
        const res = await API.get("/career-intelligence/memory");
        if (res?.data?.success && res.data.data) {
          const mem = res.data.data;
          // If memory already has overallReadiness or assessment triggered, auto-trigger fresh or show preview
          if (mem.overallReadiness !== undefined && mem.overallReadiness !== null) {
            // Auto run assessment to ensure user sees latest data
            await runAssessment();
            return;
          }
        }
      } catch (err) {
        console.warn("Could not fetch career memory:", err);
      } finally {
        setInitialChecking(false);
      }
    };

    fetchExistingAssessment();
  }, []);

  const runAssessment = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await API.post("/career-intelligence/assessment/trigger");
      if (res?.data?.success && res.data.data) {
        setAssessmentData(res.data.data);
      } else {
        setError(res?.data?.message || "Assessment returned incomplete data.");
      }
    } catch (err) {
      console.error(err);
      const msg = err.response?.data?.message || err.response?.data?.detail?.message || "Failed to generate assessment. Please try again.";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setLoading(false);
      setInitialChecking(false);
    }
  };

  const getDimensionIcon = (name) => {
    switch (name) {
      case "Coding":
        return <Code2 className="w-5 h-5 text-indigo-400" />;
      case "Aptitude":
        return <Brain className="w-5 h-5 text-amber-400" />;
      case "CS Fundamentals":
        return <BookOpen className="w-5 h-5 text-emerald-400" />;
      case "AI Interview":
        return <ShieldCheck className="w-5 h-5 text-purple-400" />;
      case "Resume":
        return <FileText className="w-5 h-5 text-cyan-400" />;
      default:
        return <Layers className="w-5 h-5 text-primary-400" />;
    }
  };

  const getScoreColorClass = (score) => {
    if (score >= 75) return "text-emerald-400";
    if (score >= 50) return "text-amber-400";
    return "text-rose-400";
  };

  const getProgressBarColor = (score) => {
    if (score >= 75) return "bg-emerald-500";
    if (score >= 50) return "bg-amber-500";
    return "bg-rose-500";
  };

  // Initial loading state
  if (initialChecking) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center p-6 text-center animate-fade-in">
        <div className="w-12 h-12 border-3 border-primary-500 border-t-transparent rounded-full animate-spin mb-4" />
        <h2 className="text-lg font-bold text-text-primary font-display">
          Initializing Career Intelligence...
        </h2>
        <p className="text-xs text-text-muted mt-1 font-mono">
          Connecting to Placement Operating System
        </p>
      </div>
    );
  }

  // Pre-assessment landing state (when no data and not loading)
  if (!assessmentData && !loading) {
    return (
      <div className="max-w-4xl mx-auto space-y-8 py-8 px-4 animate-fade-in text-left">
        {/* Navigation Bar */}
        <div className="flex items-center justify-between">
          <button
            onClick={() => navigate("/dashboard")}
            className="inline-flex items-center gap-2 text-xs font-mono font-bold text-text-secondary hover:text-text-primary transition"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>BACK TO DASHBOARD</span>
          </button>
        </div>

        {/* Hero Card */}
        <div className="rounded-3xl border border-border bg-surface p-8 md:p-12 shadow-xl relative overflow-hidden text-center">
          <div className="absolute top-0 right-0 w-96 h-96 bg-primary-600/10 rounded-full blur-3xl pointer-events-none" />
          <div className="relative z-10 max-w-xl mx-auto space-y-6">
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-tr from-primary-600 to-indigo-500 flex items-center justify-center text-white mx-auto shadow-lg shadow-primary-500/20">
              <Brain className="w-10 h-10" />
            </div>

            <div className="space-y-2">
              <h1 className="text-2xl md:text-3xl font-extrabold text-text-primary tracking-tight font-display">
                AI Career Readiness Diagnostic
              </h1>
              <p className="text-xs md:text-sm text-text-secondary leading-relaxed">
                Analyze your actual coding submissions, assessment scores, CS knowledge, mock interviews, and resume to generate your placement readiness breakdown and study plan.
              </p>
            </div>

            {error && (
              <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-xs flex items-center gap-2 text-left" role="alert">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="pt-2">
              <button
                onClick={runAssessment}
                disabled={loading}
                data-testid="run-assessment-btn"
                className="w-full sm:w-auto px-8 py-4 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-sm font-extrabold font-mono tracking-wider shadow-lg shadow-primary-600/20 active:scale-95 transition flex items-center justify-center gap-2 mx-auto cursor-pointer"
              >
                <Sparkles className="w-5 h-5" />
                <span>GENERATE PLACEMENT ROADMAP</span>
              </button>
            </div>
          </div>
        </div>

        {/* Diagnostic Dimension Previews */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[
            { title: "Coding Skills (30%)", desc: "Problems solved, submission accuracy, and algorithmic patterns" },
            { title: "Aptitude Tests (20%)", desc: "Quantitative, logical reasoning, and company pattern benchmarks" },
            { title: "CS Fundamentals (20%)", desc: "DBMS, OS, Computer Networks, and System Design concepts" },
            { title: "AI Technical Mock (20%)", desc: "Live voice/text technical interview evaluations and feedback" },
            { title: "Resume Verification (10%)", desc: "Target role alignment, formatting, and ATS scan metrics" }
          ].map((item, idx) => (
            <div key={idx} className="p-4 rounded-2xl bg-surface border border-border">
              <span className="text-xs font-bold font-mono text-primary-400 block mb-1">{item.title}</span>
              <p className="text-[11px] text-text-muted leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Loading analysis state
  if (loading) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center p-6 text-center animate-fade-in">
        <div className="w-16 h-16 rounded-2xl bg-primary-600/10 border border-primary-500/30 flex items-center justify-center text-primary-400 mb-6">
          <Brain className="w-8 h-8 animate-pulse" />
        </div>
        <h2 className="text-xl font-extrabold text-text-primary font-display mb-2">
          Analyzing Placement Identity...
        </h2>
        <p className="text-xs text-text-muted max-w-sm font-mono leading-relaxed">
          Evaluating coding submissions, assessment scores, interview sessions, skill gaps, and learning roadmap.
        </p>
        <div className="w-48 h-1.5 bg-surface-2 rounded-full overflow-hidden mt-6">
          <div className="w-full h-full bg-primary-500 animate-[pulse_1.5s_ease-in-out_infinite]" />
        </div>
      </div>
    );
  }

  // Full Assessment Report View
  const readiness = assessmentData.readiness || {};
  const dailyPlan = assessmentData.dailyPlan || {};
  const advisor = assessmentData.advisor || {};
  const dimensions = readiness.dimensions || [];
  const skillGaps = advisor.skillGap || [];
  const roadmap = advisor.recommendedRoadmap || [];
  const priorityTask = dailyPlan.priorityTask || {};
  const studySequence = dailyPlan.sequence || [];

  const overallScore = readiness.overallReadiness ?? 0;
  const readinessStatus = readiness.readinessStatus || "ANALYSIS COMPLETE";

  return (
    <div className="max-w-6xl mx-auto space-y-8 py-6 px-4 pb-20 animate-fade-in text-left">
      {/* Navigation & Controls */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <button
          onClick={() => navigate("/dashboard")}
          className="inline-flex items-center gap-2 text-xs font-mono font-bold text-text-secondary hover:text-text-primary transition cursor-pointer"
          data-testid="return-dashboard-btn"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>RETURN TO DASHBOARD</span>
        </button>

        <div className="flex items-center gap-3">
          <button
            onClick={runAssessment}
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-surface-2 hover:bg-surface-hover border border-border text-xs font-mono font-bold text-text-primary transition cursor-pointer"
            data-testid="recalibrate-btn"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>RECALIBRATE ASSESSMENT</span>
          </button>
        </div>
      </div>

      {/* Main Score Hero Card */}
      <div className="rounded-3xl border border-border bg-surface p-6 md:p-8 shadow-xl relative overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-primary-600/5 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-500/10 border border-primary-500/20 text-primary-400 text-xs font-mono font-bold">
              <Sparkles className="w-3.5 h-3.5" />
              <span>CAREER INTELLIGENCE ENGINE</span>
            </div>

            <h1 className="text-2xl md:text-3xl font-extrabold text-text-primary tracking-tight font-display">
              Placement Readiness Diagnostic
            </h1>

            <p className="text-xs md:text-sm text-text-secondary font-mono">
              TARGET ROLE: <span className="font-bold text-text-primary">{advisor.targetRole || dailyPlan.targetRole || "Software Engineer"}</span>
            </p>
          </div>

          {/* Overall Score Dial */}
          <div className="flex items-center gap-5 bg-bg-base/60 border border-border rounded-2xl p-4 md:p-6 shrink-0 shadow-sm" data-testid="overall-readiness-card">
            <div className="text-center">
              <span className="text-[10px] text-text-muted font-mono uppercase block tracking-wider">
                Readiness Score
              </span>
              <div className="flex items-baseline justify-center gap-1 mt-1">
                <span className={`text-4xl md:text-5xl font-extrabold font-mono ${getScoreColorClass(overallScore)}`} data-testid="readiness-score-value">
                  {overallScore}
                </span>
                <span className="text-sm font-mono text-text-muted">/100</span>
              </div>
            </div>

            <div className="h-12 w-px bg-border" />

            <div className="space-y-1">
              <span className="text-[10px] text-text-muted font-mono uppercase block tracking-wider">
                Current Status
              </span>
              <span className="inline-block px-3 py-1 rounded-lg text-xs font-extrabold font-mono bg-primary-500/15 text-primary-300 border border-primary-500/30">
                {readinessStatus}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Multi-Dimensional Breakdown Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-bold font-mono text-primary-400 uppercase tracking-wider flex items-center gap-2">
            <BarChart3 className="w-4 h-4" />
            <span>EVALUATION DIMENSIONS</span>
          </h2>
          <span className="text-[11px] text-text-muted font-mono">Weighted Multi-Vector Analysis</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" data-testid="dimensions-grid">
          {dimensions.map((dim, idx) => (
            <div
              key={idx}
              className="p-5 rounded-2xl bg-surface border border-border shadow-sm space-y-4 flex flex-col justify-between"
              data-testid={`dimension-card-${dim.name.toLowerCase().replace(/\s+/g, '-')}`}
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-xl bg-surface-2 border border-border">
                      {getDimensionIcon(dim.name)}
                    </div>
                    <div>
                      <h3 className="text-sm font-extrabold text-text-primary font-display">{dim.name}</h3>
                      <span className="text-[10px] text-text-muted font-mono">Weight: {dim.weight}</span>
                    </div>
                  </div>
                  <span className={`text-lg font-extrabold font-mono ${getScoreColorClass(dim.score)}`}>
                    {dim.score}%
                  </span>
                </div>

                {/* Progress bar */}
                <div className="w-full h-2 bg-surface-2 rounded-full overflow-hidden mt-3">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${getProgressBarColor(dim.score)}`}
                    style={{ width: `${Math.min(100, Math.max(0, dim.score))}%` }}
                  />
                </div>
              </div>

              <div className="pt-2 border-t border-border/40 flex items-center justify-between text-[11px] font-mono text-text-muted">
                <span>{dim.desc || "Verified activity"}</span>
                {dim.score >= 70 ? (
                  <span className="text-emerald-400 font-bold flex items-center gap-1">
                    <CheckCircle className="w-3 h-3" /> Ready
                  </span>
                ) : (
                  <span className="text-amber-400 font-bold flex items-center gap-1">
                    <Clock className="w-3 h-3" /> Developing
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Advisor Insights: Blocker & Action Recommendation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Main Blocker */}
        <div className="p-6 rounded-2xl bg-surface border border-border shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-rose-400">
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <h3 className="text-xs font-bold font-mono uppercase tracking-wider">PRIMARY BLOCKER</h3>
          </div>
          <p className="text-sm text-text-primary font-medium leading-relaxed" data-testid="main-blocker-text">
            {readiness.mainBlocker || "No critical blockers detected. Maintain consistent practice rhythm."}
          </p>
          <span className="text-[10px] text-text-muted font-mono block">
            Identified by placement intelligence diagnostics
          </span>
        </div>

        {/* Action Recommendation */}
        <div className="p-6 rounded-2xl bg-surface border border-border shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-primary-400">
            <Sparkles className="w-5 h-5 shrink-0" />
            <h3 className="text-xs font-bold font-mono uppercase tracking-wider">RECOMMENDED ACTION</h3>
          </div>
          <p className="text-sm text-text-primary font-medium leading-relaxed" data-testid="action-recommendation-text">
            {readiness.actionRecommendation || "Continue following your structured daily practice sequence."}
          </p>
          <span className="text-[10px] text-text-muted font-mono block">
            Suggested next high-impact placement milestone
          </span>
        </div>
      </div>

      {/* Skill Gaps & Recommended Roadmap */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* Left: Identified Skill Gaps */}
        <div className="lg:col-span-5 p-6 rounded-2xl bg-surface border border-border shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold font-mono text-primary-400 uppercase tracking-wider flex items-center gap-2">
              <Target className="w-4 h-4" />
              <span>SKILL GAP ANALYSIS</span>
            </h3>
            <span className="text-[10px] text-text-muted font-mono">{skillGaps.length} Areas</span>
          </div>

          <div className="space-y-3">
            {skillGaps.length > 0 ? (
              skillGaps.map((item, idx) => (
                <div key={idx} className="p-3.5 rounded-xl bg-bg-base/50 border border-border flex items-center justify-between gap-3">
                  <div>
                    <span className="text-xs font-bold text-text-primary block font-mono">
                      {item.skill}
                    </span>
                    <span className="text-[10px] text-text-muted font-mono">
                      Current: {item.level || "Beginner"}
                    </span>
                  </div>
                  <span className={`text-[10px] font-extrabold font-mono px-2 py-0.5 rounded border ${
                    item.gap === "High"
                      ? "bg-rose-500/15 text-rose-300 border-rose-500/30"
                      : item.gap === "Medium"
                      ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
                      : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                  }`}>
                    {item.gap || "Medium"} GAP
                  </span>
                </div>
              ))
            ) : (
              <p className="text-xs text-text-muted italic py-4 text-center font-mono">
                No active skill gaps flagged for target role.
              </p>
            )}
          </div>
        </div>

        {/* Right: Structured Learning Roadmap */}
        <div className="lg:col-span-7 p-6 rounded-2xl bg-surface border border-border shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold font-mono text-primary-400 uppercase tracking-wider flex items-center gap-2">
              <Compass className="w-4 h-4" />
              <span>STRUCTURED LEARNING ROADMAP</span>
            </h3>
            <span className="text-[10px] text-text-muted font-mono">Sequential Milestones</span>
          </div>

          <div className="space-y-3">
            {roadmap.length > 0 ? (
              roadmap.map((step, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-bg-base/50 border border-border flex items-start gap-4">
                  <div className="w-8 h-8 rounded-lg bg-primary-500/15 text-primary-300 border border-primary-500/30 flex items-center justify-center font-mono font-bold text-xs shrink-0 mt-0.5">
                    {idx + 1}
                  </div>
                  <div className="flex-1 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="text-xs font-bold text-text-primary font-mono">{step.step}</h4>
                      <span className="text-[10px] text-text-muted font-mono shrink-0">{step.duration}</span>
                    </div>
                    <p className="text-[11px] text-text-secondary leading-relaxed">
                      {step.goal}
                    </p>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-xs text-text-muted italic py-4 text-center font-mono">
                No roadmap steps configured.
              </p>
            )}
          </div>
        </div>

      </div>

      {/* Daily Study Plan & Priority Task */}
      <div className="p-6 rounded-2xl bg-surface border border-border shadow-sm space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-bold font-mono text-primary-400 uppercase tracking-wider flex items-center gap-2">
              <Clock className="w-4 h-4" />
              <span>PERSONALIZED STUDY PLAN</span>
            </h3>
            <p className="text-[11px] text-text-muted font-mono mt-0.5">
              Target Pace: {dailyPlan.dailyHours || 1} hour/day • Language: {dailyPlan.preferredLanguage || "Python"}
            </p>
          </div>

          {priorityTask.path && (
            <button
              onClick={() => navigate(priorityTask.path)}
              className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold font-mono transition flex items-center gap-1.5 shadow-md cursor-pointer"
            >
              <span>EXECUTE PRIORITY TASK</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Priority Task Spotlight */}
        {priorityTask.title && (
          <div className="p-4 rounded-xl bg-primary-500/10 border border-primary-500/20 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <span className="text-[10px] font-bold font-mono text-primary-400 uppercase tracking-wider block mb-0.5">
                {priorityTask.badge || "TODAY'S HIGHEST VALUE TASK"}
              </span>
              <h4 className="text-sm font-extrabold text-text-primary font-display">{priorityTask.title}</h4>
              <p className="text-xs text-text-secondary mt-0.5 font-mono">{priorityTask.subtitle}</p>
            </div>
            {priorityTask.path && (
              <button
                onClick={() => navigate(priorityTask.path)}
                className="px-4 py-2 rounded-lg bg-primary-600 text-white text-xs font-mono font-bold hover:bg-primary-500 transition shrink-0 cursor-pointer"
              >
                START NOW
              </button>
            )}
          </div>
        )}

        {/* Sequential Study Steps */}
        {studySequence.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            {studySequence.map((seq, idx) => (
              <div key={idx} className="p-3.5 rounded-xl bg-bg-base/40 border border-border space-y-1">
                <div className="flex items-center justify-between text-[10px] font-mono text-text-muted">
                  <span>PHASE {seq.phase || idx + 1}</span>
                  <span>{seq.duration}</span>
                </div>
                <h5 className="text-xs font-bold text-text-primary font-mono">{seq.name}</h5>
                <p className="text-[10px] text-text-secondary">{seq.focus}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Quick Action Hub */}
      <div className="rounded-2xl border border-border bg-surface p-6 shadow-sm space-y-4">
        <h3 className="text-xs font-bold font-mono text-primary-400 uppercase tracking-wider">
          PLACEMENT ACTION MODULES
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Coding Arena", path: "/arena", icon: <Code2 className="w-4 h-4" /> },
            { label: "Aptitude Prep", path: "/aptitude", icon: <Brain className="w-4 h-4" /> },
            { label: "CS Fundamentals", path: "/learning", icon: <BookOpen className="w-4 h-4" /> },
            { label: "AI Mock Interview", path: "/interview", icon: <ShieldCheck className="w-4 h-4" /> }
          ].map((action, idx) => (
            <button
              key={idx}
              onClick={() => navigate(action.path)}
              className="p-3 rounded-xl bg-bg-base/50 hover:bg-surface-2 border border-border flex items-center justify-between text-xs font-mono font-semibold text-text-primary transition group cursor-pointer"
            >
              <div className="flex items-center gap-2">
                <span className="text-primary-400">{action.icon}</span>
                <span>{action.label}</span>
              </div>
              <ChevronRight className="w-3.5 h-3.5 text-text-muted group-hover:text-text-primary transition" />
            </button>
          ))}
        </div>
      </div>

    </div>
  );
}
