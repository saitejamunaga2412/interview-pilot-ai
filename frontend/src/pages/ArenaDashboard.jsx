import React, { useState, useEffect, useMemo, useRef } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { codingService } from '../services/codingService';
import { LoadingState, ErrorState, EmptyState } from '../components/ui/States';
import { Skeleton } from '../components/ui/Skeleton';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import PageHeader from '../components/ui/PageHeader';
import {
  Code2,
  Target,
  CheckCircle2,
  ChevronRight,
  Zap,
  BookOpen,
  Search,
  Layers,
  Building2,
  SlidersHorizontal,
  Sparkles,
  ArrowRight,
  X,
  FileCode2,
  Cpu,
  Trophy,
  Check
} from 'lucide-react';

const DIFFICULTY_CONFIG = {
  easy: { label: 'Easy', variant: 'success', border: 'border-emerald-500/30', bg: 'bg-emerald-500/10' },
  medium: { label: 'Medium', variant: 'warning', border: 'border-amber-500/30', bg: 'bg-amber-500/10' },
  hard: { label: 'Hard', variant: 'error', border: 'border-rose-500/30', bg: 'bg-rose-500/10' },
};

export default function ArenaDashboard() {
  const navigate = useNavigate();
  const location = useLocation();
  const searchParams = new URLSearchParams(location.search);
  const problemParam = searchParams.get('problem');
  const searchInputRef = useRef(null);

  useEffect(() => {
    if (problemParam) {
      navigate(`/arena/${encodeURIComponent(problemParam)}`, { replace: true });
    }
  }, [problemParam, navigate]);

  const [patterns, setPatterns] = useState([]);
  const [problems, setProblems] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filter & Search States
  const [activeTab, setActiveTab] = useState('problems'); // 'problems' | 'patterns'
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDifficulty, setSelectedDifficulty] = useState('all');
  const [selectedStatus, setSelectedStatus] = useState('all'); // 'all' | 'solved' | 'unsolved'
  const [selectedPattern, setSelectedPattern] = useState('all');
  const [selectedCompany, setSelectedCompany] = useState('all');

  // Keyboard shortcut '/' to focus search
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (
        e.key === '/' &&
        !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName) &&
        !document.activeElement?.isContentEditable
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  useEffect(() => {
    let isMounted = true;
    const fetchArenaData = async () => {
      try {
        setLoading(true);
        setError(null);
        const [patternsRes, problemsRes, subsRes] = await Promise.all([
          codingService.getPatterns().catch(() => []),
          codingService.getProblems().catch(() => []),
          codingService.getSubmissions().catch(() => ({ data: { submissions: [] } }))
        ]);

        if (!isMounted) return;

        // Normalize patterns
        let fetchedPatterns = [];
        if (Array.isArray(patternsRes)) fetchedPatterns = patternsRes;
        else if (Array.isArray(patternsRes?.data)) fetchedPatterns = patternsRes.data;
        else if (Array.isArray(patternsRes?.data?.patterns)) fetchedPatterns = patternsRes.data.patterns;
        else if (Array.isArray(patternsRes?.patterns)) fetchedPatterns = patternsRes.patterns;
        setPatterns(fetchedPatterns);

        // Normalize problems
        let fetchedProblems = [];
        if (Array.isArray(problemsRes)) fetchedProblems = problemsRes;
        else if (Array.isArray(problemsRes?.data)) fetchedProblems = problemsRes.data;
        else if (Array.isArray(problemsRes?.data?.questions)) fetchedProblems = problemsRes.data.questions;
        else if (Array.isArray(problemsRes?.questions)) fetchedProblems = problemsRes.questions;
        setProblems(fetchedProblems);

        // Normalize submissions
        const rawSubs = subsRes?.data?.submissions || subsRes?.submissions || [];
        setSubmissions(Array.isArray(rawSubs) ? rawSubs : []);
      } catch (err) {
        if (isMounted) {
          setError(err.response?.data?.message || err.message || 'Failed to load Coding Arena data.');
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchArenaData();
    return () => { isMounted = false; };
  }, []);

  // Compute set of solved problem IDs
  const solvedProblemIds = useMemo(() => {
    const set = new Set();
    submissions.forEach(s => {
      if (s.status === 'Accepted' && s.problemId) {
        set.add(String(s.problemId));
      }
    });
    return set;
  }, [submissions]);

  // Pattern map for quick lookup
  const patternMap = useMemo(() => {
    const map = {};
    patterns.forEach(p => {
      const id = String(p._id || p.id);
      map[id] = p.name;
    });
    return map;
  }, [patterns]);

  // Distinct company tags across all problems
  const availableCompanies = useMemo(() => {
    const companiesSet = new Set();
    problems.forEach(p => {
      if (Array.isArray(p.companyTags)) {
        p.companyTags.forEach(c => companiesSet.add(c));
      }
    });
    return Array.from(companiesSet).sort();
  }, [problems]);

  // Filtered problems list
  const filteredProblems = useMemo(() => {
    return problems.filter(p => {
      const probId = String(p._id);
      const isSolved = solvedProblemIds.has(probId);

      // Status filter
      if (selectedStatus === 'solved' && !isSolved) return false;
      if (selectedStatus === 'unsolved' && isSolved) return false;

      // Difficulty filter
      if (selectedDifficulty !== 'all') {
        const pDiff = (p.difficulty || '').toLowerCase();
        if (pDiff !== selectedDifficulty.toLowerCase()) return false;
      }

      // Pattern filter
      if (selectedPattern !== 'all') {
        const patternId = String(p.pattern?._id || p.pattern || '');
        if (patternId !== selectedPattern) return false;
      }

      // Company filter
      if (selectedCompany !== 'all') {
        if (!Array.isArray(p.companyTags) || !p.companyTags.includes(selectedCompany)) {
          return false;
        }
      }

      // Search query
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase().trim();
        const titleMatch = (p.title || '').toLowerCase().includes(query);
        const descMatch = (p.questionText || '').toLowerCase().includes(query);
        const skillMatch = Array.isArray(p.skills) && p.skills.some(s => s.toLowerCase().includes(query));
        const companyMatch = Array.isArray(p.companyTags) && p.companyTags.some(c => c.toLowerCase().includes(query));
        if (!titleMatch && !descMatch && !skillMatch && !companyMatch) return false;
      }

      return true;
    });
  }, [problems, selectedDifficulty, selectedStatus, selectedPattern, selectedCompany, searchQuery, solvedProblemIds]);

  const hasActiveFilters = searchQuery.trim() !== '' || selectedDifficulty !== 'all' || selectedStatus !== 'all' || selectedPattern !== 'all' || selectedCompany !== 'all';

  const resetFilters = () => {
    setSearchQuery('');
    setSelectedDifficulty('all');
    setSelectedStatus('all');
    setSelectedPattern('all');
    setSelectedCompany('all');
  };

  const solvedCount = problems.filter(p => solvedProblemIds.has(String(p._id))).length;
  const progressPercent = problems.length > 0 ? Math.round((solvedCount / problems.length) * 100) : 0;

  if (error) {
    return (
      <div className="py-6">
        <ErrorState
          title="Unable to load Coding Arena"
          message={error}
          onRetry={() => window.location.reload()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-12 animate-fade-in">
      {/* 1. Header with Title & Quick Links */}
      <PageHeader
        title="Coding Arena"
        subtitle="Practice curated algorithmic problems, master placement patterns, and write production-ready code."
        icon={Code2}
        badge="Placement Practice"
        actions={
          <div className="flex items-center gap-2">
            <Link to="/learning">
              <Button variant="outline" size="sm" className="gap-1.5 text-xs">
                <BookOpen className="w-3.5 h-3.5" /> Learning Hub
              </Button>
            </Link>
            <Link to="/mistakes">
              <Button variant="ghost" size="sm" className="gap-1.5 text-xs">
                <Target className="w-3.5 h-3.5" /> Mistake Book
              </Button>
            </Link>
          </div>
        }
      />

      {/* 2. Truthful Operational Stats Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="metric-card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-label">Challenges</span>
            <div className="w-8 h-8 rounded-lg bg-primary-500/10 flex items-center justify-center text-primary-500">
              <FileCode2 className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-text-primary">
            {loading ? <Skeleton className="h-7 w-12" /> : problems.length}
          </div>
          <p className="text-xs text-text-muted mt-1">Curated placement problems</p>
        </div>

        <div className="metric-card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-label">Solved by You</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-500/10 flex items-center justify-center text-emerald-500">
              <Trophy className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-text-primary">
            {loading ? <Skeleton className="h-7 w-12" /> : `${solvedCount} / ${problems.length}`}
          </div>
          <p className="text-xs text-text-muted mt-1">{progressPercent}% completion rate</p>
        </div>

        <div className="metric-card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-label">Algorithmic Patterns</span>
            <div className="w-8 h-8 rounded-lg bg-warning-500/10 flex items-center justify-center text-warning-500">
              <Zap className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-text-primary">
            {loading ? <Skeleton className="h-7 w-12" /> : patterns.length}
          </div>
          <p className="text-xs text-text-muted mt-1">Core interview patterns</p>
        </div>

        <div className="metric-card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-label">Execution Engine</span>
            <div className="w-8 h-8 rounded-lg bg-purple-500/10 flex items-center justify-center text-purple-500">
              <Cpu className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold text-text-primary">
            4 <span className="text-xs font-medium text-text-muted font-mono">LANGS</span>
          </div>
          <p className="text-xs text-text-muted mt-1">JS, Python, Java, C++</p>
        </div>
      </div>

      {/* 3. Navigation Tabs: Problems vs Patterns */}
      <div className="flex items-center justify-between border-b border-border pb-px">
        <div className="flex gap-2">
          <button
            onClick={() => setActiveTab('problems')}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 transition-all cursor-pointer ${
              activeTab === 'problems'
                ? 'border-primary-600 text-primary-600 dark:text-primary-400 bg-surface/50 rounded-t-lg'
                : 'border-transparent text-text-muted hover:text-text-primary hover:border-border'
            }`}
          >
            <Code2 className="w-4 h-4" />
            <span>Practice Problems</span>
            <span className={`text-xs px-2 py-0.5 rounded-full font-mono ${
              activeTab === 'problems' ? 'bg-primary-500/10 text-primary-600 dark:text-primary-400 font-bold' : 'bg-surface-hover text-text-muted'
            }`}>
              {problems.length}
            </span>
          </button>

          <button
            onClick={() => setActiveTab('patterns')}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 transition-all cursor-pointer ${
              activeTab === 'patterns'
                ? 'border-primary-600 text-primary-600 dark:text-primary-400 bg-surface/50 rounded-t-lg'
                : 'border-transparent text-text-muted hover:text-text-primary hover:border-border'
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>Learning Patterns</span>
            <span className={`text-xs px-2 py-0.5 rounded-full font-mono ${
              activeTab === 'patterns' ? 'bg-primary-500/10 text-primary-600 dark:text-primary-400 font-bold' : 'bg-surface-hover text-text-muted'
            }`}>
              {patterns.length}
            </span>
          </button>
        </div>

        <div className="hidden sm:flex items-center text-xs text-text-muted">
          Showing {activeTab === 'problems' ? filteredProblems.length : patterns.length} items
        </div>
      </div>

      {/* 4. Problems Tab Content */}
      {activeTab === 'problems' && (
        <div className="space-y-4">
          {/* Search and Filters Bar */}
          <div className="card-base p-4 flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
            {/* Search Input with Shortcut / */}
            <div className="relative flex-1 min-w-[240px]">
              <Search className="w-4 h-4 text-text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                ref={searchInputRef}
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search problem title, skills, tags... (Press / to focus)"
                className="input-base pl-9 pr-14 text-xs sm:text-sm h-10"
              />
              <div className="absolute right-2.5 top-1/2 -translate-y-1/2 flex items-center gap-1">
                {searchQuery ? (
                  <button
                    onClick={() => setSearchQuery('')}
                    className="text-text-muted hover:text-text-primary p-0.5"
                    aria-label="Clear search"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <kbd className="hidden sm:inline-flex text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-2 border border-border text-text-muted pointer-events-none">
                    /
                  </kbd>
                )}
              </div>
            </div>

            {/* Filter Pills */}
            <div className="flex flex-wrap items-center gap-2">
              {/* Status filter: All / Solved / Unsolved */}
              <div className="flex items-center gap-1 bg-surface-2 p-1 rounded-lg border border-border">
                {[
                  { id: 'all', label: 'All' },
                  { id: 'solved', label: 'Solved' },
                  { id: 'unsolved', label: 'Unsolved' }
                ].map((st) => (
                  <button
                    key={st.id}
                    onClick={() => setSelectedStatus(st.id)}
                    className={`px-2.5 py-1 text-xs font-medium rounded-md transition-all cursor-pointer ${
                      selectedStatus === st.id
                        ? 'bg-surface text-text-primary shadow-xs font-semibold'
                        : 'text-text-muted hover:text-text-primary'
                    }`}
                  >
                    {st.label}
                  </button>
                ))}
              </div>

              {/* Difficulty selector */}
              <div className="flex items-center gap-1 bg-surface-2 p-1 rounded-lg border border-border">
                {['all', 'Easy', 'Medium', 'Hard'].map((diff) => (
                  <button
                    key={diff}
                    onClick={() => setSelectedDifficulty(diff)}
                    className={`px-2.5 py-1 text-xs font-medium rounded-md transition-all cursor-pointer ${
                      selectedDifficulty.toLowerCase() === diff.toLowerCase()
                        ? 'bg-surface text-text-primary shadow-xs font-semibold'
                        : 'text-text-muted hover:text-text-primary'
                    }`}
                  >
                    {diff === 'all' ? 'All Diff' : diff}
                  </button>
                ))}
              </div>

              {/* Pattern filter dropdown */}
              {patterns.length > 0 && (
                <select
                  value={selectedPattern}
                  onChange={(e) => setSelectedPattern(e.target.value)}
                  className="input-base h-9 text-xs py-1 px-2.5 rounded-lg border-border bg-surface text-text-primary max-w-[150px] truncate"
                >
                  <option value="all">All Patterns</option>
                  {patterns.map(p => (
                    <option key={p._id} value={p._id}>{p.name}</option>
                  ))}
                </select>
              )}

              {/* Company filter dropdown */}
              {availableCompanies.length > 0 && (
                <select
                  value={selectedCompany}
                  onChange={(e) => setSelectedCompany(e.target.value)}
                  className="input-base h-9 text-xs py-1 px-2.5 rounded-lg border-border bg-surface text-text-primary max-w-[130px] truncate"
                >
                  <option value="all">All Companies</option>
                  {availableCompanies.map(c => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              )}

              {/* Reset filter button */}
              {hasActiveFilters && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={resetFilters}
                  className="text-xs gap-1 text-text-muted hover:text-text-primary h-9 px-2"
                >
                  <X className="w-3.5 h-3.5" /> Reset
                </Button>
              )}
            </div>
          </div>

          {/* Problem Cards List */}
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map(i => (
                <div key={i} className="card-base p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <Skeleton className="h-5 w-1/3 rounded" />
                    <Skeleton className="h-5 w-16 rounded-full" />
                  </div>
                  <Skeleton className="h-4 w-3/4 rounded" />
                  <div className="flex gap-2">
                    <Skeleton className="h-4 w-20 rounded" />
                    <Skeleton className="h-4 w-20 rounded" />
                  </div>
                </div>
              ))}
            </div>
          ) : filteredProblems.length === 0 ? (
            <EmptyState
              title={hasActiveFilters ? "No matching problems" : "No coding challenges available"}
              description={
                hasActiveFilters
                  ? "Try clearing your search query or adjusting your filters to find challenges."
                  : "Curated coding challenges are currently being updated in the placement catalog."
              }
              action={
                hasActiveFilters ? (
                  <Button variant="outline" size="sm" onClick={resetFilters}>
                    Clear Filters
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="space-y-3">
              {filteredProblems.map((prob) => {
                const diffKey = (prob.difficulty || 'easy').toLowerCase();
                const diffConf = DIFFICULTY_CONFIG[diffKey] || DIFFICULTY_CONFIG.easy;
                const patternId = String(prob.pattern?._id || prob.pattern || '');
                const patternName = patternMap[patternId] || (prob.pattern && prob.pattern.name) || null;
                const isSolved = solvedProblemIds.has(String(prob._id));

                return (
                  <div
                    key={prob._id}
                    className="card-interactive p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 group"
                    onClick={() => navigate(`/arena/${prob._id}`)}
                  >
                    <div className="flex-1 space-y-2 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-base text-text-primary group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                          {prob.title}
                        </span>

                        <Badge variant={diffConf.variant} pill className="text-xs font-semibold">
                          {prob.difficulty || 'Easy'}
                        </Badge>

                        {isSolved && (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30">
                            <CheckCircle2 className="w-3 h-3" />
                            Solved
                          </span>
                        )}

                        {patternName && (
                          <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-md bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/20">
                            <Zap className="w-3 h-3" />
                            {patternName}
                          </span>
                        )}
                      </div>

                      <p className="text-xs sm:text-sm text-text-secondary line-clamp-2 leading-relaxed">
                        {prob.questionText || prob.description || 'Master algorithmic pattern and edge case management.'}
                      </p>

                      {/* Meta Tags: Skills & Companies */}
                      <div className="flex flex-wrap items-center gap-1.5 pt-1">
                        {Array.isArray(prob.skills) && prob.skills.slice(0, 3).map((skill, sIdx) => (
                          <span
                            key={sIdx}
                            className="text-[11px] font-mono px-2 py-0.5 rounded bg-surface-2 text-text-secondary border border-border"
                          >
                            {skill}
                          </span>
                        ))}

                        {Array.isArray(prob.companyTags) && prob.companyTags.slice(0, 3).map((comp, cIdx) => (
                          <span
                            key={cIdx}
                            className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-purple-500/10 text-purple-700 dark:text-purple-300 border border-purple-500/20"
                          >
                            <Building2 className="w-2.5 h-2.5" />
                            {comp}
                          </span>
                        ))}
                      </div>
                    </div>

                    {/* Action Button */}
                    <div className="shrink-0 flex items-center justify-end pt-2 md:pt-0 border-t md:border-t-0 border-border">
                      <Button
                        variant={isSolved ? "outline" : "primary"}
                        size="sm"
                        className="gap-1.5 text-xs font-semibold group-hover:shadow-glow transition-all w-full md:w-auto"
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/arena/${prob._id}`);
                        }}
                      >
                        <span>{isSolved ? "Practice Again" : "Solve Challenge"}</span>
                        <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* 5. Patterns Tab Content */}
      {activeTab === 'patterns' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="heading-section flex items-center gap-2">
                <Zap className="w-4 h-4 text-warning-500" />
                Algorithmic Patterns
              </h2>
              <p className="text-xs text-text-muted mt-0.5">
                Understand common DSA problem patterns to recognize optimal solutions instantly.
              </p>
            </div>
          </div>

          {loading ? (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {[1, 2, 3].map(i => (
                <Skeleton key={i} className="h-44 rounded-xl" />
              ))}
            </div>
          ) : patterns.length === 0 ? (
            <EmptyState
              title="No patterns loaded yet"
              description="Pattern catalogs are being mapped to live interview questions."
            />
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {patterns.map((pattern) => {
                const associatedCount = problems.filter(
                  p => String(p.pattern?._id || p.pattern || '') === String(pattern._id)
                ).length;

                return (
                  <div
                    key={pattern._id}
                    className="card-interactive flex flex-col h-full p-5 group"
                    onClick={() => {
                      setSelectedPattern(String(pattern._id));
                      setActiveTab('problems');
                    }}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <h3 className="text-base font-semibold text-text-primary group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                        {pattern.name}
                      </h3>
                      <Badge variant="secondary" pill className="text-xs">
                        Pattern
                      </Badge>
                    </div>

                    <p className="text-xs sm:text-sm text-text-secondary line-clamp-3 mb-4 flex-1">
                      {pattern.description}
                    </p>

                    {pattern.recognitionTips?.length > 0 && (
                      <div className="mb-4 bg-surface-2 p-2.5 rounded-lg border border-border">
                        <span className="text-[10px] uppercase font-mono font-bold text-text-muted block mb-1">
                          Key Signatures:
                        </span>
                        <div className="flex flex-wrap gap-1">
                          {pattern.recognitionTips.slice(0, 2).map((tip, tIdx) => (
                            <span key={tIdx} className="text-[11px] text-text-secondary">
                              • {tip}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="flex items-center justify-between pt-3 border-t border-border mt-auto">
                      <span className="text-xs font-medium text-text-muted">
                        {associatedCount} {associatedCount === 1 ? 'problem' : 'problems'}
                      </span>
                      <span className="flex items-center gap-1 text-xs font-semibold text-primary-600 dark:text-primary-400 group-hover:translate-x-0.5 transition-transform">
                        Practice <ChevronRight className="w-3.5 h-3.5" />
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
