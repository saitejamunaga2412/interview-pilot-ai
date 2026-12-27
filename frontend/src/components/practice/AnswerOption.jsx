import React from 'react';
import { Check, X } from 'lucide-react';
import { cn } from '../../utils/cn';

/**
 * AnswerOption - Interactive, accessible option button for MCQ questions.
 * Supports keyboard hints [A-D / 1-4], selection, and post-submission evaluated states.
 */
export default function AnswerOption({
  index,
  optionText,
  isSelected,
  isSubmitted,
  isCorrect,
  isUserChoice,
  disabled,
  onSelect,
}) {
  const letters = ['A', 'B', 'C', 'D', 'E', 'F'];
  const letter = letters[index] || String.fromCharCode(65 + index);
  const keyNumber = index + 1;

  // Determine state styling
  let containerStyles = 'bg-surface border-border text-text-primary hover:border-primary-500/50 hover:bg-surface-hover';
  let badgeStyles = 'bg-surface-2 text-text-secondary border-border';
  let icon = null;

  if (isSubmitted) {
    if (isCorrect) {
      // Correct answer (green)
      containerStyles = 'bg-emerald-500/10 border-emerald-500 text-emerald-400 font-medium ring-1 ring-emerald-500/30';
      badgeStyles = 'bg-emerald-500 text-white border-emerald-500';
      icon = <Check className="w-4 h-4 text-emerald-400 shrink-0" />;
    } else if (isUserChoice && !isCorrect) {
      // User's wrong answer (red)
      containerStyles = 'bg-rose-500/10 border-rose-500 text-rose-400 font-medium ring-1 ring-rose-500/30';
      badgeStyles = 'bg-rose-500 text-white border-rose-500';
      icon = <X className="w-4 h-4 text-rose-400 shrink-0" />;
    } else {
      // Other unselected options post-submission
      containerStyles = 'bg-surface/50 border-border/60 text-text-muted opacity-75';
      badgeStyles = 'bg-surface-2 text-text-muted border-border/60';
    }
  } else if (isSelected) {
    // Selected before submission
    containerStyles = 'bg-primary-500/10 border-primary-500 text-primary-400 font-semibold ring-1 ring-primary-500/40 shadow-sm';
    badgeStyles = 'bg-primary-600 text-white border-primary-500';
  }

  return (
    <button
      type="button"
      role="radio"
      aria-checked={isSelected}
      disabled={disabled}
      onClick={() => !disabled && onSelect(optionText)}
      className={cn(
        'w-full text-left p-3.5 sm:p-4 rounded-xl border transition-all duration-150 flex items-center justify-between gap-3 group focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500',
        disabled ? 'cursor-default' : 'cursor-pointer active:scale-[0.995]',
        containerStyles
      )}
    >
      <div className="flex items-center gap-3 min-w-0">
        <span
          className={cn(
            'w-7 h-7 rounded-lg border flex items-center justify-center font-mono text-xs font-bold shrink-0 transition-colors',
            badgeStyles
          )}
        >
          {letter}
        </span>
        <span className="text-xs sm:text-sm leading-relaxed break-words">
          {optionText}
        </span>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        {!isSubmitted && (
          <span className="hidden sm:inline-block text-[10px] font-mono text-text-muted px-1.5 py-0.5 rounded bg-surface-2/60 border border-border/40 opacity-0 group-hover:opacity-100 transition-opacity">
            Key {keyNumber}
          </span>
        )}
        {icon}
      </div>
    </button>
  );
}

