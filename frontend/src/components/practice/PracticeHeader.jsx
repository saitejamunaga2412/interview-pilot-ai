import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Clock, BookOpen, CheckSquare, Zap, Target, ArrowLeft } from 'lucide-react';
import { cn } from '../../utils/cn';

export default function PracticeHeader({
  topicTitle,
  domain,
  topicId,
  activeTab,
  onTabChange,
  timerSeconds,
  currentDifficulty,
  onDifficultyChange,
  activeTarget,
}) {
  const formatTime = (secs) => {
    const mins = Math.floor(secs / 60);
    const rem = secs % 60;
    return `${mins}:${rem < 10 ? '0' : ''}${rem}`;
  };

  const domainRoute = domain === 'Reasoning' ? '/reasoning' : '/aptitude';

  return (
    <div className="space-y-4">
      {/* Breadcrumb Navigation */}
      <nav className="flex items-center gap-1.5 text-xs text-text-muted" aria-label="Breadcrumb">
        <Link to={domainRoute} className="hover:text-text-primary transition-colors flex items-center gap-1">
          <ArrowLeft className="w-3 h-3" />
          <span>{domain}</span>
        </Link>
        <ChevronRight className="w-3 h-3 shrink-0" />
        <span className="text-text-primary font-medium truncate max-w-[200px] sm:max-w-none">
          {topicTitle}
        </span>
      </nav>

      {/* Main Title & Session Badges Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-2">
        <div className="space-y-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={cn(
              'text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border',
              domain === 'Reasoning'
                ? 'bg-purple-500/10 text-purple-400 border-purple-500/20'
                : 'bg-primary-500/10 text-primary-400 border-primary-500/20'
            )}>
              {domain.toUpperCase()} MODULE
            </span>

            {activeTarget && (
              <span className="text-[10px] font-mono text-cyan-400 bg-cyan-500/10 border border-cyan-500/20 px-2 py-0.5 rounded-full flex items-center gap-1">
                <Target className="w-3 h-3" />
                {activeTarget.targetName || 'Placement Target'}
              </span>
            )}
          </div>

          <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
            {topicTitle}
          </h1>
        </div>

        {/* Stopwatch & Difficulty Controls */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {activeTab === 'practice' && timerSeconds !== undefined && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-surface border border-border text-xs font-mono font-bold text-text-primary shadow-sm">
              <Clock className="w-3.5 h-3.5 text-primary-400" />
              <span>{formatTime(timerSeconds)}</span>
            </div>
          )}

          {activeTab === 'practice' && onDifficultyChange && (
            <div className="flex items-center p-1 rounded-xl bg-surface border border-border">
              {['Easy', 'Medium', 'Hard'].map((diff) => (
                <button
                  key={diff}
                  type="button"
                  onClick={() => onDifficultyChange(diff)}
                  className={cn(
                    'px-2.5 py-1 rounded-lg text-xs font-semibold transition-all cursor-pointer',
                    currentDifficulty?.toLowerCase() === diff.toLowerCase()
                      ? 'bg-primary-600 text-white shadow-xs'
                      : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
                  )}
                >
                  {diff}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Mode Navigation Tabs */}
      <div className="flex gap-2 p-1 bg-surface rounded-xl border border-border shadow-xs overflow-x-auto no-scrollbar">
        <button
          type="button"
          onClick={() => onTabChange('practice')}
          className={cn(
            'flex-1 py-2 px-3 sm:px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            activeTab === 'practice'
              ? 'bg-primary-600 text-white shadow-sm shadow-primary-500/20'
              : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
          )}
        >
          <CheckSquare className="w-3.5 h-3.5" />
          <span>Interactive Practice</span>
        </button>

        <button
          type="button"
          onClick={() => onTabChange('learn')}
          className={cn(
            'flex-1 py-2 px-3 sm:px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            activeTab === 'learn'
              ? 'bg-primary-600 text-white shadow-sm shadow-primary-500/20'
              : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
          )}
        >
          <BookOpen className="w-3.5 h-3.5" />
          <span>Formulas & Theory</span>
        </button>

        <button
          type="button"
          onClick={() => onTabChange('test')}
          className={cn(
            'flex-1 py-2 px-3 sm:px-4 rounded-lg font-bold text-xs flex items-center justify-center gap-2 transition-all whitespace-nowrap cursor-pointer',
            activeTab === 'test'
              ? 'bg-primary-600 text-white shadow-sm shadow-primary-500/20'
              : 'text-text-secondary hover:text-text-primary hover:bg-surface-hover'
          )}
        >
          <Zap className="w-3.5 h-3.5 text-amber-400" />
          <span>Timed Test (10 Qs)</span>
        </button>
      </div>
    </div>
  );
}

