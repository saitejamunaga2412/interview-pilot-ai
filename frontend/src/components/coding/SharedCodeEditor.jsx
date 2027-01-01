import React, { useEffect, useState } from 'react';
import Editor from '@monaco-editor/react';
import { useTheme } from '../../contexts/ThemeProvider';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import {
  Play,
  X,
  RotateCcw,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  HardDrive,
  Lightbulb,
  Cpu,
  Terminal,
  Info,
  Copy,
  Check,
  Type
} from 'lucide-react';

export default function SharedCodeEditor({
  questionId,
  code,
  onChange,
  language = 'javascript',
  onLanguageChange,
  onResetCode,
  onRun,
  onSubmit,
  output,
  executing = false,
  isSubmitting = false,
  mode = 'arena', // 'arena' | 'assessment'
  onClearOutput
}) {
  const { theme } = useTheme();
  const [localCode, setLocalCode] = useState(code || '');
  const [activeTestIndex, setActiveTestIndex] = useState(0);
  const [fontSize, setFontSize] = useState(13);
  const [copied, setCopied] = useState(false);

  // Sync external code changes
  useEffect(() => {
    setLocalCode(code || '');
  }, [code]);

  const handleCopyCode = async () => {
    if (!localCode) return;
    try {
      await navigator.clipboard.writeText(localCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (e) {
      // clipboard access fallback
    }
  };

  // Assessment mode auto-save
  useEffect(() => {
    if (mode !== 'assessment' || !questionId) return;
    const interval = setInterval(() => {
      if (localCode) {
        try {
          localStorage.setItem(`assessment_draft_${questionId}`, localCode);
        } catch (e) {
          // ignore storage quota issues
        }
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [localCode, mode, questionId]);

  const handleEditorChange = (val) => {
    const newCode = val ?? '';
    setLocalCode(newCode);
    if (onChange) onChange(newCode);
  };

  // Extract test results array if available
  const testResults = output?.data?.executionResult?.testResults || output?.report?.testResults || output?.testResults || null;

  return (
    <div className="flex-1 flex flex-col h-full bg-surface border border-border rounded-xl overflow-hidden shadow-xs">
      {/* 1. Editor Control Toolbar */}
      <div className="h-11 bg-surface-2 border-b border-border flex items-center justify-between px-3 sm:px-4 shrink-0 gap-2">
        {/* Language selector, Font Size & Reset */}
        <div className="flex items-center gap-2">
          <select
            value={language}
            onChange={(e) => onLanguageChange && onLanguageChange(e.target.value)}
            disabled={executing || isSubmitting}
            className="input-base h-8 text-xs py-1 px-2.5 rounded-lg border-border bg-surface text-text-primary font-medium focus:ring-1 focus:ring-primary-500 cursor-pointer"
            aria-label="Select programming language"
          >
            <option value="javascript">JavaScript (Node.js)</option>
            <option value="python">Python 3</option>
            <option value="java">Java</option>
            <option value="cpp">C++</option>
          </select>

          {/* Font Size Selector */}
          <div className="hidden lg:flex items-center gap-1 bg-surface px-1.5 py-0.5 rounded-lg border border-border text-[11px] font-mono text-text-secondary">
            <Type className="w-3 h-3 text-text-muted" />
            <select
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value))}
              className="bg-transparent text-text-primary focus:outline-none cursor-pointer"
              title="Editor font size"
            >
              <option value={12}>12px</option>
              <option value={13}>13px</option>
              <option value={14}>14px</option>
              <option value={16}>16px</option>
            </select>
          </div>

          {/* Copy Code button */}
          <button
            onClick={handleCopyCode}
            disabled={!localCode}
            className="hidden sm:inline-flex items-center gap-1 text-xs text-text-muted hover:text-text-primary px-2 py-1 rounded transition-colors"
            title="Copy editor code"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </button>

          {onResetCode && (
            <button
              onClick={onResetCode}
              disabled={executing || isSubmitting}
              className="hidden sm:inline-flex items-center gap-1 text-xs text-text-muted hover:text-text-primary px-2 py-1 rounded transition-colors"
              title="Reset to starter code"
            >
              <RotateCcw className="w-3 h-3" />
              <span>Reset</span>
            </button>
          )}
        </div>

        {/* Action Controls for Arena Mode inside toolbar */}
        {mode === 'arena' && (
          <div className="flex items-center gap-2">
            {onRun && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => onRun(localCode, language)}
                disabled={executing || isSubmitting || !localCode.trim()}
                className="h-8 text-xs gap-1.5 font-semibold"
              >
                <Play className={`w-3.5 h-3.5 text-emerald-500 ${executing && !isSubmitting ? 'animate-pulse' : ''}`} />
                <span>{executing && !isSubmitting ? 'Running...' : 'Run Code'}</span>
              </Button>
            )}

            {onSubmit && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => onSubmit(localCode, language)}
                disabled={executing || isSubmitting || !localCode.trim()}
                className="h-8 text-xs gap-1.5 font-semibold"
              >
                <span>{isSubmitting ? 'Submitting...' : 'Submit'}</span>
              </Button>
            )}
          </div>
        )}
      </div>

      {/* 2. Monaco Editor Canvas */}
      <div className="flex-1 relative min-h-[240px]">
        <Editor
          height="100%"
          language={language === 'cpp' ? 'cpp' : language}
          theme={theme === 'dark' ? 'vs-dark' : 'light'}
          value={localCode}
          onChange={handleEditorChange}
          options={{
            minimap: { enabled: false },
            fontSize: fontSize,
            lineHeight: Math.round(fontSize * 1.55),
            fontFamily: "'JetBrains Mono', Consolas, 'Fira Code', monospace",
            padding: { top: 12, bottom: 12 },
            scrollBeyondLastLine: false,
            smoothScrolling: true,
            automaticLayout: true,
            tabSize: 2,
            wordWrap: 'on',
            readOnly: executing || isSubmitting,
            formatOnPaste: true,
            renderLineHighlight: 'all',
          }}
        />
      </div>

      {/* 3. Execution & Submission Output Panel */}
      {output && (
        <div className="h-[45%] min-h-[180px] max-h-[50%] border-t border-border bg-surface flex flex-col shrink-0 animate-fade-in">
          {/* Output Panel Header */}
          <div className="h-9 px-3 sm:px-4 border-b border-border bg-surface-2 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-text-primary uppercase tracking-wider flex items-center gap-1.5">
                <Terminal className="w-3.5 h-3.5 text-primary-500" />
                {output.isSubmit ? 'Submission Results' : 'Execution Output'}
              </span>

              {/* Status Badge */}
              {output.status && (
                <Badge
                  variant={
                    output.status === 'Accepted' ? 'success' :
                    output.isUnavailable ? 'warning' :
                    output.status?.includes('Time') ? 'warning' : 'error'
                  }
                  pill
                  className="text-[11px] font-semibold"
                >
                  {output.status === 'Accepted' && <CheckCircle2 className="w-3 h-3 mr-1 inline" />}
                  {output.isUnavailable && <AlertTriangle className="w-3 h-3 mr-1 inline" />}
                  {output.status}
                </Badge>
              )}

              {/* Exact Evaluated Counts */}
              {output.isSubmit && output.data?.executionResult?.totalTests ? (
                <span className="text-[11px] font-mono text-text-muted hidden sm:inline">
                  ({output.data.executionResult.passedCount}/{output.data.executionResult.totalTests} passed)
                </span>
              ) : (!output.isSubmit && output.data?.visibleTotalCount ? (
                <span className="text-[11px] font-mono text-text-muted hidden sm:inline">
                  ({output.data.visiblePassedCount}/{output.data.visibleTotalCount} visible passed)
                </span>
              ) : null)}
            </div>

            <div className="flex items-center gap-3">
              {/* Timing & Memory */}
              {output.executionTime && (
                <div className="hidden sm:flex items-center gap-2 text-[11px] text-text-muted font-mono">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3 text-text-muted" />
                    {output.executionTime}
                  </span>
                  {output.memory && (
                    <span className="flex items-center gap-1">
                      <HardDrive className="w-3 h-3 text-text-muted" />
                      {output.memory}
                    </span>
                  )}
                </div>
              )}

              {/* Close / Clear Output */}
              {onClearOutput && (
                <button
                  onClick={onClearOutput}
                  className="text-text-muted hover:text-text-primary p-1 rounded hover:bg-surface-hover transition-colors"
                  aria-label="Clear output"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Output Content Body */}
          <div className="flex-1 p-3 sm:p-4 overflow-y-auto space-y-3 font-mono text-xs">
            {/* A. Truthful Execution Engine Unavailable Alert */}
            {output.isUnavailable && (
              <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 font-sans space-y-1">
                <div className="flex items-center gap-2 font-semibold text-xs">
                  <AlertTriangle className="w-4 h-4 shrink-0 text-amber-500" />
                  <span>Execution Engine Notice</span>
                </div>
                <p className="text-xs leading-relaxed text-amber-800 dark:text-amber-200">
                  Judge0 code execution service is not configured (<code className="px-1 py-0.5 rounded bg-amber-500/20 text-[11px]">JUDGE0_URL</code> unset in deployment). Real code evaluation is currently unavailable in this environment.
                </p>
              </div>
            )}

            {/* B. Hidden Tests Notice on Official Submission */}
            {output.isSubmit && output.data?.hiddenTestsNotice && (
              <div className="p-2.5 rounded-lg bg-surface-2 border border-border text-text-secondary text-xs flex items-center gap-2 font-sans">
                <Info className="w-4 h-4 text-primary-500 shrink-0" />
                <p className="leading-relaxed">{output.data.hiddenTestsNotice}</p>
              </div>
            )}

            {/* C. Test Cases Breakdown (When Available) */}
            {testResults && testResults.length > 0 && (
              <div className="space-y-2 font-sans">
                {/* Test case tabs */}
                <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
                  {testResults.map((tc, idx) => {
                    const isPassed = tc.passed;
                    const isSelected = activeTestIndex === idx;
                    const isHidden = tc.isHidden;
                    return (
                      <button
                        key={idx}
                        onClick={() => setActiveTestIndex(idx)}
                        className={`px-2.5 py-1 text-xs rounded-md font-mono flex items-center gap-1.5 transition-all cursor-pointer ${
                          isSelected
                            ? 'bg-surface-2 text-text-primary border border-border shadow-xs font-bold'
                            : 'text-text-muted hover:text-text-primary hover:bg-surface-2/50'
                        }`}
                      >
                        {isPassed ? (
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                        ) : tc.status === 'Execution Unavailable' ? (
                          <AlertTriangle className="w-3 h-3 text-amber-500" />
                        ) : (
                          <XCircle className="w-3 h-3 text-rose-500" />
                        )}
                        <span>Case {idx + 1}</span>
                        {isHidden && (
                          <span className="text-[10px] text-text-muted opacity-80">(Hidden)</span>
                        )}
                      </button>
                    );
                  })}
                </div>

                {/* Selected Test Case Inspection */}
                {testResults[activeTestIndex] && (
                  testResults[activeTestIndex].isHidden ? (
                    <div className="p-4 rounded-lg bg-surface-2 border border-border text-center space-y-1.5 font-sans">
                      <span className="font-semibold text-xs text-text-primary block">
                        Hidden Test Case #{activeTestIndex + 1}
                      </span>
                      <p className="text-[11px] text-text-muted leading-relaxed">
                        Input and expected output are private to preserve candidate evaluation integrity.
                      </p>
                      <div className="pt-1">
                        <Badge variant={testResults[activeTestIndex].passed ? 'success' : 'error'} pill className="text-[11px]">
                          {testResults[activeTestIndex].status}
                        </Badge>
                      </div>
                    </div>
                  ) : (
                    <div className="p-3 rounded-lg bg-surface-2 border border-border space-y-2 font-mono text-xs">
                      <div>
                        <span className="text-[10px] uppercase font-bold text-text-muted block mb-0.5 font-sans">
                          Input
                        </span>
                        <pre className="p-2 rounded bg-bg-base border border-border text-text-primary overflow-x-auto">
                          {testResults[activeTestIndex].input || '(no input)'}
                        </pre>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <div>
                          <span className="text-[10px] uppercase font-bold text-text-muted block mb-0.5 font-sans">
                            Expected Output
                          </span>
                          <pre className="p-2 rounded bg-bg-base border border-border text-emerald-600 dark:text-emerald-400 overflow-x-auto">
                            {testResults[activeTestIndex].expected || '(none)'}
                          </pre>
                        </div>

                        <div>
                          <span className="text-[10px] uppercase font-bold text-text-muted block mb-0.5 font-sans">
                            Actual Output
                          </span>
                          <pre className={`p-2 rounded bg-bg-base border overflow-x-auto ${
                            testResults[activeTestIndex].passed
                              ? 'border-emerald-500/30 text-emerald-600 dark:text-emerald-400'
                              : 'border-rose-500/30 text-rose-600 dark:text-rose-400'
                          }`}>
                            {testResults[activeTestIndex].actual || (testResults[activeTestIndex].status === 'Execution Unavailable' ? '(evaluation unavailable)' : '(empty)')}
                          </pre>
                        </div>
                      </div>
                    </div>
                  )
                )}
              </div>
            )}

            {/* C. Terminal Output / Stderr / Message */}
            {output.output && (!testResults || !output.isUnavailable) && (
              <div className="space-y-1">
                <span className="text-[10px] uppercase font-bold text-text-muted block font-sans">
                  Console Output
                </span>
                <pre className="p-3 rounded-lg bg-bg-base border border-border text-text-primary whitespace-pre-wrap leading-relaxed overflow-x-auto text-xs">
                  {output.output}
                </pre>
              </div>
            )}

            {/* D. AI Complexity & Debugger Insights (When Returned by Backend) */}
            {(output.aiComplexity || output.aiDebugger) && (
              <div className="pt-1 flex flex-wrap items-center gap-2 font-sans">
                {output.aiComplexity?.timeComplexity && output.aiComplexity.timeComplexity !== 'N/A' && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/20">
                    <Cpu className="w-3 h-3" />
                    Time: {output.aiComplexity.timeComplexity}
                  </span>
                )}
                {output.aiComplexity?.spaceComplexity && output.aiComplexity.spaceComplexity !== 'N/A' && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/20">
                    Space: {output.aiComplexity.spaceComplexity}
                  </span>
                )}
                {output.aiDebugger?.hint && (
                  <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-warning-500/10 text-warning-700 dark:text-warning-300 border border-warning-500/20">
                    <Lightbulb className="w-3 h-3 text-warning-500" />
                    {output.aiDebugger.hint}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
