import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, useLocation, Link } from 'react-router-dom';
import API from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../components/ui/Toast';
import {
  PracticeHeader,
  QuestionCard,
  ExplanationPanel,
  QuestionPalette,
  PracticeResultSummary
} from '../../components/practice';
import {
  getOrCreateAttemptId,
  retireAttemptId,
  startNewIntentionalAttempt,
  getOrCreateTestAttemptId,
  retireTestAttemptId,
  getStoredFlags,
  setStoredFlags,
  getStoredSessionAnswers,
  setStoredSessionAnswers,
  getStoredSessionResults,
  setStoredSessionResults,
  clearUserPracticeSession
} from '../../utils/practiceAttemptManager';
import { LoadingState } from '../../components/ui/States';
import {
  BookOpen,
  Lightbulb,
  CheckCircle2,
  Clock,
  Rocket,
  RotateCcw,
  ArrowRight,
  Brain,
  AlertTriangle,
  Trophy,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Zap,
  Building2,
  ShieldCheck,
  Check,
  X,
  Play
} from 'lucide-react';
import { cn } from '../../utils/cn';

export default function TopicLearningPage() {
  const { topicId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { addToast } = useToast();

  const userId = user?._id || user?.id || 'anon';
  const isReasoning = location.pathname.includes('/reasoning');
  const domain = isReasoning ? 'Reasoning' : 'Aptitude';

  // Read initial tab from query parameter if present (?tab=learn)
  const searchParams = new URLSearchParams(location.search);
  const initialTab = searchParams.get('tab') || 'practice';

  const [activeTab, setActiveTab] = useState(initialTab); // 'practice' | 'learn' | 'test'
  const [loading, setLoading] = useState(true);
  const [topicData, setTopicData] = useState(null);
  const [userProgress, setUserProgress] = useState(null);
  const [activeTarget, setActiveTarget] = useState(null);

  // Practice session state
  const [practiceDifficulty, setPracticeDifficulty] = useState('Easy');
  const [practiceQuestions, setPracticeQuestions] = useState([]);
  const [appliedDifficulty, setAppliedDifficulty] = useState('Easy');
  const [practiceLoading, setPracticeLoading] = useState(false);
  const [currentPracticeIdx, setCurrentPracticeIdx] = useState(0);
  const [selectedAnswer, setSelectedAnswer] = useState(null);
  const [submittedResult, setSubmittedResult] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [practiceCompleted, setPracticeCompleted] = useState(false);
  const [questionError, setQuestionError] = useState(null);

  // Session results map & answers map (persisted in sessionStorage)
  const [sessionResults, setSessionResults] = useState(() => getStoredSessionResults(userId, topicId));
  const [sessionAnswers, setSessionAnswers] = useState(() => getStoredSessionAnswers(userId, topicId));
  const [flaggedQuestions, setFlaggedQuestions] = useState(() => getStoredFlags(userId, topicId));

  // Question stopwatch
  const [questionTimer, setQuestionTimer] = useState(0);
  const [similarQuestion, setSimilarQuestion] = useState(null);
  const [loadingSimilar, setLoadingSimilar] = useState(false);

  // Test state
  const [testQuestions, setTestQuestions] = useState([]);
  const [testAnswers, setTestAnswers] = useState({});
  const [testTimeLeft, setTestTimeLeft] = useState(600);
  const [testSubmitted, setTestSubmitted] = useState(false);
  const [testEvaluation, setTestEvaluation] = useState(null);
  const [testStarted, setTestStarted] = useState(false);
  const [isSubmittingTest, setIsSubmittingTest] = useState(false);

  // Collapsible sections state in Learn tab
  const [openSection, setOpenSection] = useState({
    formulas: true,
    methods: true,
    examples: true,
    shortcuts: true,
    mistakes: true,
  });

  const toggleSection = (sec) => {
    setOpenSection((prev) => ({ ...prev, [sec]: !prev[sec] }));
  };

  useEffect(() => {
    fetchTopicDetails();
  }, [topicId, domain]);

  const fetchTopicDetails = async () => {
    setLoading(true);
    try {
      const endpoint = domain === 'Reasoning' ? `/reasoning/topics/${topicId}` : `/aptitude/topics/${topicId}`;
      const [topicRes, targetRes] = await Promise.all([
        API.get(endpoint),
        API.get('/exam-patterns/targets/active').catch(() => ({ data: { data: null } }))
      ]);

      const data = topicRes.data?.data || topicRes.data;
      const resolvedTopic = data?.topic || data;
      setTopicData(resolvedTopic);
      setUserProgress(data?.progress || null);
      setActiveTarget(targetRes.data?.data || targetRes.data || null);

      if (data?.progress?.highestDifficultyUnlocked) {
        setPracticeDifficulty(data.progress.highestDifficultyUnlocked);
      }
    } catch (err) {
      console.error('Error fetching topic details:', err);
      addToast('Failed to load topic details. Please retry.', 'error');
    } finally {
      setLoading(false);
    }
  };

  // Fetch practice questions when switching to practice mode or difficulty changes
  useEffect(() => {
    if (activeTab === 'practice' && topicData) {
      fetchPracticeQuestions(practiceDifficulty);
    }
  }, [activeTab, practiceDifficulty, topicData, location.search]);

  const fetchPracticeQuestions = async (diff) => {
    setPracticeLoading(true);
    setPracticeCompleted(false);
    setSimilarQuestion(null);
    setQuestionError(null);

    const currentSearchParams = new URLSearchParams(location.search);
    const targetQuestionId = currentSearchParams.get('questionId');

    try {
      let endpoint = domain === 'Reasoning'
        ? `/reasoning/topics/${topicId}/practice?difficulty=${diff}&mode=practice&limit=10`
        : `/aptitude/topics/${topicId}/practice?difficulty=${diff}&mode=practice&limit=10`;

      if (targetQuestionId) {
        endpoint += `&questionId=${encodeURIComponent(targetQuestionId)}`;
      }

      const res = await API.get(endpoint);
      const rawData = res.data?.data || res.data || [];
      const qList = Array.isArray(rawData) ? rawData : (rawData.questions || []);

      setPracticeQuestions(qList);
      setAppliedDifficulty(rawData.appliedDifficulty || diff);

      if (qList.length > 0) {
        let activeIdx = 0;
        if (targetQuestionId) {
          const foundIdx = qList.findIndex(
            (q) => String(q._id) === String(targetQuestionId) || String(q.id) === String(targetQuestionId)
          );
          if (foundIdx !== -1) {
            activeIdx = foundIdx;
          } else {
            setQuestionError('The requested practice question could not be found or does not belong to this topic.');
            setPracticeLoading(false);
            return;
          }
        }
        const activeQ = qList[activeIdx];
        const prevAns = sessionAnswers[activeQ._id];
        const prevRes = sessionResults[activeQ._id];
        setSelectedAnswer(prevAns || prevRes?.userAnswer || null);
        setSubmittedResult(prevRes || null);
        setCurrentPracticeIdx(activeIdx);
      } else if (targetQuestionId) {
        setQuestionError('The requested practice question was not found in this topic.');
      }
    } catch (err) {
      console.error('Failed to load practice questions', err);
      if (targetQuestionId) {
        setQuestionError(
          err.response?.data?.detail ||
          err.response?.data?.message ||
          'The requested practice question could not be found or does not belong to this topic.'
        );
      } else {
        addToast('Failed to load practice questions. Please retry.', 'error');
      }
    } finally {
      setPracticeLoading(false);
    }
  };

  // Synchronize persisted flags when state changes
  const handleToggleFlag = () => {
    const currQ = practiceQuestions[currentPracticeIdx];
    if (!currQ) return;
    setFlaggedQuestions((prev) => {
      const updated = { ...prev, [currQ._id]: !prev[currQ._id] };
      setStoredFlags(userId, topicId, updated);
      return updated;
    });
  };

  // Practice question timer
  useEffect(() => {
    let interval = null;
    if (activeTab === 'practice' && !submittedResult && !practiceLoading && !practiceCompleted) {
      interval = setInterval(() => {
        setQuestionTimer((prev) => prev + 1);
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [activeTab, submittedResult, practiceLoading, practiceCompleted, currentPracticeIdx]);

  // Handle option select
  const handleSelectOption = (option) => {
    if (submittedResult || isSubmitting) return;
    setSelectedAnswer(option);
    const currQ = practiceQuestions[currentPracticeIdx];
    if (currQ) {
      setSessionAnswers((prev) => {
        const updated = { ...prev, [currQ._id]: option };
        setStoredSessionAnswers(userId, topicId, updated);
        return updated;
      });
    }
  };

  // Submit single practice answer with durable attempt identity
  const handlePracticeSubmit = async () => {
    if (!selectedAnswer || isSubmitting) return;
    setIsSubmitting(true);
    const currQ = practiceQuestions[currentPracticeIdx];
    if (!currQ) {
      setIsSubmitting(false);
      return;
    }

    // 1. Retrieve or generate durable attemptId scoped to user, topic, and question
    const attemptId = getOrCreateAttemptId(userId, topicId, currQ._id);

    try {
      const endpoint = domain === 'Reasoning' ? `/reasoning/practice/submit` : `/aptitude/practice/submit`;

      const res = await API.post(endpoint, {
        attemptId: attemptId,
        topicId: topicData?.topicId || topicId,
        mode: 'practice',
        targetId: activeTarget?.targetId,
        targetType: activeTarget?.targetType,
        answers: [{
          questionId: currQ._id,
          answer: selectedAnswer,
          timeSpentSeconds: questionTimer || 45
        }]
      });

      const data = res.data?.data || res.data;
      const resItem = data?.results?.[0] || {
        questionId: currQ._id,
        userAnswer: selectedAnswer,
        correctAnswer: currQ.correctAnswer || selectedAnswer,
        isCorrect: Boolean(currQ.correctAnswer && selectedAnswer === currQ.correctAnswer),
        explanation: currQ.explanation || 'Reviewed according to placement standard rubric.'
      };

      // 2. Definitive backend outcome reached: retire attemptId so a future intentional retake receives a new ID
      retireAttemptId(userId, topicId, currQ._id);

      setSubmittedResult(resItem);
      setSessionResults((prev) => {
        const updated = { ...prev, [currQ._id]: resItem };
        setStoredSessionResults(userId, topicId, updated);
        return updated;
      });

      if (data?.highestDifficultyUnlocked) {
        setUserProgress((prev) => ({
          ...prev,
          highestDifficultyUnlocked: data.highestDifficultyUnlocked,
          masteryPercentage: data.masteryPercentage,
          status: data.masteryLevel,
          weakConcepts: data.weakConcepts
        }));
      }

      if (resItem.isCorrect) {
        addToast('Correct Answer! Great job!', 'success');
      } else {
        addToast('Incorrect. Review the step-by-step breakdown.', 'info');
      }
    } catch (err) {
      console.error('Submission failed:', err);
      // NOTE: AttemptId remains in sessionStorage so retrying reuses the identical ID,
      // guaranteeing MistakeLedgerService deduplication on server retries!
      addToast('Failed to evaluate answer. You can safely retry without penalty.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Bidirectional Navigation between questions with answer preservation
  const navigateToQuestion = (targetIdx) => {
    if (targetIdx < 0 || targetIdx >= practiceQuestions.length) return;

    setCurrentPracticeIdx(targetIdx);
    const targetQ = practiceQuestions[targetIdx];
    const prevRes = sessionResults[targetQ._id];
    const prevAns = sessionAnswers[targetQ._id];

    setSelectedAnswer(prevAns || prevRes?.userAnswer || null);
    setSubmittedResult(prevRes || null);
    setSimilarQuestion(null);
    setQuestionTimer(0);
  };

  const handleNextQuestion = () => {
    if (currentPracticeIdx + 1 < practiceQuestions.length) {
      navigateToQuestion(currentPracticeIdx + 1);
    } else {
      setPracticeCompleted(true);
    }
  };

  const handlePrevQuestion = () => {
    if (currentPracticeIdx > 0) {
      navigateToQuestion(currentPracticeIdx - 1);
    }
  };

  // Intentional retake / try again on evaluated question
  const handleRetakeQuestion = () => {
    const currQ = practiceQuestions[currentPracticeIdx];
    if (!currQ) return;

    // Generate fresh attemptId for new intentional attempt
    startNewIntentionalAttempt(userId, topicId, currQ._id);
    setSelectedAnswer(null);
    setSubmittedResult(null);
    setQuestionTimer(0);

    setSessionResults((prev) => {
      const updated = { ...prev };
      delete updated[currQ._id];
      setStoredSessionResults(userId, topicId, updated);
      return updated;
    });
    setSessionAnswers((prev) => {
      const updated = { ...prev };
      delete updated[currQ._id];
      setStoredSessionAnswers(userId, topicId, updated);
      return updated;
    });
    addToast('Ready for a new attempt on this question.', 'info');
  };

  // Keyboard navigation support
  const handleKeyDown = useCallback((e) => {
    if (activeTab !== 'practice' || practiceLoading || practiceCompleted) return;
    const key = e.key;
    const currQ = practiceQuestions[currentPracticeIdx];
    if (!currQ || !currQ.options) return;

    // Keys 1-4 or A-D select options
    if (['1', '2', '3', '4'].includes(key)) {
      const idx = parseInt(key, 10) - 1;
      if (currQ.options[idx]) {
        handleSelectOption(currQ.options[idx]);
      }
    } else if (['a', 'b', 'c', 'd', 'A', 'B', 'C', 'D'].includes(key)) {
      const map = { a: 0, b: 1, c: 2, d: 3, A: 0, B: 1, C: 2, D: 3 };
      const idx = map[key];
      if (currQ.options[idx]) {
        handleSelectOption(currQ.options[idx]);
      }
    } else if (key === 'Enter') {
      if (!submittedResult && selectedAnswer && !isSubmitting) {
        handlePracticeSubmit();
      } else if (submittedResult) {
        handleNextQuestion();
      }
    }
  }, [activeTab, practiceLoading, practiceCompleted, practiceQuestions, currentPracticeIdx, selectedAnswer, submittedResult, isSubmitting]);

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleKeyDown]);

  // Try similar remediation question (provenance verified)
  const handleTrySimilar = async () => {
    if (!submittedResult) return;
    setLoadingSimilar(true);
    try {
      const currQ = practiceQuestions[currentPracticeIdx];
      const res = await API.get(`/exam-patterns/similar-question/${topicData?.topicId || topicId}?questionId=${currQ._id}`);
      const sim = res.data?.data;
      if (sim && sim._id !== currQ._id) {
        setSimilarQuestion(sim);
        addToast('Loaded similar remediation question!', 'success');
      } else {
        setSimilarQuestion(null);
        addToast('No additional similar questions available for this topic in the question bank.', 'info');
      }
    } catch (err) {
      console.error(err);
      addToast('No similar question found. Proceed to next question.', 'info');
    } finally {
      setLoadingSimilar(false);
    }
  };

  // Mark learn phase complete
  const handleMarkLearnComplete = async () => {
    try {
      const endpoint = domain === 'Reasoning'
        ? `/reasoning/topics/${topicId}/complete-learn`
        : `/aptitude/topics/${topicId}/complete-learn`;
      const res = await API.post(endpoint, { domain });
      const data = res.data?.data || res.data;
      addToast('Lesson marked complete! +30% baseline mastery earned.', 'success');
      setUserProgress((prev) => ({
        ...prev,
        learnCompleted: true,
        masteryPercentage: data?.masteryPercentage ?? Math.max(prev?.masteryPercentage || 0, 30),
        status: data?.status || (prev?.masteryPercentage >= 50 ? 'Developing' : 'Beginner')
      }));
      setActiveTab('practice');
    } catch (err) {
      console.error('Failed to mark learn complete:', err);
      addToast('Failed to mark lesson complete. Please retry.', 'error');
    }
  };

  // Start Timed Test
  const startTest = async () => {
    setLoading(true);
    setTestAnswers({});
    setTestSubmitted(false);
    setTestEvaluation(null);
    setTestTimeLeft(600); // 10 minutes
    try {
      const endpoint = domain === 'Reasoning'
        ? `/reasoning/topics/${topicId}/practice?difficulty=all&mode=test&limit=10`
        : `/aptitude/topics/${topicId}/practice?difficulty=all&mode=test&limit=10`;

      const res = await API.get(endpoint);
      const rawData = res.data?.data || res.data || [];
      const qList = Array.isArray(rawData) ? rawData : (rawData.questions || []);
      setTestQuestions(qList);
      setTestStarted(true);
      setActiveTab('test');
    } catch (err) {
      console.error(err);
      addToast('Failed to start timed test.', 'error');
    } finally {
      setLoading(false);
    }
  };

  // Test countdown timer (guaranteed never negative)
  useEffect(() => {
    if (activeTab === 'test' && testStarted && !testSubmitted && testTimeLeft > 0) {
      const timer = setInterval(() => {
        setTestTimeLeft((prev) => {
          if (prev <= 1) {
            clearInterval(timer);
            submitTest();
            return 0;
          }
          return Math.max(0, prev - 1);
        });
      }, 1000);
      return () => clearInterval(timer);
    }
  }, [activeTab, testStarted, testSubmitted, testTimeLeft]);

  // Submit Timed Test (strictly guarded against duplicate submission)
  const submitTest = async () => {
    if (testSubmitted || isSubmittingTest) return;
    setIsSubmittingTest(true);

    // Durable test attempt ID
    const testAttemptId = getOrCreateTestAttemptId(userId, topicId);

    try {
      const answersPayload = testQuestions.map((q) => ({
        questionId: q._id,
        answer: testAnswers[q._id] || '',
        timeSpentSeconds: 45
      }));

      const endpoint = domain === 'Reasoning' ? `/reasoning/practice/submit` : `/aptitude/practice/submit`;
      const res = await API.post(endpoint, {
        attemptId: testAttemptId,
        topicId: topicData?.topicId || topicId,
        mode: 'test',
        targetId: activeTarget?.targetId,
        answers: answersPayload
      });

      const data = res.data?.data || res.data;
      retireTestAttemptId(userId, topicId);
      setTestEvaluation(data);
      setTestSubmitted(true);
      setUserProgress((prev) => ({
        ...prev,
        highestDifficultyUnlocked: data.highestDifficultyUnlocked,
        masteryPercentage: data.masteryPercentage,
        status: data.masteryLevel,
        weakConcepts: data.weakConcepts
      }));
      addToast(`Test evaluated! Score: ${data.score}%`, 'success');
    } catch (err) {
      console.error('Test submit failed:', err);
      addToast('Failed to submit test. You can safely retry.', 'error');
    } finally {
      setIsSubmittingTest(false);
    }
  };

  if (loading && !topicData) {
    return (
      <div className="page-container py-24 text-center">
        <LoadingState text={`Loading ${domain.toLowerCase()} practice workspace...`} />
      </div>
    );
  }

  if (!topicData) {
    return (
      <div className="page-container py-24 text-center space-y-4">
        <h2 className="text-xl font-bold text-text-primary">Topic Not Found</h2>
        <p className="text-xs text-text-secondary">The requested topic could not be retrieved from the catalog.</p>
        <Link
          to={domain === 'Reasoning' ? '/reasoning' : '/aptitude'}
          className="inline-block px-5 py-2.5 bg-primary-600 text-white text-xs font-bold rounded-xl"
        >
          &larr; Return to {domain}
        </Link>
      </div>
    );
  }

  const currentQuestion = practiceQuestions[currentPracticeIdx];

  // Practice session summary metrics calculation
  const totalSessionAttempted = Object.keys(sessionResults).length;
  const correctSessionCount = Object.values(sessionResults).filter((r) => r.isCorrect).length;
  const sessionSummary = {
    totalQuestions: practiceQuestions.length,
    correctCount: correctSessionCount,
    accuracy: totalSessionAttempted > 0 ? Math.round((correctSessionCount / totalSessionAttempted) * 100) : 0,
    totalTimeSpentSeconds: questionTimer,
    masteryPercentage: userProgress?.masteryPercentage,
    status: userProgress?.status,
    weakConcepts: userProgress?.weakConcepts || []
  };

  return (
    <div className="page-container space-y-6 pb-28">
      {/* ── Standard Practice Header ── */}
      <PracticeHeader
        topicTitle={topicData.title}
        domain={domain}
        topicId={topicId}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        timerSeconds={questionTimer}
        currentDifficulty={appliedDifficulty}
        onDifficultyChange={(newDiff) => setPracticeDifficulty(newDiff)}
        activeTarget={activeTarget}
      />

      {/* ── TAB 1: INTERACTIVE PRACTICE (DEFAULT) ── */}
      {activeTab === 'practice' && (
        <div className="space-y-6 animate-fadeIn">
          {practiceCompleted ? (
            <PracticeResultSummary
              summary={sessionSummary}
              topicTitle={topicData.title}
              domain={domain}
              onRetake={() => {
                clearUserPracticeSession(userId, topicId);
                setSessionResults({});
                setSessionAnswers({});
                setFlaggedQuestions({});
                fetchPracticeQuestions(practiceDifficulty);
              }}
              onGoToMistakes={() => navigate(domain === 'Reasoning' ? '/reasoning?tab=mistakes' : '/aptitude?tab=mistakes')}
            />
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Main Workspace (Questions + Evaluation) */}
              <div className="lg:col-span-8 space-y-6">
                {practiceLoading ? (
                  <div className="bg-surface rounded-2xl border border-border p-12 text-center">
                    <LoadingState text="Loading placement question..." />
                  </div>
                ) : questionError ? (
                  <div className="bg-surface rounded-2xl border border-border p-10 text-center space-y-4">
                    <div className="inline-flex p-3 rounded-2xl bg-amber-500/10 text-amber-500 border border-amber-500/20">
                      <AlertTriangle className="w-8 h-8" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-text-primary">Question Not Available</h3>
                      <p className="text-sm text-text-secondary mt-1 max-w-md mx-auto">
                        {questionError}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        const newParams = new URLSearchParams(location.search);
                        newParams.delete('questionId');
                        navigate({ pathname: location.pathname, search: newParams.toString() ? `?${newParams.toString()}` : '' }, { replace: true });
                        setQuestionError(null);
                        fetchPracticeQuestions(practiceDifficulty);
                      }}
                      className="inline-flex items-center gap-2 px-5 py-2.5 bg-primary-600 hover:bg-primary-500 text-white rounded-xl text-xs font-bold transition-all cursor-pointer shadow-sm"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Continue Topic Practice
                    </button>
                  </div>
                ) : practiceQuestions.length === 0 ? (
                  <div className="bg-surface rounded-2xl border border-border p-10 text-center space-y-3">
                    <p className="text-sm font-semibold text-text-primary">
                      No questions available for difficulty "{practiceDifficulty}".
                    </p>
                    <button
                      type="button"
                      onClick={() => setPracticeDifficulty('Easy')}
                      className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-xl text-xs font-bold transition-all cursor-pointer"
                    >
                      Reset to Easy Questions
                    </button>
                  </div>
                ) : (
                  <>
                    <QuestionCard
                      question={currentQuestion}
                      questionNumber={currentPracticeIdx + 1}
                      totalQuestions={practiceQuestions.length}
                      selectedAnswer={selectedAnswer}
                      isSubmitted={Boolean(submittedResult)}
                      submittedResult={submittedResult}
                      isSubmitting={isSubmitting}
                      isFlagged={Boolean(flaggedQuestions[currentQuestion?._id])}
                      onToggleFlag={handleToggleFlag}
                      onSelectOption={handleSelectOption}
                      onSubmit={handlePracticeSubmit}
                      onNextQuestion={handleNextQuestion}
                      onPrevQuestion={handlePrevQuestion}
                      hasNextQuestion={currentPracticeIdx + 1 < practiceQuestions.length}
                      hasPrevQuestion={currentPracticeIdx > 0}
                    />

                    {/* Evaluated Solution Panel */}
                    {submittedResult && (
                      <ExplanationPanel
                        result={submittedResult}
                        question={currentQuestion}
                        onNext={handleNextQuestion}
                        onTrySimilar={handleTrySimilar}
                        loadingSimilar={loadingSimilar}
                        hasNext={currentPracticeIdx + 1 < practiceQuestions.length}
                      />
                    )}

                    {/* Similar Remediation Question Card */}
                    {similarQuestion && (
                      <div className="bg-surface rounded-2xl border border-primary-500/30 p-6 space-y-3 animate-fadeIn">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold uppercase font-mono text-primary-400 flex items-center gap-1.5">
                            <Sparkles className="w-3.5 h-3.5" /> Remediation Practice Problem
                          </span>
                          <span className="text-[10px] font-mono text-text-muted bg-surface-2 px-2 py-0.5 rounded">
                            Verified Placement Item
                          </span>
                        </div>
                        <p className="text-sm font-medium text-text-primary leading-relaxed">
                          {similarQuestion.questionText}
                        </p>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                          {similarQuestion.options?.map((opt, oIdx) => (
                            <div key={oIdx} className="p-3 bg-surface-2 border border-border rounded-xl font-mono text-text-primary">
                              {opt}
                            </div>
                          ))}
                        </div>
                        <div className="pt-2 text-xs text-text-secondary border-t border-border flex justify-between">
                          <span>Correct Answer: <strong className="text-emerald-400">{similarQuestion.correctAnswer}</strong></span>
                          <span>{similarQuestion.explanation}</span>
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>

              {/* Sidebar: Question Palette & Topic Overview */}
              <div className="lg:col-span-4 space-y-4">
                <QuestionPalette
                  questions={practiceQuestions}
                  currentIndex={currentPracticeIdx}
                  onSelectIndex={navigateToQuestion}
                  resultsMap={sessionResults}
                  answersMap={sessionAnswers}
                  flaggedMap={flaggedQuestions}
                />

                {/* Quick Topic Overview Card */}
                <div className="bg-surface rounded-2xl border border-border p-5 space-y-3 text-xs shadow-xs">
                  <div className="flex items-center gap-2 text-primary-400 font-bold uppercase font-mono text-[10px]">
                    <Brain className="w-3.5 h-3.5" />
                    <span>Topic Concept Overview</span>
                  </div>
                  <h3 className="font-bold text-sm text-text-primary font-display">
                    {topicData.title}
                  </h3>
                  <p className="text-text-secondary leading-relaxed line-clamp-3">
                    {topicData.placementImportance || topicData.definition}
                  </p>

                  <div className="pt-3 border-t border-border flex items-center justify-between text-[11px] font-mono">
                    <span className="text-text-muted">Mastery Target:</span>
                    <span className="font-bold text-primary-400">
                      {userProgress?.masteryPercentage || 0}% / 100%
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── TAB 2: THEORY & FORMULAS (LEARN) ── */}
      {activeTab === 'learn' && (
        <div className="space-y-6 animate-fadeIn max-w-4xl mx-auto">
          {/* Header Card */}
          <div className="bg-surface rounded-2xl p-6 border border-border flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 shadow-xs">
            <div>
              <span className="text-[10px] font-mono font-bold text-primary-400 uppercase">Theory & Frameworks</span>
              <h2 className="text-xl font-bold text-text-primary font-display">
                {topicData.title} Essential Formula Reference
              </h2>
              <p className="text-xs text-text-secondary mt-1">
                Study foundational definitions, Vedic shortcuts, and common placement traps before practicing.
              </p>
            </div>
            <button
              type="button"
              onClick={handleMarkLearnComplete}
              disabled={userProgress?.learnCompleted}
              className={cn(
                'px-4 py-2.5 rounded-xl font-bold text-xs flex items-center gap-2 transition-all cursor-pointer whitespace-nowrap shadow-xs',
                userProgress?.learnCompleted
                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 cursor-default'
                  : 'bg-primary-600 hover:bg-primary-500 text-white shadow-primary-500/20 active:scale-[0.98]'
              )}
            >
              <ShieldCheck className="w-4 h-4" />
              <span>{userProgress?.learnCompleted ? 'Theory Verified' : 'Mark Theory Complete'}</span>
            </button>
          </div>

          {/* Section 1: Formulas */}
          <div className="bg-surface rounded-2xl border border-border overflow-hidden shadow-xs">
            <button
              type="button"
              onClick={() => toggleSection('formulas')}
              className="w-full p-5 text-left font-bold text-sm text-text-primary flex justify-between items-center bg-surface hover:bg-surface-hover transition-colors cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-primary-400" />
                <span>Essential Formula Sheet ({topicData.formulas?.length || 0})</span>
              </span>
              {openSection.formulas ? <ChevronUp className="w-4 h-4 text-text-muted" /> : <ChevronDown className="w-4 h-4 text-text-muted" />}
            </button>
            {openSection.formulas && (
              <div className="p-5 border-t border-border space-y-3 bg-surface-2/40">
                {topicData.formulas?.length > 0 ? (
                  topicData.formulas.map((f, i) => (
                    <div key={i} className="p-3.5 bg-surface rounded-xl border border-border space-y-1">
                      <span className="text-xs font-bold text-primary-400 block">{f.name || f.title || `Identity ${i + 1}`}</span>
                      <code className="text-xs font-mono font-bold text-text-primary block bg-surface-2 p-2 rounded-lg border border-border/60">
                        {f.formula || f.expression}
                      </code>
                      {f.description && <p className="text-[11px] text-text-secondary mt-1">{f.description}</p>}
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-text-muted italic">No explicit formulas listed for this conceptual topic.</p>
                )}
              </div>
            )}
          </div>

          {/* Section 2: Shortcuts */}
          <div className="bg-surface rounded-2xl border border-border overflow-hidden shadow-xs">
            <button
              type="button"
              onClick={() => toggleSection('shortcuts')}
              className="w-full p-5 text-left font-bold text-sm text-text-primary flex justify-between items-center bg-surface hover:bg-surface-hover transition-colors cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <Zap className="w-4 h-4 text-amber-400" />
                <span>Speed Shortcuts & Tricks ({topicData.shortcuts?.length || 0})</span>
              </span>
              {openSection.shortcuts ? <ChevronUp className="w-4 h-4 text-text-muted" /> : <ChevronDown className="w-4 h-4 text-text-muted" />}
            </button>
            {openSection.shortcuts && (
              <div className="p-5 border-t border-border space-y-2 bg-surface-2/40 text-xs text-text-secondary">
                {topicData.shortcuts?.length > 0 ? (
                  <ul className="list-disc list-inside space-y-2">
                    {topicData.shortcuts.map((s, i) => (
                      <li key={i} className="leading-relaxed text-text-primary font-medium">{s}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-text-muted italic">Standard algorithmic approaches apply for this topic.</p>
                )}
              </div>
            )}
          </div>

          {/* Section 3: Common Mistakes */}
          <div className="bg-surface rounded-2xl border border-border overflow-hidden shadow-xs">
            <button
              type="button"
              onClick={() => toggleSection('mistakes')}
              className="w-full p-5 text-left font-bold text-sm text-text-primary flex justify-between items-center bg-surface hover:bg-surface-hover transition-colors cursor-pointer"
            >
              <span className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-400" />
                <span>Common Placement Pitfalls & Traps</span>
              </span>
              {openSection.mistakes ? <ChevronUp className="w-4 h-4 text-text-muted" /> : <ChevronDown className="w-4 h-4 text-text-muted" />}
            </button>
            {openSection.mistakes && (
              <div className="p-5 border-t border-border space-y-2 bg-surface-2/40 text-xs text-text-secondary">
                {topicData.commonMistakes?.length > 0 ? (
                  <ul className="list-disc list-inside space-y-2">
                    {topicData.commonMistakes.map((m, i) => (
                      <li key={i} className="leading-relaxed text-rose-300 font-medium">{m}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-text-muted italic">Watch out for unit mismatch and inverted ratio assumptions.</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── TAB 3: TIMED PLACEMENT TEST ── */}
      {activeTab === 'test' && (
        <div className="space-y-6 animate-fadeIn max-w-4xl mx-auto">
          {/* Test Header */}
          <div className="bg-surface rounded-2xl p-5 border border-border flex flex-col sm:flex-row justify-between items-center gap-4 shadow-xs">
            <div>
              <span className="text-[10px] font-mono font-bold text-primary-400 uppercase">Simulated Assessment</span>
              <h2 className="text-lg font-bold text-text-primary font-display">
                {topicData.title} — 10 Question Timed Evaluation
              </h2>
              <p className="text-xs text-text-secondary">Strict exam conditions: 60 seconds per question recommended.</p>
            </div>

            {testStarted && !testSubmitted && (
              <div className="flex items-center gap-2 px-4 py-2 bg-rose-500/10 text-rose-400 font-mono font-bold text-lg rounded-xl border border-rose-500/20">
                <Clock className="w-4 h-4" />
                <span>
                  {Math.floor(testTimeLeft / 60).toString().padStart(2, '0')}:
                  {(testTimeLeft % 60).toString().padStart(2, '0')}
                </span>
              </div>
            )}
          </div>

          {!testStarted ? (
            /* Intro Screen: Before Starting Test */
            <div className="bg-surface rounded-2xl p-8 border border-border text-center space-y-5 shadow-xs">
              <div className="w-14 h-14 rounded-2xl bg-primary-500/10 text-primary-400 border border-primary-500/20 flex items-center justify-center mx-auto">
                <Clock className="w-7 h-7" />
              </div>
              <div className="space-y-2 max-w-md mx-auto">
                <h3 className="text-xl font-bold text-text-primary font-display">Ready for the Timed Assessment?</h3>
                <p className="text-xs text-text-secondary leading-relaxed">
                  This simulation evaluates your speed and accuracy under company placement conditions. The test consists of 10 questions with a strict 10-minute countdown.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-lg mx-auto text-xs font-mono pt-2">
                <div className="p-3 bg-surface-2 rounded-xl border border-border">
                  <span className="text-[10px] text-text-muted block uppercase">Time Limit</span>
                  <span className="font-bold text-primary-400">10 Minutes</span>
                </div>
                <div className="p-3 bg-surface-2 rounded-xl border border-border">
                  <span className="text-[10px] text-text-muted block uppercase">Questions</span>
                  <span className="font-bold text-text-primary">10 Problems</span>
                </div>
                <div className="p-3 bg-surface-2 rounded-xl border border-border">
                  <span className="text-[10px] text-text-muted block uppercase">Auto Submit</span>
                  <span className="font-bold text-rose-400">On Expiry</span>
                </div>
              </div>

              <div className="pt-4">
                <button
                  type="button"
                  onClick={startTest}
                  className="px-6 py-3 bg-primary-600 hover:bg-primary-500 text-white font-bold text-xs rounded-xl shadow-md shadow-primary-500/20 active:scale-[0.98] transition-all flex items-center gap-2 mx-auto cursor-pointer"
                >
                  <Play className="w-4 h-4 fill-white" />
                  <span>Begin Timed Assessment</span>
                </button>
              </div>
            </div>
          ) : !testSubmitted ? (
            <div className="space-y-5">
              {testQuestions.map((q, idx) => (
                <div key={q._id} className="bg-surface rounded-2xl p-6 border border-border space-y-4 shadow-xs">
                  <div className="flex justify-between items-center text-xs border-b border-border pb-2.5">
                    <span className="font-mono font-bold text-text-primary">Question {idx + 1} of {testQuestions.length}</span>
                    <span className="font-mono text-[10px] text-text-muted bg-surface-2 px-2 py-0.5 rounded">
                      {q.difficulty || 'Medium'}
                    </span>
                  </div>

                  <p className="text-sm font-medium text-text-primary leading-relaxed whitespace-pre-wrap">
                    {q.questionText}
                  </p>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {q.options?.map((opt, oIdx) => {
                      const isSelected = testAnswers[q._id] === opt;
                      return (
                        <button
                          key={oIdx}
                          type="button"
                          onClick={() => setTestAnswers((prev) => ({ ...prev, [q._id]: opt }))}
                          className={cn(
                            'p-3 rounded-xl font-medium text-xs text-left border transition-all cursor-pointer flex items-center justify-between',
                            isSelected
                              ? 'bg-primary-500/10 border-primary-500 text-primary-400 font-bold ring-1 ring-primary-500/30'
                              : 'bg-surface-2 border-border hover:border-primary-500/40 text-text-primary'
                          )}
                        >
                          <span>{opt}</span>
                          {isSelected && <Check className="w-3.5 h-3.5 text-primary-400 shrink-0 ml-2" />}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}

              <button
                type="button"
                onClick={submitTest}
                disabled={isSubmittingTest}
                className="w-full py-3.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-bold text-sm rounded-xl shadow-md shadow-emerald-600/20 active:scale-[0.99] transition-all cursor-pointer disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {isSubmittingTest ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    <span>Evaluating Assessment...</span>
                  </>
                ) : (
                  <span>Submit Timed Assessment</span>
                )}
              </button>
            </div>
          ) : (
            <div className="bg-surface rounded-2xl p-8 border border-border space-y-6 text-center shadow-md animate-fadeIn">
              <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center justify-center mx-auto text-2xl font-black font-mono">
                {testEvaluation?.score}%
              </div>
              <div>
                <h3 className="text-2xl font-bold text-text-primary font-display">Assessment Evaluated!</h3>
                <p className="text-xs text-text-secondary mt-1">
                  You answered {testEvaluation?.correctCount} out of {testEvaluation?.totalQuestions} questions correctly.
                </p>
              </div>

              <div className="flex gap-3 justify-center pt-2">
                <button
                  type="button"
                  onClick={startTest}
                  className="px-5 py-2.5 bg-surface-2 border border-border rounded-xl text-xs font-bold text-text-primary hover:bg-surface-hover cursor-pointer"
                >
                  Retake Test
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab('practice')}
                  className="px-5 py-2.5 bg-primary-600 hover:bg-primary-500 text-white rounded-xl text-xs font-bold shadow-xs cursor-pointer"
                >
                  Continue Practice
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
