import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Clock, ArrowLeft, Filter, Search, Award, CheckCircle2,
  Calendar, RotateCcw, ChevronRight, Layers, FileText
} from 'lucide-react';
import API from '../../services/api';
import { useToast } from '../../components/ui/Toast';

export default function AssessmentHistory() {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ search: '', type: '', difficulty: '', status: '', date: '' });
  const navigate = useNavigate();
  const { addToast } = useToast();

  useEffect(() => {
    fetchHistory();
  }, []);

  const fetchHistory = async () => {
    try {
      const res = await API.get('/assessments/history');
      const data = res.data?.data || res.data || [];
      setHistory(Array.isArray(data) ? data : []);
    } catch (err) {
      addToast('Failed to load assessment history', 'error');
    } finally {
      setLoading(false);
    }
  };

  const filteredHistory = history.filter(attempt => {
    const title = attempt.assessmentId?.title || attempt.assessmentType || 'Assessment';
    const company = attempt.assessmentId?.companyTag || attempt.company || '';
    if (filters.search && !title.toLowerCase().includes(filters.search.toLowerCase()) && !company.toLowerCase().includes(filters.search.toLowerCase())) {
      return false;
    }
    if (filters.type && (attempt.assessmentId?.type !== filters.type && attempt.assessmentType !== filters.type)) {
      return false;
    }
    if (filters.difficulty && (attempt.assessmentId?.difficulty !== filters.difficulty && attempt.difficulty !== filters.difficulty)) {
      return false;
    }
    if (filters.status && attempt.status !== filters.status) {
      return false;
    }
    if (filters.date) {
      const attemptDate = new Date(attempt.createdAt).toISOString().split('T')[0];
      if (attemptDate !== filters.date) return false;
    }
    return true;
  });

  const resetFilters = () => {
    setFilters({ search: '', type: '', difficulty: '', status: '', date: '' });
  };

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto py-12 px-4 text-center">
        <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
        <p className="text-sm font-mono text-text-muted">Loading Assessment Dossier...</p>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto py-8 px-4 sm:px-6 space-y-6 animate-fade-in text-left">

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border/60 pb-5">
        <div className="space-y-1">
          <button
            onClick={() => navigate('/assessment')}
            className="inline-flex items-center gap-1.5 text-xs font-mono font-medium text-text-muted hover:text-text-primary transition-colors cursor-pointer mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>BACK TO ASSESSMENT DASHBOARD</span>
          </button>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
            ASSESSMENT ATTEMPT HISTORY
          </h1>
          <p className="text-xs text-text-secondary">
            Comprehensive audit record of all official online assessments and diagnostic examinations.
          </p>
        </div>

        <div className="flex items-center gap-2 font-mono text-xs">
          <span className="px-3 py-1.5 rounded-xl bg-surface border border-border text-text-secondary">
            Total Logged: <strong className="text-text-primary">{history.length}</strong>
          </span>
        </div>
      </div>

      {/* Filter Strip */}
      <div className="bg-surface p-4 rounded-2xl border border-border space-y-3 shadow-sm">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted">
          <span className="flex items-center gap-1.5 font-bold text-text-primary">
            <Filter className="w-3.5 h-3.5 text-primary-400" />
            <span>FILTER ATTEMPTS</span>
          </span>
          {(filters.search || filters.type || filters.difficulty || filters.status || filters.date) && (
            <button
              onClick={resetFilters}
              className="text-xs text-primary-400 hover:text-primary-300 flex items-center gap-1 cursor-pointer font-bold"
            >
              <RotateCcw className="w-3 h-3" />
              <span>Reset Filters</span>
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-5 gap-3">
          {/* Search */}
          <div className="sm:col-span-2 relative">
            <Search className="w-3.5 h-3.5 text-text-muted absolute left-3 top-3" />
            <input
              type="text"
              placeholder="Search by title or company..."
              value={filters.search}
              onChange={e => setFilters({ ...filters, search: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl pl-9 pr-3 py-2 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium"
            />
          </div>

          {/* Type */}
          <div>
            <select
              value={filters.type}
              onChange={e => setFilters({ ...filters, type: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium cursor-pointer"
            >
              <option value="">All Types</option>
              <option value="Mixed">Mixed OA</option>
              <option value="Coding">Coding</option>
              <option value="Aptitude">Aptitude</option>
              <option value="Core CS">Core CS</option>
            </select>
          </div>

          {/* Status */}
          <div>
            <select
              value={filters.status}
              onChange={e => setFilters({ ...filters, status: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium cursor-pointer"
            >
              <option value="">All Statuses</option>
              <option value="Evaluated">Evaluated</option>
              <option value="In Progress">In Progress</option>
              <option value="Submitted">Submitted</option>
            </select>
          </div>

          {/* Date */}
          <div>
            <input
              type="date"
              value={filters.date}
              onChange={e => setFilters({ ...filters, date: e.target.value })}
              className="w-full bg-surface-2 border border-border rounded-xl px-3 py-2 text-xs text-text-primary focus:outline-none focus:border-primary-500 font-medium"
            />
          </div>
        </div>
      </div>

      {/* Attempts List */}
      <div className="space-y-3">
        {filteredHistory.map(attempt => {
          const isEvaluated = attempt.status === 'Evaluated';
          const title = attempt.assessmentId?.title || attempt.assessmentType || 'Diagnostic Assessment';
          const dateStr = new Date(attempt.createdAt).toLocaleDateString(undefined, {
            year: 'numeric', month: 'short', day: 'numeric'
          });

          return (
            <div
              key={attempt._id}
              className="p-5 rounded-2xl border border-border bg-surface flex flex-wrap items-center justify-between gap-4 hover:border-border-strong transition-all shadow-sm"
            >
              <div className="space-y-1.5 flex-1 min-w-[240px]">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-bold text-base text-text-primary font-display">
                    {title}
                  </h3>
                  <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold border uppercase tracking-wider ${
                    isEvaluated
                      ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                      : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                  }`}>
                    {attempt.status}
                  </span>
                </div>

                <div className="text-xs text-text-muted font-mono flex flex-wrap items-center gap-3">
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3 h-3 text-text-muted" />
                    <span>{dateStr}</span>
                  </span>
                  <span>•</span>
                  <span>Type: <strong className="text-text-primary">{attempt.assessmentId?.type || attempt.assessmentType || 'Mixed'}</strong></span>
                  {attempt.company && (
                    <>
                      <span>•</span>
                      <span>Target: <strong className="text-text-primary">{attempt.company}</strong></span>
                    </>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-6">
                {isEvaluated && (
                  <div className="text-right font-mono">
                    <div className="text-2xl font-black text-primary-400">{attempt.overallScore}%</div>
                    <div className="text-[10px] text-text-muted uppercase">Overall Score</div>
                  </div>
                )}

                <button
                  onClick={() => navigate(isEvaluated ? `/assessment/result/${attempt._id}` : `/assessment/test/${attempt._id}`)}
                  className={`px-5 py-2.5 rounded-xl font-mono text-xs font-bold transition-transform hover:-translate-y-0.5 cursor-pointer shadow-sm ${
                    isEvaluated
                      ? 'bg-surface-2 hover:bg-surface-hover border border-border text-text-primary'
                      : 'bg-primary-600 hover:bg-primary-500 text-white'
                  }`}
                >
                  {isEvaluated ? 'View Dossier' : 'Resume Examination'}
                </button>
              </div>
            </div>
          );
        })}

        {filteredHistory.length === 0 && (
          <div className="p-12 rounded-2xl border border-dashed border-border bg-surface text-center space-y-3">
            <FileText className="w-10 h-10 text-text-muted mx-auto opacity-40" />
            <h3 className="text-sm font-bold text-text-primary font-mono">No Matching Assessments Found</h3>
            <p className="text-xs text-text-muted max-w-sm mx-auto">
              No examination records match the selected filter criteria. Try resetting the filters or launching a new test.
            </p>
            <button
              onClick={resetFilters}
              className="px-4 py-2 bg-surface-2 hover:bg-surface-hover border border-border rounded-xl text-xs font-mono font-bold text-text-primary cursor-pointer"
            >
              Reset All Filters
            </button>
          </div>
        )}
      </div>

    </div>
  );
}
