import React from 'react';
import { Check, Code2, AlignLeft } from 'lucide-react';
import SharedCodeEditor from '../coding/SharedCodeEditor';

export default function QuestionRenderer({ question, answer, onAnswerChange }) {
  if (!question) return null;

  const OPTION_LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];

  // 1. Coding Question
  if (question.type === 'Coding') {
    return (
      <div className="space-y-3 mt-2">
        <div className="flex items-center justify-between text-xs font-mono text-text-muted px-1">
          <span className="flex items-center gap-1.5">
            <Code2 className="w-3.5 h-3.5 text-primary-400" />
            <span>Sandboxed Code Implementation</span>
          </span>
          <span>Official Evaluation Environment</span>
        </div>
        <div className="h-96 border border-border rounded-xl overflow-hidden shadow-sm bg-surface">
          <SharedCodeEditor
            questionId={question._id}
            code={typeof answer === 'object' ? (answer?.code || '') : (answer || '')}
            onChange={(val) => onAnswerChange({ code: val, language: answer?.language || 'javascript' })}
            language={answer?.language || 'javascript'}
            onLanguageChange={(lang) => onAnswerChange({ ...(typeof answer === 'object' ? answer : {}), language: lang })}
            mode="assessment"
          />
        </div>
      </div>
    );
  }

  // 2. MCQ Question
  if (question.type === 'MCQ' || (question.options && question.options.length > 0)) {
    return (
      <div className="space-y-3 mt-4">
        {question.options?.map((option, idx) => {
          const isSelected = answer === option;
          const letter = OPTION_LETTERS[idx] || String(idx + 1);

          return (
            <label
              key={idx}
              className={`group flex items-center justify-between p-4 rounded-xl border transition-all cursor-pointer select-none ${
                isSelected
                  ? 'border-primary-500 bg-primary-500/15 text-primary-400 shadow-sm'
                  : 'border-border bg-surface hover:bg-surface-2 hover:border-border-strong text-text-primary'
              }`}
            >
              <div className="flex items-center gap-3.5 flex-1 pr-4">
                <span className={`w-7 h-7 rounded-lg font-mono text-xs font-bold flex items-center justify-center shrink-0 transition-colors ${
                  isSelected
                    ? 'bg-primary-500 text-white shadow-sm'
                    : 'bg-surface-2 text-text-secondary group-hover:text-text-primary group-hover:bg-surface-hover'
                }`}>
                  {letter}
                </span>
                <span className="text-sm font-medium leading-relaxed">
                  {option}
                </span>
              </div>

              <div className="shrink-0 flex items-center">
                <input
                  type="radio"
                  name={`q-${question._id}`}
                  value={option}
                  checked={isSelected}
                  onChange={(e) => onAnswerChange(e.target.value)}
                  className="sr-only"
                />
                <div className={`w-5 h-5 rounded-full border flex items-center justify-center transition-colors ${
                  isSelected
                    ? 'border-primary-500 bg-primary-500 text-white'
                    : 'border-border-strong bg-surface group-hover:border-text-secondary'
                }`}>
                  {isSelected && <Check className="w-3.5 h-3.5 stroke-[3]" />}
                </div>
              </div>
            </label>
          );
        })}
      </div>
    );
  }

  // 3. Subjective / Theory / Fill Blank
  const textValue = typeof answer === 'string' ? answer : '';
  const wordCount = textValue.trim() ? textValue.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-2 mt-4">
      <div className="flex items-center justify-between text-xs font-mono text-text-muted px-1">
        <span className="flex items-center gap-1.5">
          <AlignLeft className="w-3.5 h-3.5 text-primary-400" />
          <span>Written Explanation</span>
        </span>
        <span>{wordCount} words</span>
      </div>
      <textarea
        className="w-full h-52 p-4 text-sm bg-surface-2 border border-border rounded-xl focus:border-primary-500 focus:ring-1 focus:ring-primary-500 text-text-primary font-mono placeholder:text-text-muted leading-relaxed outline-none transition-colors"
        placeholder="Structure your answer methodically. Mention core principles, assumptions, and practical examples..."
        value={textValue}
        onChange={(e) => onAnswerChange(e.target.value)}
      />
    </div>
  );
}
