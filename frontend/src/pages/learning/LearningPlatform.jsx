import React, { useState, useEffect, useMemo } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  BookOpen,
  Code2,
  Calculator,
  BookMarked,
  CheckCircle2,
  ArrowRight,
  Layers,
  Clock,
  ChevronRight,
  ChevronDown,
  Award,
  Compass,
  GraduationCap,
} from "lucide-react";
import api from "../../services/api";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";
import { Progress } from "../../components/ui/Progress";
import { Input } from "../../components/ui/Input";
import { LoadingState, EmptyState } from "../../components/ui/States";
import FlashcardDeck from "../../components/learning/FlashcardDeck";
import VisualRoadmapGraph from "../../components/learning/VisualRoadmapGraph";

const FALLBACK_TRACKS = [
  {
    id: "dsa-linear",
    title: "Linear Structures",
    category: "Data Structures and Algorithms",
    desc: "Contiguous memory, pointer structures, LIFO/FIFO stacks, queues, and hashing.",
    topics: ["arrays", "strings", "linked-lists", "stack", "queue", "hashing"],
  },
  {
    id: "dsa-nonlinear",
    title: "Trees, Heaps & Graphs",
    category: "Data Structures and Algorithms",
    desc: "Hierarchical traversals, priority queues, BST invariants, and graph shortest paths.",
    topics: ["recursion", "trees", "bst", "heaps", "graphs"],
  },
  {
    id: "algorithms",
    title: "Algorithms & Dynamic Programming",
    category: "Data Structures and Algorithms",
    desc: "Sorting, binary search spaces, greedy proofs, backtracking, and DP memoization.",
    topics: ["sorting", "binary-search", "greedy", "backtracking", "dynamic-programming"],
  },
  {
    id: "languages-fullstack",
    title: "Languages & Full Stack Systems",
    category: "Full Stack Development",
    desc: "Python internals, JVM runtime, JavaScript event loop, React architecture, and FastAPI.",
    topics: ["python-programming", "python-internals", "javascript-core", "react-architecture", "fastapi-backend-design"],
  },
  {
    id: "ai-ml-cs",
    title: "AI, ML, Databases & System Design",
    category: "Generative AI and LLMs",
    desc: "ML evaluation, Transformer attention, grounded RAG, SQL indexing, and System Design.",
    topics: ["ml-foundations", "deep-learning-transformers", "genai-rag-systems", "sql-relations", "db-indexing", "system-design-intro"],
  },
];

export default function LearningPlatform() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [preferredLanguage, setPreferredLanguage] = useState(
    () => localStorage.getItem("preferred_study_language") || "Python"
  );
  const [activeTab, setActiveTab] = useState(() => {
    const t = searchParams.get("tab");
    if (t === "roadmaps" || t === "paths") return "paths";
    if (t === "lessons") return "lessons";
    if (t === "flashcards") return "flashcards";
    return "domains";
  });
  const [recentTopicsList, setRecentTopicsList] = useState([]);
  const [overviewCourse, setOverviewCourse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [topics, setTopics] = useState([]);
  const [categories, setCategories] = useState([]);
  const [paths, setPaths] = useState([]);
  const [domainsData, setDomainsData] = useState({ domains: [], lastVisited: null });
  const [expandedDomainId, setExpandedDomainId] = useState("databases");
  const [expandedCourseId, setExpandedCourseId] = useState("sql-complete");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [expandedPathId, setExpandedPathId] = useState(null);
  const [userProgressMap, setUserProgressMap] = useState({});
  const [lastStudiedTopicId, setLastStudiedTopicId] = useState(null);
  const [search, setSearch] = useState("");

  useEffect(() => {
    localStorage.setItem("preferred_study_language", preferredLanguage);
  }, [preferredLanguage]);

  useEffect(() => {
    let mounted = true;
    async function fetchLearningHub() {
      try {
        setLoading(true);
        const [dashRes, pathsRes, domainsRes] = await Promise.allSettled([
          api.get("/learning/dashboard"),
          api.get("/learning/paths"),
          api.get("/learning/domains"),
        ]);
        if (!mounted) return;

        const dashData = dashRes.status === "fulfilled" ? dashRes.value.data?.data || {} : {};
        const pathsData = pathsRes.status === "fulfilled" ? pathsRes.value.data?.data || {} : {};
        const domPayload = domainsRes.status === "fulfilled" ? domainsRes.value.data?.data || {} : {};
        setDomainsData({
          domains: Array.isArray(domPayload.domains) ? domPayload.domains : [],
          lastVisited: domPayload.lastVisited || null,
        });

        const loadedTopics = Array.isArray(dashData.topics) ? dashData.topics : [];
        setTopics(loadedTopics);

        const loadedCategories = pathsData.categories || dashData.categories || [];
        const loadedPaths = pathsData.paths || dashData.paths || [];
        setCategories(loadedCategories);
        setPaths(loadedPaths);
        if (loadedPaths.length > 0 && !expandedPathId) {
          setExpandedPathId(loadedPaths[0].pathId);
        }

        const map = {};
        const recent = dashData.recentTopics || [];
        setRecentTopicsList(recent);
        recent.forEach((item) => {
          const tid = item.topicId || (item._id ? String(item._id) : null);
          if (tid) {
            map[tid] = { status: item.status || "in_progress", score: item.score };
          }
        });
        if (recent[0]?.topicId) setLastStudiedTopicId(recent[0].topicId);
        setUserProgressMap(map);
      } catch (err) {
        console.warn("Could not fetch learning dashboard:", err);
      } finally {
        if (mounted) setLoading(false);
      }
    }
    fetchLearningHub();
    return () => {
      mounted = false;
    };
  }, []);

  const topicMap = useMemo(() => {
    const map = {};
    topics.forEach((t) => {
      if (t?.topicId) map[t.topicId] = t;
    });
    return map;
  }, [topics]);

  const allTopicIds = useMemo(() => {
    if (topics.length > 0) return topics.map((t) => t.topicId);
    const ids = [];
    FALLBACK_TRACKS.forEach((track) =>
      track.topics.forEach((t) => {
        if (!ids.includes(t)) ids.push(t);
      })
    );
    return ids;
  }, [topics]);

  const completedCount = useMemo(
    () => allTopicIds.filter((id) => userProgressMap[id]?.status === "completed").length,
    [allTopicIds, userProgressMap]
  );
  const totalTopicsCount = Math.max(1, allTopicIds.length);
  const progressPercent = Math.round((completedCount / totalTopicsCount) * 100);

  const currentFocusId = useMemo(() => {
    if (lastStudiedTopicId && userProgressMap[lastStudiedTopicId]?.status !== "completed") {
      return lastStudiedTopicId;
    }
    const firstIncomplete = allTopicIds.find((id) => userProgressMap[id]?.status !== "completed");
    return firstIncomplete || allTopicIds[0] || "arrays";
  }, [lastStudiedTopicId, allTopicIds, userProgressMap]);

  const currentFocusMeta = topicMap[currentFocusId] || {
    title: "Arrays & Memory Contiguity",
    duration: "30 mins",
    difficulty: "Easy",
    summary: "Master O(1) index math, sub-arrays, and contiguous memory scanning.",
  };

  const getStatusBadge = (topicId) => {
    const entry = userProgressMap[topicId];
    if (entry?.status === "completed") {
      return (
        <Badge className="bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30">
          Completed
        </Badge>
      );
    }
    if (entry) {
      return (
        <Badge className="bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/30">
          In Progress
        </Badge>
      );
    }
    return <Badge className="bg-surface-2 text-text-secondary border-border">Ready to Learn</Badge>;
  };

  const getDifficultyBadge = (diff) => {
    const classes =
      diff === "Hard"
        ? "bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25"
        : diff === "Medium"
          ? "bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25"
          : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25";
    return <Badge className={classes}>{diff || "Medium"}</Badge>;
  };

  const categoryFilterOptions = useMemo(() => {
    const names = new Set(["All"]);
    paths.forEach((p) => p.category && names.add(p.category));
    topics.forEach((t) => t.category && names.add(t.category));
    categories.forEach((c) => c.name && names.add(c.name));
    return Array.from(names);
  }, [paths, topics, categories]);

  const filteredPaths = useMemo(() => {
    const q = search.trim().toLowerCase();
    return paths.filter((path) => {
      const catMatch = selectedCategory === "All" || path.category === selectedCategory;
      if (!catMatch) return false;
      if (!q) return true;
      const pathHit =
        path.title?.toLowerCase().includes(q) ||
        path.summary?.toLowerCase().includes(q) ||
        path.category?.toLowerCase().includes(q);
      const moduleTopicHit = (path.modules || []).some(
        (m) =>
          m.title?.toLowerCase().includes(q) ||
          (m.topics || []).some(
            (t) => t.title?.toLowerCase().includes(q) || t.topicId?.toLowerCase().includes(q)
          )
      );
      return pathHit || moduleTopicHit;
    });
  }, [paths, selectedCategory, search]);

  const filteredStandaloneTopics = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = topics.length > 0 ? topics : FALLBACK_TRACKS.flatMap((tr) =>
      tr.topics.map((tid) => ({
        topicId: tid,
        title: tid.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
        category: tr.category,
        difficulty: "Medium",
        duration: "30 mins",
        summary: tr.desc,
      }))
    );
    return list.filter((t) => {
      const catMatch = selectedCategory === "All" || t.category === selectedCategory;
      if (!catMatch) return false;
      if (!q) return true;
      return (
        t.title?.toLowerCase().includes(q) ||
        t.topicId?.toLowerCase().includes(q) ||
        t.category?.toLowerCase().includes(q) ||
        t.summary?.toLowerCase().includes(q)
      );
    });
  }, [topics, selectedCategory, search]);

  const handleStartLesson = (topicId) => navigate(`/learning/${topicId}`);

  const handleEnrollCourse = async (courseId, e) => {
    e?.stopPropagation();
    try {
      await api.post("/learning/enroll", { courseId });
      setDomainsData((prev) => ({
        ...prev,
        domains: (prev.domains || []).map((d) => ({
          ...d,
          courses: (d.courses || []).map((c) =>
            c.courseId === courseId ? { ...c, enrolled: true } : c
          ),
        })),
      }));
    } catch {
      // ignore if guest
    }
  };

  const handleEcosystemRoute = (route) => {
    if (!route || route === "#roadmaps") {
      setActiveTab("roadmaps");
      return;
    }
    navigate(route);
  };

  return (
    <div className="p-4 sm:p-6 max-w-6xl mx-auto text-text-primary">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold font-display text-text-primary">
            Learning Hub
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            Structured learning paths, standalone lessons, examples, coding practice, and placement assessments.
          </p>
        </div>
        <div className="flex items-center gap-2 w-full sm:w-auto">
          <Input
            placeholder="Search paths or topics..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full sm:w-56"
          />
          <Button
            variant="outline"
            onClick={() =>
              setPreferredLanguage((prev) => (prev === "Python" ? "JavaScript" : "Python"))
            }
          >
            Lang: {preferredLanguage}
          </Button>
        </div>
      </div>

      {/* Ecosystem Integration Quick Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 mb-6">
        <button
          type="button"
          onClick={() => handleEcosystemRoute("#roadmaps")}
          className="flex items-center gap-2 p-3 rounded-xl bg-surface border border-border hover:border-primary-500/50 text-left transition-colors cursor-pointer"
        >
          <Compass className="w-4 h-4 text-primary-600 dark:text-primary-400 shrink-0" />
          <span className="text-xs font-semibold text-text-primary truncate">Visual Roadmaps</span>
        </button>
        <button
          type="button"
          onClick={() => navigate("/arena")}
          className="flex items-center gap-2 p-3 rounded-xl bg-surface border border-border hover:border-primary-500/50 text-left transition-colors cursor-pointer"
        >
          <Code2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
          <span className="text-xs font-semibold text-text-primary truncate">Coding Arena</span>
        </button>
        <button
          type="button"
          onClick={() => navigate("/aptitude")}
          className="flex items-center gap-2 p-3 rounded-xl bg-surface border border-border hover:border-primary-500/50 text-left transition-colors cursor-pointer"
        >
          <Calculator className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />
          <span className="text-xs font-semibold text-text-primary truncate">Aptitude</span>
        </button>
        <button
          type="button"
          onClick={() => navigate("/mistakes")}
          className="flex items-center gap-2 p-3 rounded-xl bg-surface border border-border hover:border-primary-500/50 text-left transition-colors cursor-pointer"
        >
          <BookMarked className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0" />
          <span className="text-xs font-semibold text-text-primary truncate">Mistake Book</span>
        </button>
        <button
          type="button"
          onClick={() => navigate("/assessment")}
          className="flex items-center gap-2 p-3 rounded-xl bg-surface border border-border hover:border-primary-500/50 text-left transition-colors cursor-pointer col-span-2 sm:col-span-1"
        >
          <Award className="w-4 h-4 text-indigo-600 dark:text-indigo-400 shrink-0" />
          <span className="text-xs font-semibold text-text-primary truncate">Assessments</span>
        </button>
      </div>

      {/* Curated Learning Hub Overview: Continue + My Enrolled Courses + Recently Visited */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
        {/* Card 1: Continue Where You Left Off / Start Point */}
        <div className="p-4 rounded-xl bg-surface border border-primary-500/30 shadow-soft flex flex-col justify-between gap-3">
          <div className="space-y-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
              {domainsData.lastVisited?.topicId ? "Continue Where You Left Off" : "Recommended Starting Point"}
            </span>
            <h3 className="text-base font-bold text-text-primary">
              {domainsData.lastVisited?.title || currentFocusMeta.title}
            </h3>
            <p className="text-xs text-text-secondary line-clamp-2">
              {domainsData.lastVisited?.explanationLevel
                ? `Saved explanation depth: ${domainsData.lastVisited.explanationLevel}`
                : currentFocusMeta.summary}
            </p>
          </div>
          <Button size="sm" onClick={() => handleStartLesson(domainsData.lastVisited?.topicId || currentFocusId)}>
            {domainsData.lastVisited?.topicId ? "Resume Lesson" : "Start Recommended Lesson"}
            <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
          </Button>
        </div>

        {/* Card 2: My Enrolled Courses */}
        <div className="p-4 rounded-xl bg-surface border border-border shadow-soft flex flex-col justify-between gap-3">
          <div className="space-y-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-text-muted">
              My Enrolled Courses
            </span>
            {(() => {
              const enrolledList = (domainsData.domains || [])
                .flatMap((d) => d.courses || [])
                .filter((c) => c.enrolled);
              if (enrolledList.length === 0) {
                return (
                  <p className="text-xs text-text-secondary">
                    No courses enrolled yet. Open any domain below and click <strong>Enroll</strong> to track course mastery.
                  </p>
                );
              }
              return (
                <div className="space-y-2">
                  {enrolledList.slice(0, 2).map((ec) => (
                    <div key={ec.courseId} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-text-primary truncate">{ec.title}</span>
                        <span className="font-mono text-primary-600 dark:text-primary-400 shrink-0 ml-2">
                          {ec.completedTopics}/{ec.totalTopics} ({ec.completionPercentage}%)
                        </span>
                      </div>
                      <Progress value={ec.completionPercentage} className="h-1.5" />
                    </div>
                  ))}
                </div>
              );
            })()}
          </div>
          <Button size="sm" variant="outline" onClick={() => setActiveTab("paths")}>
            Open Visual Roadmaps
          </Button>
        </div>

        {/* Card 3: Recently Visited Topics */}
        <div className="p-4 rounded-xl bg-surface border border-border shadow-soft flex flex-col justify-between gap-3">
          <div className="space-y-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-text-muted">
              Recently Visited Topics
            </span>
            {recentTopicsList.length === 0 ? (
              <p className="text-xs text-text-secondary">
                No recent lesson sessions yet. Pick a roadmap node or SQL Sandbox lesson to begin.
              </p>
            ) : (
              <div className="space-y-1.5">
                {recentTopicsList.slice(0, 3).map((rt) => (
                  <button
                    key={rt.topicId}
                    type="button"
                    onClick={() => handleStartLesson(rt.topicId)}
                    className="w-full flex items-center justify-between text-xs px-2.5 py-1.5 rounded-lg bg-surface-2 hover:bg-surface-hover border border-border text-left cursor-pointer"
                  >
                    <span className="truncate font-medium text-text-primary">
                      {(topicMap[rt.topicId]?.title) || rt.topicId}
                    </span>
                    <span className="text-[10px] font-mono text-text-muted shrink-0 ml-2 capitalize">
                      {rt.status || "visited"}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Course Overview Drawer / Card when inspected */}
      {overviewCourse && (
        <div className="mb-6 p-5 rounded-xl bg-surface border border-primary-500/40 shadow-soft space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
                Course Overview • {overviewCourse.contentStatus || overviewCourse.statusLabel}
              </span>
              <h3 className="text-lg font-bold text-text-primary mt-0.5">{overviewCourse.title}</h3>
              <p className="text-xs text-text-secondary mt-1">{overviewCourse.summary}</p>
            </div>
            <button
              type="button"
              onClick={() => setOverviewCourse(null)}
              className="text-xs px-2.5 py-1 rounded-lg border border-border bg-surface-2 hover:bg-surface-hover text-text-secondary cursor-pointer"
            >
              Close Overview
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-muted">
            <span>Level: <strong className="text-text-primary">{overviewCourse.level || "Structured"}</strong></span>
            <span>Estimated Duration: <strong className="text-text-primary">~{overviewCourse.estimatedHours || 4} hrs (Estimate)</strong></span>
            <span>Progress: <strong className="text-primary-600 dark:text-primary-400">{overviewCourse.completedTopics || 0}/{overviewCourse.totalTopics || 0} lessons ({overviewCourse.completionPercentage || 0}%)</strong></span>
          </div>
          <div className="flex flex-wrap items-center gap-2 pt-1">
            {overviewCourse.modules?.[0]?.topics?.[0]?.topicId && (
              <Button size="sm" onClick={() => handleStartLesson(overviewCourse.modules[0].topics[0].topicId)}>
                {overviewCourse.completedTopics > 0 ? "Continue Learning" : "Start Course"} <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={() => navigate("/assessment")}>
              Course Assessment
            </Button>
          </div>
        </div>
      )}

      {/* Tabs Navigation */}
      <div
        className="flex items-center gap-2 border-b border-border mb-6 overflow-x-auto"
        role="tablist"
        aria-label="Learning Views"
      >
        <button
          role="tab"
          id="tab-domains"
          aria-selected={activeTab === "domains"}
          onClick={() => setActiveTab("domains")}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors cursor-pointer ${
            activeTab === "domains"
              ? "border-primary-600 text-primary-600 dark:text-primary-400 font-semibold"
              : "border-transparent text-text-secondary hover:text-text-primary hover:border-border"
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Full Domains & Courses ({domainsData.domains.length || 7})</span>
        </button>
        <button
          role="tab"
          id="tab-paths"
          aria-selected={activeTab === "paths"}
          onClick={() => setActiveTab("paths")}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors cursor-pointer ${
            activeTab === "paths"
              ? "border-primary-600 text-primary-600 dark:text-primary-400 font-semibold"
              : "border-transparent text-text-secondary hover:text-text-primary hover:border-border"
          }`}
        >
          <Compass className="w-4 h-4" />
          <span>Visual Roadmaps ({paths.length || FALLBACK_TRACKS.length})</span>
        </button>
        <button
          role="tab"
          id="tab-lessons"
          aria-selected={activeTab === "lessons"}
          onClick={() => setActiveTab("lessons")}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors cursor-pointer ${
            activeTab === "lessons"
              ? "border-primary-600 text-primary-600 dark:text-primary-400 font-semibold"
              : "border-transparent text-text-secondary hover:text-text-primary hover:border-border"
          }`}
        >
          <BookOpen className="w-4 h-4" />
          <span>All Standalone Lessons ({filteredStandaloneTopics.length})</span>
        </button>
        <button
          role="tab"
          id="tab-flashcards"
          aria-selected={activeTab === "flashcards"}
          onClick={() => setActiveTab("flashcards")}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors cursor-pointer ${
            activeTab === "flashcards"
              ? "border-primary-600 text-primary-600 dark:text-primary-400 font-semibold"
              : "border-transparent text-text-secondary hover:text-text-primary hover:border-border"
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Spaced Flashcards</span>
        </button>
      </div>

      {activeTab !== "flashcards" && (
        <>
          {/* Progress & Recommended Focus */}
          <div className="mb-6">
            <div className="flex items-center justify-between mb-2">
              <span className="font-medium text-sm text-text-primary">
                Overall Progress: {completedCount} / {totalTopicsCount} lessons completed
              </span>
              <span className="text-sm font-semibold text-primary-600 dark:text-primary-400">
                {progressPercent}%
              </span>
            </div>
            <Progress value={progressPercent} className="h-2 bg-surface-2" />
          </div>

          <div className="bg-surface rounded-xl shadow-soft p-5 mb-6 border border-border">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-primary-600 dark:text-primary-400">
                  Recommended Next Lesson
                </span>
                <h2 className="text-xl font-semibold text-text-primary mt-0.5">
                  {currentFocusMeta.title}
                </h2>
              </div>
              {getDifficultyBadge(currentFocusMeta.difficulty)}
            </div>
            <p className="text-sm text-text-secondary mt-2">{currentFocusMeta.summary}</p>
            <div className="flex flex-wrap items-center gap-3 mt-4">
              <Button onClick={() => handleStartLesson(currentFocusId)}>
                Start Lesson
                <ArrowRight className="ml-1.5 h-4 w-4" />
              </Button>
              <Badge className="bg-surface-2 text-text-secondary border-border">
                <Clock className="w-3.5 h-3.5 mr-1 inline" />
                {currentFocusMeta.duration || "30 mins"}
              </Badge>
              {getStatusBadge(currentFocusId)}
            </div>
          </div>

          {/* Category Filters */}
          <div className="flex flex-wrap gap-2 mb-6">
            {categoryFilterOptions.slice(0, 10).map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setSelectedCategory(cat)}
                className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                  selectedCategory === cat
                    ? "bg-primary-600 text-white border-primary-600"
                    : "bg-surface text-text-secondary border-border hover:text-text-primary hover:border-primary-500/40"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </>
      )}

      {/* Tab 0: Complete Domain-Wise Curricula */}
      {activeTab === "domains" && (
        <div className="space-y-4">
          {loading ? (
            <LoadingState />
          ) : domainsData.domains.length > 0 ? (
            domainsData.domains
              .filter((dom) => {
                const q = search.trim().toLowerCase();
                if (!q) return true;
                return (
                  dom.title?.toLowerCase().includes(q) ||
                  dom.description?.toLowerCase().includes(q) ||
                  (dom.courses || []).some(
                    (c) =>
                      c.title?.toLowerCase().includes(q) ||
                      (c.modules || []).some((m) => m.title?.toLowerCase().includes(q))
                  )
                );
              })
              .map((dom) => {
                const isDomOpen = expandedDomainId === dom.domainId || Boolean(search.trim());
                return (
                  <div
                    key={dom.domainId}
                    className="bg-surface rounded-xl border border-border shadow-soft overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() => setExpandedDomainId(isDomOpen ? null : dom.domainId)}
                      className="w-full p-5 text-left flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-surface-2/60 transition-colors cursor-pointer"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2 mb-1">
                          <Badge className="bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/30">
                            {dom.courses?.length || 0} Courses
                          </Badge>
                          {(dom.courses || []).some((c) => c.status === "COMPLETE") && (
                            <Badge className="bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30">
                              Includes Full 10-Level Course
                            </Badge>
                          )}
                        </div>
                        <h3 className="text-lg font-bold text-text-primary">{dom.title}</h3>
                        <p className="text-sm text-text-secondary mt-0.5">{dom.description}</p>
                      </div>
                      {isDomOpen ? (
                        <ChevronDown className="w-5 h-5 text-text-secondary shrink-0" />
                      ) : (
                        <ChevronRight className="w-5 h-5 text-text-secondary shrink-0" />
                      )}
                    </button>

                    {isDomOpen && (
                      <div className="border-t border-border p-4 sm:p-5 bg-surface-2/40 space-y-3">
                        {(dom.courses || []).map((course) => {
                          const isCourseOpen = expandedCourseId === course.courseId;
                          const statusMeta =
                            course.status === "COMPLETE"
                              ? {
                                  label: "COMPLETE · 10 Levels",
                                  cls: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/30",
                                }
                              : course.status === "CURATED_STARTER"
                                ? {
                                    label: course.contentStatus || "STARTER CONTENT",
                                    cls: "bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/30",
                                  }
                                : course.status === "NOT_AVAILABLE"
                                  ? {
                                      label: "NOT AVAILABLE",
                                      cls: "bg-surface-2 text-text-muted border-border",
                                    }
                                  : {
                                      label: course.contentStatus || "IN PROGRESS",
                                      cls: "bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25",
                                    };

                          return (
                            <div
                              key={course.courseId}
                              className="bg-surface rounded-xl border border-border overflow-hidden"
                            >
                              <div className="w-full p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-surface-2/50 transition-colors">
                                <button
                                  type="button"
                                  onClick={() => setExpandedCourseId(isCourseOpen ? null : course.courseId)}
                                  className="text-left flex-1 space-y-1 cursor-pointer"
                                >
                                  <div className="flex flex-wrap items-center gap-2">
                                    <Badge className={statusMeta.cls}>{statusMeta.label}</Badge>
                                    {course.level && (
                                      <span className="text-xs text-text-muted">{course.level}</span>
                                    )}
                                  </div>
                                  <h4 className="font-bold text-text-primary">{course.title}</h4>
                                  <p className="text-xs text-text-secondary">{course.summary}</p>
                                </button>
                                <div className="flex items-center gap-2.5 shrink-0">
                                  <Button
                                    size="xs"
                                    variant="outline"
                                    onClick={(e) => { e.stopPropagation(); setOverviewCourse(course); }}
                                  >
                                    Overview
                                  </Button>
                                  {course.modules?.length > 0 && (
                                    <Button
                                      size="xs"
                                      variant={course.enrolled ? "outline" : "primary"}
                                      onClick={(e) => handleEnrollCourse(course.courseId, e)}
                                    >
                                      {course.enrolled ? "Enrolled" : "Enroll"}
                                    </Button>
                                  )}
                                  {course.totalTopics > 0 && (
                                    <span className="text-xs font-bold text-primary-600 dark:text-primary-400">
                                      {course.completedTopics}/{course.totalTopics} ({course.completionPercentage}%)
                                    </span>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => setExpandedCourseId(isCourseOpen ? null : course.courseId)}
                                    aria-label="Toggle course modules"
                                    className="p-1 cursor-pointer"
                                  >
                                    {isCourseOpen ? (
                                      <ChevronDown className="w-4 h-4 text-text-secondary" />
                                    ) : (
                                      <ChevronRight className="w-4 h-4 text-text-secondary" />
                                    )}
                                  </button>
                                </div>
                              </div>

                              {isCourseOpen && (
                                <div className="border-t border-border p-4 bg-bg-base/40 space-y-3">
                                  {course.modules && course.modules.length > 0 ? (
                                    course.modules.map((mod) => (
                                      <div
                                        key={mod.moduleId}
                                        className="rounded-lg border border-border bg-surface p-3.5 space-y-2.5"
                                      >
                                        <div className="flex flex-wrap items-center justify-between gap-2">
                                          <div>
                                            <span className="text-[11px] font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
                                              {mod.levelTag || "Module"}
                                            </span>
                                            <h5 className="text-sm font-bold text-text-primary">{mod.title}</h5>
                                            {mod.description && (
                                              <p className="text-xs text-text-secondary">{mod.description}</p>
                                            )}
                                          </div>
                                          <span className="text-xs text-text-muted">
                                            {mod.completedCount}/{mod.totalCount} done
                                          </span>
                                        </div>

                                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                                          {(mod.topics || []).map((t) => (
                                            <button
                                              key={t.topicId}
                                              type="button"
                                              onClick={() => handleStartLesson(t.topicId)}
                                              className="flex items-center justify-between p-2.5 rounded-lg border border-border bg-surface-2/50 hover:border-primary-500/60 text-left transition-colors cursor-pointer"
                                            >
                                              <div className="min-w-0 pr-2">
                                                <div className="flex items-center gap-1.5">
                                                  {t.completed && (
                                                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" />
                                                  )}
                                                  <span className="text-xs sm:text-sm font-medium text-text-primary truncate">
                                                    {t.title}
                                                  </span>
                                                </div>
                                                <span className="text-[11px] text-text-muted">
                                                  {t.difficulty} • {t.duration}
                                                </span>
                                              </div>
                                              <ChevronRight className="w-4 h-4 text-text-secondary shrink-0" />
                                            </button>
                                          ))}
                                        </div>
                                      </div>
                                    ))
                                  ) : (
                                    <p className="text-xs text-text-muted italic">
                                      Curriculum structure registered. Full interactive lessons for this course are marked "In Authoring" and will appear here as modules are completed.
                                    </p>
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })
          ) : (
            <EmptyState
              title="Full-domain catalog loading"
              description="Switch to Learning Paths or Standalone Lessons to continue studying."
            />
          )}
        </div>
      )}

      {/* Tab 1: Interactive Visual & Structured Roadmaps */}
      {activeTab === "paths" && (
        <div>
          {loading ? (
            <LoadingState />
          ) : filteredPaths.length > 0 ? (
            <VisualRoadmapGraph
              paths={filteredPaths}
              onSelectTopic={handleStartLesson}
              onNavigateRoute={handleEcosystemRoute}
            />
          ) : (
            <EmptyState
              title="No matching roadmaps"
              description="Try clearing the search query or selecting All categories."
            />
          )}
        </div>
      )}

      {/* Tab 2: Standalone Lessons Grid */}
      {activeTab === "lessons" && (
        <div>
          {loading ? (
            <LoadingState />
          ) : filteredStandaloneTopics.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {filteredStandaloneTopics.map((item) => (
                <div
                  key={item.topicId}
                  className="bg-surface rounded-xl shadow-soft border border-border p-4 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-xs font-semibold text-primary-600 dark:text-primary-400">
                        {item.category}
                      </span>
                      {getDifficultyBadge(item.difficulty)}
                    </div>
                    <h3 className="text-base font-bold text-text-primary mb-1">{item.title}</h3>
                    <p className="text-xs text-text-secondary mb-3 line-clamp-2">{item.summary}</p>
                  </div>
                  <div className="space-y-2.5 pt-2 border-t border-border/60">
                    <div className="flex items-center justify-between text-xs text-text-muted">
                      <span>{item.duration || "30 mins"}</span>
                      {getStatusBadge(item.topicId)}
                    </div>
                    <Button
                      variant="outline"
                      onClick={() => handleStartLesson(item.topicId)}
                      className="w-full justify-center"
                    >
                      Open Lesson
                      <ChevronRight className="ml-1 h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No standalone lessons match your filter"
              description="Reset your search or category filter to browse all curriculum topics."
            />
          )}
        </div>
      )}

      {/* Tab 3: Flashcards */}
      {activeTab === "flashcards" && (
        <div id="panel-flashcards" role="tabpanel" aria-labelledby="tab-flashcards" className="mt-2">
          <FlashcardDeck />
        </div>
      )}
    </div>
  );
}
