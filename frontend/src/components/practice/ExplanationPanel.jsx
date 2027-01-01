import React from 'react';
import { CheckCircle2, XCircle, Sparkles, BookOpen, RotateCcw, ArrowRight, Zap, AlertTriangle } from 'lucide-react';
import { cn } from '../../utils/cn';

export default function ExplanationPanel({
  result,
  question,
  onNext,
  onTrySimilar,
  loadingSimilar,
  hasNext,
}) {
  if (!result) return null;

  const isCorrect = Boolean(result.isCorrect);
  const whyWrongExplanation = question?.whyWrong && question.whyWrong[result.userAnswer];
  const formulaUsed = question?.formulaUsed;
  const shortcuts = question?.shortcuts;

  return (
    <div
      className={cn(
        'rounded-2xl border p-5 sm:p-7 space-y-5 animate-fadeIn shadow-sm',
        isCorrect
          ? 'bg-emerald-500/5 border-emerald-500/30'
          : 'bg-rose-500/5 border-rose-500/30'
      )}
    >
      {/* Status Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border/80">
        <div className="flex items-center gap-3">
          {isCorrect ? (
            <div className="w-9 h-9 rounded-xl bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 flex items-center justify-center shrink-0">
              <CheckCircle2 className="w-5 h-5" />
            </div>
          ) : (
            <div className="w-9 h-9 rounded-xl bg-rose-500/20 text-rose-400 border border-rose-500/30 flex items-center justify-center shrink-0">
              <XCircle className="w-5 h-5" />
            </div>
          )}

          <div>
            <h3
              className={cn(
                'text-base font-bold font-display',
                isCorrect ? 'text-emerald-400' : 'text-rose-400'
              )}
            >
              {isCorrect ? 'Correct! Outstanding Problem Solving' : 'Incorrect Approach'}
            </h3>
            <p className="text-xs text-text-secondary">
              {isCorrect
                ? 'Your logic is sound and matches the verified placement rubric.'
                : 'A mistake was logged in your retention notebook for spaced revision.'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-mono font-bold text-text-muted">
            Time Spent: <span className="text-text-primary">{result.timeSpentSeconds || 45}s</span>
          </span>
        </div>
      </div>

      {/* Answer Comparison */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
        <div className={cn(
          'p-3 rounded-xl border',
          isCorrect ? 'bg-surface border-border text-text-primary' : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
        )}>
          <span className="text-[10px] text-text-muted block uppercase">Your Selection</span>
          <span className="font-bold text-sm block mt-0.5">{result.userAnswer || 'No answer'}</span>
        </div>

        <div className="p-3 rounded-xl bg-surface border border-border text-text-primary">
          <span className="text-[10px] text-text-muted block uppercase">Correct Answer</span>
          <span className="font-bold text-sm text-emerald-400 block mt-0.5">{result.correctAnswer}</span>
        </div>
      </div>

      {/* Why Wrong Trap Explanation (if present) */}
      {!isCorrect && whyWrongExplanation && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-300 space-y-1.5">
          <div className="flex items-center gap-2 font-bold text-rose-400">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Common Conceptual Trap Detected</span>
          </div>
          <p className="leading-relaxed pl-6">{whyWrongExplanation}</p>
        </div>
      )}

      {/* Step-by-Step Official Explanation */}
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-xs font-bold text-text-primary uppercase tracking-wider font-mono">
          <BookOpen className="w-3.5 h-3.5 text-primary-400" />
          <span>Step-by-Step Solution</span>
        </div>
        <div className="p-4 rounded-xl bg-surface border border-border text-xs sm:text-sm text-text-secondary leading-relaxed whitespace-pre-wrap font-sans">
          {result.explanation || 'Apply standard quantitative logic to simplify expressions and compute baseline rates.'}
        </div>
      </div>

      {/* Formula & Shortcuts (if available) */}
      {(formulaUsed || shortcuts) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
          {formulaUsed && (
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1 text-xs">
              <span className="text-[10px] font-mono font-bold text-primary-400 uppercase flex items-center gap-1">
                <Sparkles className="w-3 h-3" /> Formula Used
              </span>
              <p className="font-mono text-text-primary font-medium">{formulaUsed}</p>
            </div>
          )}

          {shortcuts && (
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1 text-xs">
              <span className="text-[10px] font-mono font-bold text-amber-400 uppercase flex items-center gap-1">
                <Zap className="w-3 h-3" /> Speed Shortcut
              </span>
              <p className="text-text-primary leading-relaxed">{shortcuts}</p>
            </div>
          )}
        </div>
      )}

      {/* Action Footer */}
      <div className="pt-3 border-t border-border flex flex-col sm:flex-row items-center justify-between gap-3">
        {!isCorrect && onTrySimilar && (
          <button
            type="button"
            onClick={onTrySimilar}
            disabled={loadingSimilar}
            className="w-full sm:w-auto px-4 py-2 bg-surface hover:bg-surface-hover border border-border text-text-primary text-xs font-bold rounded-xl flex items-center justify-center gap-2 transition-colors cursor-pointer"
          >
            <RotateCcw className={cn('w-3.5 h-3.5 text-primary-400', loadingSimilar && 'animate-spin')} />
            <span>{loadingSimilar ? 'Loading Similar...' : 'Try Similar Problem'}</span>
          </button>
        )}

        <button
          type="button"
          onClick={onNext}
          className="w-full sm:w-auto ml-auto px-5 py-2.5 bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold rounded-xl shadow-md shadow-primary-500/20 active:scale-[0.98] transition-all flex items-center justify-center gap-2 cursor-pointer"
        >
          <span>{hasNext ? 'Next Question' : 'Complete Practice'}</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}

