import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Clock, CheckCircle2, AlertTriangle, ArrowRight, ArrowLeft,
  Bookmark, BookmarkCheck, ShieldAlert, Sparkles, Send,
  FileQuestion, Check, RotateCcw, AlertCircle, X
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import API from '../../services/api';
import { useToast } from '../../components/ui/Toast';
import QuestionRenderer from '../../components/assessment/QuestionRenderer';

export default function AssessmentTest() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [attempt, setAttempt] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  // Examination Gate State
  const [examStarted, setExamStarted] = useState(false);

  // Active Question State
  const [currentSectionIndex, setCurrentSectionIndex] = useState(0);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);

  // Answers & Flags
  const [answers, setAnswers] = useState({});
  const [reviewFlags, setReviewFlags] = useState({});

  // Timer State
  const [timeLeft, setTimeLeft] = useState(null);
  const [totalDuration, setTotalDuration] = useState(1800);
  const [lastSaved, setLastSaved] = useState(null);

  // Modal State
  const [showSubmitModal, setShowSubmitModal] = useState(false);
  const [showMobilePalette, setShowMobilePalette] = useState(false);

  const { addToast } = useToast();

  useEffect(() => {
    fetchAttempt();
  }, [id]);

  const fetchAttempt = async () => {
    try {
      const response = await API.get(`/assessments/attempt/${id}`);
      const att = response.data?.data || response.data;
      setAttempt(att);

      if (att.status === 'Evaluated' || att.status === 'Submitted') {
        navigate(`/assessment/result/${id}`);
        return;
      }

      // Check duration
      const durationSecs = att.duration || 1800;
      setTotalDuration(durationSecs);

      // Restore saved answers and flags from localStorage or attempt document
      const storedAnswers = JSON.parse(localStorage.getItem(`assessment_${id}_answers`)) || att.answers || {};
      setAnswers(storedAnswers);

      const storedFlags = JSON.parse(localStorage.getItem(`assessment_${id}_flags`)) || att.reviewFlags || {};
      setReviewFlags(storedFlags);

      // Check remaining time from localStorage or default to totalDuration
      const storedTime = localStorage.getItem(`assessment_${id}_time_left`);
      if (storedTime !== null && Number(storedTime) > 0) {
        setTimeLeft(Number(storedTime));
        setExamStarted(true); // If already in progress, skip gate
      } else {
        setTimeLeft(durationSecs);
      }

    } catch (err) {
      console.error(err);
      addToast('Failed to load assessment', 'error');
    } finally {
      setLoading(false);
    }
  };

  // Timer Tick
  useEffect(() => {
    if (!examStarted || timeLeft === null) return;

    if (timeLeft <= 0) {
      if (!loading && !submitting) {
        addToast('Time expired! Auto-submitting assessment...', 'warning');
        handleFinalSubmit();
      }
      return;
    }

    const timer = setInterval(() => {
      setTimeLeft(prev => {
        const next = Math.max(0, prev - 1);
        localStorage.setItem(`assessment_${id}_time_left`, String(next));
        return next;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [timeLeft, examStarted, loading, submitting]);

  // Backend Autosave
  const saveToBackend = async (silent = true) => {
    try {
      await API.post(`/assessments/attempt/${id}/autosave`, { answers, reviewFlags });
      setLastSaved(new Date());
      if (!silent) addToast('Progress saved to cloud', 'success');
    } catch (e) {
      console.warn('Autosave warning:', e);
    }
  };

  // Autosave interval (every 60s)
  useEffect(() => {
    if (!examStarted || loading || !attempt) return;
    const interval = setInterval(() => {
      saveToBackend(true);
    }, 60000);
    return () => clearInterval(interval);
  }, [examStarted, loading, attempt, answers, reviewFlags]);

  // Instant LocalStorage save on change
  useEffect(() => {
    if (examStarted && !loading && attempt) {
      localStorage.setItem(`assessment_${id}_answers`, JSON.stringify(answers));
      localStorage.setItem(`assessment_${id}_flags`, JSON.stringify(reviewFlags));
    }
  }, [answers, reviewFlags, examStarted, loading, attempt, id]);

  const handleAnswerChange = (questionId, value) => {
    setAnswers(prev => ({ ...prev, [questionId]: value }));
  };

  const handleClearAnswer = (questionId) => {
    setAnswers(prev => {
      const next = { ...prev };
      delete next[questionId];
      return next;
    });
  };

  const toggleReviewFlag = (questionId) => {
    setReviewFlags(prev => ({ ...prev, [questionId]: !prev[questionId] }));
  };

  const handleFinalSubmit = async () => {
    try {
      setSubmitting(true);
      setShowSubmitModal(false);

      const elapsed = Math.max(1, totalDuration - (timeLeft || 0));
      const payload = {
        attemptId: id,
        answers: answers,
        durationSeconds: elapsed
      };

      await API.post('/assessments/submit', payload);

      // Clean local storage cache
      localStorage.removeItem(`assessment_${id}_answers`);
      localStorage.removeItem(`assessment_${id}_flags`);
      localStorage.removeItem(`assessment_${id}_time_left`);

      addToast('Assessment submitted successfully!', 'success');
      navigate(`/assessment/result/${id}`);
    } catch (err) {
      console.error(err);
      addToast('Failed to submit assessment', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const formatTimer = (secs) => {
    if (secs === null || isNaN(secs)) return '00:00';
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };

  if (loading || !attempt) {
    return (
      <div className="min-h-[70vh] flex flex-col items-center justify-center p-8 text-center">
        <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-sm font-mono text-text-muted">Loading Examination Workspace...</p>
      </div>
    );
  }

  const sections = attempt.sections || [];
  const currentSection = sections[currentSectionIndex] || { questions: [] };
  const currentQEntry = currentSection.questions[currentQuestionIndex] || {};
  const currentQuestion = currentQEntry.questionId || currentQEntry;
  const currentQuestionId = currentQuestion._id || currentQuestion.id;

  // Question counts across sections
  const allQuestions = sections.flatMap(s => s.questions || []);
  const totalQCount = allQuestions.length;
  const answeredCount = Object.keys(answers).length;
  const flaggedCount = Object.values(reviewFlags).filter(Boolean).length;
  const unansweredCount = Math.max(0, totalQCount - answeredCount);

  // ──────────────────────────────────────────────
  // 1. PRE-EXAMINATION GATE SCREEN
  // ──────────────────────────────────────────────
  if (!examStarted) {
    return (
      <div className="max-w-3xl mx-auto py-12 px-4 sm:px-6 space-y-6 animate-fade-in text-left">
        <div className="p-8 rounded-2xl border border-border bg-surface shadow-xl space-y-6">
          <div className="space-y-2 border-b border-border/60 pb-5">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-500/15 border border-primary-500/30 font-mono text-[10px] font-bold text-primary-400 uppercase tracking-wider">
              <ShieldAlert className="w-3.5 h-3.5 text-primary-400" />
              AUTHENTIC EXAMINATION ENVIRONMENT
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
              {attempt.assessmentId?.title || attempt.assessmentType || 'Diagnostic Placement Examination'}
            </h1>
            <p className="text-xs text-text-secondary">
              Review examination parameters and protocols before starting the timer.
            </p>
          </div>

          {/* Quick Specifications */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono">
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
              <span className="text-[10px] text-text-muted uppercase">Duration</span>
              <div className="text-lg font-bold text-text-primary">{Math.round(totalDuration / 60)} Mins</div>
            </div>
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
              <span className="text-[10px] text-text-muted uppercase">Total Questions</span>
              <div className="text-lg font-bold text-text-primary">{totalQCount}</div>
            </div>
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
              <span className="text-[10px] text-text-muted uppercase">Marking Scheme</span>
              <div className="text-lg font-bold text-emerald-400">+1 / 0 Marks</div>
            </div>
            <div className="p-3.5 rounded-xl bg-surface-2 border border-border space-y-1">
              <span className="text-[10px] text-text-muted uppercase">Sections</span>
              <div className="text-lg font-bold text-primary-400">{sections.length}</div>
            </div>
          </div>

          {/* Rules Checklist */}
          <div className="p-5 rounded-xl bg-surface-2 border border-border space-y-2.5 text-xs text-text-secondary leading-relaxed">
            <span className="font-bold text-text-primary block font-mono uppercase tracking-wider">
              Examination Guidelines:
            </span>
            <ul className="list-disc list-inside space-y-1.5 text-[11px]">
              <li>Once you click <strong>Begin Examination</strong>, the countdown timer cannot be paused.</li>
              <li>Your progress is continuously autosaved to the server.</li>
              <li>You may navigate between questions freely using the question palette.</li>
              <li>Mark questions for review if you wish to revisit them before final submission.</li>
              <li>Upon timer expiration, your answers are automatically collected and evaluated.</li>
            </ul>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              type="button"
              onClick={() => setExamStarted(true)}
              className="px-8 py-3.5 bg-gradient-to-r from-primary-600 via-primary-500 to-indigo-600 hover:from-primary-500 hover:to-indigo-500 text-white rounded-xl font-mono text-xs font-bold shadow-lg shadow-primary-500/25 flex items-center gap-2 cursor-pointer transition-transform hover:-translate-y-0.5"
            >
              <span>I UNDERSTAND — BEGIN EXAMINATION</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ──────────────────────────────────────────────
  // 2. ACTIVE TEST WORKSPACE
  // ──────────────────────────────────────────────
  const isTimeCritical = timeLeft < 60;
  const isTimeWarning = timeLeft < 300 && !isTimeCritical;

  return (
    <div className="min-h-screen bg-bg-base flex flex-col pb-12 text-left">

      {/* Sticky Exam Header */}
      <header className="bg-surface border-b border-border p-4 sticky top-0 z-20 shadow-sm">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-text-muted block">
              {attempt.assessmentId?.title || attempt.assessmentType || 'PLACEMENT ASSESSMENT'}
            </span>
            <div className="flex items-center gap-2 mt-0.5">
              <h1 className="text-base font-bold text-text-primary font-display">
                {currentSection.name || `Section ${currentSectionIndex + 1}`}
              </h1>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-md bg-surface-2 border border-border text-text-secondary">
                Q {currentQuestionIndex + 1} of {currentSection.questions?.length || 1}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Mobile Palette Toggle */}
            <button
              type="button"
              onClick={() => setShowMobilePalette(prev => !prev)}
              className="lg:hidden px-3 py-2 rounded-xl border border-border bg-surface-2 text-xs font-mono font-bold text-text-primary flex items-center gap-1.5 cursor-pointer"
            >
              <FileQuestion className="w-3.5 h-3.5 text-primary-400" />
              <span>Palette ({answeredCount}/{totalQCount})</span>
            </button>

            {/* Countdown Timer */}
            <div className={`px-4 py-2 rounded-xl border font-mono text-sm font-extrabold flex items-center gap-2 transition-all ${
              isTimeCritical
                ? 'bg-rose-500/20 border-rose-500/40 text-rose-400 animate-pulse'
                : isTimeWarning
                ? 'bg-amber-500/20 border-amber-500/40 text-amber-400'
                : 'bg-surface-2 border-border text-primary-400'
            }`}>
              <Clock className="w-4 h-4" />
              <span>{formatTimer(timeLeft)}</span>
            </div>

            {/* Finish Button */}
            <button
              type="button"
              onClick={() => setShowSubmitModal(true)}
              className="bg-emerald-600 hover:bg-emerald-500 text-white px-5 py-2 rounded-xl font-mono text-xs font-bold transition-colors cursor-pointer shadow-sm flex items-center gap-1.5"
            >
              <Send className="w-3.5 h-3.5" />
              <span>FINISH & SUBMIT</span>
            </button>
          </div>
        </div>
      </header>

      {/* Optional Section Selector Bar */}
      {sections.length > 1 && (
        <div className="bg-surface-2 border-b border-border px-4 py-2">
          <div className="max-w-7xl mx-auto flex items-center gap-2 overflow-x-auto no-scrollbar font-mono text-xs">
            {sections.map((sec, sIdx) => {
              const isCurrent = currentSectionIndex === sIdx;
              const secAnswered = sec.questions?.filter(q => {
                const qId = q.questionId?._id || q.questionId?.id || q.questionId || q._id;
                return answers[qId] !== undefined && answers[qId] !== '';
              }).length || 0;
              return (
                <button
                  key={sIdx}
                  type="button"
                  onClick={() => {
                    setCurrentSectionIndex(sIdx);
                    setCurrentQuestionIndex(0);
                    saveToBackend(true);
                  }}
                  className={`px-3 py-1.5 rounded-lg border font-bold flex items-center gap-1.5 cursor-pointer whitespace-nowrap transition-colors ${
                    isCurrent
                      ? 'bg-primary-600 text-white border-primary-500 shadow-sm'
                      : 'bg-surface border-border text-text-secondary hover:text-text-primary'
                  }`}
                >
                  <span>{sec.name || `Section ${sIdx + 1}`}</span>
                  <span className={`px-1.5 py-0.5 rounded text-[10px] ${isCurrent ? 'bg-white/20 text-white' : 'bg-surface-2 text-text-muted'}`}>
                    {secAnswered}/{sec.questions?.length || 0}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Main Examination Workspace */}
      <div className="flex-1 max-w-7xl mx-auto w-full p-4 sm:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* Left Panel: Question Workspace */}
        <div className="lg:col-span-8 bg-surface rounded-2xl border border-border p-6 shadow-sm flex flex-col justify-between">
          <div className="space-y-6">

            {/* Question Header */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-4">
              <div className="flex items-center gap-2">
                <span className="px-3 py-1 rounded-full bg-primary-500/15 border border-primary-500/30 text-primary-400 font-mono text-xs font-bold">
                  Question {currentQuestionIndex + 1}
                </span>
                <span className="text-xs font-mono text-text-muted">
                  Type: <strong className="text-text-primary">{currentQuestion.type || 'MCQ'}</strong>
                </span>
              </div>

              {/* Review Flag Toggle */}
              <button
                type="button"
                onClick={() => toggleReviewFlag(currentQuestionId)}
                className={`px-3 py-1 rounded-lg text-xs font-mono font-medium flex items-center gap-1.5 border transition-colors cursor-pointer ${
                  reviewFlags[currentQuestionId]
                    ? 'bg-amber-500/20 border-amber-500/50 text-amber-400'
                    : 'bg-surface-2 border-border text-text-secondary hover:text-text-primary'
                }`}
              >
                {reviewFlags[currentQuestionId] ? (
                  <>
                    <BookmarkCheck className="w-3.5 h-3.5 text-amber-400" />
                    <span>Marked for Review</span>
                  </>
                ) : (
                  <>
                    <Bookmark className="w-3.5 h-3.5 text-text-muted" />
                    <span>Mark for Review</span>
                  </>
                )}
              </button>
            </div>

            {/* Question Text */}
            <div className="space-y-2">
              <h2 className="text-base sm:text-lg font-medium text-text-primary leading-relaxed">
                {currentQuestion.questionText || currentQuestion.title}
              </h2>
            </div>

            {/* Answer Input Component */}
            <div className="pt-2">
              <QuestionRenderer
                question={currentQuestion}
                answer={answers[currentQuestionId]}
                onAnswerChange={(val) => handleAnswerChange(currentQuestionId, val)}
              />
            </div>
          </div>

          {/* Navigation Controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 mt-8 pt-6 border-t border-border/60 font-mono text-xs">
            <button
              type="button"
              onClick={() => {
                setCurrentQuestionIndex(prev => Math.max(0, prev - 1));
                saveToBackend(true);
              }}
              disabled={currentQuestionIndex === 0}
              className="px-5 py-2.5 rounded-xl border border-border bg-surface-2 hover:bg-surface-hover text-text-secondary hover:text-text-primary disabled:opacity-30 cursor-pointer flex items-center gap-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Previous</span>
            </button>

            {answers[currentQuestionId] && (
              <button
                type="button"
                onClick={() => handleClearAnswer(currentQuestionId)}
                className="px-3 py-1.5 text-xs text-text-muted hover:text-rose-400 transition-colors cursor-pointer flex items-center gap-1"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Clear Choice</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => {
                if (currentQuestionIndex < currentSection.questions.length - 1) {
                  setCurrentQuestionIndex(prev => prev + 1);
                  saveToBackend(true);
                } else if (currentSectionIndex < sections.length - 1) {
                  setCurrentSectionIndex(prev => prev + 1);
                  setCurrentQuestionIndex(0);
                  saveToBackend(true);
                } else {
                  setShowSubmitModal(true);
                }
              }}
              className="bg-primary-600 hover:bg-primary-500 text-white px-6 py-2.5 rounded-xl font-bold transition-colors cursor-pointer shadow-sm flex items-center gap-1.5"
            >
              <span>{currentQuestionIndex < currentSection.questions.length - 1 ? "Next Question" : "Review & Submit"}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Right Panel: Question Navigator & Palette */}
        <div className="lg:col-span-4 space-y-4">
          <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm space-y-5">

            <div className="flex items-center justify-between border-b border-border/60 pb-3">
              <h3 className="font-bold text-sm text-text-primary font-mono uppercase tracking-wider">
                Question Palette
              </h3>
              {lastSaved && (
                <span className="text-[10px] font-mono text-emerald-500 flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>Autosaved</span>
                </span>
              )}
            </div>

            {/* Status Legend Counters */}
            <div className="grid grid-cols-3 gap-2 font-mono text-xs">
              <div className="p-2.5 rounded-xl bg-surface-2 border border-border text-center">
                <span className="text-[10px] text-text-muted block">Answered</span>
                <span className="text-sm font-bold text-emerald-400">{answeredCount}</span>
              </div>
              <div className="p-2.5 rounded-xl bg-surface-2 border border-border text-center">
                <span className="text-[10px] text-text-muted block">Flagged</span>
                <span className="text-sm font-bold text-amber-400">{flaggedCount}</span>
              </div>
              <div className="p-2.5 rounded-xl bg-surface-2 border border-border text-center">
                <span className="text-[10px] text-text-muted block">Pending</span>
                <span className="text-sm font-bold text-text-muted">{unansweredCount}</span>
              </div>
            </div>

            {/* Question Buttons Grid */}
            <div className="space-y-3">
              <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider block">
                {currentSection.name || 'Current Section'}
              </span>
              <div className="grid grid-cols-5 gap-2 font-mono text-xs">
                {currentSection.questions?.map((q, idx) => {
                  const qId = q.questionId?._id || q.questionId?.id || q.questionId || q._id;
                  const isAnswered = answers[qId] !== undefined && answers[qId] !== '';
                  const isReview = !!reviewFlags[qId];
                  const isActive = currentQuestionIndex === idx;

                  let btnStyle = 'bg-surface-2 border-border text-text-secondary hover:border-text-muted';
                  if (isActive) {
                    btnStyle = 'border-2 border-primary-500 bg-primary-500/20 text-primary-400 font-black shadow-sm';
                  } else if (isReview) {
                    btnStyle = 'bg-amber-500/20 border-amber-500/60 text-amber-400 font-bold';
                  } else if (isAnswered) {
                    btnStyle = 'bg-emerald-500/20 border-emerald-500/60 text-emerald-400 font-bold';
                  }

                  return (
                    <button
                      key={qId || idx}
                      type="button"
                      onClick={() => {
                        setCurrentQuestionIndex(idx);
                        saveToBackend(true);
                      }}
                      className={`h-9 rounded-xl border flex items-center justify-center transition-all cursor-pointer ${btnStyle}`}
                    >
                      {idx + 1}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Quick Actions */}
            <div className="pt-2">
              <button
                type="button"
                onClick={() => setShowSubmitModal(true)}
                className="w-full py-2.5 bg-surface-2 hover:bg-surface-hover border border-border rounded-xl font-mono text-xs font-bold text-text-primary transition-colors cursor-pointer"
              >
                Review Summary & Submit
              </button>
            </div>

          </div>
        </div>

      </div>

      {/* Mobile Question Palette Modal */}
      <AnimatePresence>
        {showMobilePalette && (
          <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-4 bg-black/80 backdrop-blur-md lg:hidden">
            <motion.div
              initial={{ opacity: 0, y: 50 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 50 }}
              className="bg-surface border border-border rounded-2xl p-5 max-w-md w-full space-y-4 shadow-2xl text-left"
            >
              <div className="flex items-center justify-between border-b border-border/60 pb-3">
                <div className="flex items-center gap-2">
                  <FileQuestion className="w-4 h-4 text-primary-400" />
                  <h3 className="text-sm font-bold text-text-primary font-mono uppercase tracking-wider">
                    Question Palette ({currentSection.name || 'Current Section'})
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setShowMobilePalette(false)}
                  className="p-1 rounded-lg hover:bg-surface-2 text-text-muted hover:text-text-primary cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Status Legend Counters */}
              <div className="grid grid-cols-3 gap-2 font-mono text-xs">
                <div className="p-2 rounded-xl bg-surface-2 border border-border text-center">
                  <span className="text-[10px] text-text-muted block">Answered</span>
                  <span className="text-sm font-bold text-emerald-400">{answeredCount}</span>
                </div>
                <div className="p-2 rounded-xl bg-surface-2 border border-border text-center">
                  <span className="text-[10px] text-text-muted block">Flagged</span>
                  <span className="text-sm font-bold text-amber-400">{flaggedCount}</span>
                </div>
                <div className="p-2 rounded-xl bg-surface-2 border border-border text-center">
                  <span className="text-[10px] text-text-muted block">Pending</span>
                  <span className="text-sm font-bold text-text-muted">{unansweredCount}</span>
                </div>
              </div>

              {/* Question Grid */}
              <div className="grid grid-cols-5 gap-2 font-mono text-xs max-h-56 overflow-y-auto p-1">
                {currentSection.questions?.map((q, idx) => {
                  const qId = q.questionId?._id || q.questionId?.id || q.questionId || q._id;
                  const isAnswered = answers[qId] !== undefined && answers[qId] !== '';
                  const isReview = !!reviewFlags[qId];
                  const isActive = currentQuestionIndex === idx;

                  let btnStyle = 'bg-surface-2 border-border text-text-secondary hover:border-text-muted';
                  if (isActive) {
                    btnStyle = 'border-2 border-primary-500 bg-primary-500/20 text-primary-400 font-black shadow-sm';
                  } else if (isReview) {
                    btnStyle = 'bg-amber-500/20 border-amber-500/60 text-amber-400 font-bold';
                  } else if (isAnswered) {
                    btnStyle = 'bg-emerald-500/20 border-emerald-500/60 text-emerald-400 font-bold';
                  }

                  return (
                    <button
                      key={qId || idx}
                      type="button"
                      onClick={() => {
                        setCurrentQuestionIndex(idx);
                        setShowMobilePalette(false);
                        saveToBackend(true);
                      }}
                      className={`h-10 rounded-xl border flex items-center justify-center transition-all cursor-pointer ${btnStyle}`}
                    >
                      {idx + 1}
                    </button>
                  );
                })}
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  type="button"
                  onClick={() => setShowMobilePalette(false)}
                  className="w-full py-2 bg-surface-2 hover:bg-surface-hover border border-border rounded-xl font-mono text-xs font-bold text-text-primary cursor-pointer"
                >
                  Close Palette
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* Confirmation & Submit Modal */}
      <AnimatePresence>
        {showSubmitModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md">
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="bg-surface border border-border rounded-2xl p-6 max-w-md w-full space-y-5 shadow-2xl text-left"
            >
              <div className="flex items-center justify-between border-b border-border/60 pb-3">
                <h3 className="text-base font-bold text-text-primary font-display">
                  Submit Examination Dossier?
                </h3>
                <button
                  type="button"
                  onClick={() => setShowSubmitModal(false)}
                  className="p-1 rounded-lg hover:bg-surface-2 text-text-muted hover:text-text-primary"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Status Breakdown */}
              <div className="grid grid-cols-3 gap-2 text-center font-mono text-xs">
                <div className="p-3 rounded-xl bg-surface-2 border border-border">
                  <span className="text-[10px] text-text-muted block">Answered</span>
                  <span className="text-base font-bold text-emerald-400">{answeredCount}</span>
                </div>
                <div className="p-3 rounded-xl bg-surface-2 border border-border">
                  <span className="text-[10px] text-text-muted block">Flagged</span>
                  <span className="text-base font-bold text-amber-400">{flaggedCount}</span>
                </div>
                <div className="p-3 rounded-xl bg-surface-2 border border-border">
                  <span className="text-[10px] text-text-muted block">Unanswered</span>
                  <span className="text-base font-bold text-rose-400">{unansweredCount}</span>
                </div>
              </div>

              <p className="text-xs text-text-secondary leading-relaxed">
                You have {formatTimer(timeLeft)} remaining. Unanswered questions will receive 0 marks. Once submitted, answers cannot be altered.
              </p>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowSubmitModal(false)}
                  className="px-4 py-2 border border-border rounded-xl text-xs font-mono text-text-secondary hover:bg-surface-hover cursor-pointer"
                >
                  Return to Test
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleFinalSubmit}
                  className="px-5 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl font-mono text-xs font-bold cursor-pointer disabled:opacity-50 shadow-sm"
                >
                  {submitting ? "SUBMITTING..." : "CONFIRM & SUBMIT"}
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

    </div>
  );
}
