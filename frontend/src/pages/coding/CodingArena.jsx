import React, { useState, useEffect, useRef, Suspense, lazy } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { codingService } from '../../services/codingService';
import SharedCodeEditor from '../../components/coding/SharedCodeEditor';
import { LoadingState, ErrorState } from '../../components/ui/States';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import TopicNotes from '../../components/learning/TopicNotes';
import API from '../../services/api';

const CodingExecutionFlowPanel = lazy(() => import('../../components/coding/CodingExecutionFlowPanel'));
import {
  Play,
  Send,
  Lightbulb,
  Bookmark,
  BookmarkCheck,
  ArrowLeft,
  X,
  FileCode2,
  Terminal,
  CheckCircle2,
  Clock,
  Zap,
  Building2,
  BookOpen,
  Code2,
  Cpu,
  Layers,
  HelpCircle
} from 'lucide-react';

const DIFFICULTY_CONFIG = {
  easy: { label: 'Easy', variant: 'success' },
  medium: { label: 'Medium', variant: 'warning' },
  hard: { label: 'Hard', variant: 'error' },
};

export default function CodingArena() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [problem, setProblem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [language, setLanguage] = useState('javascript');
  const [code, setCode] = useState('');
  const [activeLeftTab, setActiveLeftTab] = useState('problem'); // 'problem' | 'testcases' | 'solutions' | 'notes'
  const [mobileWorkspaceTab, setMobileWorkspaceTab] = useState('problem'); // 'problem' | 'editor' | 'output'
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [isResetConfirmOpen, setIsResetConfirmOpen] = useState(false);

  const [executing, setExecuting] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [output, setOutput] = useState(null);
  const activeSubmissionKeyRef = useRef(null);

  useEffect(() => {
    let isMounted = true;
    const fetchProblem = async () => {
      try {
        console.log("ARENA FETCH PROBLEM ID:", id);
        setLoading(true);
        setError(null);
        const res = await codingService.getProblemDetails(id);
        const data = res.data || res;
        console.log("ARENA PROBLEM LOADED:", data?.title);

        if (!isMounted) return;
        setProblem(data);

        // Pick starter code
        if (data.starterCode) {
          if (data.starterCode.javascript) {
            setCode(data.starterCode.javascript);
            setLanguage('javascript');
          } else {
            const firstLang = Object.keys(data.starterCode)[0];
            if (firstLang) {
              setCode(data.starterCode[firstLang]);
              setLanguage(firstLang);
            }
          }
        }

        // Check bookmark status
        try {
          const bkRes = await API.get(`/user-actions/bookmarks/check?entityId=${id}&entityType=Problem`);
          if (isMounted) {
            setIsBookmarked(Boolean(bkRes.data?.bookmarked));
          }
        } catch (bkErr) {
          // graceful fallback
        }
      } catch (err) {
        console.error("ARENA FETCH PROBLEM ERROR:", err);
        if (isMounted) {
          setError(err.response?.data?.detail || err.response?.data?.message || err.message || 'Problem not found or unavailable.');
        }
      } finally {
        console.log("ARENA FETCH PROBLEM FINISHED, isMounted:", isMounted);
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchProblem();
    return () => { isMounted = false; };
  }, [id]);

  const toggleBookmark = async () => {
    try {
      const res = await API.post('/user-actions/bookmarks/toggle', {
        entityId: id,
        entityType: 'Problem',
        title: problem?.title || 'Coding Problem',
        url: `/arena/${id}`
      });
      setIsBookmarked(Boolean(res.data?.bookmarked));
    } catch (err) {
      console.error('Bookmark toggle failed:', err);
    }
  };

  const handleLanguageChange = (newLang) => {
    setLanguage(newLang);
    if (problem?.starterCode && problem.starterCode[newLang]) {
      setCode(problem.starterCode[newLang]);
    }
  };

  const handleRequestReset = () => {
    setIsResetConfirmOpen(true);
  };

  const handleConfirmReset = () => {
    if (problem?.starterCode && problem.starterCode[language]) {
      setCode(problem.starterCode[language]);
    } else {
      setCode('');
    }
    setIsResetConfirmOpen(false);
  };

  // Run Code (temporary execution on visible test cases only)
  const handleRun = async (overrideCode, overrideLang) => {
    const runCode = overrideCode ?? code;
    const runLang = overrideLang ?? language;
    if (!runCode || !runCode.trim() || executing || isSubmitting) return;

    setExecuting(true);
    setIsSubmitting(false);
    try {
      const res = await codingService.executeCode(id, runCode, runLang);
      const data = res.data || {};
      const exec = data.executionResult || data;
      const rawStatus = data.status || exec.status || 'Accepted';
      const isUnavailable = rawStatus === 'Execution Unavailable' || rawStatus === 'Service Unavailable';

      const outputPayload = {
        status: rawStatus,
        output: isUnavailable
          ? (exec.stderr || data.message || "Code execution service is not configured. Real code evaluation is currently unavailable in this environment.")
          : (exec.stderr || exec.compile_output || exec.stdout || data.message || (rawStatus === 'Accepted' ? 'All visible test cases passed.' : 'Execution completed.')),
        executionTime: exec.time ? `${exec.time}s` : null,
        memory: exec.memory ? `${exec.memory} KB` : null,
        isUnavailable,
        isSubmit: false,
        testResults: exec.testResults || null,
        aiDebugger: data.aiDebugger || null,
        aiComplexity: data.aiComplexity || null,
        data
      };

      setOutput(outputPayload);
      if (window.innerWidth < 768) {
        setMobileWorkspaceTab('output');
      }
    } catch (err) {
      const is503 = err.response?.status === 503;
      const errMsg = err.response?.data?.detail || err.response?.data?.message || err.message || (is503 ? "Code execution service is temporarily unavailable." : "Execution failed.");
      setOutput({
        status: is503 ? 'Service Unavailable' : 'Execution Error',
        output: errMsg,
        isUnavailable: is503,
        isSubmit: false
      });
      if (window.innerWidth < 768) {
        setMobileWorkspaceTab('output');
      }
    } finally {
      setExecuting(false);
    }
  };

  // Submit Code (evaluates against all configured tests and persists official submission with idempotency)
  const handleSubmit = async (overrideCode, overrideLang, isRetry = false) => {
    const subCode = overrideCode ?? code;
    const subLang = overrideLang ?? language;
    if (!subCode || !subCode.trim() || executing || isSubmitting) return;

    let idempotencyKey;
    if (isRetry && activeSubmissionKeyRef.current) {
      idempotencyKey = activeSubmissionKeyRef.current;
    } else {
      idempotencyKey = typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : `sub_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
      activeSubmissionKeyRef.current = idempotencyKey;
    }

    setExecuting(true);
    setIsSubmitting(true);
    try {
      const res = await codingService.submitCode(id, subCode, subLang, idempotencyKey);
      activeSubmissionKeyRef.current = null;
      const data = res.data || {};
      const exec = data.executionResult || data;
      const rawStatus = data.status || exec.status || 'Accepted';
      const isUnavailable = rawStatus === 'Execution Unavailable' || rawStatus === 'Service Unavailable';

      const outputPayload = {
        status: rawStatus,
        output: isUnavailable
          ? (exec.stderr || data.message || "Code execution service is not configured. Real code evaluation is currently unavailable in this environment.")
          : (exec.stderr || exec.compile_output || exec.stdout || data.message || (rawStatus === 'Accepted' ? 'All configured test cases passed! Submission accepted.' : 'Submission completed.')),
        executionTime: exec.time ? `${exec.time}s` : null,
        memory: exec.memory ? `${exec.memory} KB` : null,
        isSubmit: true,
        isUnavailable,
        testResults: exec.testResults || null,
        submission: data.submission || null,
        hasHiddenTests: data.hasHiddenTests ?? false,
        hiddenTestsNotice: data.hiddenTestsNotice || null,
        report: data.report || null,
        aiDebugger: data.aiDebugger || null,
        aiComplexity: data.aiComplexity || null,
        data
      };

      setOutput(outputPayload);
      if (window.innerWidth < 768) {
        setMobileWorkspaceTab('output');
      }
    } catch (err) {
      const is503 = err.response?.status === 503;
      const errMsg = err.response?.data?.detail || err.response?.data?.message || err.message || (is503 ? "Code execution service is temporarily unavailable." : "Submission failed.");
      setOutput({
        status: is503 ? 'Service Unavailable' : 'Submission Error',
        output: errMsg,
        isUnavailable: is503,
        isSubmit: true
      });
      if (window.innerWidth < 768) {
        setMobileWorkspaceTab('output');
      }
    } finally {
      setExecuting(false);
      setIsSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="py-16">
        <LoadingState text="Loading Coding Workspace..." />
      </div>
    );
  }

  if (error || !problem) {
    return (
      <div className="py-12">
        <ErrorState
          title="Problem Not Found"
          message={error || "The requested coding problem could not be loaded."}
          action={
            <Link to="/arena">
              <Button variant="outline" size="sm" className="gap-1.5">
                <ArrowLeft className="w-4 h-4" /> Back to Arena
              </Button>
            </Link>
          }
        />
      </div>
    );
  }

  const diffKey = (problem.difficulty || 'easy').toLowerCase();
  const diffConf = DIFFICULTY_CONFIG[diffKey] || DIFFICULTY_CONFIG.easy;

  return (
    <div className="flex flex-col h-[calc(100vh-6.5rem)] min-h-[620px] max-w-full overflow-hidden animate-fade-in -mx-4 sm:-mx-6 lg:-mx-8 -my-4 sm:-my-6 lg:-my-8">
      {/* 1. Dedicated Workspace Header */}
      <div className="bg-surface border-b border-border shrink-0 z-10">
        <div className="h-14 flex items-center justify-between px-3 sm:px-6 gap-2">
          {/* Left: Navigation and Title */}
          <div className="flex items-center gap-2 sm:gap-3 min-w-0 flex-1">
            <Link
              to="/arena"
              className="flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-text-muted hover:text-text-primary px-2 py-1 rounded-lg hover:bg-surface-hover transition-colors shrink-0"
              title="Return to Coding Arena"
            >
              <ArrowLeft className="w-4 h-4" />
              <span className="hidden sm:inline">Arena</span>
            </Link>

            <div className="w-px h-4 bg-border shrink-0" />

            <h1 className="text-xs sm:text-sm md:text-base font-bold text-text-primary truncate">
              {problem.title}
            </h1>

            <Badge variant={diffConf.variant} pill className="text-[10px] sm:text-[11px] font-semibold shrink-0">
              {problem.difficulty || 'Easy'}
            </Badge>

            {problem.pattern && (
              <span className="hidden lg:inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/20 shrink-0">
                <Zap className="w-3 h-3 text-primary-500" />
                {problem.pattern.name || 'Pattern'}
              </span>
            )}
          </div>

          {/* Right: Actions, Bookmark, Desktop Execution */}
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={toggleBookmark}
              className="p-1.5 sm:p-2 rounded-lg text-text-muted hover:text-text-primary hover:bg-surface-hover transition-colors cursor-pointer"
              title={isBookmarked ? "Remove Bookmark" : "Bookmark Problem"}
              aria-label="Bookmark"
            >
              {isBookmarked ? (
                <BookmarkCheck className="w-4 h-4 text-primary-600 dark:text-primary-400" fill="currentColor" />
              ) : (
                <Bookmark className="w-4 h-4" />
              )}
            </button>

            {/* Desktop Execution Buttons */}
            <div className="hidden md:flex items-center gap-2 pl-2 border-l border-border">
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleRun()}
                disabled={executing || isSubmitting || !code.trim()}
                className="h-8 text-xs gap-1.5 font-semibold"
              >
                <Play className={`w-3.5 h-3.5 text-emerald-500 ${executing && !isSubmitting ? 'animate-pulse' : ''}`} />
                <span>{executing && !isSubmitting ? 'Running...' : 'Run Code'}</span>
              </Button>

              <Button
                variant="primary"
                size="sm"
                onClick={() => handleSubmit()}
                disabled={executing || isSubmitting || !code.trim()}
                className="h-8 text-xs gap-1.5 font-semibold"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{isSubmitting ? 'Submitting...' : 'Submit'}</span>
              </Button>
            </div>
          </div>
        </div>

        {/* Mobile-only Segmented Sub-bar for Workspace Mode */}
        <div className="flex md:hidden items-center justify-around px-3 py-1.5 bg-surface-2 border-t border-border">
          {[
            { key: 'problem', label: 'Description', icon: FileCode2 },
            { key: 'editor', label: 'Code Editor', icon: Code2 },
            { key: 'output', label: 'Results', icon: Terminal, count: output ? 1 : 0 }
          ].map(tab => {
            const Icon = tab.icon;
            const isSelected = mobileWorkspaceTab === tab.key;
            return (
              <button
                key={tab.key}
                onClick={() => setMobileWorkspaceTab(tab.key)}
                className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 text-xs font-semibold rounded-md transition-all cursor-pointer ${
                  isSelected
                    ? 'bg-surface text-primary-600 dark:text-primary-400 shadow-xs font-bold'
                    : 'text-text-muted hover:text-text-primary'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
                {tab.count > 0 && <span className="w-1.5 h-1.5 rounded-full bg-primary-500" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* 2. Main Workspace Body */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Pane: Problem Description & Editorial */}
        <div className={`
          flex-col bg-surface border-r border-border overflow-hidden
          ${mobileWorkspaceTab === 'problem' ? 'flex w-full' : 'hidden'}
          md:flex md:w-[45%] lg:w-[42%] shrink-0
        `}>
          {/* Sub-tabs header */}
          <div className="h-10 bg-surface-2 border-b border-border flex items-center px-2 shrink-0 overflow-x-auto">
            {[
              { id: 'problem', label: 'Description', icon: FileCode2 },
              { id: 'testcases', label: 'Test Cases', icon: Terminal },
              { id: 'visual', label: 'Execution Flow', icon: Cpu },
              { id: 'solutions', label: 'Editorial', icon: BookOpen },
              { id: 'notes', label: 'Notes', icon: HelpCircle }
            ].map(t => {
              const Icon = t.icon;
              const isActive = activeLeftTab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setActiveLeftTab(t.id)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md transition-all cursor-pointer whitespace-nowrap ${
                    isActive
                      ? 'bg-surface text-primary-600 dark:text-primary-400 shadow-xs'
                      : 'text-text-muted hover:text-text-primary hover:bg-surface/50'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{t.label}</span>
                </button>
              );
            })}
          </div>

          {/* Sub-tabs content */}
          <div className="flex-1 p-4 sm:p-6 overflow-y-auto space-y-6 text-sm text-text-primary">
            {/* Description Tab */}
            {activeLeftTab === 'problem' && (
              <div className="space-y-6">
                {/* Meta Pills: Pattern and Tags */}
                <div className="flex flex-wrap items-center gap-1.5">
                  {problem.pattern && (
                    <span className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/20 font-medium">
                      <Zap className="w-3 h-3 text-primary-500" />
                      Pattern: {problem.pattern.name}
                    </span>
                  )}

                  {Array.isArray(problem.companyTags) && problem.companyTags.map(c => (
                    <span
                      key={c}
                      className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-purple-500/10 text-purple-700 dark:text-purple-300 border border-purple-500/20 font-medium"
                    >
                      <Building2 className="w-3 h-3 text-purple-500" />
                      {c}
                    </span>
                  ))}
                </div>

                {/* Problem Statement */}
                <div className="prose prose-sm dark:prose-invert max-w-none">
                  <p className="whitespace-pre-wrap leading-relaxed text-text-primary font-normal">
                    {problem.questionText || problem.description || 'No detailed prompt provided.'}
                  </p>
                </div>

                {/* Constraints */}
                {Array.isArray(problem.constraints) && problem.constraints.length > 0 && (
                  <div className="space-y-2 pt-2 border-t border-border">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-text-muted flex items-center gap-1.5 font-mono">
                      <span>Constraints</span>
                    </h3>
                    <ul className="space-y-1.5 pl-2 font-mono text-xs text-text-secondary">
                      {problem.constraints.map((c, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="text-primary-500 font-bold">•</span>
                          <span>{c}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Sample Examples */}
                {Array.isArray(problem.testCases) && problem.testCases.length > 0 && (
                  <div className="space-y-3 pt-2 border-t border-border">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-text-muted font-mono">
                      Sample Examples
                    </h3>
                    <div className="space-y-2.5">
                      {problem.testCases.slice(0, 2).map((tc, idx) => (
                        <div key={idx} className="p-3 rounded-lg bg-surface-2 border border-border space-y-1.5 font-mono text-xs">
                          <span className="text-[11px] font-sans font-semibold text-text-muted">
                            Example {idx + 1}
                          </span>
                          <div>
                            <span className="text-text-muted">Input: </span>
                            <span className="text-text-primary">{tc.input || '(empty)'}</span>
                          </div>
                          <div>
                            <span className="text-text-muted">Expected: </span>
                            <span className="text-emerald-600 dark:text-emerald-400 font-semibold">{tc.expectedOutput || '(empty)'}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Hints Accordion */}
                {Array.isArray(problem.hints) && problem.hints.length > 0 && (
                  <div className="space-y-2 pt-2 border-t border-border">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-text-muted font-mono">
                      Algorithmic Hints
                    </h3>
                    <div className="space-y-2">
                      {problem.hints.map((hint, i) => (
                        <details key={i} className="group border border-border rounded-lg bg-surface-2">
                          <summary className="px-3.5 py-2 cursor-pointer font-medium text-xs flex items-center justify-between text-text-secondary hover:text-text-primary">
                            <span className="flex items-center gap-2">
                              <Lightbulb className="w-3.5 h-3.5 text-warning-500" /> Hint {i + 1}
                            </span>
                            <span className="text-[10px] text-text-muted group-open:rotate-180 transition-transform">▼</span>
                          </summary>
                          <div className="px-3.5 pb-3 pt-1 text-xs text-text-primary border-t border-border/50 leading-relaxed font-normal">
                            {hint}
                          </div>
                        </details>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Test Cases Tab */}
            {activeLeftTab === 'testcases' && (
              <div className="space-y-4">
                <h3 className="text-xs font-bold uppercase tracking-wider text-text-muted font-mono">
                  Sample Test Cases
                </h3>
                {Array.isArray(problem.testCases) && problem.testCases.length > 0 ? (
                  problem.testCases.map((tc, idx) => (
                    <div key={idx} className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-2 font-mono text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-text-primary font-sans">
                          Test Case #{idx + 1}
                        </span>
                        {tc.isHidden && (
                          <Badge variant="secondary" className="text-[10px]">Hidden Evaluation</Badge>
                        )}
                      </div>
                      <div>
                        <span className="text-[10px] uppercase font-bold text-text-muted block mb-0.5 font-sans">Input</span>
                        <pre className="p-2 rounded bg-bg-base border border-border text-text-primary overflow-x-auto">
                          {tc.input || '(empty)'}
                        </pre>
                      </div>
                      <div>
                        <span className="text-[10px] uppercase font-bold text-text-muted block mb-0.5 font-sans">Expected Output</span>
                        <pre className="p-2 rounded bg-bg-base border border-border text-emerald-600 dark:text-emerald-400 overflow-x-auto">
                          {tc.expectedOutput || '(empty)'}
                        </pre>
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-text-muted">No explicit sample test cases provided.</p>
                )}
              </div>
            )}

            {/* Solutions / Editorial Tab */}
            {activeLeftTab === 'solutions' && (
              <div className="space-y-6">
                {problem.optimalSolution ? (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="font-bold text-sm text-emerald-600 dark:text-emerald-400">
                        Optimal Approach
                      </h3>
                      <div className="flex items-center gap-2 text-xs font-mono text-text-muted">
                        <span>Time: {problem.optimalSolution.timeComplexity || 'O(n)'}</span>
                        <span>Space: {problem.optimalSolution.spaceComplexity || 'O(1)'}</span>
                      </div>
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed">
                      {problem.optimalSolution.explanation || 'Optimal algorithmic solution using target pattern.'}
                    </p>
                    {problem.optimalSolution.code && (
                      <pre className="p-3 rounded-lg bg-bg-base border border-border overflow-x-auto text-xs font-mono text-text-primary">
                        <code>{problem.optimalSolution.code}</code>
                      </pre>
                    )}
                  </div>
                ) : null}

                {problem.bruteForce ? (
                  <div className="space-y-3 pt-4 border-t border-border">
                    <div className="flex items-center justify-between">
                      <h3 className="font-bold text-sm text-text-primary">
                        Brute Force Approach
                      </h3>
                      <div className="flex items-center gap-2 text-xs font-mono text-text-muted">
                        <span>Time: {problem.bruteForce.timeComplexity || 'O(n²)'}</span>
                        <span>Space: {problem.bruteForce.spaceComplexity || 'O(1)'}</span>
                      </div>
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed">
                      {problem.bruteForce.explanation || 'Baseline approach for initial correctness.'}
                    </p>
                    {problem.bruteForce.code && (
                      <pre className="p-3 rounded-lg bg-bg-base border border-border overflow-x-auto text-xs font-mono text-text-primary">
                        <code>{problem.bruteForce.code}</code>
                      </pre>
                    )}
                  </div>
                ) : null}

                {!problem.optimalSolution && !problem.bruteForce && (
                  <div className="text-center py-8 text-text-muted space-y-1">
                    <BookOpen className="w-8 h-8 mx-auto text-text-muted opacity-50 mb-2" />
                    <p className="text-xs font-semibold">Editorial in progress</p>
                    <p className="text-[11px]">Solve the problem first, or consult the algorithmic hints!</p>
                  </div>
                )}
              </div>
            )}

            {/* Execution Flow & Memory Trace Tab */}
            {activeLeftTab === 'visual' && (
              <Suspense fallback={<div className="py-10 text-center text-xs font-mono text-text-muted">Loading Execution Flow Visualizer...</div>}>
                <CodingExecutionFlowPanel
                  problem={problem}
                  language={language}
                  executionOutput={output}
                />
              </Suspense>
            )}

            {/* Notes Tab */}
            {activeLeftTab === 'notes' && (
              <div className="h-full min-h-[400px]">
                <TopicNotes topicId={id} />
              </div>
            )}
          </div>
        </div>

        {/* Right Pane: Code Editor & Execution Results */}
        <div className={`
          flex-1 flex-col bg-bg-base overflow-hidden
          ${mobileWorkspaceTab === 'editor' ? 'flex w-full' : (mobileWorkspaceTab === 'output' ? 'hidden' : 'hidden md:flex')}
        `}>
          <SharedCodeEditor
            questionId={id}
            code={code}
            onChange={setCode}
            language={language}
            onLanguageChange={handleLanguageChange}
            onResetCode={handleRequestReset}
            onRun={(c, l) => handleRun(c, l)}
            onSubmit={(c, l) => handleSubmit(c, l)}
            output={output}
            executing={executing}
            isSubmitting={isSubmitting}
            mode="arena"
            onClearOutput={() => setOutput(null)}
          />
        </div>

        {/* Mobile Dedicated Output View */}
        {mobileWorkspaceTab === 'output' && (
          <div className="flex-1 flex flex-col bg-surface p-4 overflow-y-auto md:hidden">
            <div className="flex items-center justify-between pb-3 border-b border-border mb-3">
              <span className="font-bold text-sm text-text-primary">Execution Results</span>
              {output && (
                <Badge
                  variant={
                    output.status === 'Accepted' ? 'success' :
                    output.isUnavailable ? 'warning' : 'error'
                  }
                  pill
                  className="text-xs font-semibold"
                >
                  {output.status}
                </Badge>
              )}
            </div>

            {output ? (
              <div className="space-y-3 font-mono text-xs">
                {output.isUnavailable && (
                  <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 font-sans space-y-1">
                    <div className="flex items-center gap-2 font-semibold text-xs">
                      <Terminal className="w-4 h-4 shrink-0 text-amber-500" />
                      <span>Execution Notice</span>
                    </div>
                    <p className="text-xs leading-relaxed text-amber-800 dark:text-amber-200">
                      Judge0 execution service is unconfigured. Real code execution is currently unavailable.
                    </p>
                  </div>
                )}

                <div className="space-y-1">
                  <span className="text-[10px] uppercase font-bold text-text-muted font-sans block">Output</span>
                  <pre className="p-3 rounded-lg bg-bg-base border border-border text-text-primary whitespace-pre-wrap overflow-x-auto text-xs">
                    {output.output}
                  </pre>
                </div>

                {output.executionTime && (
                  <div className="flex items-center gap-3 text-text-muted text-[11px]">
                    <span>Time: {output.executionTime}</span>
                    {output.memory && <span>Memory: {output.memory}</span>}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-12 text-text-muted">
                <Terminal className="w-8 h-8 mx-auto mb-2 opacity-50" />
                <p className="text-xs">No execution output yet. Run or submit your code to see results.</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* 3. Mobile Floating Action Bar */}
      <div className="flex md:hidden items-center justify-between p-3 bg-surface border-t border-border shrink-0 z-20">
        <div className="text-xs font-mono text-text-muted truncate max-w-[120px]">
          {language}
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleRun()}
            disabled={executing || isSubmitting || !code.trim()}
            className="h-9 text-xs gap-1.5"
          >
            <Play className={`w-3.5 h-3.5 text-emerald-500 ${executing && !isSubmitting ? 'animate-pulse' : ''}`} />
            <span>{executing && !isSubmitting ? 'Running...' : 'Run'}</span>
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => handleSubmit()}
            disabled={executing || isSubmitting || !code.trim()}
            className="h-9 text-xs gap-1.5"
          >
            <Send className="w-3.5 h-3.5" />
            <span>{isSubmitting ? 'Submitting...' : 'Submit'}</span>
          </Button>
        </div>
      </div>

      {/* Reset Confirmation Dialog */}
      <ConfirmDialog
        isOpen={isResetConfirmOpen}
        onClose={() => setIsResetConfirmOpen(false)}
        onConfirm={handleConfirmReset}
        title="Reset Code Template"
        description="Are you sure you want to revert to the initial starter code? Any unsaved logic and edits in the current editor will be permanently overwritten."
        confirmText="Reset Code"
        variant="error"
      />
    </div>
  );
}
