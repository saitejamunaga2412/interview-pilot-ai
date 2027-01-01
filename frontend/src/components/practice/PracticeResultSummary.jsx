import React from 'react';
import { Link } from 'react-router-dom';
import { Trophy, CheckCircle2, XCircle, Clock, Zap, ArrowRight, RotateCcw, BookOpen, AlertTriangle } from 'lucide-react';
import { cn } from '../../utils/cn';

export default function PracticeResultSummary({
  summary,
  topicTitle,
  domain,
  onRetake,
  onGoToMistakes,
}) {
  if (!summary) return null;

  const total = summary.totalQuestions || summary.totalCount || 1;
  const correct = summary.correctCount || 0;
  const incorrect = total - correct;
  const accuracy = summary.accuracy !== undefined ? summary.accuracy : Math.round((correct / total) * 100);
  const totalTime = summary.totalTimeSpentSeconds || summary.totalTime || 0;
  const avgTime = summary.timeAnalytics?.averageTimePerQuestion || Math.round(totalTime / Math.max(1, total));
  const mastery = summary.masteryPercentage || summary.score || accuracy;
  const status = summary.status || summary.masteryLevel || (accuracy >= 80 ? 'Mastered' : accuracy >= 50 ? 'Developing' : 'Beginner');
  const weakConcepts = summary.weakConcepts || [];

  const domainRoute = domain === 'Reasoning' ? '/reasoning' : '/aptitude';

  return (
    <div className="bg-surface rounded-2xl border border-border p-6 sm:p-8 space-y-6 max-w-2xl mx-auto shadow-md animate-fadeIn">
      {/* Trophy Header */}
      <div className="text-center space-y-2">
        <div className="w-14 h-14 mx-auto rounded-2xl bg-primary-500/10 text-primary-400 border border-primary-500/20 flex items-center justify-center">
          <Trophy className="w-7 h-7" />
        </div>
        <h2 className="text-2xl font-bold font-display text-text-primary tracking-tight">
          Practice Session Complete!
        </h2>
        <p className="text-xs text-text-secondary">
          Summary of your performance in <span className="text-text-primary font-semibold">{topicTitle}</span>.
        </p>
      </div>

      {/* Main Score Pill */}
      <div className="p-5 rounded-2xl bg-surface-2 border border-border flex items-center justify-around text-center">
        <div>
          <span className="text-[10px] font-mono text-text-muted uppercase">Accuracy</span>
          <p className="text-3xl font-extrabold font-mono text-emerald-400">{accuracy}%</p>
        </div>
        <div className="w-px h-10 bg-border" />
        <div>
          <span className="text-[10px] font-mono text-text-muted uppercase">Mastery Level</span>
          <p className="text-base font-extrabold text-primary-400 mt-1">{status}</p>
        </div>
        <div className="w-px h-10 bg-border" />
        <div>
          <span className="text-[10px] font-mono text-text-muted uppercase">Avg Pace</span>
          <p className="text-base font-extrabold font-mono text-text-primary mt-1">{avgTime}s / q</p>
        </div>
      </div>

      {/* Detailed Metrics Grid */}
      <div className="grid grid-cols-3 gap-3 text-center text-xs font-mono">
        <div className="p-3 rounded-xl bg-surface-2 border border-border">
          <span className="text-text-muted text-[10px] block">TOTAL</span>
          <span className="text-base font-bold text-text-primary">{total}</span>
        </div>
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
          <span className="text-emerald-400/80 text-[10px] block">CORRECT</span>
          <span className="text-base font-bold text-emerald-400">{correct}</span>
        </div>
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20">
          <span className="text-rose-400/80 text-[10px] block">INCORRECT</span>
          <span className="text-base font-bold text-rose-400">{incorrect}</span>
        </div>
      </div>

      {/* Weak Concepts Alert if present */}
      {weakConcepts.length > 0 && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 space-y-1.5 text-xs">
          <div className="flex items-center gap-1.5 font-bold text-amber-400">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Target Revision Focus</span>
          </div>
          <p className="text-text-secondary leading-relaxed">
            Retention gaps logged in: <span className="font-semibold text-text-primary">{weakConcepts.join(', ')}</span>. Practice additional problems to reinforce formula retention.
          </p>
        </div>
      )}

      {/* Action Navigation Buttons */}
      <div className="flex flex-col sm:flex-row items-center gap-3 pt-2">
        <button
          type="button"
          onClick={onRetake}
          className="w-full sm:flex-1 py-2.5 px-4 rounded-xl bg-surface-2 hover:bg-surface-hover border border-border text-xs font-bold text-text-primary flex items-center justify-center gap-2 transition-colors cursor-pointer"
        >
          <RotateCcw className="w-3.5 h-3.5 text-primary-400" />
          <span>Retake Session</span>
        </button>

        <Link
          to={domainRoute}
          className="w-full sm:flex-1 py-2.5 px-4 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold flex items-center justify-center gap-2 shadow-sm shadow-primary-500/20 active:scale-[0.98] transition-all"
        >
          <span>More Topics</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>
    </div>
  );
}

