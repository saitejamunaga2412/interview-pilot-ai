import React, { useState, useEffect, useMemo } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import {
  Calculator, Brain, BookOpen, Rocket, Trophy, CheckCircle2,
  AlertTriangle, ArrowRight, Search, SlidersHorizontal, Building2,
  Flame, Calendar, RotateCcw, ShieldCheck, Target, Sparkles, Filter,
  Layers, Check, X, ChevronRight, Activity, Zap
} from 'lucide-react';
import API from '../services/api';
import TargetSelectionModal from '../components/aptitude/TargetSelectionModal';
import ExamSimulationModal from '../components/aptitude/ExamSimulationModal';
import { LoadingState, EmptyState } from '../components/ui/States';
import { TopicCard } from '../components/practice';
import { cn } from '../utils/cn';

export default function Aptitude() {
  const navigate = useNavigate();
  const location = useLocation();

  // Route-aware domain detection
  const isReasoning = location.pathname.startsWith('/reasoning');
  const currentDomain = isReasoning ? 'Reasoning' : 'Aptitude';

  const [hubView, setHubView] = useState('topics'); // 'topics' | 'mistakes' | 'roadmap'
  const [activeCategory, setActiveCategory] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all'); // 'all' | 'in_progress' | 'mastered' | 'needs_revision'
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);

  const [aptitudeTopics, setAptitudeTopics] = useState([]);
  const [reasoningTopics, setReasoningTopics] = useState([]);
  const [aptitudeProgress, setAptitudeProgress] = useState(null);
  const [reasoningProgress, setReasoningProgress] = useState(null);
  const [activeTarget, setActiveTarget] = useState(null);

  // Mistake Notebook & Roadmap State
  const [mistakes, setMistakes] = useState([]);
  const [todaysRevisionQueue, setTodaysRevisionQueue] = useState(null);
  const [roadmapData, setRoadmapData] = useState(null);

  // Modals
  const [isTargetModalOpen, setIsTargetModalOpen] = useState(false);
  const [isSimulationModalOpen, setIsSimulationModalOpen] = useState(false);

  useEffect(() => {
    fetchHubData();
  }, [currentDomain]);

  const fetchHubData = async () => {
    setLoading(true);
    try {
      const [aptRes, rsnRes, aptProg, rsnProg, targetRes, mistakesRes, revisionRes, roadmapRes] = await Promise.all([
        API.get('/aptitude/topics').catch(() => ({ data: { data: [] } })),
        API.get('/reasoning/topics').catch(() => ({ data: { data: [] } })),
        API.get('/aptitude/progress').catch(() => ({ data: { data: null } })),
        API.get('/reasoning/progress').catch(() => ({ data: { data: null } })),
        API.get('/exam-patterns/targets/active').catch(() => ({ data: { data: null } })),
        API.get('/aptitude/mistakes').catch(() => ({ data: { data: [] } })),
        API.get('/aptitude/mistakes/today').catch(() => ({ data: { data: null } })),
        API.get('/aptitude/roadmap').catch(() => ({ data: { data: null } }))
      ]);

      setAptitudeTopics(aptRes.data?.data || aptRes.data || []);
      setReasoningTopics(rsnRes.data?.data || rsnRes.data || []);
      setAptitudeProgress(aptProg.data?.data || aptProg.data || null);
      setReasoningProgress(rsnProg.data?.data || rsnProg.data || null);
      setActiveTarget(targetRes.data?.data || targetRes.data || null);
      setMistakes(mistakesRes.data?.data || mistakesRes.data || []);
      setTodaysRevisionQueue(revisionRes.data?.data || revisionRes.data || null);
      setRoadmapData(roadmapRes.data?.data || roadmapRes.data || null);
    } catch (err) {
      console.error('Failed to load practice hub data', err);
    } finally {
      setLoading(false);
    }
  };

  const handleReviewMistake = async (mistakeId, isCorrect) => {
    try {
      await API.post(`/aptitude/mistakes/${mistakeId}/review`, { isCorrect });
      fetchHubData();
    } catch (err) {
      console.error('Error updating mistake review', err);
    }
  };

  // Select topics for the active domain
  const rawDomainTopics = isReasoning ? reasoningTopics : aptitudeTopics;
  const domainTopics = useMemo(() => {
    return (Array.isArray(rawDomainTopics) ? rawDomainTopics : []).map(t => ({
      ...t,
      domainType: currentDomain
    }));
  }, [rawDomainTopics, currentDomain]);

  // Dynamic Category filters based on active domain
  const categoryFilters = useMemo(() => {
    if (isReasoning) {
      return [
        { id: 'all', label: 'All Reasoning', count: domainTopics.length },
        { id: 'series', label: 'Series & Codes', count: domainTopics.filter(t => t.topicId.includes('series') || t.topicId.includes('coding')).length },
        { id: 'relations', label: 'Logic & Relations', count: domainTopics.filter(t => t.topicId.includes('blood') || t.topicId.includes('syllogism') || t.topicId.includes('statement')).length },
        { id: 'puzzles', label: 'Puzzles & Orders', count: domainTopics.filter(t => t.topicId.includes('puzzle') || t.topicId.includes('seating') || t.topicId.includes('direction')).length }
      ];
    }
    return [
      { id: 'all', label: 'All Quantitative', count: domainTopics.length },
      { id: 'arithmetic', label: 'Arithmetic & Rates', count: domainTopics.filter(t => t.topicId.includes('percentage') || t.topicId.includes('profit') || t.topicId.includes('work') || t.topicId.includes('train')).length },
      { id: 'numbers', label: 'Numbers & Ratios', count: domainTopics.filter(t => t.topicId.includes('number') || t.topicId.includes('ratio') || t.topicId.includes('average')).length },
      { id: 'data', label: 'Data Interpretation', count: domainTopics.filter(t => t.subCategory === 'Data Interpretation' || t.topicId.includes('data')).length }
    ];
  }, [isReasoning, domainTopics]);

  // Filtered topics
  const filteredTopics = useMemo(() => {
    return domainTopics.filter(t => {
      // 1. Search Query
      const query = searchQuery.toLowerCase().trim();
      const matchesSearch = !query ||
        (t.title || '').toLowerCase().includes(query) ||
        (t.subCategory || '').toLowerCase().includes(query) ||
        (t.placementImportance || '').toLowerCase().includes(query) ||
        (t.conceptTags || []).some(c => c.toLowerCase().includes(query));

      if (!matchesSearch) return false;

      // 2. Category Filter
      if (activeCategory !== 'all') {
        if (isReasoning) {
          if (activeCategory === 'series' && !(t.topicId.includes('series') || t.topicId.includes('coding'))) return false;
          if (activeCategory === 'relations' && !(t.topicId.includes('blood') || t.topicId.includes('syllogism') || t.topicId.includes('statement'))) return false;
          if (activeCategory === 'puzzles' && !(t.topicId.includes('puzzle') || t.topicId.includes('seating') || t.topicId.includes('direction'))) return false;
        } else {
          if (activeCategory === 'arithmetic' && !(t.topicId.includes('percentage') || t.topicId.includes('profit') || t.topicId.includes('work') || t.topicId.includes('train'))) return false;
          if (activeCategory === 'numbers' && !(t.topicId.includes('number') || t.topicId.includes('ratio') || t.topicId.includes('average'))) return false;
          if (activeCategory === 'data' && !(t.subCategory === 'Data Interpretation' || t.topicId.includes('data'))) return false;
        }
      }

      // 3. Status / Mastery Filter
      if (statusFilter !== 'all') {
        const mastery = t.progress?.masteryPercentage || 0;
        const status = t.progress?.status || 'Not Started';
        if (statusFilter === 'mastered' && mastery < 80 && status !== 'Mastered') return false;
        if (statusFilter === 'in_progress' && (mastery === 0 || mastery >= 80)) return false;
        if (statusFilter === 'needs_revision' && status !== 'Needs Revision' && mastery < 50 && mastery > 0) return false;
      }

      return true;
    });
  }, [domainTopics, searchQuery, activeCategory, statusFilter, isReasoning]);

  // Actual progress data (grounded in backend without hardcoded fake metrics)
  const activeProgress = isReasoning ? reasoningProgress : aptitudeProgress;
  const accuracy = activeProgress?.overallAccuracy ?? (activeProgress?.accuracy ?? 0);
  const streakDays = activeProgress?.streakDays ?? 0;
  const totalSolved = activeProgress?.totalSolved ?? (activeProgress?.solvedQuestions?.length ?? 0);
  const targetReadiness = activeTarget?.targetReadinessScore || 0;

  // Weak concept or recommended practice topic
  const recommendedTopic = useMemo(() => {
    return domainTopics.find(t => t.progress?.status === 'Needs Revision') ||
           domainTopics.find(t => t.progress?.masteryPercentage > 0 && t.progress?.masteryPercentage < 60) ||
           domainTopics[0] || null;
  }, [domainTopics]);

  const handleStartPractice = () => {
    if (recommendedTopic) {
      const route = isReasoning ? `/reasoning/${recommendedTopic.topicId}` : `/aptitude/${recommendedTopic.topicId}`;
      navigate(route);
    }
  };

  return (
    <div className="page-container space-y-6 pb-20">

      {/* ── Top Domain Switcher Tabs ── */}
      <div className="flex items-center justify-between border-b border-border pb-3 flex-wrap gap-3">
        <div className="flex p-1 bg-surface-2 rounded-xl border border-border">
          <Link
            to="/aptitude"
            className={cn(
              'px-4 py-2 rounded-lg text-xs font-bold transition-all flex items-center gap-2',
              !isReasoning
                ? 'bg-primary-600 text-white shadow-xs'
                : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
            )}
          >
            <Calculator className="w-3.5 h-3.5" />
            <span>Quantitative Aptitude</span>
          </Link>

          <Link
            to="/reasoning"
            className={cn(
              'px-4 py-2 rounded-lg text-xs font-bold transition-all flex items-center gap-2',
              isReasoning
                ? 'bg-primary-600 text-white shadow-xs'
                : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
            )}
          >
            <Brain className="w-3.5 h-3.5" />
            <span>Logical Reasoning</span>
          </Link>
        </div>

        {activeTarget && (
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono text-cyan-400 bg-cyan-500/10 border border-cyan-500/20 px-2.5 py-1 rounded-lg flex items-center gap-1.5 font-bold">
              <Building2 className="w-3.5 h-3.5" />
              <span>Target: {activeTarget.targetName || 'Placement Pattern'}</span>
            </span>
          </div>
        )}
      </div>

      {/* ── Header Introduction ── */}
      <div className="space-y-1 text-left">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
          {isReasoning ? 'LOGICAL REASONING PRACTICE' : 'QUANTITATIVE APTITUDE PRACTICE'}
        </h1>
        <p className="text-xs sm:text-sm text-text-secondary max-w-2xl">
          {isReasoning
            ? 'Master series completion, blood relations, deductive syllogisms, and arrangement puzzles with step-by-step verified explanations.'
            : 'Strengthen numerical proficiency, arithmetic speeds, percentage multipliers, and data interpretation with placement-focused problem solving.'}
        </p>
      </div>

      {/* ── Placement Cockpit ── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">

        {/* Left Pane: Target & Mastery */}
        <div className="lg:col-span-7 rounded-2xl border border-border bg-surface p-6 relative overflow-hidden shadow-xs flex flex-col justify-between min-h-[210px]">
          <div className="space-y-2.5 relative z-10">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-mono font-bold text-primary-400 bg-primary-500/10 px-2.5 py-0.5 rounded-full border border-primary-500/20">
                ACTIVE CURRICULUM
              </span>
              {activeTarget?.targetType === 'government' ? (
                <span className="text-[10px] font-mono font-semibold bg-amber-500/10 text-amber-400 px-2.5 py-0.5 rounded-full border border-amber-500/20">
                  Govt Exam Pattern
                </span>
              ) : (
                <span className="text-[10px] font-mono font-semibold bg-cyan-500/10 text-cyan-400 px-2.5 py-0.5 rounded-full border border-cyan-500/20">
                  Campus Placement Pattern
                </span>
              )}
            </div>

            <h2 className="text-xl sm:text-2xl font-extrabold text-text-primary tracking-tight font-display">
              {activeTarget?.targetName || (isReasoning ? 'Cognitive & Analytical Reasoning' : 'Quantitative Assessment')}
            </h2>

            <p className="text-text-secondary text-xs leading-relaxed max-w-xl">
              Target-aware curriculum with previous-year question provenance, formula reference sheets, step-by-step solutions, and exam simulations.
            </p>
          </div>

          <div className="flex items-center justify-between gap-4 pt-4 border-t border-border mt-4 relative z-10">
            <div className="flex items-center gap-3">
              <div className="text-left">
                <span className="text-[10px] text-text-muted uppercase font-mono tracking-wider">TARGET MASTERY</span>
                <p className="text-2xl font-extrabold font-mono text-emerald-400">{targetReadiness}%</p>
              </div>
              <div className="w-24 bg-bg-base h-2 rounded-full overflow-hidden border border-border">
                <div
                  className="bg-emerald-500 h-full rounded-full transition-all duration-500"
                  style={{ width: `${targetReadiness}%` }}
                />
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsSimulationModalOpen(true)}
                className="px-3 py-2 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white text-xs font-bold rounded-xl shadow-xs shadow-emerald-600/20 flex items-center gap-1.5 transition-all active:scale-[0.98] cursor-pointer"
              >
                <Rocket className="w-3.5 h-3.5" />
                <span>Simulate Exam</span>
              </button>

              <button
                type="button"
                onClick={() => setIsTargetModalOpen(true)}
                className="px-3 py-2 rounded-xl text-xs font-semibold text-text-secondary hover:text-text-primary bg-surface-2 hover:bg-surface-hover border border-border transition-colors cursor-pointer"
              >
                Change Target
              </button>
            </div>
          </div>
        </div>

        {/* Right Pane: Today's Focus & Actual Progress */}
        <div className="lg:col-span-5 rounded-2xl border border-border bg-surface-2 p-6 flex flex-col justify-between min-h-[210px] shadow-xs">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-mono font-bold text-cyan-400 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5" />
                <span>DAILY ACTION FOCUS</span>
              </span>
              <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-bold">
                {isReasoning ? 'Logic Sprint' : 'Quant Sprint'}
              </span>
            </div>

            <div>
              <span className="text-[10px] font-mono text-text-muted uppercase">Recommended Topic</span>
              <h3 className="text-base sm:text-lg font-bold text-text-primary font-display mt-0.5 line-clamp-1">
                {recommendedTopic?.title || (isReasoning ? 'Number Series' : 'Percentages')}
              </h3>
            </div>

            {/* Real Metrics Grid */}
            <div className="grid grid-cols-3 gap-2 py-1 text-center font-mono">
              <div className="p-2 rounded-xl bg-surface border border-border">
                <span className="text-[9px] text-text-muted block">Accuracy</span>
                <span className="text-xs font-bold text-emerald-400">{accuracy}%</span>
              </div>
              <div className="p-2 rounded-xl bg-surface border border-border">
                <span className="text-[9px] text-text-muted block">Streak</span>
                <span className="text-xs font-bold text-amber-400">{streakDays} Days</span>
              </div>
              <div className="p-2 rounded-xl bg-surface border border-border">
                <span className="text-[9px] text-text-muted block">Solved</span>
                <span className="text-xs font-bold text-primary-300">{totalSolved}</span>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleStartPractice}
            disabled={!recommendedTopic}
            className="w-full mt-4 py-2.5 bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold rounded-xl shadow-xs shadow-primary-600/20 flex items-center justify-center gap-2 active:scale-[0.98] transition-all cursor-pointer"
          >
            <span>START PRACTICE NOW</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

      </div>

      {/* ── Section 2: Hub View Segmented Tabs ── */}
      <div className="flex gap-2 p-1.5 bg-surface rounded-xl border border-border shadow-xs overflow-x-auto no-scrollbar">
        <button
          type="button"
          onClick={() => setHubView('topics')}
          className={cn(
            'flex-1 py-2 px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            hubView === 'topics'
              ? 'bg-primary-600 text-white shadow-xs'
              : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
          )}
        >
          <BookOpen className="w-4 h-4" />
          <span>Curriculum Topics ({domainTopics.length})</span>
        </button>

        <button
          type="button"
          onClick={() => setHubView('mistakes')}
          className={cn(
            'flex-1 py-2 px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            hubView === 'mistakes'
              ? 'bg-primary-600 text-white shadow-xs'
              : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
          )}
        >
          <Flame className="w-4 h-4 text-rose-400" />
          <span>Mistake Notebook ({mistakes.length})</span>
        </button>

        <button
          type="button"
          onClick={() => setHubView('roadmap')}
          className={cn(
            'flex-1 py-2 px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            hubView === 'roadmap'
              ? 'bg-primary-600 text-white shadow-xs'
              : 'text-text-secondary hover:bg-surface-hover hover:text-text-primary'
          )}
        >
          <Calendar className="w-4 h-4" />
          <span>Preparation Roadmap</span>
        </button>
      </div>

      {/* ── VIEW 1: CURRICULUM TOPICS ── */}
      {hubView === 'topics' && (
        <div className="space-y-4">
          {/* Filters Bar */}
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
            <div className="flex flex-wrap gap-1.5 p-1 bg-surface rounded-xl border border-border">
              {categoryFilters.map(cat => (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setActiveCategory(cat.id)}
                  className={cn(
                    'px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer',
                    activeCategory === cat.id
                      ? 'bg-primary-600 text-white shadow-xs'
                      : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
                  )}
                >
                  {cat.label} <span className="text-[10px] font-mono opacity-80">({cat.count})</span>
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 w-full md:w-auto">
              {/* Status Filter */}
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="bg-surface border border-border rounded-xl px-3 py-2 text-xs text-text-primary focus:outline-none focus:ring-2 focus:ring-primary-500/40"
              >
                <option value="all">All Progress</option>
                <option value="in_progress">In Progress</option>
                <option value="mastered">Mastered (&gt;80%)</option>
                <option value="needs_revision">Needs Revision</option>
              </select>

              {/* Search Bar */}
              <div className="relative w-full md:w-64">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted w-4 h-4" />
                <input
                  type="text"
                  placeholder="Search topic or concept..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full bg-surface border border-border rounded-xl pl-9 pr-4 py-2 text-xs text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500/40 focus:border-primary-500"
                />
              </div>
            </div>
          </div>

          {/* Topics Grid */}
          {loading ? (
            <div className="py-16 text-center">
              <LoadingState text={`Loading ${currentDomain.toLowerCase()} curriculum topics...`} />
            </div>
          ) : filteredTopics.length === 0 ? (
            <div className="p-12 text-center bg-surface rounded-2xl border border-border space-y-3">
              <EmptyState
                title="No Topics Found"
                description={`No ${currentDomain.toLowerCase()} topics match your current search and filter criteria.`}
                action={
                  <button
                    type="button"
                    onClick={() => { setSearchQuery(''); setActiveCategory('all'); setStatusFilter('all'); }}
                    className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold rounded-xl transition-all shadow-xs cursor-pointer"
                  >
                    Reset Filters
                  </button>
                }
              />
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredTopics.map((topic) => (
                <TopicCard key={topic.topicId} topic={topic} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── VIEW 2: MISTAKE NOTEBOOK & SPACED REVISION ── */}
      {hubView === 'mistakes' && (
        <div className="space-y-4">
          {todaysRevisionQueue && todaysRevisionQueue.queue?.length > 0 && (
            <div className="p-5 bg-rose-500/10 border border-rose-500/30 rounded-2xl space-y-3">
              <div className="flex items-center gap-2 text-rose-400 font-bold text-xs uppercase font-mono">
                <Flame className="w-4 h-4" />
                <span>Today's Spaced Repetition Queue ({todaysRevisionQueue.queue.length} due)</span>
              </div>
              <p className="text-xs text-text-secondary">
                Review these questions today to reset retention decay timers according to spaced repetition schedules.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                {todaysRevisionQueue.queue.slice(0, 4).map(item => (
                  <div key={item._id} className="p-4 bg-surface rounded-xl border border-border space-y-2.5">
                    <div className="flex justify-between items-center text-xs">
                      <span className="font-bold text-text-primary">{item.topicTitle}</span>
                      <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-400 text-[10px] font-mono font-bold">
                        {item.mistakeCategory || 'Retention Gap'}
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-text-primary line-clamp-2">
                      {item.question?.questionText || 'Practice Problem'}
                    </p>
                    <div className="text-xs text-text-muted">
                      Correct Answer: <strong className="text-emerald-400">{item.correctAnswer}</strong>
                    </div>
                    <div className="flex gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => handleReviewMistake(item._id, true)}
                        className="flex-1 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-bold flex items-center justify-center gap-1 shadow-xs cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" />
                        <span>Got It Right</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReviewMistake(item._id, false)}
                        className="flex-1 py-1.5 bg-surface-2 hover:bg-rose-500/10 text-rose-400 border border-border rounded-lg text-xs font-bold cursor-pointer"
                      >
                        Still Hard
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* All Recorded Mistakes */}
          <div className="bg-surface rounded-2xl p-5 sm:p-6 border border-border space-y-4">
            <h3 className="font-bold text-base text-text-primary">Logged Practice Mistakes ({mistakes.length})</h3>
            {mistakes.length === 0 ? (
              <div className="py-10 text-center text-text-muted text-xs">
                No mistakes recorded yet. Attempt topic practice sessions to log retention gaps.
              </div>
            ) : (
              <div className="space-y-3">
                {mistakes.map((m) => (
                  <div key={m._id} className="p-4 bg-surface-2/60 rounded-xl border border-border space-y-2.5">
                    <div className="flex justify-between items-start">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="px-2 py-0.5 bg-surface rounded text-xs font-mono font-semibold text-text-primary border border-border">
                          {m.topic || m.topicTitle}
                        </span>
                        <span className="px-2 py-0.5 bg-rose-500/15 text-rose-400 text-[10px] font-mono font-bold rounded">
                          {m.mistakeCategory || 'Attempt Failed'}
                        </span>
                      </div>
                      <span className={cn('text-xs font-mono font-bold', m.resolved ? 'text-emerald-400' : 'text-amber-400')}>
                        {m.resolved ? '✓ Resolved' : `Attempt #${m.attemptCount || 1}`}
                      </span>
                    </div>

                    <p className="text-xs font-bold text-text-primary">
                      {m.question || m.questionText || 'Question Statement'}
                    </p>

                    {m.whyWrong && (
                      <div className="p-2.5 bg-rose-500/10 rounded-lg text-xs text-rose-300 border border-rose-500/20">
                        <strong>Why wrong:</strong> {m.whyWrong}
                      </div>
                    )}

                    <div className="text-xs text-text-muted flex justify-between items-center pt-2 border-t border-border/80">
                      <span>Correct Answer: <strong className="text-emerald-400">{m.correctAnswer || 'See Explanation'}</strong></span>
                      {m.topic && (
                        <Link
                          to={isReasoning ? `/reasoning/${m.topic.toLowerCase().replace(/\s+/g, '-')}` : `/aptitude/${m.topic.toLowerCase().replace(/\s+/g, '-')}`}
                          className="text-primary-400 hover:text-primary-300 font-semibold"
                        >
                          Revise Topic &rarr;
                        </Link>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── VIEW 3: PERSONALIZED ROADMAP ── */}
      {hubView === 'roadmap' && (
        <div className="bg-surface rounded-2xl p-6 border border-border space-y-6">
          <div>
            <span className="text-xs uppercase font-mono font-bold text-primary-400">Adaptive Study Plan</span>
            <h2 className="text-xl font-bold text-text-primary mt-0.5">
              {roadmapData?.targetName || `${currentDomain} Preparation Roadmap`}
            </h2>
            <p className="text-xs text-text-secondary mt-1">
              Synchronized automatically based on your real test accuracy and detected weak concepts.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {roadmapData?.phases?.map((phase) => (
              <div key={phase.phase} className="p-5 bg-surface-2/60 rounded-xl border border-border space-y-3">
                <div className="flex justify-between items-center border-b border-border pb-2.5">
                  <h3 className="font-bold text-sm text-text-primary">{phase.title}</h3>
                  <span className="text-xs font-mono text-primary-400 font-bold">Phase {phase.phase}</span>
                </div>

                <div className="space-y-1.5">
                  {phase.topics?.map((t, idx) => (
                    <div key={idx} className="flex justify-between items-center p-2.5 bg-surface rounded-lg border border-border text-xs">
                      <span className="font-medium text-text-primary">{t}</span>
                      <span className="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-primary-500/10 text-primary-400 border border-primary-500/20">
                        Curated
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Target Selection Modal */}
      <TargetSelectionModal
        isOpen={isTargetModalOpen}
        onClose={() => setIsTargetModalOpen(false)}
        activeTarget={activeTarget}
        onTargetSelected={(tgt) => {
          setActiveTarget(tgt);
          fetchHubData();
        }}
      />

      {/* Full Exam Simulation Modal */}
      <ExamSimulationModal
        isOpen={isSimulationModalOpen}
        onClose={() => setIsSimulationModalOpen(false)}
        patternId={activeTarget?.patternId || 'tcs-nqt-fresher-v1'}
        patternName={activeTarget?.targetName || 'TCS NQT Full Simulation'}
      />
    </div>
  );
}
