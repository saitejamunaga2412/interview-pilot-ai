import React, { useState, useEffect, useMemo, useCallback } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  BookmarkCheck, AlertTriangle, CheckCircle2, RotateCcw,
  Search, Filter, ArrowRight, X, Sparkles, ExternalLink,
  Code2, Calculator, Mic, BookOpen, Layers, Check,
  ChevronLeft, ChevronRight, Brain, FileCheck2, Target,
  HelpCircle, RefreshCw, Eye, ArrowUpRight, Flame
} from "lucide-react";
import mistakeService from "../../services/mistakeService";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";
import { LoadingState, EmptyState } from "../../components/ui/States";

export default function MistakeBook() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  // Primary Data State
  const [mistakes, setMistakes] = useState([]);
  const [stats, setStats] = useState({
    totalMistakes: 0,
    unresolvedCount: 0,
    resolvedCount: 0,
    repeatedCount: 0,
    byDomain: { Coding: 0, Aptitude: 0, Reasoning: 0, Interview: 0, Assessment: 0, Simulation: 0 },
    topRepeatedTopics: []
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [pagination, setPagination] = useState({ page: 1, totalPages: 1, total: 0 });

  // Filters & Sorting
  const [domainFilter, setDomainFilter] = useState(searchParams.get("domain") || "all");
  const [statusFilter, setStatusFilter] = useState(searchParams.get("status") || "all");
  const [difficultyFilter, setDifficultyFilter] = useState(searchParams.get("difficulty") || "all");
  const [searchQuery, setSearchQuery] = useState(searchParams.get("search") || "");
  const [sortBy, setSortBy] = useState("recent");

  // Detail & Remediation Modal State
  const [selectedMistake, setSelectedMistake] = useState(null);
  const [remediationData, setRemediationData] = useState(null);
  const [loadingRemediation, setLoadingRemediation] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [activeModalTab, setActiveModalTab] = useState("overview"); // "overview" | "code" | "remediation"

  // Sync state to URL params cleanly
  const updateQueryParam = useCallback((key, value) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (value && value !== "all") {
        next.set(key, value);
      } else {
        next.delete(key);
      }
      return next;
    });
  }, [setSearchParams]);

  // Fetch mistakes & stats
  const fetchMistakesData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const [listResult, statsResult] = await Promise.all([
        mistakeService.getMistakes({
          page: pagination.page,
          limit: 15,
          domain: domainFilter,
          status: statusFilter,
          difficulty: difficultyFilter,
          search: searchQuery,
          sort: sortBy
        }),
        mistakeService.getStats()
      ]);

      setMistakes(listResult.mistakes || []);
      if (listResult.pagination) {
        setPagination(listResult.pagination);
      }
      if (statsResult) {
        setStats(statsResult);
      }
    } catch (err) {
      console.warn("Failed to load mistake book data:", err);
      setError("Unable to retrieve mistake records. Please check your network and retry.");
    } finally {
      setLoading(false);
    }
  }, [domainFilter, statusFilter, difficultyFilter, searchQuery, sortBy, pagination.page]);

  useEffect(() => {
    fetchMistakesData();
  }, [fetchMistakesData]);

  // Handle Mark Resolved / Unresolved Toggle
  const handleToggleResolve = async (id, currentResolved, e) => {
    if (e) e.stopPropagation();
    try {
      setActionLoading(true);
      const nextResolved = !currentResolved;
      await mistakeService.resolveMistake(id, nextResolved);

      // Optimistic local update
      setMistakes((prev) =>
        prev.map((m) =>
          m._id === id
            ? { ...m, resolved: nextResolved, priority: nextResolved ? "LOW" : "HIGH" }
            : m
        )
      );

      setStats((prev) => {
        const delta = nextResolved ? 1 : -1;
        return {
          ...prev,
          resolvedCount: Math.max(0, prev.resolvedCount + delta),
          unresolvedCount: Math.max(0, prev.unresolvedCount - delta)
        };
      });

      if (selectedMistake?._id === id) {
        setSelectedMistake((prev) => ({
          ...prev,
          resolved: nextResolved,
          priority: nextResolved ? "LOW" : "HIGH"
        }));
      }
    } catch (err) {
      console.error("Resolve toggle error:", err);
    } finally {
      setActionLoading(false);
    }
  };

  // Open Detail Modal & Fetch Remediation
  const handleOpenDetail = async (mistake) => {
    setSelectedMistake(mistake);
    setActiveModalTab("overview");
    setRemediationData(null);

    try {
      setLoadingRemediation(true);
      const rem = await mistakeService.getRemediation(mistake._id);
      setRemediationData(rem);
    } catch (err) {
      console.warn("Could not fetch remediation plan:", err);
    } finally {
      setLoadingRemediation(false);
    }
  };

  // Handle Retry Action (Deliberate Practice)
  const handleRetry = (mistake) => {
    if (!mistake) return;
    const domain = (mistake.domain || mistake.sourceType || "").toLowerCase();
    const topic = mistake.topic || "";
    const sourceId = mistake.problemId || mistake.sourceId || "";

    let targetRoute = mistake.practiceRoute;
    if (!targetRoute) {
      if (domain.includes("coding") || domain.includes("dsa")) {
        targetRoute = sourceId ? `/arena/${sourceId}` : `/arena?topic=${encodeURIComponent(topic)}`;
      } else if (domain.includes("aptitude")) {
        targetRoute = `/aptitude/${encodeURIComponent(topic.toLowerCase().replace(/\s+/g, "-"))}`;
      } else if (domain.includes("reasoning")) {
        targetRoute = `/reasoning/${encodeURIComponent(topic.toLowerCase().replace(/\s+/g, "-"))}`;
      } else if (domain.includes("interview")) {
        targetRoute = "/interview";
      } else if (domain.includes("simulation")) {
        targetRoute = "/simulation";
      } else if (domain.includes("assessment")) {
        targetRoute = "/assessment";
      } else {
        targetRoute = "/learning";
      }
    }
    navigate(targetRoute);
  };

  const mapTopicToLearningSlug = (topic) => {
    if (!topic) return "arrays";
    const clean = topic.toLowerCase();
    if (clean.includes("array")) return "arrays";
    if (clean.includes("string")) return "strings";
    if (clean.includes("linked") || clean.includes("list")) return "linked-lists";
    if (clean.includes("stack")) return "stack";
    if (clean.includes("queue")) return "queue";
    if (clean.includes("hash")) return "hashing";
    if (clean.includes("tree")) return "trees";
    if (clean.includes("bst")) return "bst";
    if (clean.includes("heap")) return "heaps";
    if (clean.includes("graph")) return "graphs";
    if (clean.includes("sort")) return "sorting";
    if (clean.includes("search")) return "binary-search";
    if (clean.includes("dp") || clean.includes("dynamic")) return "dynamic-programming";
    if (clean.includes("greedy")) return "greedy";
    if (clean.includes("backtrack")) return "backtracking";
    if (clean.includes("python")) return "python-internals";
    if (clean.includes("java") && !clean.includes("script")) return "java-programming";
    if (clean.includes("script") || clean.includes("js") || clean.includes("typescript")) return "javascript-core";
    if (clean.includes("react") || clean.includes("frontend")) return "react-architecture";
    if (clean.includes("fastapi") || clean.includes("backend") || clean.includes("api")) return "fastapi-backend-design";
    if (clean.includes("rag") || clean.includes("llm") || clean.includes("generative")) return "genai-rag-systems";
    if (clean.includes("deep") || clean.includes("transformer") || clean.includes("pytorch")) return "deep-learning-transformers";
    if (clean.includes("machine learning") || clean.includes("scikit")) return "ml-foundations";
    if (clean.includes("index") || clean.includes("b-tree") || clean.includes("mongo")) return "db-indexing";
    if (clean.includes("sql") || clean.includes("db")) return "sql-relations";
    if (clean.includes("star") || clean.includes("behavior")) return "interview-behavioral-star";
    if (clean.includes("system") || clean.includes("design")) return "system-design-intro";
    return "arrays";
  };

  // Canonical answer resolution helper supporting both backend schemas
  const resolveMistakeAnswer = (mistake) => {
    if (!mistake) return "";
    const ans = mistake.studentAnswer ?? mistake.userAnswer ?? mistake.student_answer ?? mistake.user_answer;
    if (ans === null || ans === undefined) return "";
    return typeof ans === "object" ? JSON.stringify(ans) : String(ans);
  };

  const handleStudyConcept = (mistake) => {
    if (!mistake) return;
    const slug = mapTopicToLearningSlug(mistake.topic);
    setSelectedMistake(null);
    navigate(`/learning/${slug}?fromMistake=${mistake._id}`);
  };

  // Domain styling helper
  const getDomainConfig = (type) => {
    const clean = (type || "").toLowerCase();
    if (clean.includes("coding") || clean.includes("dsa")) {
      return {
        label: "Coding",
        icon: <Code2 className="w-3.5 h-3.5" />,
        badgeClass: "bg-blue-500/10 text-blue-500 border-blue-500/20 dark:bg-blue-500/15 dark:text-blue-400 dark:border-blue-500/30",
        accent: "text-blue-500 dark:text-blue-400"
      };
    }
    if (clean.includes("aptitude")) {
      return {
        label: "Aptitude",
        icon: <Calculator className="w-3.5 h-3.5" />,
        badgeClass: "bg-cyan-500/10 text-cyan-600 border-cyan-500/20 dark:bg-cyan-500/15 dark:text-cyan-400 dark:border-cyan-500/30",
        accent: "text-cyan-600 dark:text-cyan-400"
      };
    }
    if (clean.includes("reasoning")) {
      return {
        label: "Reasoning",
        icon: <Brain className="w-3.5 h-3.5" />,
        badgeClass: "bg-purple-500/10 text-purple-600 border-purple-500/20 dark:bg-purple-500/15 dark:text-purple-400 dark:border-purple-500/30",
        accent: "text-purple-600 dark:text-purple-400"
      };
    }
    if (clean.includes("interview") || clean.includes("hr")) {
      return {
        label: "Interview",
        icon: <Mic className="w-3.5 h-3.5" />,
        badgeClass: "bg-indigo-500/10 text-indigo-600 border-indigo-500/20 dark:bg-indigo-500/15 dark:text-indigo-400 dark:border-indigo-500/30",
        accent: "text-indigo-600 dark:text-indigo-400"
      };
    }
    if (clean.includes("simulation")) {
      return {
        label: "Simulation",
        icon: <Target className="w-3.5 h-3.5" />,
        badgeClass: "bg-amber-500/10 text-amber-600 border-amber-500/20 dark:bg-amber-500/15 dark:text-amber-400 dark:border-amber-500/30",
        accent: "text-amber-600 dark:text-amber-400"
      };
    }
    if (clean.includes("assessment")) {
      return {
        label: "Assessment",
        icon: <FileCheck2 className="w-3.5 h-3.5" />,
        badgeClass: "bg-emerald-500/10 text-emerald-600 border-emerald-500/20 dark:bg-emerald-500/15 dark:text-emerald-400 dark:border-emerald-500/30",
        accent: "text-emerald-600 dark:text-emerald-400"
      };
    }
    return {
      label: "Concept",
      icon: <BookOpen className="w-3.5 h-3.5" />,
      badgeClass: "bg-primary-500/10 text-primary-600 border-primary-500/20 dark:bg-primary-500/15 dark:text-primary-400 dark:border-primary-500/30",
      accent: "text-primary-600 dark:text-primary-400"
    };
  };

  // High priority repeated mistakes needing immediate attention
  const needsAttentionList = useMemo(() => {
    return mistakes.filter((m) => !m.resolved && (m.attemptCount >= 2 || m.priority === "HIGH")).slice(0, 3);
  }, [mistakes]);

  // Resolution Rate calculation
  const resolutionRate = useMemo(() => {
    if (!stats.totalMistakes || stats.totalMistakes === 0) return 0;
    return Math.round((stats.resolvedCount / stats.totalMistakes) * 100);
  }, [stats.totalMistakes, stats.resolvedCount]);

  return (
    <div className="space-y-8 animate-fade-in pb-20 text-left max-w-7xl mx-auto px-4 sm:px-6">
      
      {/* ── 1. HEADER COCKPIT ── */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-6 pt-2">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-primary-500/10 dark:bg-primary-500/15 border border-primary-500/25 font-mono text-[11px] font-bold text-primary-700 dark:text-primary-300 uppercase tracking-wider">
              <BookmarkCheck className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400" />
              INTELLIGENT REMEDIATION ENGINE
            </span>
            <span className="text-xs text-text-muted font-mono hidden sm:inline">&bull; Stage 8.3.5 Unified Ledger</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
            MISTAKE BOOK & REMEDIATION NOTEBOOK
          </h1>
          <p className="text-sm text-text-secondary max-w-2xl">
            Evidence-based recovery workflow. Every recorded error links to its root-cause analysis, step-by-step invariant guidance, and targeted similar-problem practice.
          </p>
        </div>

        {stats.repeatedCount > 0 && (
          <div className="bg-amber-500/10 border border-amber-500/30 rounded-2xl px-4 py-3 flex items-center gap-3 shrink-0 shadow-sm">
            <div className="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-600 dark:text-amber-400">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <span className="text-[11px] font-mono uppercase font-bold text-amber-700 dark:text-amber-400 block">
                Recurring Weakness
              </span>
              <span className="text-xs text-text-primary font-bold">
                {stats.repeatedCount} {stats.repeatedCount === 1 ? "concept needs" : "concepts need"} deliberate practice
              </span>
            </div>
          </div>
        )}
      </div>

      {/* ── 2. METRICS OVERVIEW (REAL BACKEND DATA ONLY) ── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 font-mono">
        {/* Total Mistakes */}
        <div className="p-4 sm:p-5 rounded-2xl border border-border bg-surface shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase font-bold text-text-muted tracking-wider">Total Mistakes</span>
            <Layers className="w-4 h-4 text-text-muted" />
          </div>
          <div className="flex items-baseline justify-between mt-3">
            <span className="text-2xl sm:text-3xl font-extrabold text-text-primary">{stats.totalMistakes}</span>
            <span className="text-[11px] text-text-muted font-sans">Recorded across all modules</span>
          </div>
        </div>

        {/* Needs Attention / Unresolved */}
        <div className="p-4 sm:p-5 rounded-2xl border border-amber-500/20 bg-amber-500/5 dark:bg-amber-500/10 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase font-bold text-amber-700 dark:text-amber-400 tracking-wider">Needs Attention</span>
            <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
          </div>
          <div className="flex items-baseline justify-between mt-3">
            <span className="text-2xl sm:text-3xl font-extrabold text-amber-700 dark:text-amber-400">{stats.unresolvedCount}</span>
            <span className="text-[11px] text-amber-700/80 dark:text-amber-400/80 font-sans">Awaiting resolution</span>
          </div>
        </div>

        {/* Repeated Mistakes */}
        <div className="p-4 sm:p-5 rounded-2xl border border-primary-500/20 bg-primary-500/5 dark:bg-primary-500/10 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase font-bold text-primary-700 dark:text-primary-300 tracking-wider">Repeated (2x+)</span>
            <RotateCcw className="w-4 h-4 text-primary-600 dark:text-primary-400" />
          </div>
          <div className="flex items-baseline justify-between mt-3">
            <span className="text-2xl sm:text-3xl font-extrabold text-primary-700 dark:text-primary-300">{stats.repeatedCount}</span>
            <span className="text-[11px] text-primary-700/80 dark:text-primary-300/80 font-sans">Multiple failed attempts</span>
          </div>
        </div>

        {/* Resolved Mistakes */}
        <div className="p-4 sm:p-5 rounded-2xl border border-emerald-500/20 bg-emerald-500/5 dark:bg-emerald-500/10 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase font-bold text-emerald-700 dark:text-emerald-400 tracking-wider">Resolved</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
          </div>
          <div className="flex items-baseline justify-between mt-3">
            <span className="text-2xl sm:text-3xl font-extrabold text-emerald-700 dark:text-emerald-400">{stats.resolvedCount}</span>
            <span className="text-[11px] text-emerald-700/80 dark:text-emerald-400/80 font-sans">{resolutionRate}% clear rate</span>
          </div>
        </div>
      </div>

      {/* ── 3. PHASE 4: RECURRING WEAKNESS & DOMAIN ANALYSIS ── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Identified Weak Concepts */}
        <div className="lg:col-span-2 p-5 rounded-2xl border border-border bg-surface space-y-4 shadow-sm">
          <div className="flex items-center justify-between border-b border-border pb-3">
            <div className="flex items-center gap-2">
              <Flame className="w-4 h-4 text-rose-500" />
              <h3 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
                RECURRING CONCEPT WEAKNESSES
              </h3>
            </div>
            <span className="text-xs font-mono text-text-muted">Derived from actual attempt history</span>
          </div>

          {stats.topRepeatedTopics && stats.topRepeatedTopics.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {stats.topRepeatedTopics.map((topicItem, idx) => {
                const domCfg = getDomainConfig(topicItem.domain || topicItem.sourceType);
                return (
                  <div
                    key={idx}
                    className="p-3.5 rounded-xl border border-border bg-surface-2 flex items-center justify-between gap-3"
                  >
                    <div className="space-y-1 min-w-0">
                      <div className="flex items-center gap-1.5 font-mono text-[10px]">
                        <span className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded border ${domCfg.badgeClass}`}>
                          {domCfg.icon}
                          <span>{domCfg.label}</span>
                        </span>
                        <span className="text-rose-600 dark:text-rose-400 font-bold bg-rose-500/10 px-1.5 py-0.5 rounded">
                          {topicItem.attemptCount}x Attempts
                        </span>
                      </div>
                      <h4 className="text-xs font-bold text-text-primary truncate">
                        {topicItem.topic}
                      </h4>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery(topicItem.topic);
                        updateQueryParam("search", topicItem.topic);
                      }}
                      className="p-2 rounded-lg border border-border bg-surface hover:bg-surface-hover text-text-secondary hover:text-text-primary transition-colors text-xs font-mono shrink-0 cursor-pointer"
                      title="Filter mistakes by this topic"
                    >
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="p-8 rounded-xl border border-dashed border-border bg-surface-2/40 text-center space-y-2">
              <HelpCircle className="w-6 h-6 text-text-muted mx-auto" />
              <p className="text-xs text-text-secondary font-medium">
                Not enough attempt history yet.
              </p>
              <p className="text-[11px] text-text-muted max-w-sm mx-auto">
                Repeated errors (concepts failed 2 or more times) will automatically populate here as you complete coding, aptitude, or interview drills.
              </p>
            </div>
          )}
        </div>

        {/* Domain Distribution Cockpit */}
        <div className="p-5 rounded-2xl border border-border bg-surface space-y-4 shadow-sm flex flex-col justify-between">
          <div className="space-y-1 border-b border-border pb-3">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-primary-500" />
              <h3 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
                DOMAIN BREAKDOWN
              </h3>
            </div>
            <p className="text-xs text-text-muted">Mistakes logged per preparation track</p>
          </div>

          <div className="space-y-2.5 font-mono text-xs">
            {Object.entries(stats.byDomain || {}).map(([domainName, count]) => {
              const domCfg = getDomainConfig(domainName);
              const pct = stats.totalMistakes > 0 ? Math.round((count / stats.totalMistakes) * 100) : 0;
              return (
                <div key={domainName} className="space-y-1">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="flex items-center gap-1.5 font-bold text-text-secondary">
                      {domCfg.icon}
                      <span>{domainName}</span>
                    </span>
                    <span className="text-text-primary font-bold">
                      {count} <span className="text-text-muted font-normal">({pct}%)</span>
                    </span>
                  </div>
                  <div className="h-1.5 w-full bg-surface-2 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        domainName === "Coding" ? "bg-blue-500" :
                        domainName === "Aptitude" ? "bg-cyan-500" :
                        domainName === "Reasoning" ? "bg-purple-500" :
                        domainName === "Interview" ? "bg-indigo-500" :
                        domainName === "Simulation" ? "bg-amber-500" :
                        "bg-emerald-500"
                      }`}
                      style={{ width: `${Math.min(100, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pt-2 text-[11px] font-mono text-text-muted text-center border-t border-border">
            100% verified ledger integration
          </div>
        </div>

      </div>

      {/* ── 4. PHASE 1: INTERACTIVE FILTERS, SEARCH & SORT ── */}
      <div className="p-4 sm:p-5 rounded-2xl border border-border bg-surface space-y-4 shadow-sm">
        
        {/* Search & Sort Controls */}
        <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
          {/* Search Box */}
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-text-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  updateQueryParam("search", searchQuery);
                  setPagination((p) => ({ ...p, page: 1 }));
                }
              }}
              placeholder="Search by topic, question text, or error type..."
              className="w-full bg-surface-2 border border-border rounded-xl pl-9 pr-8 py-2 text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500/40"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => {
                  setSearchQuery("");
                  updateQueryParam("search", "");
                  setPagination((p) => ({ ...p, page: 1 }));
                }}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-primary p-1 cursor-pointer"
                title="Clear Search"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          {/* Sort Dropdown */}
          <div className="flex items-center gap-2 font-mono text-xs">
            <span className="text-text-muted shrink-0">Sort:</span>
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPagination((p) => ({ ...p, page: 1 }));
              }}
              className="bg-surface-2 border border-border rounded-xl px-3 py-2 text-xs text-text-primary focus:outline-none focus:ring-2 focus:ring-primary-500/40 cursor-pointer"
            >
              <option value="recent">Most Recent</option>
              <option value="repeated">Most Repeated (Attempts)</option>
              <option value="priority">Highest Priority</option>
              <option value="unresolvedFirst">Unresolved First</option>
            </select>
          </div>
        </div>

        {/* Filter Pills Strip */}
        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-border text-xs font-mono">
          
          {/* Domains */}
          <div className="flex flex-wrap items-center gap-1 bg-surface-2 p-1 rounded-xl border border-border">
            {[
              { id: "all", label: "All Tracks", icon: null },
              { id: "Coding", label: "Coding", icon: <Code2 className="w-3 h-3" /> },
              { id: "Aptitude", label: "Aptitude", icon: <Calculator className="w-3 h-3" /> },
              { id: "Reasoning", label: "Reasoning", icon: <Brain className="w-3 h-3" /> },
              { id: "Interview", label: "Interview", icon: <Mic className="w-3 h-3" /> },
              { id: "Assessment", label: "Assessment", icon: <FileCheck2 className="w-3 h-3" /> },
              { id: "Simulation", label: "Simulation", icon: <Target className="w-3 h-3" /> },
            ].map((d) => (
              <button
                key={d.id}
                type="button"
                onClick={() => {
                  setDomainFilter(d.id);
                  updateQueryParam("domain", d.id);
                  setPagination((p) => ({ ...p, page: 1 }));
                }}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold flex items-center gap-1 transition-colors cursor-pointer ${
                  domainFilter === d.id
                    ? "bg-primary-600 text-white shadow-sm"
                    : "text-text-secondary hover:text-text-primary hover:bg-surface"
                }`}
              >
                {d.icon}
                <span>{d.label}</span>
              </button>
            ))}
          </div>

          {/* Status */}
          <div className="flex items-center gap-1 bg-surface-2 p-1 rounded-xl border border-border">
            {[
              { id: "all", label: "All" },
              { id: "unresolved", label: "Unresolved" },
              { id: "resolved", label: "Resolved" }
            ].map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setStatusFilter(s.id);
                  updateQueryParam("status", s.id);
                  setPagination((p) => ({ ...p, page: 1 }));
                }}
                className={`px-2.5 py-1 rounded-lg capitalize text-[11px] font-bold transition-colors cursor-pointer ${
                  statusFilter === s.id
                    ? "bg-primary-600 text-white shadow-sm"
                    : "text-text-secondary hover:text-text-primary hover:bg-surface"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>

          {/* Difficulty */}
          <div className="flex items-center gap-1 bg-surface-2 p-1 rounded-xl border border-border">
            {["all", "Easy", "Medium", "Hard"].map((diff) => (
              <button
                key={diff}
                type="button"
                onClick={() => {
                  setDifficultyFilter(diff);
                  updateQueryParam("difficulty", diff);
                  setPagination((p) => ({ ...p, page: 1 }));
                }}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-colors cursor-pointer ${
                  difficultyFilter === diff
                    ? "bg-primary-600 text-white shadow-sm"
                    : "text-text-secondary hover:text-text-primary hover:bg-surface"
                }`}
              >
                {diff === "all" ? "All Diff" : diff}
              </button>
            ))}
          </div>

          {/* Reset Filters */}
          {(domainFilter !== "all" || statusFilter !== "all" || difficultyFilter !== "all" || searchQuery) && (
            <button
              type="button"
              onClick={() => {
                setDomainFilter("all");
                setStatusFilter("all");
                setDifficultyFilter("all");
                setSearchQuery("");
                setSearchParams({});
                setPagination((p) => ({ ...p, page: 1 }));
              }}
              className="text-[11px] font-mono text-text-muted hover:text-rose-500 font-bold ml-auto cursor-pointer"
            >
              [ Clear All Filters ]
            </button>
          )}

        </div>

      </div>

      {/* ── 5. MISTAKE CARDS LIST ── */}
      {loading ? (
        <div className="py-16 flex flex-col items-center justify-center space-y-3">
          <LoadingState text="Loading verified mistake records..." />
        </div>
      ) : error ? (
        <div className="rounded-2xl border border-rose-500/30 bg-rose-500/5 p-8 text-center space-y-3">
          <AlertTriangle className="w-8 h-8 text-rose-500 mx-auto" />
          <h3 className="text-sm font-bold text-text-primary font-display">{error}</h3>
          <Button onClick={fetchMistakesData} variant="primary" size="sm">
            Retry Connection
          </Button>
        </div>
      ) : mistakes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border bg-surface p-12 text-center space-y-4 shadow-sm">
          <BookmarkCheck className="w-12 h-12 text-text-muted mx-auto" />
          <div className="space-y-1">
            <h3 className="text-base font-bold text-text-primary font-display">
              {domainFilter !== "all" || statusFilter !== "all" || searchQuery
                ? "No mistakes match the active filters."
                : "Your Mistake Notebook is completely clear."}
            </h3>
            <p className="text-xs text-text-secondary max-w-md mx-auto leading-relaxed">
              {domainFilter !== "all" || statusFilter !== "all" || searchQuery
                ? "Try adjusting your search criteria, domain selector, or status filter."
                : "Errors encountered during coding submissions, aptitude practice drills, or AI mock interviews will be automatically logged here with root-cause analysis."}
            </p>
          </div>

          <div className="pt-2 flex flex-wrap justify-center gap-3">
            <Button onClick={() => navigate("/arena")} variant="primary" size="sm">
              Practice Coding Arena
            </Button>
            <Button onClick={() => navigate("/aptitude")} variant="secondary" size="sm">
              Aptitude Practice
            </Button>
            <Button onClick={() => navigate("/interview")} variant="secondary" size="sm">
              AI Mock Interview
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {mistakes.map((m) => {
            const domCfg = getDomainConfig(m.domain || m.sourceType);
            const isResolved = Boolean(m.resolved);
            const attemptCount = Number(m.attemptCount || 1);

            return (
              <div
                key={m._id}
                className={`p-4 sm:p-5 rounded-2xl border transition-all cursor-pointer ${
                  isResolved
                    ? "border-border/60 bg-surface/50 opacity-80"
                    : "border-border bg-surface hover:border-primary-500/40 shadow-sm"
                }`}
                onClick={() => handleOpenDetail(m)}
              >
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">

                  {/* Left Content */}
                  <div className="space-y-2 flex-1 min-w-0">

                    {/* Badges Strip */}
                    <div className="flex flex-wrap items-center gap-2 font-mono text-[10px]">
                      {/* Domain Badge */}
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border font-bold capitalize ${domCfg.badgeClass}`}>
                        {domCfg.icon}
                        <span>{domCfg.label}</span>
                      </span>

                      {/* Difficulty */}
                      <span className="px-2 py-0.5 rounded bg-surface-2 text-text-secondary font-bold border border-border">
                        {m.difficulty || "Medium"}
                      </span>

                      {/* Error Type */}
                      {m.mistakeType && (
                        <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-700 dark:text-amber-400 font-bold border border-amber-500/20">
                          {m.mistakeType}
                        </span>
                      )}

                      {/* Attempt Count Badge */}
                      {attemptCount >= 2 ? (
                        <span className="px-2 py-0.5 rounded bg-rose-500/10 text-rose-700 dark:text-rose-400 font-bold border border-rose-500/20 flex items-center gap-1">
                          <RotateCcw className="w-2.5 h-2.5" />
                          Repeated ({attemptCount}x Attempts)
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-surface-2 text-text-muted font-bold border border-border">
                          1 Attempt
                        </span>
                      )}

                      {/* Resolution Status */}
                      {isResolved ? (
                        <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 font-bold border border-emerald-500/20 flex items-center gap-1">
                          <Check className="w-2.5 h-2.5" />
                          Resolved
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-700 dark:text-amber-400 font-bold border border-amber-500/20">
                          Unresolved
                        </span>
                      )}
                    </div>

                    {/* Topic Title */}
                    <h3 className="text-base font-bold text-text-primary font-display truncate">
                      {m.topic || "Core Concept"}
                    </h3>

                    {/* Question Excerpt */}
                    {m.question && (
                      <p className="text-xs text-text-secondary line-clamp-1 leading-relaxed">
                        <span className="font-semibold text-text-muted">Question:</span> {m.question}
                      </p>
                    )}

                    {/* What went wrong / Explanation */}
                    <p className="text-xs text-text-secondary line-clamp-2 leading-relaxed">
                      <span className="font-semibold text-amber-700 dark:text-amber-400">Analysis:</span>{" "}
                      {m.explanation || "Review the step-by-step invariant guidance to correct this conceptual gap."}
                    </p>
                  </div>

                  {/* Right Actions */}
                  <div className="flex sm:flex-col items-center sm:items-end justify-between gap-3 shrink-0 pt-2 sm:pt-0 border-t sm:border-t-0 border-border">
                    <span className="text-[11px] font-mono text-text-muted">
                      {new Date(m.lastAttemptAt || m.createdAt || Date.now()).toLocaleDateString(undefined, {
                        month: "short",
                        day: "numeric",
                        year: "numeric"
                      })}
                    </span>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={(e) => handleToggleResolve(m._id, isResolved, e)}
                        className={`p-1.5 rounded-lg border text-xs transition-colors cursor-pointer ${
                          isResolved
                            ? "border-emerald-500/30 text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 hover:bg-emerald-500/20"
                            : "border-border text-text-muted hover:text-emerald-600 hover:border-emerald-500/30 hover:bg-emerald-500/10"
                        }`}
                        title={isResolved ? "Mark as Unresolved" : "Mark as Resolved"}
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleRetry(m);
                        }}
                        className="px-3 py-1.5 bg-primary-600 hover:bg-primary-500 text-white rounded-xl font-mono text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-sm transition-colors"
                      >
                        <span>RETRY</span>
                        <ArrowRight className="w-3 h-3" />
                      </button>
                    </div>
                  </div>

                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ── 6. PAGINATION CONTROLS ── */}
      {pagination.totalPages > 1 && (
        <div className="flex items-center justify-between font-mono text-xs pt-4 border-t border-border">
          <span className="text-text-muted">
            Page {pagination.page} of {pagination.totalPages} ({pagination.total} total records)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={pagination.page <= 1}
              onClick={() => setPagination((prev) => ({ ...prev, page: prev.page - 1 }))}
              className="p-2 rounded-xl border border-border bg-surface hover:bg-surface-hover disabled:opacity-40 cursor-pointer"
              title="Previous Page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              disabled={pagination.page >= pagination.totalPages}
              onClick={() => setPagination((prev) => ({ ...prev, page: prev.page + 1 }))}
              className="p-2 rounded-xl border border-border bg-surface hover:bg-surface-hover disabled:opacity-40 cursor-pointer"
              title="Next Page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* ── 7. PHASE 2 & 3: DETAIL & REMEDIATION MODAL ── */}
      {selectedMistake && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm overflow-y-auto">
          <div
            className="bg-surface border border-border rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl relative my-8 text-left animate-fade-in"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="p-6 border-b border-border bg-surface-2 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-primary-600/10 dark:bg-primary-600/20 border border-primary-500/30 flex items-center justify-center text-primary-600 dark:text-primary-400">
                  <BookmarkCheck className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2 font-mono text-[10px]">
                    <span className="uppercase font-bold text-primary-700 dark:text-primary-300">
                      {selectedMistake.domain || selectedMistake.sourceType || "Concept"}
                    </span>
                    <span>&bull;</span>
                    <span className="text-text-muted">{selectedMistake.difficulty || "Medium"}</span>
                    <span>&bull;</span>
                    <span className="text-amber-700 dark:text-amber-400 font-bold">
                      {selectedMistake.mistakeType || "Review Required"}
                    </span>
                  </div>
                  <h2 className="text-lg font-bold text-text-primary font-display mt-0.5">
                    {selectedMistake.topic}
                  </h2>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setSelectedMistake(null)}
                className="p-2 hover:bg-surface rounded-xl text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                title="Close Modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Navigation Tabs */}
            <div className="flex items-center gap-2 px-6 pt-3 border-b border-border bg-surface text-xs font-mono">
              <button
                type="button"
                onClick={() => setActiveModalTab("overview")}
                className={`pb-2.5 px-3 border-b-2 font-bold cursor-pointer transition-colors ${
                  activeModalTab === "overview"
                    ? "border-primary-500 text-primary-600 dark:text-primary-400"
                    : "border-transparent text-text-muted hover:text-text-primary"
                }`}
              >
                Overview & Invariants
              </button>
              <button
                type="button"
                onClick={() => setActiveModalTab("attempt")}
                className={`pb-2.5 px-3 border-b-2 font-bold cursor-pointer transition-colors ${
                  activeModalTab === "attempt"
                    ? "border-primary-500 text-primary-600 dark:text-primary-400"
                    : "border-transparent text-text-muted hover:text-text-primary"
                }`}
              >
                Attempt Comparison
              </button>
              <button
                type="button"
                onClick={() => setActiveModalTab("remediation")}
                className={`pb-2.5 px-3 border-b-2 font-bold cursor-pointer transition-colors ${
                  activeModalTab === "remediation"
                    ? "border-primary-500 text-primary-600 dark:text-primary-400"
                    : "border-transparent text-text-muted hover:text-text-primary"
                }`}
              >
                Remediation Plan
              </button>
            </div>

            {/* Modal Content */}
            <div className="p-6 space-y-5 max-h-[65vh] overflow-y-auto text-xs leading-relaxed">

              {/* TAB 1: OVERVIEW & INVARIANTS */}
              {activeModalTab === "overview" && (
                <div className="space-y-4">
                  {/* Original Question Statement */}
                  <div className="space-y-1.5">
                    <span className="font-mono text-[10px] font-bold uppercase text-text-muted tracking-wider block">
                      ORIGINAL QUESTION / STATEMENT
                    </span>
                    <div className="p-4 rounded-xl bg-surface-2 border border-border text-text-primary font-medium leading-relaxed">
                      {selectedMistake.question || "Original question text not available for this legacy entry."}
                    </div>
                  </div>

                  {/* Multiple Choice Options (if available) */}
                  {Array.isArray(selectedMistake.options) && selectedMistake.options.length > 0 && (
                    <div className="space-y-1.5">
                      <span className="font-mono text-[10px] font-bold uppercase text-text-muted tracking-wider block">
                        OPTIONS REVIEW
                      </span>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {selectedMistake.options.map((opt, oIdx) => {
                          const isCorrect = String(opt) === String(selectedMistake.correctAnswer);
                          return (
                            <div
                              key={oIdx}
                              className={`p-2.5 rounded-xl border text-[11px] font-mono flex items-center justify-between ${
                                isCorrect
                                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 font-bold"
                                  : "border-border bg-surface-2 text-text-secondary"
                              }`}
                            >
                              <span>{opt}</span>
                              {isCorrect && <Check className="w-3.5 h-3.5 shrink-0" />}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* What Went Wrong */}
                  <div className="p-4 rounded-xl border border-amber-500/25 bg-amber-500/5 dark:bg-amber-500/10 space-y-1">
                    <span className="font-mono text-[10px] font-bold uppercase text-amber-700 dark:text-amber-400 tracking-wider block">
                      ROOT CAUSE ANALYSIS
                    </span>
                    <p className="text-text-primary font-medium leading-relaxed">
                      {selectedMistake.explanation || "Explanation not available."}
                    </p>
                  </div>

                  {/* Key Concept & Common Trap Grid */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
                      <span className="font-mono text-[10px] font-bold uppercase text-primary-600 dark:text-primary-400 block">
                        KEY CONCEPT INVARIANT
                      </span>
                      <p className="text-text-secondary text-[11px]">
                        {selectedMistake.keyConcept || `${selectedMistake.topic} Principles`}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
                      <span className="font-mono text-[10px] font-bold uppercase text-rose-600 dark:text-rose-400 block">
                        COMMON TRAP
                      </span>
                      <p className="text-text-secondary text-[11px]">
                        {selectedMistake.commonTrap || "Rushing execution without dry-running boundary constraints."}
                      </p>
                    </div>
                  </div>

                  {/* How to Avoid */}
                  <div className="p-3.5 rounded-xl bg-surface-2 border border-border text-[11px] space-y-1">
                    <span className="font-mono font-bold text-text-primary block">HOW TO AVOID NEXT TIME:</span>
                    <p className="text-text-secondary">
                      {selectedMistake.howToAvoid || "Trace a 2-element edge case on paper before writing or submitting your final answer."}
                    </p>
                  </div>

                  {/* AI Guided Concept Remediation */}
                  <div className="p-4 rounded-xl border border-primary-500/30 bg-primary-500/5 dark:bg-primary-500/10 space-y-2.5">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <BookOpen className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                        <span className="font-bold text-xs text-text-primary">
                          Guided Concept Remediation
                        </span>
                      </div>
                      <span className="text-[10px] font-mono text-text-muted">
                        Preserves Mistake Status
                      </span>
                    </div>
                    <p className="text-[11px] text-text-secondary leading-relaxed">
                      Open the structured lesson walkthrough, visual step examples, and targeted practice exercises for this topic in Learning Hub.
                    </p>
                    <div className="flex flex-wrap items-center gap-2 pt-0.5">
                      <button
                        type="button"
                        onClick={() => handleStudyConcept(selectedMistake)}
                        className="px-3 py-1.5 bg-primary-600 hover:bg-primary-700 text-white rounded-lg font-mono text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-xs transition-colors"
                      >
                        <BookOpen className="w-3.5 h-3.5" />
                        <span>STUDY IN LEARNING HUB</span>
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 2: ATTEMPT COMPARISON */}
              {activeModalTab === "attempt" && (
                <div className="space-y-4">
                  {/* Student's Answer */}
                  <div className="space-y-1.5">
                    <span className="font-mono text-[10px] font-bold uppercase text-text-muted tracking-wider block">
                      YOUR PREVIOUS SUBMISSION / ATTEMPT
                    </span>
                    <div className="p-4 rounded-xl bg-surface-2 border border-border font-mono text-[11px] text-text-secondary whitespace-pre-wrap max-h-48 overflow-y-auto">
                      {resolveMistakeAnswer(selectedMistake) || "No previous code or answer text was recorded for this attempt."}
                    </div>
                  </div>

                  {/* Correct Solution / Approach */}
                  <div className="space-y-1.5">
                    <span className="font-mono text-[10px] font-bold uppercase text-emerald-700 dark:text-emerald-400 tracking-wider block">
                      EXPECTED ANSWER / CORRECT APPROACH
                    </span>
                    <div className="p-4 rounded-xl border border-emerald-500/25 bg-emerald-500/5 dark:bg-emerald-500/10 text-text-primary font-medium leading-relaxed">
                      {selectedMistake.correctAnswer || selectedMistake.correctApproach || "Apply standard conceptual formula and verify invariant conditions."}
                    </div>
                  </div>

                  {/* Telemetry info */}
                  <div className="p-3.5 rounded-xl bg-surface-2 border border-border font-mono text-[11px] text-text-muted space-y-1">
                    <div><span className="text-text-secondary font-bold">Total Attempts:</span> {selectedMistake.attemptCount || 1}</div>
                    {selectedMistake.lastAppliedSubmissionId && (
                      <div><span className="text-text-secondary font-bold">Official Submission Reference:</span> {selectedMistake.lastAppliedSubmissionId}</div>
                    )}
                    {selectedMistake.sourceId && (
                      <div><span className="text-text-secondary font-bold">Source Identifier:</span> {selectedMistake.sourceId}</div>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 3: REMEDIATION & SIMILAR PRACTICE */}
              {activeModalTab === "remediation" && (
                <div className="space-y-4">
                  {loadingRemediation ? (
                    <div className="py-8 flex justify-center">
                      <LoadingState text="Loading similar practice questions..." />
                    </div>
                  ) : (
                    <>
                      {/* Remediation Overview */}
                      <div className="p-4 rounded-xl bg-surface-2 border border-border space-y-2">
                        <span className="font-mono text-[10px] font-bold uppercase text-primary-600 dark:text-primary-400 block tracking-wider">
                          TARGETED REMEDIATION STRATEGY
                        </span>
                        <p className="text-text-secondary text-xs">
                          {remediationData?.correctApproach || "Review core topic fundamentals, trace edge cases, and solve related problems."}
                        </p>
                      </div>

                      {/* Similar Questions List (Excluding Original) */}
                      <div className="space-y-2">
                        <span className="font-mono text-[10px] font-bold uppercase text-text-muted tracking-wider block">
                          RELATED PRACTICE PROBLEMS (SIMILAR CONCEPT)
                        </span>

                        {remediationData?.similarQuestions && remediationData.similarQuestions.length > 0 ? (
                          <div className="space-y-2">
                            {remediationData.similarQuestions.map((simQ) => (
                              <div
                                key={simQ.id}
                                className="p-3 rounded-xl border border-border bg-surface-2 flex items-center justify-between gap-3 hover:border-primary-500/40 transition-colors"
                              >
                                <div className="space-y-0.5 min-w-0">
                                  <div className="flex items-center gap-2 font-mono text-[10px]">
                                    <span className="px-1.5 py-0.5 rounded bg-surface border border-border text-text-muted font-bold">
                                      {simQ.difficulty || "Medium"}
                                    </span>
                                  </div>
                                  <h4 className="text-xs font-bold text-text-primary truncate">
                                    {simQ.title}
                                  </h4>
                                </div>

                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedMistake(null);
                                    navigate(simQ.route);
                                  }}
                                  className="px-3 py-1 bg-surface hover:bg-surface-hover border border-border text-primary-600 dark:text-primary-400 rounded-lg font-mono text-xs font-bold flex items-center gap-1 shrink-0 cursor-pointer"
                                >
                                  <span>PRACTICE</span>
                                  <ArrowUpRight className="w-3 h-3" />
                                </button>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="p-4 rounded-xl border border-dashed border-border bg-surface-2/40 text-center text-xs text-text-secondary">
                            No additional questions found for this specific subtopic. Retry the original question below.
                          </div>
                        )}
                      </div>
                    </>
                  )}
                </div>
              )}

            </div>

            {/* Modal Footer */}
            <div className="p-4 sm:p-5 border-t border-border bg-surface-2 flex flex-col sm:flex-row items-center justify-between gap-3">
              <button
                type="button"
                disabled={actionLoading}
                onClick={() => handleToggleResolve(selectedMistake._id, Boolean(selectedMistake.resolved))}
                className={`px-4 py-2 rounded-xl font-mono text-xs font-bold flex items-center gap-1.5 cursor-pointer border transition-colors w-full sm:w-auto justify-center ${
                  selectedMistake.resolved
                    ? "bg-surface hover:bg-surface-hover border-border text-text-muted"
                    : "bg-surface hover:bg-surface-hover border-emerald-500/40 text-emerald-600 dark:text-emerald-400"
                }`}
              >
                <Check className="w-3.5 h-3.5" />
                <span>{selectedMistake.resolved ? "MARK UNRESOLVED" : "MARK RESOLVED"}</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  const m = selectedMistake;
                  setSelectedMistake(null);
                  handleRetry(m);
                }}
                className="px-6 py-2.5 bg-primary-600 hover:bg-primary-500 text-white rounded-xl font-mono text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-md transition-colors w-full sm:w-auto justify-center"
              >
                <span>RETRY ORIGINAL QUESTION</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

          </div>
        </div>
      )}

    </div>
  );
}
