import React from 'react';
import { Check, X, Flag } from 'lucide-react';
import { cn } from '../../utils/cn';

export default function QuestionPalette({
  questions,
  currentIndex,
  onSelectIndex,
  resultsMap = {}, // { [questionId]: { isCorrect, userAnswer } }
  answersMap = {}, // { [questionId]: answer }
  flaggedMap = {}, // { [questionId]: boolean }
}) {
  if (!questions || questions.length <= 1) return null;

  const total = questions.length;
  const answeredCount = questions.filter(
    (q) => resultsMap[q._id] !== undefined || answersMap[q._id] !== undefined
  ).length;
  const flaggedCount = questions.filter((q) => Boolean(flaggedMap[q._id])).length;
  const progressPercent = Math.round((answeredCount / total) * 100);

  return (
    <div className="bg-surface rounded-2xl border border-border p-4 space-y-3 shadow-xs">
      <div className="flex items-center justify-between text-xs flex-wrap gap-1">
        <span className="font-mono text-text-muted uppercase text-[10px] tracking-wider">
          QUESTION PALETTE
        </span>
        <div className="flex items-center gap-2 font-mono text-xs font-bold text-text-primary">
          <span>{answeredCount}/{total} Answered</span>
          {flaggedCount > 0 && (
            <span className="text-amber-400 flex items-center gap-1 text-[11px]">
              <Flag className="w-3 h-3 fill-amber-400" />
              {flaggedCount} Flagged
            </span>
          )}
        </div>
      </div>

      {/* Mini Progress Bar */}
      <div className="w-full bg-surface-2 h-1.5 rounded-full overflow-hidden border border-border/50">
        <div
          className="bg-primary-500 h-full rounded-full transition-all duration-300"
          style={{ width: `${progressPercent}%` }}
        />
      </div>

      {/* Question Number Pills */}
      <div className="flex flex-wrap gap-2 pt-1" role="tablist" aria-label="Question selector">
        {questions.map((q, idx) => {
          const isCurrent = idx === currentIndex;
          const res = resultsMap[q._id];
          const hasAnswer = answersMap[q._id] !== undefined || res !== undefined;
          const isFlagged = Boolean(flaggedMap[q._id]);

          let badgeStyle = 'bg-surface-2 text-text-secondary border-border hover:border-text-muted';

          if (res) {
            badgeStyle = res.isCorrect
              ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
              : 'bg-rose-500/15 text-rose-400 border-rose-500/30';
          } else if (hasAnswer) {
            badgeStyle = 'bg-primary-500/15 text-primary-400 border-primary-500/30';
          }

          if (isFlagged) {
            badgeStyle = cn(badgeStyle, 'border-amber-500/60 ring-1 ring-amber-500/30');
          }

          if (isCurrent) {
            badgeStyle = cn(badgeStyle, 'ring-2 ring-primary-500 ring-offset-2 ring-offset-bg-base font-extrabold');
          }

          return (
            <button
              key={q._id || idx}
              type="button"
              onClick={() => onSelectIndex(idx)}
              className={cn(
                'w-8 h-8 rounded-lg border font-mono text-xs font-bold flex items-center justify-center transition-all cursor-pointer relative',
                badgeStyle
              )}
              title={`Question ${idx + 1}${isFlagged ? ' (Marked for review)' : ''}${res ? (res.isCorrect ? ' - Correct' : ' - Incorrect') : hasAnswer ? ' - Answered' : ''}`}
              aria-label={`Jump to question ${idx + 1}${isFlagged ? ' (Flagged for review)' : ''}`}
            >
              {idx + 1}
              
              {/* Flagged marker top-left */}
              {isFlagged && (
                <span className="absolute -top-1 -left-1 w-2.5 h-2.5 rounded-full bg-amber-400 ring-1 ring-bg-base flex items-center justify-center">
                  <Flag className="w-1.5 h-1.5 text-black fill-black" />
                </span>
              )}

              {/* Evaluation marker top-right */}
              {res && (
                <span className="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full flex items-center justify-center">
                  {res.isCorrect ? (
                    <span className="w-2 h-2 rounded-full bg-emerald-400 ring-1 ring-bg-base" />
                  ) : (
                    <span className="w-2 h-2 rounded-full bg-rose-400 ring-1 ring-bg-base" />
                  )}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Legend */}
      <div className="pt-2 border-t border-border/50 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] text-text-muted font-mono">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-emerald-400" /> Correct
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-rose-400" /> Incorrect
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-sm bg-primary-500/40 border border-primary-500" /> Answered
        </span>
        <span className="flex items-center gap-1">
          <Flag className="w-2.5 h-2.5 text-amber-400 fill-amber-400" /> Flagged
        </span>
      </div>
    </div>
  );
}
