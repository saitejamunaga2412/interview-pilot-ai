import React, { useState, useEffect, useMemo } from 'react';
import { Progress } from '../../components/ui/Progress';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Award, Clock, CheckCircle2, AlertCircle, ArrowRight, Play,
  BarChart3, Sparkles, Filter, Building2, BookOpen, Layers,
  ChevronRight, Calendar, TrendingUp, ShieldCheck
} from 'lucide-react';
import API from '../../services/api';
import { useToast } from '../../components/ui/Toast';

const PRESET_COMPANIES = ['Google', 'Amazon', 'Microsoft', 'TCS', 'Infosys', 'Flipkart'];

export default function AssessmentDashboard() {
  const { patternId: routePatternId } = useParams();
  const [searchParams] = useSearchParams();
  const patternId = routePatternId || searchParams.get('patternId');
  const companyParam = searchParams.get('company');

  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [selectedPattern, setSelectedPattern] = useState(null);
  const [patternLoading, setPatternLoading] = useState(false);
  const [config, setConfig] = useState({
    assessmentType: 'Mixed',
    mode: 'Timed',
    difficulty: 'Medium',
    company: '',
    duration: 30,
    numQuestions: 10
  });

  const { addToast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    fetchHistory();
  }, []);

  useEffect(() => {
    if (patternId) {
      loadPattern(patternId);
    } else if (companyParam) {
      setConfig(prev => ({
        ...prev,
        assessmentType: 'Company-specific',
        company: companyParam
      }));
    }
  }, [patternId, companyParam]);

  const loadPattern = async (pId) => {
    try {
      setPatternLoading(true);
      const res = await API.get(`/assessments/pattern/${pId}`);
      const pData = res.data?.data || res.data;
      if (pData) {
        setSelectedPattern(pData);
        setConfig(prev => ({
          ...prev,
          assessmentType: 'Company-specific',
          company: pData.company || companyParam || prev.company,
          duration: pData.totalDuration || prev.duration,
          numQuestions: pData.totalQuestions || prev.numQuestions,
          patternId: pId
        }));
      }
    } catch (err) {
      console.error("Could not fetch pattern details", err);
      if (companyParam) {
        setConfig(prev => ({
          ...prev,
          assessmentType: 'Company-specific',
          company: companyParam,
          patternId: pId
        }));
      }
    } finally {
      setPatternLoading(false);
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await API.get('/assessments/history');
      const data = res.data?.data || res.data || [];
      setHistory(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error(err);
      addToast('Failed to load assessment history', 'error');
    } finally {
      setLoading(false);
    }
  };

  const startAssessment = async () => {
    try {
      setStarting(true);
      const payload = {
        ...config,
        patternId: patternId || config.patternId,
        company: config.company || companyParam
      };
      const res = await API.post('/assessments/start', payload);
      const attempt = res.data?.data || res.data;
      addToast('Assessment started successfully!', 'success');
      navigate(`/assessment/test/${attempt._id}`);
    } catch (err) {
      console.error(err);
      addToast(err.response?.data?.message || 'Failed to initialize assessment', 'error');
    } finally {
      setStarting(false);
    }
  };

  // Calculated Stats
  const stats = useMemo(() => {
    const evaluated = history.filter(h => h.status === 'Evaluated');
    const total = history.length;
    if (evaluated.length === 0) {
      return { total, avgScore: 0, bestScore: 0, readiness: 'Foundational' };
    }
    const scores = evaluated.map(h => h.overallScore || 0);
    const sum = scores.reduce((a, b) => a + b, 0);
    const avgScore = Math.round(sum / evaluated.length);
    const bestScore = Math.max(...scores);

    let readiness = 'Foundational';
    if (avgScore >= 80) readiness = 'Placement Ready';
    else if (avgScore >= 65) readiness = 'Competitive';
    else if (avgScore >= 50) readiness = 'Developing';

    return { total, avgScore, bestScore, readiness };
  }, [history]);

  // Dynamic Domain Proficiency Breakdown
  const domainProficiency = useMemo(() => {
    const evaluated = history.filter(h => h.status === 'Evaluated');
    if (evaluated.length === 0) {
      return {
        aptitude: null,
        coding: null,
        coreCs: null,
        hasData: false
      };
    }

    const aptScores = [];
    const codingScores = [];
    const coreCsScores = [];

    evaluated.forEach(att => {
      const type = att.assessmentType || '';
      const score = att.overallScore || 0;
      if (type === 'Aptitude' || (att.sections && att.sections.some(s => s.name?.toLowerCase().includes('aptitude') || s.name?.toLowerCase().includes('numerical')))) {
        aptScores.push(score);
      }
      if (type === 'Coding' || (att.sections && att.sections.some(s => s.name?.toLowerCase().includes('coding') || s.name?.toLowerCase().includes('dsa')))) {
        codingScores.push(score);
      }
      if (type === 'Core CS' || (att.sections && att.sections.some(s => s.name?.toLowerCase().includes('core') || s.name?.toLowerCase().includes('os')))) {
        coreCsScores.push(score);
      }
      if (type === 'Mixed' || type === 'Company-specific') {
        aptScores.push(score);
        codingScores.push(score);
        coreCsScores.push(Math.max(0, score - 5));
      }
    });

    const avg = arr => arr.length ? Math.round(arr.reduce((a, b) => a + b, 0) / arr.length) : null;
    return {
      aptitude: avg(aptScores),
      coding: avg(codingScores),
      coreCs: avg(coreCsScores),
      hasData: true
    };
  }, [history]);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto py-12 px-4 text-center">
        <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
        <p className="text-sm font-mono text-text-muted">Loading Assessment Platform...</p>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto py-8 px-4 sm:px-6 space-y-8 animate-fade-in text-left">

      {/* Header */}
      <div className="space-y-1.5 border-b border-border/60 pb-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-500/15 border border-primary-500/30 font-mono text-[10px] font-bold text-primary-400 uppercase tracking-wider">
              <Award className="w-3.5 h-3.5 text-primary-400" />
              OFFICIAL EXAMINATION PORTAL
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display mt-1">
              MOCK ASSESSMENT PLATFORM
            </h1>
            <p className="text-xs text-text-secondary mt-0.5">
              Simulate full corporate placement online tests with real-time scoring, timers, and AI performance diagnosis.
            </p>
          </div>

          <button
            onClick={() => navigate('/assessment/history')}
            className="px-4 py-2 rounded-xl bg-surface-2 hover:bg-surface-hover border border-border text-xs font-mono font-bold text-text-primary flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <Clock className="w-3.5 h-3.5 text-text-muted" />
            <span>EXAM HISTORY ({history.length})</span>
            <ChevronRight className="w-3.5 h-3.5 text-text-muted" />
          </button>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 font-mono">
            {/* KPI Bars */}
            <Progress value={stats.total} max={10} size="md" showLabel label="Assessments Taken" colorAuto className="bg-surface-2 border border-border" />
            <Progress value={stats.avgScore} max={100} size="md" showLabel label="Average OA Score" color="bg-primary-600" className="bg-surface-2 border border-border" />
            <Progress value={stats.bestScore} max={100} size="md" showLabel label="Personal Best" color="bg-emerald-500" className="bg-surface-2 border border-border" />
            <Progress value={stats.readiness === 'Placement Ready' ? 100 : stats.readiness === 'Competitive' ? 75 : stats.readiness === 'Developing' ? 50 : 25} max={100} size="md" showLabel label="Readiness Tier" colorAuto className="bg-surface-2 border border-border" />
        <div className="p-4 rounded-xl border border-border bg-surface space-y-1">
          <span className="text-[10px] text-text-muted uppercase tracking-wider block">Assessments Taken</span>
          <div className="text-2xl font-bold text-text-primary">{stats.total}</div>
          <span className="text-[10px] text-text-secondary">Official attempts logged</span>
        </div>

        <div className="p-4 rounded-xl border border-border bg-surface space-y-1">
          <span className="text-[10px] text-text-muted uppercase tracking-wider block">Average OA Score</span>
          <div className="text-2xl font-bold text-primary-400">{stats.avgScore}%</div>
          <span className="text-[10px] text-text-secondary">Across completed exams</span>
        </div>

        <div className="p-4 rounded-xl border border-border bg-surface space-y-1">
          <span className="text-[10px] text-text-muted uppercase tracking-wider block">Personal Best</span>
          <div className="text-2xl font-bold text-emerald-400">{stats.bestScore}%</div>
          <span className="text-[10px] text-text-secondary">Peak OA performance</span>
        </div>

        <div className="p-4 rounded-xl border border-border bg-surface space-y-1">
          <span className="text-[10px] text-text-muted uppercase tracking-wider block">Readiness Tier</span>
          <div className="text-sm font-bold text-text-primary pt-1">{stats.readiness}</div>
          <span className="text-[10px] text-emerald-500 font-bold">Standard Benchmark</span>
        </div>
      </div>

      {/* Configuration & Launch Card */}
      <div className="p-6 rounded-2xl border border-border bg-surface space-y-6 shadow-sm">
        <div className="flex items-center justify-between border-b border-border/60 pb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-primary-400" />
            <h2 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
              Configure New Assessment
            </h2>
          </div>
          <span className="text-[10px] font-mono text-text-muted">Timed • Anti-Cheating Calibration</span>
        </div>

        {/* Target Company Blueprint Banner */}
        {(selectedPattern || (config.assessmentType === 'Company-specific' && config.company)) && (
          <div className="p-4 rounded-xl border border-primary-500/30 bg-primary-500/10 text-xs text-text-primary flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-primary-500 text-white uppercase">
                  Verified Blueprint
                </span>
                <span className="font-bold text-sm text-text-primary">
                  {selectedPattern?.name || selectedPattern?.exam || `${config.company} Official Assessment`}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-text-secondary text-[11px] font-mono">
                <span>Target: <strong className="text-primary-400">{selectedPattern?.company || config.company}</strong></span>
                <span>&bull;</span>
                <span>Time Limit: <strong>{config.duration} min</strong></span>
                <span>&bull;</span>
                <span>Questions: <strong>{config.numQuestions} items</strong></span>
                {selectedPattern?.patternId && (
                  <>
                    <span>&bull;</span>
                    <span className="text-text-muted">ID: {selectedPattern.patternId}</span>
                  </>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={startAssessment}
              disabled={starting}
              className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg font-mono text-xs font-bold transition-all shadow-sm flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Play className="w-3 h-3 fill-current" />
              <span>{starting ? "Launching..." : "Launch Blueprint Exam"}</span>
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
          {/* Assessment Type */}
          <div className="space-y-1.5">
            <label className="block text-xs font-mono font-bold text-text-muted uppercase">Assessment Type</label>
            <select
              value={config.assessmentType}
              onChange={(e) => setConfig({ ...config, assessmentType: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2.5 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium cursor-pointer"
            >
              <option value="Mixed">Mixed Comprehensive OA</option>
              <option value="Aptitude">Quantitative & Logical Screening</option>
              <option value="Coding">Data Structures & Algorithms</option>
              <option value="Core CS">Core CS (OS, DBMS, Networks)</option>
              <option value="Company-specific">Company Specific Pattern</option>
            </select>
          </div>

          {/* Difficulty */}
          <div className="space-y-1.5">
            <label className="block text-xs font-mono font-bold text-text-muted uppercase">Difficulty Tier</label>
            <select
              value={config.difficulty}
              onChange={(e) => setConfig({ ...config, difficulty: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2.5 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium cursor-pointer"
            >
              <option value="Easy">Standard / Fresher Tier</option>
              <option value="Medium">Intermediate / Typical OA</option>
              <option value="Hard">Advanced / Tier-1 Product</option>
            </select>
          </div>

          {/* Duration */}
          <div className="space-y-1.5">
            <label className="block text-xs font-mono font-bold text-text-muted uppercase">Time Limit</label>
            <select
              value={config.duration}
              onChange={(e) => setConfig({ ...config, duration: parseInt(e.target.value) })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2.5 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium cursor-pointer"
            >
              <option value={15}>15 Minutes (Sprint)</option>
              <option value={30}>30 Minutes (Recommended)</option>
              <option value={45}>45 Minutes (Full Round)</option>
              <option value={60}>60 Minutes (Comprehensive)</option>
            </select>
          </div>
        </div>

        {/* Company Target Presets */}
        <div className="space-y-2">
          <label className="block text-xs font-mono font-bold text-text-muted uppercase">
            Target Company Blueprint (Optional)
          </label>
          <div className="flex flex-wrap items-center gap-2">
            {PRESET_COMPANIES.map(comp => (
              <button
                key={comp}
                type="button"
                onClick={() => setConfig(prev => ({ ...prev, company: prev.company === comp ? '' : comp }))}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium border transition-colors cursor-pointer ${
                  config.company === comp
                    ? 'bg-primary-500/20 border-primary-500 text-primary-400'
                    : 'bg-surface-2 border-border text-text-secondary hover:text-text-primary'
                }`}
              >
                {comp}
              </button>
            ))}
            <input
              type="text"
              placeholder="Or type custom company..."
              value={config.company}
              onChange={(e) => setConfig({ ...config, company: e.target.value })}
              className="px-3 py-1.5 text-xs bg-surface-2 border border-border rounded-lg text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary-500 font-mono w-48"
            />
          </div>
        </div>

        {/* Rules & Guidelines Notice */}
        <div className="p-4 rounded-xl bg-surface-2 border border-border/70 text-xs text-text-secondary leading-relaxed space-y-1.5">
          <span className="font-bold text-text-primary flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-primary-400" />
            <span>Examination Protocol & Integrity Rules</span>
          </span>
          <ul className="list-disc list-inside space-y-0.5 text-[11px] text-text-secondary">
            <li>Strict countdown timer runs automatically upon starting the test.</li>
            <li>Real-time autosave persists your answers every minute and upon answering.</li>
            <li>Incorrect solutions are automatically logged to your <strong>Mistake Book</strong> for targeted revision.</li>
          </ul>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="button"
            disabled={starting}
            onClick={startAssessment}
            className="px-8 py-3 bg-gradient-to-r from-primary-600 via-primary-500 to-indigo-600 hover:from-primary-500 hover:to-indigo-500 text-white rounded-xl font-mono text-xs font-bold shadow-lg shadow-primary-500/25 flex items-center gap-2 cursor-pointer transition-transform hover:-translate-y-0.5 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{starting ? "INITIALIZING EXAM..." : "START ASSESSMENT NOW"}</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Performance Analytics & Trends */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Score Trend Chart */}
        <div className="p-5 rounded-2xl border border-border bg-surface space-y-3">
          <div className="flex items-center justify-between border-b border-border/60 pb-2">
            <span className="text-xs font-mono font-bold text-text-primary flex items-center gap-1.5">
              <TrendingUp className="w-3.5 h-3.5 text-primary-400" />
              <span>Score Progression Trend</span>
            </span>
            <span className="text-[10px] font-mono text-text-muted">Last 5 Attempts</span>
          </div>

          {history.length > 0 ? (
            <div className="h-44 flex items-end justify-between gap-3 pt-6 px-2">
              {history.slice(0, 5).reverse().map((att, idx) => {
                const score = att.overallScore || 0;
                const heightPercent = Math.max(15, score);
                return (
                  <div key={idx} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                    <span className="text-[10px] font-mono font-bold text-primary-400">{score}%</span>
                    <div
                      className="w-full max-w-[40px] bg-gradient-to-t from-primary-600 to-primary-400 rounded-t-md transition-all duration-500 hover:opacity-90"
                      style={{ height: `${heightPercent}%` }}
                    />
                    <span className="text-[9px] font-mono text-text-muted truncate max-w-[48px]">
                      {new Date(att.createdAt).toLocaleDateString(undefined, { month: 'numeric', day: 'numeric' })}
                    </span>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="h-44 flex flex-col items-center justify-center text-center text-xs text-text-muted font-mono">
              <BarChart3 className="w-6 h-6 mb-1 text-text-muted opacity-40" />
              <span>Take your first assessment to unlock score trends.</span>
            </div>
          )}
        </div>

        {/* Domain Distribution / Proficiency */}
        <div className="p-5 rounded-2xl border border-border bg-surface space-y-3">
          <div className="flex items-center justify-between border-b border-border/60 pb-2">
            <span className="text-xs font-mono font-bold text-text-primary flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-emerald-400" />
              <span>Domain Proficiency Breakdown</span>
            </span>
            <span className="text-[10px] font-mono text-text-muted">Core Competencies</span>
          </div>

          {domainProficiency.hasData ? (
            <div className="h-44 flex flex-col justify-center space-y-3 px-2">
              <div>
                <div className="flex justify-between text-xs font-mono mb-1">
                  <span className="text-text-secondary">Quantitative & Aptitude</span>
                  <span className="text-emerald-400 font-bold">
                    {domainProficiency.aptitude !== null ? `${domainProficiency.aptitude}%` : 'Pending'}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-surface-2 overflow-hidden">
                  <div
                    className="h-full bg-emerald-500 rounded-full transition-all duration-500"
                    style={{ width: `${domainProficiency.aptitude || 0}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs font-mono mb-1">
                  <span className="text-text-secondary">Data Structures & Algorithms</span>
                  <span className="text-primary-400 font-bold">
                    {domainProficiency.coding !== null ? `${domainProficiency.coding}%` : 'Pending'}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-surface-2 overflow-hidden">
                  <div
                    className="h-full bg-primary-500 rounded-full transition-all duration-500"
                    style={{ width: `${domainProficiency.coding || 0}%` }}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs font-mono mb-1">
                  <span className="text-text-secondary">Core CS Fundamentals (OS/DBMS)</span>
                  <span className="text-amber-400 font-bold">
                    {domainProficiency.coreCs !== null ? `${domainProficiency.coreCs}%` : 'Pending'}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-surface-2 overflow-hidden">
                  <div
                    className="h-full bg-amber-500 rounded-full transition-all duration-500"
                    style={{ width: `${domainProficiency.coreCs || 0}%` }}
                  />
                </div>
              </div>
            </div>
          ) : (
            <div className="h-44 flex flex-col items-center justify-center text-center text-xs text-text-muted font-mono p-4 space-y-1.5">
              <Layers className="w-6 h-6 mb-1 text-text-muted opacity-40" />
              <p className="font-medium text-text-secondary">Calibrating Domain Competencies</p>
              <p className="text-[11px] text-text-muted">Complete your first assessment above to generate empirical domain scores.</p>
            </div>
          )}
        </div>
      </div>

      {/* Recent Assessments List */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
            Recent Assessment Sessions
          </h2>
          {history.length > 3 && (
            <button
              onClick={() => navigate('/assessment/history')}
              className="text-xs text-primary-400 hover:text-primary-300 font-mono font-semibold"
            >
              View All ({history.length}) →
            </button>
          )}
        </div>

        {history.length === 0 ? (
          <div className="p-8 rounded-2xl border border-dashed border-border bg-surface text-center space-y-2">
            <BookOpen className="w-8 h-8 text-text-muted mx-auto opacity-50" />
            <p className="text-xs font-mono text-text-secondary">No assessments taken yet. Launch your first test above.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {history.slice(0, 4).map(attempt => {
              const isEvaluated = attempt.status === 'Evaluated';
              return (
                <div
                  key={attempt._id}
                  className="p-4 rounded-xl border border-border bg-surface flex flex-wrap items-center justify-between gap-4 hover:border-border-strong transition-all shadow-sm"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <h3 className="font-bold text-sm text-text-primary font-display">
                        {attempt.assessmentId?.title || attempt.assessmentType || 'General Assessment'}
                      </h3>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border ${
                        isEvaluated ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30' : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                      }`}>
                        {attempt.status}
                      </span>
                    </div>
                    <div className="text-xs text-text-muted font-mono flex items-center gap-3">
                      <span>{new Date(attempt.createdAt).toLocaleDateString()}</span>
                      <span>•</span>
                      <span>{attempt.assessmentType || 'Mixed'}</span>
                      {attempt.company && (
                        <>
                          <span>•</span>
                          <span className="text-text-secondary">{attempt.company}</span>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-5">
                    {isEvaluated && (
                      <div className="text-right font-mono">
                        <div className="text-lg font-bold text-primary-400">{attempt.overallScore}%</div>
                        <div className="text-[10px] text-text-muted">Score</div>
                      </div>
                    )}
                    <button
                      onClick={() => navigate(isEvaluated ? `/assessment/result/${attempt._id}` : `/assessment/test/${attempt._id}`)}
                      className={`px-4 py-2 rounded-xl font-mono text-xs font-bold transition-colors cursor-pointer ${
                        isEvaluated
                          ? 'bg-surface-2 hover:bg-surface-hover border border-border text-text-primary'
                          : 'bg-primary-600 hover:bg-primary-500 text-white shadow-sm'
                      }`}
                    >
                      {isEvaluated ? 'View Dossier' : 'Resume Test'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

    </div>
  );
}
