import React, { useState } from 'react';
import { Lightbulb, Sparkles, Building2, HelpCircle, CheckCircle2, ChevronRight, ChevronLeft, CornerDownLeft, Flag } from 'lucide-react';
import AnswerOption from './AnswerOption';
import { cn } from '../../utils/cn';

export default function QuestionCard({
  question,
  questionNumber,
  totalQuestions,
  selectedAnswer,
  isSubmitted,
  submittedResult,
  isSubmitting,
  isFlagged = false,
  onToggleFlag,
  onSelectOption,
  onSubmit,
  onNextQuestion,
  onPrevQuestion,
  hasNextQuestion,
  hasPrevQuestion,
}) {
  const [showHint, setShowHint] = useState(false);

  if (!question) return null;

  const options = question.options || [];
  const difficulty = question.difficulty || 'Medium';
  const hints = question.hints || [];
  const sourceName = question.sourceName || (question.provenance?.sourceType === 'previous_year' ? 'Previous Year' : 'Curated');
  const companyTags = question.companies || question.companyTags || [];

  const getDifficultyBadge = (diff) => {
    switch (diff.toLowerCase()) {
      case 'easy':
        return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
      case 'hard':
        return 'bg-rose-500/10 text-rose-400 border-rose-500/20';
      case 'medium':
      default:
        return 'bg-amber-500/10 text-amber-400 border-amber-500/20';
    }
  };

  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm p-5 sm:p-7 space-y-6">
      {/* Question Header Meta */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-mono text-xs font-bold text-text-primary px-2.5 py-1 rounded-lg bg-surface-2 border border-border">
            Q{questionNumber} {totalQuestions ? `of ${totalQuestions}` : ''}
          </span>
          <span className={cn('text-xs font-mono font-semibold px-2.5 py-0.5 rounded-full border', getDifficultyBadge(difficulty))}>
            {difficulty}
          </span>
          {companyTags.length > 0 && (
            <span className="text-[11px] font-mono text-cyan-400 bg-cyan-500/10 border border-cyan-500/20 px-2.5 py-0.5 rounded-full flex items-center gap-1">
              <Building2 className="w-3 h-3" />
              {companyTags.slice(0, 2).join(', ')}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {/* Mark for Review (Flag) */}
          {onToggleFlag && (
            <button
              type="button"
              onClick={onToggleFlag}
              aria-pressed={isFlagged}
              aria-label={isFlagged ? "Unmark question from review" : "Mark question for review"}
              className={cn(
                'text-xs font-semibold px-2.5 py-1 rounded-lg border flex items-center gap-1.5 transition-colors cursor-pointer',
                isFlagged
                  ? 'bg-amber-500/15 text-amber-400 border-amber-500/40 ring-1 ring-amber-500/30'
                  : 'bg-surface-2 text-text-secondary hover:text-text-primary border-border hover:bg-surface-hover'
              )}
            >
              <Flag className={cn('w-3.5 h-3.5', isFlagged ? 'fill-amber-400 text-amber-400' : 'text-text-muted')} />
              <span>{isFlagged ? 'Flagged' : 'Flag for Review'}</span>
            </button>
          )}

          {hints.length > 0 && (
            <button
              type="button"
              onClick={() => setShowHint(!showHint)}
              className={cn(
                'text-xs font-semibold px-2.5 py-1 rounded-lg border flex items-center gap-1.5 transition-colors cursor-pointer',
                showHint
                  ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                  : 'bg-surface-2 text-text-secondary hover:text-text-primary border-border hover:bg-surface-hover'
              )}
            >
              <Lightbulb className="w-3.5 h-3.5 text-amber-400" />
              <span>{showHint ? 'Hide Hint' : 'Hint'}</span>
            </button>
          )}

          <span className="text-[10px] font-mono text-text-muted bg-surface-2 px-2 py-1 rounded border border-border/60">
            {sourceName}
          </span>
        </div>
      </div>

      {/* Progressive Hint Reveal */}
      {showHint && hints.length > 0 && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs text-amber-300 space-y-1.5 animate-fadeIn">
          <div className="flex items-center gap-1.5 font-bold text-amber-400">
            <Lightbulb className="w-3.5 h-3.5" />
            <span>Problem Hint</span>
          </div>
          <ul className="list-disc list-inside space-y-1 pl-1 text-text-secondary">
            {hints.map((h, i) => (
              <li key={i} className="leading-relaxed">{h}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Question Statement */}
      <div className="space-y-3">
        {question.title && question.title !== question.questionText && (
          <h2 className="text-base sm:text-lg font-bold text-text-primary font-display tracking-tight">
            {question.title}
          </h2>
        )}
        <div className="text-sm sm:text-base text-text-primary leading-relaxed whitespace-pre-wrap font-sans">
          {question.questionText}
        </div>
      </div>

      {/* Answer Options Grid */}
      <div className="space-y-2.5 pt-2" role="radiogroup" aria-label="Answer options">
        {options.map((opt, idx) => {
          const isUserChoice = selectedAnswer === opt;
          const isCorrect = submittedResult ? (submittedResult.correctAnswer === opt) : false;

          return (
            <AnswerOption
              key={idx}
              index={idx}
              optionText={opt}
              isSelected={isUserChoice}
              isSubmitted={isSubmitted}
              isCorrect={isCorrect}
              isUserChoice={isUserChoice}
              disabled={isSubmitted || isSubmitting}
              onSelect={onSelectOption}
            />
          );
        })}
      </div>

      {/* Action Footer */}
      <div className="pt-4 border-t border-border flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="text-xs text-text-muted flex items-center gap-1.5 self-start sm:self-center">
          <CornerDownLeft className="w-3.5 h-3.5 text-text-muted" />
          <span>Press <kbd className="px-1 py-0.5 rounded bg-surface-2 border border-border font-mono text-[10px]">1-4</kbd> to select, <kbd className="px-1 py-0.5 rounded bg-surface-2 border border-border font-mono text-[10px]">Enter</kbd> to submit</span>
        </div>

        <div className="flex items-center gap-2.5 w-full sm:w-auto justify-end flex-wrap">
          {/* Previous Question Button */}
          {hasPrevQuestion && (
            <button
              type="button"
              onClick={onPrevQuestion}
              className="px-3.5 py-2.5 rounded-xl text-xs font-semibold text-text-secondary hover:text-text-primary bg-surface-2 hover:bg-surface-hover border border-border transition-all flex items-center gap-1 cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>Previous</span>
            </button>
          )}

          {!isSubmitted ? (
            <button
              type="button"
              onClick={onSubmit}
              disabled={!selectedAnswer || isSubmitting}
              className={cn(
                'w-full sm:w-auto px-5 py-2.5 rounded-xl text-xs font-bold text-white transition-all duration-150 flex items-center justify-center gap-2 cursor-pointer shadow-sm',
                selectedAnswer && !isSubmitting
                  ? 'bg-primary-600 hover:bg-primary-500 shadow-primary-500/25 active:scale-[0.98]'
                  : 'bg-surface-2 text-text-muted border border-border cursor-not-allowed opacity-60'
              )}
            >
              {isSubmitting ? (
                <>
                  <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  <span>Evaluating...</span>
                </>
              ) : (
                <>
                  <span>Submit Answer</span>
                  <CheckCircle2 className="w-3.5 h-3.5" />
                </>
              )}
            </button>
          ) : (
            <button
              type="button"
              onClick={onNextQuestion}
              className="w-full sm:w-auto px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-primary-600 to-indigo-600 hover:from-primary-500 hover:to-indigo-500 shadow-md shadow-primary-600/20 active:scale-[0.98] transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{hasNextQuestion ? 'Next Question' : 'Complete Practice'}</span>
              <ChevronRight className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
