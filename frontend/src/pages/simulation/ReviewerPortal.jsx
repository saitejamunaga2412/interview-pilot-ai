import React, { useState, useEffect, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Scale, Shield, CheckCircle2, AlertTriangle, Eye, Clock,
  FileText, Bot, Users, ChevronRight, Check, X, RefreshCw,
  Award, Lock, Activity, BarChart3, AlertCircle, Info, Database,
  Sliders, MessageSquare, ThumbsUp, ThumbsDown, HelpCircle,
  Search, Filter, ExternalLink, ArrowRight, CheckSquare, Sparkles
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import reviewerService from "../../services/reviewerService";
import { useToast } from "../../components/ui/Toast";
import { Button } from "../../components/ui/Button";

const RUBRIC_BANDS = [
  {
    level: "Level 4: Exceptional",
    range: "85 – 100",
    color: "text-emerald-500 dark:text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    desc: "Rigorous architectural precision, comprehensive trade-off defense, complete STAR structure with quantified business impact, deep system ownership."
  },
  {
    level: "Level 3: Proficient",
    range: "70 – 84",
    color: "text-cyan-500 dark:text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
    desc: "Technically sound and coherent, clear logical flow, adequate STAR framing, minor omissions in edge-case scalability or error handling."
  },
  {
    level: "Level 2: Developing",
    range: "50 – 69",
    color: "text-amber-500 dark:text-amber-400 bg-amber-500/10 border-amber-500/20",
    desc: "Surface-level understanding, generic buzzwords, unquantified project claims, incomplete trade-off analysis, lacks structured STAR delivery."
  },
  {
    level: "Level 1: Inadequate",
    range: "0 – 49",
    color: "text-rose-500 dark:text-rose-400 bg-rose-500/10 border-rose-500/20",
    desc: "Significant technical falsehoods, hallucinated APIs/algorithms, non-responsive answers, absence of verifiable project ownership or problem-solving."
  }
];

const PRESET_STRENGTHS = [
  "Sound Architectural Principles",
  "Well-Structured STAR Delivery",
  "Quantified Business Impact",
  "Clear Trade-Off Analysis",
  "Deep Concurrency Knowledge",
  "Realistic Scaling Strategy"
];

const PRESET_MISSING = [
  "Lacks Error Handling Strategy",
  "Vague Personal Contribution",
  "No Edge-Case Consideration",
  "Unquantified Metrics",
  "Surface-Level Answers",
  "Ignored Distributed Failure Modes"
];

const PRESET_FACTUAL_ERRORS = [
  "Invented Library / Framework API",
  "Incorrect Big-O Complexity Claim",
  "Architectural Contradiction",
  "Fabricated System Protocol",
  "Invalid Database Locking Claim"
];

export default function ReviewerPortal() {
  const { user } = useAuth();
  const { addToast } = useToast();

  const userRole = (user?.role || "").toLowerCase();
  const isReviewerOrAdmin = ["reviewer", "admin", "superadmin"].includes(userRole);
  const isAdmin = ["admin", "superadmin"].includes(userRole);

  const [activeTab, setActiveTab] = useState("dashboard"); // "dashboard" | "queue" | "workspace" | "history"
  const [queue, setQueue] = useState([]);
  const [selectedSim, setSelectedSim] = useState(null);
  const [myReviews, setMyReviews] = useState([]);

  // Queue Search & Filtering
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all"); // "all" | "new" | "consensus"

  const [loadingQueue, setLoadingQueue] = useState(false);
  const [loadingReviews, setLoadingReviews] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [confirmModalOpen, setConfirmModalOpen] = useState(false);

  // Form State
  const [technicalScore, setTechnicalScore] = useState(75);
  const [behavioralScore, setBehavioralScore] = useState(75);
  const [resumeScore, setResumeScore] = useState(75);
  const [technicalCorrectness, setTechnicalCorrectness] = useState("fully_correct");
  const [keyStrengths, setKeyStrengths] = useState([]);
  const [missingEvidence, setMissingEvidence] = useState([]);
  const [factualErrors, setFactualErrors] = useState([]);
  const [justification, setJustification] = useState("");

  const [customStrength, setCustomStrength] = useState("");
  const [customMissing, setCustomMissing] = useState("");
  const [customError, setCustomError] = useState("");

  // Live Score Calculation (50% Tech + 30% Behav + 20% Resume - Canonical v8.5.6)
  const overallScore = useMemo(() => {
    const score = (technicalScore * 0.5) + (behavioralScore * 0.3) + (resumeScore * 0.2);
    return Math.round(score * 10) / 10;
  }, [technicalScore, behavioralScore, resumeScore]);

  const performanceLevel = useMemo(() => {
    if (overallScore >= 85) return { label: "Exceptional", color: "text-emerald-500 dark:text-emerald-400 bg-emerald-500/10 border-emerald-500/20" };
    if (overallScore >= 70) return { label: "Proficient", color: "text-cyan-500 dark:text-cyan-400 bg-cyan-500/10 border-cyan-500/20" };
    if (overallScore >= 50) return { label: "Developing", color: "text-amber-500 dark:text-amber-400 bg-amber-500/10 border-amber-500/20" };
    return { label: "Inadequate", color: "text-rose-500 dark:text-rose-400 bg-rose-500/10 border-rose-500/20" };
  }, [overallScore]);

  // Load Data
  const loadQueue = async () => {
    if (!isReviewerOrAdmin) return;
    setLoadingQueue(true);
    try {
      const data = await reviewerService.getReviewQueue(50);
      setQueue(data || []);
      if (data && data.length > 0 && !selectedSim) {
        setSelectedSim(data[0]);
      } else if (!data || data.length === 0) {
        setSelectedSim(null);
      }
    } catch (err) {
      addToast(err.response?.data?.detail || "Failed to load reviewer queue", "error");
    } finally {
      setLoadingQueue(false);
    }
  };

  const loadMyReviews = async () => {
    if (!isReviewerOrAdmin) return;
    setLoadingReviews(true);
    try {
      const data = await reviewerService.getMyReviews(100);
      setMyReviews(data || []);
    } catch (err) {
      addToast(err.response?.data?.detail || "Failed to load review history", "error");
    } finally {
      setLoadingReviews(false);
    }
  };

  useEffect(() => {
    if (isReviewerOrAdmin) {
      loadQueue();
      loadMyReviews();
    }
  }, [isReviewerOrAdmin]);

  // Filtered Queue
  const filteredQueue = useMemo(() => {
    let result = [...queue];
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      result = result.filter(item =>
        (item.candidateRef && item.candidateRef.toLowerCase().includes(q)) ||
        (item.targetRole && item.targetRole.toLowerCase().includes(q)) ||
        (item.simulationId && item.simulationId.toLowerCase().includes(q))
      );
    }
    if (statusFilter === "new") {
      result = result.filter(item => (item.existingReviewsCount || 0) === 0);
    } else if (statusFilter === "consensus") {
      result = result.filter(item => (item.existingReviewsCount || 0) === 1);
    }
    return result;
  }, [queue, searchQuery, statusFilter]);

  // Reset Form when switching candidates
  const handleSelectSim = (sim) => {
    setSelectedSim(sim);
    setTechnicalScore(75);
    setBehavioralScore(75);
    setResumeScore(75);
    setTechnicalCorrectness("fully_correct");
    setKeyStrengths([]);
    setMissingEvidence([]);
    setFactualErrors([]);
    setJustification("");
    setActiveTab("workspace");
  };

  // Tag Toggles
  const toggleTag = (list, setList, item) => {
    if (list.includes(item)) {
      setList(list.filter((x) => x !== item));
    } else {
      setList([...list, item]);
    }
  };

  const addCustomTag = (list, setList, value, setValue) => {
    const trimmed = value.trim();
    if (trimmed && !list.includes(trimmed)) {
      setList([...list, trimmed]);
      setValue("");
    }
  };

  // Submit Review
  const handleSubmitReview = async () => {
    if (!selectedSim) return;
    if (justification.trim().length < 15) {
      addToast("Please provide a justification of at least 15 characters.", "warning");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        technicalScore,
        behavioralScore,
        resumeScore,
        technicalCorrectness,
        keyStrengths,
        missingEvidence,
        factualErrors,
        justification: justification.trim(),
        rubricVersion: "8.5.6"
      };

      await reviewerService.submitHumanReview(selectedSim.simulationId, payload);
      addToast("Review successfully sealed under double-blind protocol.", "success");
      setConfirmModalOpen(false);

      // Refresh Queue & History
      await loadQueue();
      await loadMyReviews();
      setActiveTab("dashboard");
    } catch (err) {
      addToast(err.response?.data?.detail || "Failed to submit evaluation.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  // Permission Denied View
  if (!isReviewerOrAdmin) {
    return (
      <div className="min-h-[75vh] flex items-center justify-center p-6 bg-bg-base">
        <div className="max-w-md w-full bg-surface border border-border rounded-2xl p-8 text-center shadow-sm space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-500 flex items-center justify-center mx-auto">
            <Lock className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-bold text-text-primary font-display">Access Restricted</h2>
          <p className="text-xs text-text-secondary leading-relaxed">
            The Qualitative Reviewer Portal is strictly reserved for authorized human evaluators and administrators. Candidate scoring is executed under a verified double-blind protocol with strict tenant isolation.
          </p>
          <div className="p-3 bg-surface-2 rounded-xl border border-border text-xs text-text-muted font-mono">
            Current account role: <span className="font-bold text-text-primary uppercase">{userRole || "STUDENT"}</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg-base transition-colors duration-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        
        {/* Header Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-6">
          <div>
            <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-primary-500/10 border border-primary-500/20 text-primary-600 dark:text-primary-400 text-xs font-mono font-semibold mb-2">
              <Scale className="w-3.5 h-3.5" />
              <span>DOUBLE-BLIND HUMAN EVALUATION ENGINE</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-text-primary tracking-tight font-display">
              Reviewer Workspace
            </h1>
            <p className="text-text-secondary text-xs sm:text-sm mt-0.5">
              Independent qualitative assessment, multi-rater calibration, and rubric alignment.
            </p>
          </div>

          {/* Navigation & Admin Bridge */}
          <div className="flex flex-wrap items-center gap-2.5">
            {isAdmin && (
              <a
                href="/admin"
                className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-surface-2 hover:bg-surface-3 text-text-primary border border-border transition-colors flex items-center gap-1.5"
              >
                <Activity className="w-3.5 h-3.5 text-primary-500" />
                <span>Admin Dashboard →</span>
              </a>
            )}
            
            <div className="flex items-center gap-1 p-1 bg-surface border border-border rounded-xl">
              {[
                { id: "dashboard", label: "Dashboard", icon: BarChart3 },
                { id: "queue", label: `Queue (${queue.length})`, icon: Eye },
                { id: "workspace", label: "Review Workspace", icon: Sliders },
                { id: "history", label: `History (${myReviews.length})`, icon: Clock }
              ].map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 cursor-pointer ${
                      isActive
                        ? "bg-primary-500 text-white shadow-xs font-bold"
                        : "text-text-muted hover:text-text-primary hover:bg-surface-2"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Double-Blind Protocol Notice Banner */}
        <div className="p-4 rounded-xl bg-primary-500/10 border border-primary-500/20 text-text-primary flex items-start gap-3">
          <Shield className="w-5 h-5 text-primary-500 shrink-0 mt-0.5" />
          <div className="text-xs leading-relaxed">
            <strong className="font-semibold text-primary-600 dark:text-primary-400 font-display">Double-Blind Governance Protocol: </strong>
            Deterministic heuristic scores, LLM judge shadow evaluations, score deltas, and candidate personal identifying information (PII) are permanently scrubbed from this interface. You are rating candidate responses strictly against the qualitative benchmark rubric.
          </div>
        </div>

        {/* ─────────────────────────────────────────────────────────────
            TAB 1: REVIEWER DASHBOARD & WORKLOAD OVERVIEW
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "dashboard" && (
          <div className="space-y-6 animate-fadeIn">
            
            {/* Metric Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                {
                  label: "Queue Backlog",
                  value: queue.length,
                  desc: "Awaiting your evaluation",
                  icon: Eye,
                  color: "text-primary-500 dark:text-primary-400"
                },
                {
                  label: "Completed by You",
                  value: myReviews.length,
                  desc: "Submitted evaluations",
                  icon: CheckCircle2,
                  color: "text-emerald-500 dark:text-emerald-400"
                },
                {
                  label: "Consensus Required",
                  value: queue.filter(q => (q.existingReviewsCount || 0) === 1).length,
                  desc: "Awaiting 2nd rater",
                  icon: Scale,
                  color: "text-amber-500 dark:text-amber-400"
                },
                {
                  label: "Active Rubric",
                  value: "v8.5.6",
                  desc: "Canonical 50/30/20 rubric",
                  icon: Award,
                  color: "text-cyan-500 dark:text-cyan-400"
                }
              ].map((stat, i) => {
                const Icon = stat.icon;
                return (
                  <div key={i} className="p-4 rounded-xl border border-border bg-surface flex flex-col justify-between h-28 shadow-xs">
                    <div className="flex justify-between items-start">
                      <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">{stat.label}</span>
                      <Icon className={`w-4 h-4 ${stat.color}`} />
                    </div>
                    <div>
                      <p className="text-2xl font-extrabold font-mono text-text-primary mt-1">
                        {stat.value}
                      </p>
                      <p className="text-[10px] text-text-muted mt-0.5 leading-normal">{stat.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Quick Actions & Recent Activity Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              
              {/* Left 2 Cols: Next Up Queue Preview */}
              <div className="lg:col-span-2 space-y-4">
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                  <div className="flex items-center justify-between border-b border-border/70 pb-3">
                    <div>
                      <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider">
                        Pending Candidate Submissions
                      </h3>
                      <p className="text-[11px] text-text-muted">Directly assigned for blinded human review.</p>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setActiveTab("queue")}
                      className="text-xs"
                    >
                      View Full Queue ({queue.length}) →
                    </Button>
                  </div>

                  {loadingQueue ? (
                    <div className="p-8 text-center text-xs text-text-muted">
                      <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-primary-500" />
                      Loading queue...
                    </div>
                  ) : queue.length === 0 ? (
                    <div className="p-8 text-center bg-surface-2/40 border border-dashed border-border rounded-xl space-y-2">
                      <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto" />
                      <p className="text-xs font-semibold text-text-primary">Queue completely cleared!</p>
                      <p className="text-[11px] text-text-muted">No pending candidates require human review at this time.</p>
                    </div>
                  ) : (
                    <div className="divide-y divide-border">
                      {queue.slice(0, 4).map((item) => (
                        <div key={item.simulationId} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-bold text-text-primary">{item.candidateRef}</span>
                              <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${
                                item.existingReviewsCount === 1
                                  ? "bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20"
                                  : "bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20"
                              }`}>
                                {item.existingReviewsCount === 1 ? "1/2 Consensual" : "0/2 Fresh"}
                              </span>
                            </div>
                            <p className="text-text-secondary mt-0.5">Role: {item.targetRole} • Sim #{item.simulationId.slice(-6)}</p>
                          </div>
                          <Button
                            variant="primary"
                            size="sm"
                            onClick={() => handleSelectSim(item)}
                            className="text-xs shrink-0"
                          >
                            Review Candidate →
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Right Col: Reviewer Guidelines */}
              <div className="space-y-4">
                <div className="p-5 rounded-2xl border border-border bg-surface-2/50 space-y-3">
                  <h4 className="text-xs font-bold text-text-primary flex items-center gap-2 font-display uppercase tracking-wider">
                    <Scale className="w-4 h-4 text-primary-500" />
                    <span>Evaluation Standards</span>
                  </h4>
                  <p className="text-[11px] text-text-secondary leading-relaxed">
                    Evaluations determine placement readiness. Always evaluate technical architecture, STAR methodology coherence, and project defense integrity with empirical evidence.
                  </p>
                  <div className="pt-2 border-t border-border space-y-1.5 text-[11px]">
                    <div className="flex justify-between text-text-muted">
                      <span>Technical Interview:</span>
                      <strong className="font-mono text-text-primary">50% Weight</strong>
                    </div>
                    <div className="flex justify-between text-text-muted">
                      <span>Behavioral (STAR):</span>
                      <strong className="font-mono text-text-primary">30% Weight</strong>
                    </div>
                    <div className="flex justify-between text-text-muted">
                      <span>Resume Project Defense:</span>
                      <strong className="font-mono text-text-primary">20% Weight</strong>
                    </div>
                  </div>
                </div>

                <div className="p-5 rounded-2xl border border-border bg-surface text-xs space-y-2">
                  <span className="text-[10px] font-mono uppercase text-text-muted font-bold">Consensus Rule</span>
                  <p className="text-text-secondary text-[11px] leading-relaxed">
                    A candidate simulation requires 2 independent blinded reviews to achieve inter-rater consensus. Discrepancies exceeding 15 points trigger administrative audit.
                  </p>
                </div>
              </div>

            </div>

          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            TAB 2: REVIEW QUEUE
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "queue" && (
          <div className="space-y-4 animate-fadeIn">
            {/* Search and Filters Bar */}
            <div className="p-4 rounded-2xl border border-border bg-surface flex flex-col sm:flex-row items-center justify-between gap-3 shadow-xs">
              <div className="relative w-full sm:w-80">
                <Search className="w-4 h-4 text-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search by candidate ref, role, or ID..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 bg-surface-2 border border-border rounded-xl text-xs text-text-primary focus:outline-none focus:border-primary-500 transition-colors"
                />
              </div>

              <div className="flex items-center gap-2 w-full sm:w-auto justify-between sm:justify-start">
                <div className="flex items-center gap-1 bg-surface-2 p-1 rounded-xl border border-border text-xs">
                  {[
                    { id: "all", label: "All Items" },
                    { id: "new", label: "Fresh (0/2)" },
                    { id: "consensus", label: "Consensus (1/2)" }
                  ].map((f) => (
                    <button
                      key={f.id}
                      onClick={() => setStatusFilter(f.id)}
                      className={`px-2.5 py-1 rounded-lg transition-colors cursor-pointer text-[11px] font-medium ${
                        statusFilter === f.id
                          ? "bg-surface text-text-primary font-bold shadow-xs"
                          : "text-text-muted hover:text-text-primary"
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={loadQueue}
                  disabled={loadingQueue}
                  leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${loadingQueue ? "animate-spin" : ""}`} />}
                  className="text-xs"
                >
                  Refresh
                </Button>
              </div>
            </div>

            {/* Queue Table */}
            <div className="rounded-2xl border border-border bg-surface overflow-hidden shadow-xs">
              {loadingQueue ? (
                <div className="p-12 text-center text-xs text-text-muted">
                  <RefreshCw className="w-6 h-6 animate-spin text-primary-500 mx-auto mb-2" />
                  Refreshing review queue...
                </div>
              ) : filteredQueue.length === 0 ? (
                <div className="p-12 text-center space-y-2">
                  <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto" />
                  <p className="text-xs font-semibold text-text-primary">No submissions match the current filter.</p>
                  <p className="text-[11px] text-text-muted">Try clearing your search query or refreshing the queue.</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {filteredQueue.map((item) => (
                    <div
                      key={item.simulationId}
                      className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-surface-2/40 transition-colors"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2.5">
                          <span className="font-mono font-bold text-sm text-text-primary">{item.candidateRef}</span>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold ${
                            item.existingReviewsCount === 1
                              ? "bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20"
                              : "bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20"
                          }`}>
                            {item.existingReviewsCount === 1 ? "Consensus Needed (1/2)" : "Awaiting 1st Review (0/2)"}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-3 text-xs text-text-muted">
                          <span>Target Role: <strong className="text-text-primary font-medium">{item.targetRole}</strong></span>
                          <span>•</span>
                          <span className="font-mono">Sim #{item.simulationId.slice(-8)}</span>
                          <span>•</span>
                          <span>Rubric v8.5.6</span>
                        </div>
                      </div>

                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => handleSelectSim(item)}
                        className="text-xs font-bold self-end sm:self-auto cursor-pointer"
                      >
                        Start Evaluation →
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            TAB 3: EVALUATION REVIEW WORKSPACE
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "workspace" && (
          <div className="space-y-6 animate-fadeIn">
            {selectedSim ? (
              <div className="space-y-6">
                
                {/* Active Candidate Banner */}
                <div className="p-5 rounded-2xl border border-border bg-surface flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono uppercase bg-primary-500/10 text-primary-600 dark:text-primary-400 px-2.5 py-0.5 rounded-lg border border-primary-500/20 font-bold">
                        {selectedSim.candidateRef}
                      </span>
                      <span className="text-xs text-text-muted">Target:</span>
                      <span className="text-xs font-bold text-text-primary">{selectedSim.targetRole}</span>
                    </div>
                    <p className="text-[11px] text-text-muted mt-1 font-mono">
                      Simulation ID: #{selectedSim.simulationId} • Double-Blind Sealed
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setActiveTab("queue")}
                      className="text-xs"
                    >
                      Change Candidate
                    </Button>
                  </div>
                </div>

                {/* Candidate Qualitative Responses Accordion */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-5 shadow-xs">
                  <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                    <FileText className="w-4 h-4 text-primary-500" />
                    <span>Candidate Qualitative Submissions</span>
                  </h3>

                  {/* Round 3: Technical */}
                  <div className="p-4 rounded-xl bg-surface-2/60 border border-border space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-primary-600 dark:text-primary-400 uppercase tracking-wider flex items-center gap-1.5 font-display">
                        <Bot className="w-3.5 h-3.5" />
                        <span>Round 3: Technical Architecture & System Design</span>
                      </span>
                      <span className="text-[10px] text-text-muted font-mono font-bold">Weight: 50%</span>
                    </div>
                    {selectedSim.candidateResponses?.technical?.question && (
                      <div className="text-xs text-text-muted italic bg-bg-base/70 p-2.5 rounded-lg border border-border">
                        <strong className="text-text-primary font-sans not-italic">Question: </strong>
                        {selectedSim.candidateResponses.technical.question}
                      </div>
                    )}
                    <div className="text-xs text-text-primary bg-bg-base p-3 rounded-lg border border-border whitespace-pre-wrap leading-relaxed">
                      {selectedSim.candidateResponses?.technical?.answer || (
                        <span className="text-text-muted italic">No candidate response submitted for this round.</span>
                      )}
                    </div>

                    {selectedSim.candidateResponses?.technical?.followUp && (
                      <div className="pt-2 border-t border-border/70 space-y-2">
                        <div className="text-xs text-text-muted italic bg-bg-base/70 p-2.5 rounded-lg border border-border">
                          <strong className="text-text-primary font-sans not-italic">Technical Follow-Up: </strong>
                          {selectedSim.candidateResponses.technical.followUp}
                        </div>
                        <div className="text-xs text-text-primary bg-bg-base p-3 rounded-lg border border-border whitespace-pre-wrap leading-relaxed">
                          {selectedSim.candidateResponses?.technical?.followUpAnswer || (
                            <span className="text-text-muted italic">No follow-up response submitted.</span>
                          )}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Round 4: Behavioral */}
                  <div className="p-4 rounded-xl bg-surface-2/60 border border-border space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-primary-600 dark:text-primary-400 uppercase tracking-wider flex items-center gap-1.5 font-display">
                        <Users className="w-3.5 h-3.5" />
                        <span>Round 4: Behavioral STAR Methodology</span>
                      </span>
                      <span className="text-[10px] text-text-muted font-mono font-bold">Weight: 30%</span>
                    </div>
                    {selectedSim.candidateResponses?.behavioral?.question && (
                      <div className="text-xs text-text-muted italic bg-bg-base/70 p-2.5 rounded-lg border border-border">
                        <strong className="text-text-primary font-sans not-italic">Behavioral Prompt: </strong>
                        {selectedSim.candidateResponses.behavioral.question}
                      </div>
                    )}
                    <div className="text-xs text-text-primary bg-bg-base p-3 rounded-lg border border-border whitespace-pre-wrap leading-relaxed">
                      {selectedSim.candidateResponses?.behavioral?.answer || (
                        <span className="text-text-muted italic">No candidate response submitted for this round.</span>
                      )}
                    </div>
                  </div>

                  {/* Round 5: Resume */}
                  <div className="p-4 rounded-xl bg-surface-2/60 border border-border space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-primary-600 dark:text-primary-400 uppercase tracking-wider flex items-center gap-1.5 font-display">
                        <FileText className="w-3.5 h-3.5" />
                        <span>Round 5: Resume Project Defense & Authenticity</span>
                      </span>
                      <span className="text-[10px] text-text-muted font-mono font-bold">Weight: 20%</span>
                    </div>
                    {selectedSim.candidateResponses?.resume?.question && (
                      <div className="text-xs text-text-muted italic bg-bg-base/70 p-2.5 rounded-lg border border-border">
                        <strong className="text-text-primary font-sans not-italic">Project Defense Prompt: </strong>
                        {selectedSim.candidateResponses.resume.question}
                      </div>
                    )}
                    <div className="text-xs text-text-primary bg-bg-base p-3 rounded-lg border border-border whitespace-pre-wrap leading-relaxed">
                      {selectedSim.candidateResponses?.resume?.answer || (
                        <span className="text-text-muted italic">No candidate response submitted for this round.</span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Standard Placement Rubric Calibration Bands */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                  <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                    <HelpCircle className="w-4 h-4 text-primary-500" />
                    <span>Placement Rubric Calibration Reference</span>
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    {RUBRIC_BANDS.map((band) => (
                      <div key={band.level} className={`p-3.5 rounded-xl border ${band.color}`}>
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-bold">{band.level}</span>
                          <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-bg-base/60 border border-border">
                            {band.range}
                          </span>
                        </div>
                        <p className="text-[11px] text-text-secondary leading-relaxed">{band.desc}</p>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Structured Scoring Form */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-6 shadow-xs">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border">
                    <div>
                      <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                        <Sliders className="w-4 h-4 text-primary-500" />
                        <span>Independent Evaluator Scoring Form</span>
                      </h3>
                      <p className="text-[11px] text-text-muted">Enter quantitative marks and qualitative justification.</p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-xs text-text-muted">Calculated Mark:</span>
                      <div className="flex items-center gap-2">
                        <span className="text-xl font-bold font-mono text-text-primary">{overallScore}</span>
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${performanceLevel.color}`}>
                          {performanceLevel.label}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Sliders */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    {/* Technical */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <label className="font-semibold text-text-primary">Technical (50%)</label>
                        <span className="font-mono font-bold text-primary-600 dark:text-primary-400">{technicalScore} / 100</span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        value={technicalScore}
                        onChange={(e) => setTechnicalScore(Number(e.target.value))}
                        className="w-full accent-primary-500 cursor-pointer"
                      />
                      <div className="flex justify-between text-[10px] text-text-muted font-mono">
                        <span>0</span>
                        <span>50</span>
                        <span>100</span>
                      </div>
                    </div>

                    {/* Behavioral */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <label className="font-semibold text-text-primary">Behavioral STAR (30%)</label>
                        <span className="font-mono font-bold text-primary-600 dark:text-primary-400">{behavioralScore} / 100</span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        value={behavioralScore}
                        onChange={(e) => setBehavioralScore(Number(e.target.value))}
                        className="w-full accent-primary-500 cursor-pointer"
                      />
                      <div className="flex justify-between text-[10px] text-text-muted font-mono">
                        <span>0</span>
                        <span>50</span>
                        <span>100</span>
                      </div>
                    </div>

                    {/* Resume */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <label className="font-semibold text-text-primary">Project Defense (20%)</label>
                        <span className="font-mono font-bold text-primary-600 dark:text-primary-400">{resumeScore} / 100</span>
                      </div>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        value={resumeScore}
                        onChange={(e) => setResumeScore(Number(e.target.value))}
                        className="w-full accent-primary-500 cursor-pointer"
                      />
                      <div className="flex justify-between text-[10px] text-text-muted font-mono">
                        <span>0</span>
                        <span>50</span>
                        <span>100</span>
                      </div>
                    </div>
                  </div>

                  {/* Technical Correctness */}
                  <div className="space-y-2 pt-4 border-t border-border">
                    <label className="text-xs font-semibold text-text-primary block">
                      Technical Correctness Classification
                    </label>
                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2.5">
                      {[
                        { id: "fully_correct", label: "Fully Correct", desc: "Sound design & syntax" },
                        { id: "minor_errors", label: "Minor Errors", desc: "Small syntax/edge omissions" },
                        { id: "major_errors", label: "Major Errors", desc: "Flawed logic or architecture" },
                        { id: "incorrect", label: "Factually Incorrect", desc: "Hallucinated or invalid" }
                      ].map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => setTechnicalCorrectness(item.id)}
                          className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                            technicalCorrectness === item.id
                              ? "bg-primary-500/10 border-primary-500 text-text-primary"
                              : "bg-surface-2 border-border text-text-muted hover:border-border-hover"
                          }`}
                        >
                          <div className="text-xs font-semibold text-text-primary flex items-center justify-between">
                            {item.label}
                            {technicalCorrectness === item.id && <Check className="w-3.5 h-3.5 text-primary-500" />}
                          </div>
                          <div className="text-[10px] text-text-muted mt-0.5">{item.desc}</div>
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Key Strengths */}
                  <div className="space-y-2 pt-4 border-t border-border">
                    <label className="text-xs font-semibold text-text-primary flex items-center gap-1.5">
                      <ThumbsUp className="w-3.5 h-3.5 text-emerald-500" />
                      Observed Key Strengths
                    </label>
                    <div className="flex flex-wrap gap-2">
                      {PRESET_STRENGTHS.map((str) => {
                        const active = keyStrengths.includes(str);
                        return (
                          <button
                            key={str}
                            type="button"
                            onClick={() => toggleTag(keyStrengths, setKeyStrengths, str)}
                            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                              active
                                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-600 dark:text-emerald-400"
                                : "bg-surface-2 border-border text-text-muted hover:text-text-primary"
                            }`}
                          >
                            {str}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Missing Evidence */}
                  <div className="space-y-2 pt-4 border-t border-border">
                    <label className="text-xs font-semibold text-text-primary flex items-center gap-1.5">
                      <ThumbsDown className="w-3.5 h-3.5 text-amber-500" />
                      Missing Evidence / Qualitative Gaps
                    </label>
                    <div className="flex flex-wrap gap-2">
                      {PRESET_MISSING.map((gap) => {
                        const active = missingEvidence.includes(gap);
                        return (
                          <button
                            key={gap}
                            type="button"
                            onClick={() => toggleTag(missingEvidence, setMissingEvidence, gap)}
                            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                              active
                                ? "bg-amber-500/10 border-amber-500/30 text-amber-600 dark:text-amber-400"
                                : "bg-surface-2 border-border text-text-muted hover:text-text-primary"
                            }`}
                          >
                            {gap}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Factual Errors */}
                  <div className="space-y-2 pt-4 border-t border-border">
                    <label className="text-xs font-semibold text-text-primary flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 text-rose-500" />
                      Factual Errors / Hallucination Flags
                    </label>
                    <div className="flex flex-wrap gap-2">
                      {PRESET_FACTUAL_ERRORS.map((err) => {
                        const active = factualErrors.includes(err);
                        return (
                          <button
                            key={err}
                            type="button"
                            onClick={() => toggleTag(factualErrors, setFactualErrors, err)}
                            className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors cursor-pointer ${
                              active
                                ? "bg-rose-500/10 border-rose-500/30 text-rose-600 dark:text-rose-400"
                                : "bg-surface-2 border-border text-text-muted hover:text-text-primary"
                            }`}
                          >
                            {err}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Justification Textarea */}
                  <div className="space-y-2 pt-4 border-t border-border">
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-semibold text-text-primary flex items-center gap-1.5">
                        <MessageSquare className="w-3.5 h-3.5 text-primary-500" />
                        Evaluator Justification Notes (Required)
                      </label>
                      <span className="text-[11px] text-text-muted font-mono">
                        {justification.length} / 15 chars min
                      </span>
                    </div>
                    <textarea
                      rows={4}
                      placeholder="Explain your score rationale across technical architecture, STAR adherence, and project authenticity..."
                      value={justification}
                      onChange={(e) => setJustification(e.target.value)}
                      className="w-full text-xs bg-surface-2 border border-border rounded-xl p-3 text-text-primary focus:outline-none focus:border-primary-500 resize-y leading-relaxed font-sans"
                    />
                  </div>

                  {/* Submit CTA */}
                  <div className="pt-4 border-t border-border flex justify-end">
                    <Button
                      variant="primary"
                      disabled={justification.trim().length < 15 || submitting}
                      onClick={() => setConfirmModalOpen(true)}
                      className="text-xs font-bold cursor-pointer"
                    >
                      Review & Seal Evaluation →
                    </Button>
                  </div>

                </div>

              </div>
            ) : (
              <div className="p-12 text-center bg-surface border border-dashed border-border rounded-2xl space-y-3">
                <Eye className="w-10 h-10 text-text-muted mx-auto" />
                <h3 className="text-base font-bold text-text-primary">No Candidate Selected</h3>
                <p className="text-xs text-text-secondary max-w-sm mx-auto">
                  Select a candidate from the review queue to load qualitative responses and begin evaluation.
                </p>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => setActiveTab("queue")}
                  className="text-xs"
                >
                  Go to Queue
                </Button>
              </div>
            )}
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            TAB 4: MY REVIEW HISTORY
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "history" && (
          <div className="space-y-4 animate-fadeIn">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider">
                  My Submitted Qualitative Evaluations ({myReviews.length})
                </h2>
                <p className="text-[11px] text-text-muted">Sealed and archived under the double-blind protocol.</p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={loadMyReviews}
                disabled={loadingReviews}
                leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${loadingReviews ? "animate-spin" : ""}`} />}
                className="text-xs"
              >
                Refresh
              </Button>
            </div>

            {loadingReviews ? (
              <div className="p-12 text-center text-xs text-text-muted bg-surface rounded-2xl border border-border">
                <RefreshCw className="w-6 h-6 animate-spin text-primary-500 mx-auto mb-2" />
                Loading review history...
              </div>
            ) : myReviews.length === 0 ? (
              <div className="p-12 text-center bg-surface border border-dashed border-border rounded-2xl space-y-2">
                <FileText className="w-8 h-8 text-text-muted mx-auto" />
                <p className="text-xs font-semibold text-text-primary">No evaluations submitted yet.</p>
                <p className="text-[11px] text-text-muted">Your completed double-blind reviews will appear here with an immutable seal.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {myReviews.map((rev) => {
                  const subDate = rev.submittedAt ? new Date(rev.submittedAt).toLocaleString() : "Recently";
                  return (
                    <div key={rev.evaluationId} className="bg-surface border border-border rounded-2xl p-5 space-y-3 shadow-xs">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-mono font-bold text-primary-600 dark:text-primary-400 bg-primary-500/10 px-2 py-0.5 rounded border border-primary-500/20">
                            {rev.candidateRef}
                          </span>
                          <span className="text-[11px] text-text-muted font-mono">Sim #{rev.simulationId?.slice(-6)}</span>
                        </div>
                        <span className="text-xs font-bold font-mono px-2 py-0.5 rounded bg-surface-2 text-text-primary">
                          Score: {rev.scores?.overallScore}
                        </span>
                      </div>

                      <div className="grid grid-cols-3 gap-2 text-center p-2 rounded-xl bg-surface-2 text-xs">
                        <div>
                          <div className="text-[10px] text-text-muted">Technical</div>
                          <div className="font-semibold text-text-primary font-mono">{rev.scores?.technical}</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-text-muted">Behavioral</div>
                          <div className="font-semibold text-text-primary font-mono">{rev.scores?.behavioral}</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-text-muted">Resume</div>
                          <div className="font-semibold text-text-primary font-mono">{rev.scores?.resume}</div>
                        </div>
                      </div>

                      {rev.justification && (
                        <p className="text-xs text-text-secondary line-clamp-2 italic">
                          "{rev.justification}"
                        </p>
                      )}

                      <div className="flex items-center justify-between text-[11px] text-text-muted pt-2 border-t border-border">
                        <span>Submitted: {subDate}</span>
                        <span className="font-mono text-emerald-500 dark:text-emerald-400 flex items-center gap-1 font-bold">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Sealed
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            CONFIRMATION MODAL
            ───────────────────────────────────────────────────────────── */}
        <AnimatePresence>
          {confirmModalOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
              <motion.div
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                className="max-w-md w-full bg-surface border border-border rounded-2xl p-6 shadow-2xl space-y-4"
              >
                <div className="flex items-center gap-3">
                  <div className="p-2.5 rounded-xl bg-primary-500/10 border border-primary-500/20 text-primary-500">
                    <Scale className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-text-primary font-display">Confirm Qualitative Evaluation</h3>
                    <p className="text-xs text-text-muted font-mono">Candidate Ref: {selectedSim?.candidateRef}</p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-surface-2 border border-border space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="text-text-muted">Calculated Overall Score:</span>
                    <span className="font-mono font-bold text-text-primary">{overallScore} / 100</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-text-muted">Performance Level:</span>
                    <span className={`font-semibold ${performanceLevel.color} px-2 py-0.5 rounded text-[11px]`}>
                      {performanceLevel.label}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-text-muted">Technical Correctness:</span>
                    <span className="font-semibold text-text-primary uppercase font-mono">{technicalCorrectness}</span>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-[11px] text-amber-600 dark:text-amber-400 leading-relaxed">
                  <strong className="font-semibold text-amber-700 dark:text-amber-300">Double-Blind Immutability Notice: </strong>
                  Once submitted, your qualitative score is permanently sealed to protect multi-rater consensus. It cannot be altered or deleted.
                </div>

                <div className="flex justify-end gap-2.5 pt-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={submitting}
                    onClick={() => setConfirmModalOpen(false)}
                    className="text-xs"
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={submitting}
                    onClick={handleSubmitReview}
                    className="text-xs font-bold"
                  >
                    {submitting ? (
                      <>
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                        <span>Sealing Evaluation...</span>
                      </>
                    ) : (
                      <>
                        <Check className="w-3.5 h-3.5" />
                        <span>Confirm & Seal</span>
                      </>
                    )}
                  </Button>
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>

      </div>
    </div>
  );
}
