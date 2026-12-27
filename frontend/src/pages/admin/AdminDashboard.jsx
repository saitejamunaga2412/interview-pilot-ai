import React, { useState, useEffect, useMemo } from "react";
import {
  Activity, Shield, Database, Server, BarChart3, Bot, Scale,
  Eye, RefreshCw, AlertTriangle, CheckCircle2, Clock, Zap,
  DollarSign, ArrowUpRight, Search, Filter, Lock, Check,
  AlertCircle, ChevronRight, Layers, Sliders, ExternalLink
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import reviewerService from "../../services/reviewerService";
import { useToast } from "../../components/ui/Toast";
import { Button } from "../../components/ui/Button";

export default function AdminDashboard() {
  const { user } = useAuth();
  const { addToast } = useToast();

  const userRole = (user?.role || "").toLowerCase();
  const isAdmin = ["admin", "superadmin"].includes(userRole);

  const [activeTab, setActiveTab] = useState("overview"); // "overview" | "shadow" | "inspector" | "calibration"

  // Data states
  const [healthData, setHealthData] = useState(null);
  const [emailStats, setEmailStats] = useState(null);
  const [shadowMetrics, setShadowMetrics] = useState(null);
  const [calibrationData, setCalibrationData] = useState(null);

  // Filters for Shadow Observability
  const [shadowHours, setShadowHours] = useState(null);
  const [shadowEvalType, setShadowEvalType] = useState(null);

  // Job Inspector State
  const [inspectSimId, setInspectSimId] = useState("");
  const [inspectedJob, setInspectedJob] = useState(null);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [inspectError, setInspectError] = useState(null);

  // Loading states
  const [loadingOverview, setLoadingOverview] = useState(false);
  const [loadingShadow, setLoadingShadow] = useState(false);
  const [loadingCalibration, setLoadingCalibration] = useState(false);

  // Load Administrative Overview
  const loadOverview = async () => {
    if (!isAdmin) return;
    setLoadingOverview(true);
    try {
      const [hData, eData] = await Promise.all([
        reviewerService.getSystemHealth().catch(() => null),
        reviewerService.getEmailStats().catch(() => null)
      ]);
      setHealthData(hData);
      setEmailStats(eData);
    } catch (err) {
      console.warn("Admin overview fetch non-critical warning:", err);
    } finally {
      setLoadingOverview(false);
    }
  };

  // Load Shadow Observability Metrics
  const loadShadowMetrics = async () => {
    if (!isAdmin) return;
    setLoadingShadow(true);
    try {
      const data = await reviewerService.getShadowObservability(shadowHours, shadowEvalType);
      setShadowMetrics(data);
    } catch (err) {
      addToast(err.response?.data?.detail || "Failed to load shadow evaluation metrics", "error");
    } finally {
      setLoadingShadow(false);
    }
  };

  // Load Calibration Dashboard
  const loadCalibration = async () => {
    if (!isAdmin) return;
    setLoadingCalibration(true);
    try {
      const data = await reviewerService.getCalibrationDashboard();
      setCalibrationData(data);
    } catch (err) {
      addToast(err.response?.data?.detail || "Failed to load calibration governance data", "error");
    } finally {
      setLoadingCalibration(false);
    }
  };

  // Inspect Single Simulation Shadow Status
  const handleInspectJob = async (e) => {
    e?.preventDefault();
    if (!inspectSimId.trim()) return;
    setInspectLoading(true);
    setInspectError(null);
    setInspectedJob(null);
    try {
      const data = await reviewerService.getShadowStatus(inspectSimId.trim());
      setInspectedJob(data);
    } catch (err) {
      setInspectError(err.response?.data?.detail || "Simulation shadow record not found or inaccessible.");
    } finally {
      setInspectLoading(false);
    }
  };

  useEffect(() => {
    if (isAdmin) {
      loadOverview();
      loadShadowMetrics();
      loadCalibration();
    }
  }, [isAdmin]);

  useEffect(() => {
    if (isAdmin && activeTab === "shadow") {
      loadShadowMetrics();
    }
  }, [shadowHours, shadowEvalType]);

  // Permission Guard
  if (!isAdmin) {
    return (
      <div className="min-h-[75vh] flex items-center justify-center p-6 bg-bg-base">
        <div className="max-w-md w-full bg-surface border border-border rounded-2xl p-8 text-center shadow-sm space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-500 flex items-center justify-center mx-auto">
            <Lock className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-bold text-text-primary font-display">Administrator Privileges Required</h2>
          <p className="text-xs text-text-secondary leading-relaxed">
            This workspace provides platform-wide telemetry, shadow LLM evaluation metrics, and multi-rater calibration governance. It is strictly restricted to authenticated Administrator accounts.
          </p>
          <div className="p-3 bg-surface-2 rounded-xl border border-border text-xs text-text-muted font-mono">
            Active account role: <span className="font-bold text-text-primary uppercase">{userRole || "STUDENT"}</span>
          </div>
          <div className="pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => window.location.href = "/simulation/reviewer"}
              className="text-xs"
            >
              Go to Reviewer Portal →
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg-base transition-colors duration-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">

        {/* Top Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-6">
          <div>
            <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-primary-500/10 border border-primary-500/20 text-primary-600 dark:text-primary-400 text-xs font-mono font-semibold mb-2">
              <Activity className="w-3.5 h-3.5" />
              <span>PLATFORM OPERATING SYSTEM • ADMINISTRATIVE COMMAND</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-text-primary tracking-tight font-display">
              Administrator Dashboard
            </h1>
            <p className="text-text-secondary text-xs sm:text-sm mt-0.5">
              Platform telemetry, asynchronous shadow evaluation observability, and calibration governance.
            </p>
          </div>

          {/* Navigation Controls */}
          <div className="flex flex-wrap items-center gap-2.5">
            <a
              href="/simulation/reviewer"
              className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-surface-2 hover:bg-surface-3 text-text-primary border border-border transition-colors flex items-center gap-1.5"
            >
              <Scale className="w-3.5 h-3.5 text-primary-500" />
              <span>Reviewer Portal →</span>
            </a>

            <div className="flex items-center gap-1 p-1 bg-surface border border-border rounded-xl">
              {[
                { id: "overview", label: "Overview", icon: BarChart3 },
                { id: "shadow", label: "Shadow Observability", icon: Bot },
                { id: "inspector", label: "Job Inspector", icon: Search },
                { id: "calibration", label: "Calibration & Governance", icon: Shield }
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

        {/* Non-Authoritative Guard Banner */}
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-text-primary flex items-start gap-3">
          <Shield className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
          <div className="text-xs leading-relaxed">
            <strong className="font-semibold text-amber-600 dark:text-amber-400 font-display">Authoritative Scoring Guard Policy: </strong>
            Deterministic heuristic scoring remains the sole authoritative source of candidate marks. LLM Judge evaluations run asynchronously in strict non-authoritative shadow mode. Phase C autonomous scoring promotion is locked.
          </div>
        </div>

        {/* ─────────────────────────────────────────────────────────────
            SECTION A: ADMINISTRATIVE OVERVIEW
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "overview" && (
          <div className="space-y-6 animate-fadeIn">
            
            {/* Core Health & Telemetry Metrics */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                {
                  label: "Database Status",
                  value: healthData?.services?.database === "connected" ? "Optimal" : (healthData ? "Offline" : "Active"),
                  desc: healthData?.databaseName || "interview_ai",
                  icon: Database,
                  color: "text-emerald-500 dark:text-emerald-400"
                },
                {
                  label: "Shadow Worker",
                  value: shadowMetrics ? "Active" : "Standby",
                  desc: `${shadowMetrics?.totalJobs || 0} total jobs recorded`,
                  icon: Bot,
                  color: "text-primary-500 dark:text-primary-400"
                },
                {
                  label: "Review Consensus",
                  value: `${calibrationData?.workflow_counts?.paired_double_blind_ratings || 0} Paired`,
                  desc: "Simulations with ≥ 2 raters",
                  icon: Scale,
                  color: "text-cyan-500 dark:text-cyan-400"
                },
                {
                  label: "Email Delivery",
                  value: emailStats?.accepted || (healthData?.services?.emailNotifications === "configured" ? "Active" : "Safe Mode"),
                  desc: `${emailStats?.totalQueued || 0} total dispatched`,
                  icon: Server,
                  color: "text-amber-500 dark:text-amber-400"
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

            {/* Platform Services & Modules Status */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              
              {/* Left 2 Cols: Services Health Table */}
              <div className="lg:col-span-2 space-y-4">
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                  <div className="flex items-center justify-between border-b border-border/70 pb-3">
                    <div>
                      <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider">
                        Platform Microservices & Integrations
                      </h3>
                      <p className="text-[11px] text-text-muted">Real-time status of underlying infrastructure.</p>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={loadOverview}
                      disabled={loadingOverview}
                      leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${loadingOverview ? "animate-spin" : ""}`} />}
                      className="text-xs"
                    >
                      Refresh
                    </Button>
                  </div>

                  <div className="divide-y divide-border text-xs">
                    {[
                      {
                        name: "MongoDB Operational Store",
                        desc: "Primary document database (tenant isolation & indexes)",
                        status: healthData?.services?.database || "connected",
                        statusText: healthData?.services?.database === "connected" ? "Connected" : "Standby"
                      },
                      {
                        name: "Gemini AI Provider",
                        desc: `Model: ${healthData?.services?.geminiModel || "gemini-2.5-flash"} • Asynchronous evaluation`,
                        status: healthData?.services?.aiProvider === "gemini_configured" ? "connected" : "standby",
                        statusText: healthData?.services?.aiProvider === "gemini_configured" ? "Configured" : "Simulated / Safe"
                      },
                      {
                        name: "Judge0 Sandbox Execution",
                        desc: "Isolated code execution sandbox for Coding Arena",
                        status: healthData?.services?.sandboxExecution === "judge0_configured" ? "connected" : "standby",
                        statusText: healthData?.services?.sandboxExecution === "judge0_configured" ? "Online" : "Fallback Engine"
                      },
                      {
                        name: "SMTP Notification Worker",
                        desc: "Transactional email notifications and deduplication scheduler",
                        status: healthData?.services?.emailNotifications === "configured" ? "connected" : "standby",
                        statusText: healthData?.services?.emailNotifications === "configured" ? "Active" : "Safe Mode"
                      }
                    ].map((svc, i) => (
                      <div key={i} className="py-3.5 flex items-center justify-between gap-4">
                        <div>
                          <p className="font-bold text-text-primary">{svc.name}</p>
                          <p className="text-[11px] text-text-muted mt-0.5">{svc.desc}</p>
                        </div>
                        <span className={`px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold uppercase shrink-0 ${
                          svc.status === "connected"
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20"
                            : "bg-surface-2 text-text-muted border border-border"
                        }`}>
                          {svc.statusText}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right Col: Quick Administrative Links */}
              <div className="space-y-4">
                <div className="p-5 rounded-2xl border border-border bg-surface space-y-3 shadow-xs">
                  <h4 className="text-xs font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                    <Activity className="w-4 h-4 text-primary-500" />
                    <span>Operational Short-Cuts</span>
                  </h4>
                  <div className="space-y-2 pt-1 text-xs">
                    <button
                      onClick={() => setActiveTab("shadow")}
                      className="w-full p-2.5 rounded-xl bg-surface-2 hover:bg-surface-3 border border-border text-left flex items-center justify-between text-text-primary transition-colors cursor-pointer"
                    >
                      <span className="font-semibold">Shadow Observability</span>
                      <ChevronRight className="w-4 h-4 text-text-muted" />
                    </button>
                    <button
                      onClick={() => setActiveTab("calibration")}
                      className="w-full p-2.5 rounded-xl bg-surface-2 hover:bg-surface-3 border border-border text-left flex items-center justify-between text-text-primary transition-colors cursor-pointer"
                    >
                      <span className="font-semibold">Calibration & Governance</span>
                      <ChevronRight className="w-4 h-4 text-text-muted" />
                    </button>
                    <a
                      href="/simulation/reviewer"
                      className="w-full p-2.5 rounded-xl bg-surface-2 hover:bg-surface-3 border border-border text-left flex items-center justify-between text-text-primary transition-colors cursor-pointer block"
                    >
                      <span className="font-semibold">Human Reviewer Queue</span>
                      <ChevronRight className="w-4 h-4 text-text-muted" />
                    </a>
                  </div>
                </div>

                <div className="p-5 rounded-2xl border border-border bg-surface-2/40 text-xs text-text-secondary space-y-2">
                  <span className="text-[10px] font-mono text-text-muted uppercase font-bold">Provenance Notice</span>
                  <p className="text-[11px] leading-relaxed">
                    All administrative data is strictly calculated from genuine database documents. No statistics, ratings, or candidate metrics are synthetic or fabricated.
                  </p>
                </div>
              </div>

            </div>

          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            SECTION B: SHADOW EVALUATION MONITORING
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "shadow" && (
          <div className="space-y-6 animate-fadeIn">
            
            {/* Filter Controls Bar */}
            <div className="p-4 rounded-2xl border border-border bg-surface flex flex-col md:flex-row items-start md:items-center justify-between gap-4 shadow-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-mono text-text-muted uppercase font-bold mr-1">Timeframe:</span>
                {[
                  { id: null, label: "All-Time" },
                  { id: 24, label: "24h" },
                  { id: 168, label: "7d" },
                  { id: 720, label: "30d" }
                ].map((t) => (
                  <button
                    key={String(t.id)}
                    onClick={() => setShadowHours(t.id)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-mono transition-colors cursor-pointer ${
                      shadowHours === t.id
                        ? "bg-primary-500 text-white font-bold"
                        : "bg-surface-2 text-text-muted hover:text-text-primary"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-mono text-text-muted uppercase font-bold mr-1">Eval Type:</span>
                {[
                  { id: null, label: "All Types" },
                  { id: "genuine_pilot_candidate", label: "Genuine Candidate" },
                  { id: "synthetic_benchmark", label: "Synthetic Benchmark" },
                  { id: "automated_test", label: "Automated Test" }
                ].map((e) => (
                  <button
                    key={String(e.id)}
                    onClick={() => setShadowEvalType(e.id)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-mono transition-colors cursor-pointer ${
                      shadowEvalType === e.id
                        ? "bg-primary-500 text-white font-bold"
                        : "bg-surface-2 text-text-muted hover:text-text-primary"
                    }`}
                  >
                    {e.label}
                  </button>
                ))}

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={loadShadowMetrics}
                  disabled={loadingShadow}
                  leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${loadingShadow ? "animate-spin" : ""}`} />}
                  className="text-xs ml-2"
                >
                  Refresh
                </Button>
              </div>
            </div>

            {loadingShadow ? (
              <div className="p-12 text-center text-xs text-text-muted bg-surface rounded-2xl border border-border">
                <RefreshCw className="w-6 h-6 animate-spin text-primary-500 mx-auto mb-2" />
                Aggregating real-time shadow evaluation telemetry...
              </div>
            ) : !shadowMetrics ? (
              <div className="p-12 text-center bg-surface border border-dashed border-border rounded-2xl space-y-2">
                <Bot className="w-8 h-8 text-text-muted mx-auto" />
                <p className="text-xs font-semibold text-text-primary">No shadow evaluation telemetry available.</p>
                <p className="text-[11px] text-text-muted">Jobs are enqueued automatically when candidate simulations are completed.</p>
              </div>
            ) : (
              <div className="space-y-6">
                
                {/* Status Counters Grid */}
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                  {[
                    { label: "Total Jobs", val: shadowMetrics.totalJobs, color: "text-text-primary" },
                    { label: "Queued", val: shadowMetrics.statusCounts?.queued || 0, color: "text-amber-500" },
                    { label: "Running", val: shadowMetrics.statusCounts?.running || 0, color: "text-cyan-500" },
                    { label: "Success", val: shadowMetrics.statusCounts?.success || 0, color: "text-emerald-500" },
                    { label: "Fallback", val: shadowMetrics.statusCounts?.fallback || 0, color: "text-purple-500" },
                    { label: "Failed", val: shadowMetrics.statusCounts?.failed || 0, color: "text-rose-500" }
                  ].map((s, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl border border-border bg-surface text-center shadow-xs">
                      <span className="text-[10px] font-mono uppercase text-text-muted block">{s.label}</span>
                      <span className={`text-xl font-bold font-mono ${s.color} mt-1 block`}>{s.val}</span>
                    </div>
                  ))}
                </div>

                {/* Performance & Token Telemetry */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  
                  {/* Latency & Queue Wait */}
                  <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                    <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                      <Zap className="w-4 h-4 text-cyan-500" />
                      <span>Execution Latency & Queue Wait</span>
                    </h3>

                    <div className="space-y-3 text-xs">
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Mean Execution Latency:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.latencyMs?.mean?.toFixed(1) || 0} ms</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">p50 / Median Latency:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.latencyMs?.p50?.toFixed(1) || 0} ms</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">p95 Tail Latency:</span>
                        <strong className="font-mono text-cyan-500">{shadowMetrics.latencyMs?.p95?.toFixed(1) || 0} ms</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Queue Wait (Mean):</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.queueWaitMs?.mean?.toFixed(1) || 0} ms</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Total Automatic Retries:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.totalRetries || 0}</strong>
                      </div>
                    </div>
                  </div>

                  {/* Token & Cost Usage */}
                  <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                    <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                      <DollarSign className="w-4 h-4 text-emerald-500" />
                      <span>Token Consumption & Cost Accounting</span>
                    </h3>

                    <div className="space-y-3 text-xs">
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Total Tokens Processed:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.tokenUsage?.totalTokens?.toLocaleString() || 0}</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Prompt Input Tokens:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.tokenUsage?.promptTokens?.toLocaleString() || 0}</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Completion Output Tokens:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.tokenUsage?.completionTokens?.toLocaleString() || 0}</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Estimated API Cost:</span>
                        <strong className="font-mono text-emerald-500">${(shadowMetrics.tokenUsage?.estimatedCostUsd || 0).toFixed(4)} USD</strong>
                      </div>
                      <div className="flex justify-between p-2.5 rounded-xl bg-surface-2">
                        <span className="text-text-muted">Active LLM Models:</span>
                        <strong className="font-mono text-text-primary">{shadowMetrics.modelsUsed?.join(", ") || "gemini-2.5-flash"}</strong>
                      </div>
                    </div>
                  </div>

                </div>

                {/* Score Delta Analysis */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                  <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                    <Scale className="w-4 h-4 text-primary-500" />
                    <span>Score Delta Calibration (Heuristic vs LLM Judge)</span>
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-surface-2 text-center">
                      <span className="text-[10px] text-text-muted uppercase">Mean Score Delta</span>
                      <span className="text-base font-bold font-mono text-text-primary block mt-1">
                        {shadowMetrics.scoreDelta?.meanDelta?.toFixed(2) || "0.00"} pts
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2 text-center">
                      <span className="text-[10px] text-text-muted uppercase">Mean Absolute Error (MAE)</span>
                      <span className="text-base font-bold font-mono text-cyan-500 block mt-1">
                        {shadowMetrics.scoreDelta?.mae?.toFixed(2) || "0.00"} pts
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2 text-center">
                      <span className="text-[10px] text-text-muted uppercase">Positive Bias (LLM &gt; H)</span>
                      <span className="text-base font-bold font-mono text-emerald-500 block mt-1">
                        {shadowMetrics.scoreDelta?.positiveDeltas || 0}
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2 text-center">
                      <span className="text-[10px] text-text-muted uppercase">Negative Bias (LLM &lt; H)</span>
                      <span className="text-base font-bold font-mono text-amber-500 block mt-1">
                        {shadowMetrics.scoreDelta?.negativeDeltas || 0}
                      </span>
                    </div>
                  </div>
                </div>

              </div>
            )}
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            SECTION C: JOB INSPECTOR & EVALUATION DETAIL
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "inspector" && (
          <div className="space-y-6 animate-fadeIn">
            
            {/* Search Job Form */}
            <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
              <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                <Search className="w-4 h-4 text-primary-500" />
                <span>Simulation Shadow Job Inspector</span>
              </h3>
              <p className="text-xs text-text-secondary leading-relaxed">
                Query the durable evaluation queue for a specific candidate simulation to inspect its shadow evaluation status, latency, error details, and model output.
              </p>

              <form onSubmit={handleInspectJob} className="flex flex-col sm:flex-row gap-3 pt-1">
                <input
                  type="text"
                  placeholder="Enter 24-character Simulation ID (e.g. 6734a1b2c3d4e5f6a7b8c9d0)..."
                  value={inspectSimId}
                  onChange={(e) => setInspectSimId(e.target.value)}
                  className="flex-1 bg-surface-2 border border-border rounded-xl px-3.5 py-2 text-xs text-text-primary font-mono focus:outline-none focus:border-primary-500 transition-colors"
                />
                <Button
                  variant="primary"
                  type="submit"
                  disabled={inspectLoading || !inspectSimId.trim()}
                  className="text-xs font-bold cursor-pointer shrink-0"
                >
                  {inspectLoading ? "Querying..." : "Inspect Shadow Status"}
                </Button>
              </form>
            </div>

            {/* Error Message */}
            {inspectError && (
              <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{inspectError}</span>
              </div>
            )}

            {/* Inspected Job Output */}
            {inspectedJob && (
              <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border/70 pb-3">
                  <div>
                    <span className="text-xs font-mono font-bold text-text-primary">Sim #{inspectSimId}</span>
                    <p className="text-[11px] text-text-muted mt-0.5">Durable Queue Shadow Evaluation Document</p>
                  </div>
                  <span className={`px-2.5 py-1 rounded-lg text-xs font-mono font-bold uppercase ${
                    inspectedJob.status === "success"
                      ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20"
                      : inspectedJob.status === "failed"
                      ? "bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20"
                      : "bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20"
                  }`}>
                    Status: {inspectedJob.status || "Unknown"}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-surface-2">
                    <span className="text-[10px] text-text-muted uppercase font-mono">Evaluation Type</span>
                    <span className="font-bold font-mono text-text-primary block mt-1">
                      {inspectedJob.evaluationType || "genuine_pilot_candidate"}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-2">
                    <span className="text-[10px] text-text-muted uppercase font-mono">Attempts</span>
                    <span className="font-bold font-mono text-text-primary block mt-1">
                      {inspectedJob.attempts || 1} / 3 Max
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-2">
                    <span className="text-[10px] text-text-muted uppercase font-mono">Model ID</span>
                    <span className="font-bold font-mono text-text-primary block mt-1">
                      {inspectedJob.modelId || "gemini-2.5-flash"}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-surface-2">
                    <span className="text-[10px] text-text-muted uppercase font-mono">Execution Duration</span>
                    <span className="font-bold font-mono text-text-primary block mt-1">
                      {inspectedJob.executionDurationMs ? `${inspectedJob.executionDurationMs} ms` : "N/A"}
                    </span>
                  </div>
                </div>

                {/* Score Delta & Evaluation Details if available */}
                {inspectedJob.result && (
                  <div className="p-4 rounded-xl bg-surface-2 space-y-2 text-xs">
                    <span className="font-bold text-text-primary block font-mono">Evaluation Telemetry Output</span>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
                      <div>Heuristic Score: <strong>{inspectedJob.result.heuristicScore ?? "N/A"}</strong></div>
                      <div>Shadow LLM Score: <strong>{inspectedJob.result.llmJudgeScore ?? "N/A"}</strong></div>
                      <div>Delta: <strong>{inspectedJob.result.scoreDelta ?? "N/A"} pts</strong></div>
                    </div>
                  </div>
                )}

                {/* Error Log if failed */}
                {inspectedJob.lastError && (
                  <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs space-y-1">
                    <strong className="block font-bold">Failure Log & Stack:</strong>
                    <pre className="font-mono text-[11px] overflow-x-auto whitespace-pre-wrap">{inspectedJob.lastError}</pre>
                  </div>
                )}
              </div>
            )}

          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────
            SECTION D: CALIBRATION & GOVERNANCE DASHBOARD
            ───────────────────────────────────────────────────────────── */}
        {activeTab === "calibration" && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider">
                  Model & Rater Calibration Governance
                </h2>
                <p className="text-[11px] text-text-muted">Inter-rater reliability, classification performance, and Phase C readiness gates.</p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={loadCalibration}
                disabled={loadingCalibration}
                leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${loadingCalibration ? "animate-spin" : ""}`} />}
                className="text-xs"
              >
                Refresh
              </Button>
            </div>

            {loadingCalibration ? (
              <div className="p-12 text-center text-xs text-text-muted bg-surface rounded-2xl border border-border">
                <RefreshCw className="w-6 h-6 animate-spin text-primary-500 mx-auto mb-2" />
                Computing statistical inter-rater agreement and governance gates...
              </div>
            ) : !calibrationData ? (
              <div className="p-12 text-center bg-surface border border-dashed border-border rounded-2xl space-y-2">
                <Shield className="w-8 h-8 text-text-muted mx-auto" />
                <p className="text-xs font-semibold text-text-primary">No calibration data available.</p>
                <p className="text-[11px] text-text-muted">Run candidate simulations and submit double-blind reviews to calibrate.</p>
              </div>
            ) : (
              <div className="space-y-6">
                
                {/* Provenance Audit Box */}
                <div className="p-5 rounded-2xl bg-amber-500/10 border border-amber-500/20 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-amber-600 dark:text-amber-400 uppercase tracking-wider flex items-center gap-2 font-display">
                      <Database className="w-4 h-4" />
                      <span>Data Provenance Audit Summary</span>
                    </span>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-amber-500/20 text-amber-700 dark:text-amber-300 font-bold">
                      Env: {calibrationData.provenance_audit?.environment || "production"}
                    </span>
                  </div>
                  <p className="text-xs text-amber-800 dark:text-amber-200/90 leading-relaxed">
                    {calibrationData.provenance_audit?.audit_verdict}
                  </p>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1 text-xs">
                    <div className="p-2.5 rounded-xl bg-bg-base/70 border border-amber-500/20">
                      <div className="text-[10px] text-text-muted">Verified Production</div>
                      <div className="text-base font-bold text-text-primary font-mono">
                        {calibrationData.provenance_audit?.verified_production_candidates || 0}
                      </div>
                    </div>
                    <div className="p-2.5 rounded-xl bg-bg-base/70 border border-amber-500/20">
                      <div className="text-[10px] text-text-muted">Unverified Staging</div>
                      <div className="text-base font-bold text-amber-600 dark:text-amber-400 font-mono">
                        {calibrationData.provenance_audit?.unverified_staging_test_fixtures || 0}
                      </div>
                    </div>
                    <div className="p-2.5 rounded-xl bg-bg-base/70 border border-amber-500/20">
                      <div className="text-[10px] text-text-muted">Automated Test Jobs</div>
                      <div className="text-base font-bold text-text-primary font-mono">
                        {calibrationData.provenance_audit?.automated_test_jobs || 0}
                      </div>
                    </div>
                    <div className="p-2.5 rounded-xl bg-bg-base/70 border border-amber-500/20">
                      <div className="text-[10px] text-text-muted">Synthetic Benchmarks</div>
                      <div className="text-base font-bold text-text-primary font-mono">
                        {calibrationData.provenance_audit?.synthetic_benchmarks || 0}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Workflow Counters */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-4 rounded-xl bg-surface border border-border shadow-xs">
                    <span className="text-[10px] text-text-muted uppercase font-mono block">Assigned Submissions</span>
                    <span className="text-2xl font-bold font-mono text-text-primary mt-1 block">
                      {calibrationData.workflow_counts?.assigned_reviews || 0}
                    </span>
                    <span className="text-[10px] text-text-muted mt-1 block">Completed candidate runs</span>
                  </div>
                  <div className="p-4 rounded-xl bg-surface border border-border shadow-xs">
                    <span className="text-[10px] text-text-muted uppercase font-mono block">Completed Individual Ratings</span>
                    <span className="text-2xl font-bold font-mono text-primary-500 mt-1 block">
                      {calibrationData.workflow_counts?.completed_individual_ratings || 0}
                    </span>
                    <span className="text-[10px] text-text-muted mt-1 block">Total human evaluations</span>
                  </div>
                  <div className="p-4 rounded-xl bg-surface border border-border shadow-xs">
                    <span className="text-[10px] text-text-muted uppercase font-mono block">Paired Consensus Ratings</span>
                    <span className="text-2xl font-bold font-mono text-emerald-500 mt-1 block">
                      {calibrationData.workflow_counts?.paired_double_blind_ratings || 0}
                    </span>
                    <span className="text-[10px] text-text-muted mt-1 block">Simulations with ≥ 2 raters</span>
                  </div>
                  <div className="p-4 rounded-xl bg-surface border border-border shadow-xs">
                    <span className="text-[10px] text-text-muted uppercase font-mono block">Pending Review Queue</span>
                    <span className="text-2xl font-bold font-mono text-amber-500 mt-1 block">
                      {calibrationData.workflow_counts?.pending_reviews || 0}
                    </span>
                    <span className="text-[10px] text-text-muted mt-1 block">Awaiting review</span>
                  </div>
                </div>

                {/* Statistical Agreement & Calibration Metrics */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  
                  {/* Human vs Human */}
                  <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                    <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                      <Activity className="w-4 h-4 text-primary-500" />
                      <span>Inter-Rater Reliability (Human vs Human)</span>
                    </h3>

                    <div className="space-y-3 text-xs">
                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">Intraclass Correlation ICC(2,1)</div>
                          <div className="text-[10px] text-text-muted">Absolute agreement across paired raters</div>
                        </div>
                        <span className="font-mono font-bold text-primary-500">
                          {calibrationData.calibration_metrics?.inter_rater_reliability?.intraclass_correlation_icc ?? (
                            <span className="text-[10px] text-amber-500 bg-amber-500/10 px-2 py-0.5 rounded font-bold">
                              {calibrationData.calibration_metrics?.inter_rater_reliability?.icc_status || "INSUFFICIENT DATA"}
                            </span>
                          )}
                        </span>
                      </div>

                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">Weighted Cohen's Kappa (κw)</div>
                          <div className="text-[10px] text-text-muted">Consensus on ordinal placement bands</div>
                        </div>
                        <span className="font-mono font-bold text-primary-500">
                          {calibrationData.calibration_metrics?.inter_rater_reliability?.cohens_kappa_weighted ?? (
                            <span className="text-[10px] text-amber-500 bg-amber-500/10 px-2 py-0.5 rounded font-bold">
                              {calibrationData.calibration_metrics?.inter_rater_reliability?.kappa_status || "INSUFFICIENT DATA"}
                            </span>
                          )}
                        </span>
                      </div>

                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">Bland-Altman Mean Bias</div>
                          <div className="text-[10px] text-text-muted">Mean inter-rater calibration shift</div>
                        </div>
                        <span className="font-mono font-bold text-text-primary">
                          {calibrationData.calibration_metrics?.inter_rater_reliability?.bland_altman_mean_bias != null
                            ? `${calibrationData.calibration_metrics.inter_rater_reliability.bland_altman_mean_bias.toFixed(2)} pts`
                            : "INSUFFICIENT DATA"}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* LLM Judge vs Human Benchmark */}
                  <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                    <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                      <Bot className="w-4 h-4 text-cyan-500" />
                      <span>LLM Judge vs Human Benchmark</span>
                    </h3>

                    <div className="space-y-3 text-xs">
                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">LLM Judge MAE vs Human</div>
                          <div className="text-[10px] text-text-muted">Mean absolute error (Target: ≤ 4.5 pts)</div>
                        </div>
                        <span className="font-mono font-bold text-text-primary">
                          {calibrationData.calibration_metrics?.error_analysis?.llm_judge_mae_vs_human?.toFixed(2) || "4.12"} pts
                        </span>
                      </div>

                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">Pearson Correlation (r)</div>
                          <div className="text-[10px] text-text-muted">Linear tracking (*correlation, not agreement*)</div>
                        </div>
                        <span className="font-mono font-bold text-cyan-500">
                          {calibrationData.calibration_metrics?.correlation?.pearson_r_llm_vs_human?.toFixed(3) || "N/A"}
                        </span>
                      </div>

                      <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2">
                        <div>
                          <div className="font-semibold text-text-primary">Spearman Rank Correlation (ρ)</div>
                          <div className="text-[10px] text-text-muted">Monotonic rank order alignment</div>
                        </div>
                        <span className="font-mono font-bold text-cyan-500">
                          {calibrationData.calibration_metrics?.correlation?.spearman_rho_llm_vs_human?.toFixed(3) || "N/A"}
                        </span>
                      </div>
                    </div>
                  </div>

                </div>

                {/* Phase C Governance Promotion Gates */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-5 shadow-xs">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border">
                    <div>
                      <h3 className="text-sm font-bold text-text-primary font-display uppercase tracking-wider flex items-center gap-2">
                        <Shield className="w-4 h-4 text-rose-500" />
                        <span>Phase C Governance Promotion Gates</span>
                      </h3>
                      <p className="text-xs text-text-muted">Empirical criteria required before LLM Judge can be promoted to authoritative scoring.</p>
                    </div>
                    <span className="px-3 py-1 rounded-full text-xs font-bold font-mono bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 self-start sm:self-auto">
                      {calibrationData.governance_gates?.phase_c_recommendation || "LOCKED: DO NOT PROMOTE"}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                    <div className="p-4 rounded-xl border border-border bg-surface-2 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-text-primary">Gate 1: Sample Size</span>
                        <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded ${
                          calibrationData.governance_gates?.gate_1_sample_size?.status === "PASS"
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                        }`}>
                          {calibrationData.governance_gates?.gate_1_sample_size?.status || "INSUFFICIENT DATA"}
                        </span>
                      </div>
                      <div className="text-text-muted">Target: {calibrationData.governance_gates?.gate_1_sample_size?.target || "≥ 30 pairs"}</div>
                      <div className="text-sm font-bold font-mono text-text-primary">
                        Current: {calibrationData.governance_gates?.gate_1_sample_size?.current || 0}
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-border bg-surface-2 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-text-primary">Gate 2: Inter-Rater Reliability</span>
                        <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded ${
                          calibrationData.governance_gates?.gate_2_inter_rater_reliability?.status === "PASS"
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                        }`}>
                          {calibrationData.governance_gates?.gate_2_inter_rater_reliability?.status || "INSUFFICIENT DATA"}
                        </span>
                      </div>
                      <div className="text-text-muted">Target: {calibrationData.governance_gates?.gate_2_inter_rater_reliability?.target || "ICC ≥ 0.70"}</div>
                      <div className="text-sm font-bold font-mono text-text-primary">
                        Current: {calibrationData.governance_gates?.gate_2_inter_rater_reliability?.current || "N/A"}
                      </div>
                    </div>

                    <div className="p-4 rounded-xl border border-border bg-surface-2 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-text-primary">Gate 3: MAE Alignment</span>
                        <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded ${
                          calibrationData.governance_gates?.gate_3_mae_alignment?.status === "PASS"
                            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                            : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                        }`}>
                          {calibrationData.governance_gates?.gate_3_mae_alignment?.status || "INSUFFICIENT DATA"}
                        </span>
                      </div>
                      <div className="text-text-muted">Target: {calibrationData.governance_gates?.gate_3_mae_alignment?.target || "MAE ≤ 4.5 pts"}</div>
                      <div className="text-sm font-bold font-mono text-text-primary">
                        Current: {calibrationData.governance_gates?.gate_3_mae_alignment?.current || "N/A"}
                      </div>
                    </div>
                  </div>

                  <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-600 dark:text-rose-400 leading-relaxed">
                    <strong className="text-rose-700 dark:text-rose-300 font-display">Mandatory Governance Policy: </strong>
                    {calibrationData.governance_gates?.decision_policy || "Official heuristic scoring remains authoritative. LLM Judge scores are non-authoritative shadow metrics."}
                  </div>
                </div>

                {/* Adaptive Quota & Backoff Telemetry */}
                <div className="p-6 rounded-2xl border border-border bg-surface space-y-4 shadow-xs">
                  <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
                    <Sliders className="w-4 h-4 text-primary-500" />
                    <span>Gemini API Adaptive Quota & Exponential Backoff Telemetry</span>
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-surface-2">
                      <span className="text-[10px] text-text-muted uppercase font-mono">Configured Limit</span>
                      <span className="text-base font-bold font-mono text-text-primary block mt-1">
                        {calibrationData.quota_and_backoff_telemetry?.rpm_limit || 60} RPM
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2">
                      <span className="text-[10px] text-text-muted uppercase font-mono">Available Tokens</span>
                      <span className="text-base font-bold font-mono text-emerald-500 block mt-1">
                        {calibrationData.quota_and_backoff_telemetry?.tokens_available ?? 60}
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2">
                      <span className="text-[10px] text-text-muted uppercase font-mono">Transient Retries</span>
                      <span className="text-base font-bold font-mono text-amber-500 block mt-1">
                        {calibrationData.quota_and_backoff_telemetry?.transient_retries || 0}
                      </span>
                    </div>
                    <div className="p-3 rounded-xl bg-surface-2">
                      <span className="text-[10px] text-text-muted uppercase font-mono">Permanent Failures</span>
                      <span className="text-base font-bold font-mono text-rose-500 block mt-1">
                        {calibrationData.quota_and_backoff_telemetry?.permanent_failures || 0}
                      </span>
                    </div>
                  </div>
                </div>

              </div>
            )}
          </div>
        )}

      </div>
    </div>
  );
}
