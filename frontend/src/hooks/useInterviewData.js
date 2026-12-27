import { useState, useEffect, useCallback, useRef } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import API from "../services/api";

export function useInterviewData() {
  const [role, setRole] = useState("");
  const [level, setLevel] = useState("");
  const [company, setCompany] = useState("");
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [results, setResults] = useState({});
  const [sessionId, setSessionId] = useState("");
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);

  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [isTimedInterview, setIsTimedInterview] = useState(false);
  const [duration, setDuration] = useState(30);
  const [timeLeft, setTimeLeft] = useState(0);

  const [toast, setToast] = useState(null);
  const toastTimeoutRef = useRef(null);

  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const hasResults = Object.keys(results).length > 0;
  const questionsGenerated = questions.length > 0;

  useEffect(() => {
    return () => {
      if (toastTimeoutRef.current) clearTimeout(toastTimeoutRef.current);
    };
  }, []);

  const showToast = useCallback((type, message) => {
    if (toastTimeoutRef.current) clearTimeout(toastTimeoutRef.current);
    setToast({ type, message });
    toastTimeoutRef.current = setTimeout(() => setToast(null), 4000);
  }, []);

  const restoreSession = useCallback(async (sid) => {
    try {
      setLoading(true);
      const res = await API.get(`/result/session/${sid}`);
      const sessionData = res.data?.data?.session || {};
      
      setSessionId(sid);
      setRole(sessionData.role);
      setLevel(sessionData.level);
      if (sessionData.company) setCompany(sessionData.company);
      setIsTimedInterview(sessionData.isTimedInterview || false);
      if (sessionData.duration) setDuration(sessionData.duration);
      setQuestions(sessionData.questions || []);
      
      const completedDraft = localStorage.getItem(`interview:completed:${sid}`);
      const savedDraft = localStorage.getItem(`interview:draft:${sid}`);
      let parsedAnswers = {};
      if (completedDraft) {
        try {
          parsedAnswers = JSON.parse(completedDraft);
        } catch {}
      } else if (savedDraft) {
        try {
          parsedAnswers = JSON.parse(savedDraft);
        } catch {}
      }
      setAnswers(parsedAnswers);
      
      const questionsData = res.data?.data?.questions || [];
      if (questionsData.length > 0) {
        const existingResults = {};
        const sessQuestions = sessionData.questions || [];

        questionsData.forEach((q, rawIdx) => {
          // Identify precise index using q.questionIndex or matching question text
          let matchedIdx = q.questionIndex;
          if (matchedIdx === undefined || matchedIdx === null || matchedIdx < 0) {
            matchedIdx = sessQuestions.findIndex((sq) => {
              const sqText = typeof sq === "string" ? sq : (sq?.questionText || sq?.title || "");
              return sqText.trim() === (q.question || "").trim();
            });
          }
          if (matchedIdx === -1) matchedIdx = rawIdx;

          if (q.status !== "Not Answered" && q.attemptStatus === "Attempted") {
            existingResults[matchedIdx] = q;
            parsedAnswers[matchedIdx] = q.answer || parsedAnswers[matchedIdx] || "";
          }
        });

        setResults(existingResults);
        setAnswers(parsedAnswers);

        // Find first question without an evaluated result
        let firstUnanswered = 0;
        const totalQ = sessQuestions.length || 5;
        for (let i = 0; i < totalQ; i++) {
          if (!existingResults[i]) {
            firstUnanswered = i;
            break;
          }
        }
        setCurrentQuestionIndex(firstUnanswered);
      }

      
      if (sessionData.isTimedInterview && sessionData.startTime) {
        setStartTime(sessionData.startTime);
        const elapsed = Math.floor((Date.now() - new Date(sessionData.startTime).getTime()) / 1000);
        const totalSecs = (sessionData.duration || 30) * 60;
        const remaining = Math.max(0, totalSecs - elapsed);
        setTimeLeft(remaining);
      }
    } catch (error) {
      console.error("Failed to restore session", error);
      showToast("error", "Failed to restore interview session");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    const roleParam = searchParams.get("role");
    if (roleParam) {
      setRole(roleParam);
    }

    const companyParam = searchParams.get("company");
    if (companyParam) {
      setCompany(companyParam);
    }
    
    const sessionIdParam = searchParams.get("session");
    if (sessionIdParam && sessionIdParam !== sessionId) {
      restoreSession(sessionIdParam);
    }
  }, [searchParams, sessionId, restoreSession]);

  const [startTime, setStartTime] = useState(null);

  useEffect(() => {
    setQuestions([]);
    setAnswers({});
    setResults({});
    setSessionId("");
    setTimeLeft(0);
    setStartTime(null);
    setSubmitting(false);
    setCurrentQuestionIndex(0);
  }, [level]);

  useEffect(() => {
    if (!isTimedInterview || !startTime || !duration) return;

    const calculateRemaining = () => {
      const startMs = typeof startTime === "number" ? startTime : new Date(startTime).getTime();
      const endMs = startMs + duration * 60 * 1000;
      const remainingSecs = Math.max(0, Math.floor((endMs - Date.now()) / 1000));
      setTimeLeft(remainingSecs);
      return remainingSecs;
    };

    calculateRemaining();
    const timer = setInterval(() => {
      const rem = calculateRemaining();
      if (rem <= 0) {
        clearInterval(timer);
      }
    }, 1000);

    return () => clearInterval(timer);
  }, [isTimedInterview, startTime, duration]);

  useEffect(() => {
    if (!sessionId) return;
    localStorage.setItem(
      `interview:draft:${sessionId}`,
      JSON.stringify(answers)
    );
  }, [answers, sessionId]);

  const submitInterview = useCallback(async (submissionSource = "manual") => {
    if (submitting) return;

    if (questions.length === 0) {
      showToast("error", "Generate questions first");
      return;
    }

    if (!sessionId) {
      showToast("error", "Please generate questions again");
      return;
    }

    // Validation: Require selection for all single_choice questions and verify exactly 4 options
    for (let i = 0; i < questions.length; i++) {
      const q = questions[i];
      if (q && typeof q === "object" && q.responseFormat === "single_choice") {
        if (!Array.isArray(q.options) || q.options.length !== 4) {
          showToast("error", `Question ${i + 1} configuration error: single-choice questions require exactly 4 options.`);
          return;
        }
        const chosenAnswer = (answers[i] || "").trim();
        if (!chosenAnswer) {
          showToast("error", `Please select an option for Question ${i + 1} before submitting.`);
          setCurrentQuestionIndex(i);
          return;
        }
        if (!q.options.includes(chosenAnswer)) {
          showToast("error", `Selected answer for Question ${i + 1} is not one of the available options.`);
          return;
        }
      }
    }

    try {
      setSubmitting(true);

      const resultEntries = await Promise.all(
        questions.map(async (question, i) => {
          const questionText = typeof question === "string"
            ? question
            : (question?.questionText || question?.title || "");

          try {
            const res = await API.post(
              "/result/evaluate",
              {
                sessionId,
                role,
                level,
                question: questionText,
                questionIndex: i,
                answer: answers[i] ?? "",
                submissionSource
              }
            );

            const evalData = res.data?.data || res.data || {};
            return [i, { ...evalData, answer: evalData.answer || answers[i] || "" }];
          } catch (error) {
            console.error(`Question ${i + 1} failed`, error);

            const errStatus = error.response?.status;
            const errDetail = error.response?.data?.detail || "";

            if (errStatus === 503) {
              return [
                i,
                {
                  attemptStatus: answers[i]?.trim() ? "Attempted" : "Not Attempted",
                  status: "Service Unavailable",
                  score: 0,
                  feedback: errDetail || "Situational Judgement evaluation is temporarily unavailable because database integrity enforcement is not ready.",
                  correctAnswer: "",
                  confidenceLevel: "",
                  knowledgeLevel: "",
                  priorityLevel: "",
                  performanceLevel: "",
                  topicCategory: "",
                  strengths: [],
                  weaknesses: ["Database integrity enforcement is not ready."],
                  mistakes: [],
                  suggestions: ["Please try again later or contact the administrator."]
                }
              ];
            }

            if (errStatus === 409) {
              return [
                i,
                {
                  attemptStatus: "Attempted",
                  status: "Rejected",
                  score: 0,
                  feedback: errDetail || "Only one attempt is permitted per Situational Judgement question per session.",
                  correctAnswer: "",
                  confidenceLevel: "",
                  knowledgeLevel: "",
                  priorityLevel: "",
                  performanceLevel: "",
                  topicCategory: "",
                  strengths: [],
                  weaknesses: ["Multiple conflicting submissions detected for single-choice scenario."],
                  mistakes: [],
                  suggestions: ["Complete the remaining interview questions."]
                }
              ];
            }

            if (errStatus === 422) {
              return [
                i,
                {
                  attemptStatus: answers[i]?.trim() ? "Attempted" : "Not Attempted",
                  status: "Rejected",
                  score: 0,
                  feedback: errDetail || "Invalid submission or answer option.",
                  correctAnswer: "",
                  confidenceLevel: "",
                  knowledgeLevel: "",
                  priorityLevel: "",
                  performanceLevel: "",
                  topicCategory: "",
                  strengths: [],
                  weaknesses: [errDetail || "Invalid answer submitted."],
                  mistakes: [],
                  suggestions: ["Select a valid option and try again."]
                }
              ];
            }

            return [
              i,
              {
                attemptStatus:
                  answers[i]?.trim()
                    ? "Attempted"
                    : "Not Attempted",
                status: "Evaluation Failed",
                score: 0,
                feedback:
                  answers[i]?.trim()
                    ? "Evaluation failed. Please review your answer."
                    : "No answer provided.",
                correctAnswer:
                  answers[i]?.trim()
                    ? "Unable to generate ideal answer."
                    : "",
                confidenceLevel: "",
                knowledgeLevel: "",
                priorityLevel: "",
                performanceLevel: "",
                topicCategory: "",
                strengths: [],
                weaknesses:
                  answers[i]?.trim()
                    ? [
                        "Evaluation service failed.",
                        "Answer could not be analyzed."
                      ]
                    : [
                        "Question was skipped.",
                        "Concept understanding cannot be assessed."
                      ],
                mistakes: [],
                suggestions: [
                  "Try submitting again.",
                  "Review the topic."
                ]
              }
            ];
          }
        })
      );

      const newResults = Object.fromEntries(resultEntries);
      setResults(newResults);

      // Keep answers in state and archive draft for safe review/retries
      try {
        localStorage.setItem(`interview:completed:${sessionId}`, JSON.stringify(answers));
      } catch (_) {}
      localStorage.removeItem(`interview:draft:${sessionId}`);
      
      setTimeLeft(0);
      setIsTimedInterview(false);

      window.scrollTo({
        top: 0,
        behavior: "smooth"
      });

      showToast(
        "success",
        submissionSource === "auto"
          ? "Time's up! Interview auto-submitted."
          : "Interview Submitted Successfully"
      );
    } catch (error) {
      console.error("Submit Error:", error);
      showToast("error", error?.response?.data?.message || "Submission Failed");
    } finally {
      setSubmitting(false);
    }
  }, [submitting, questions, sessionId, answers, role, level, showToast]);

  const retryEvaluation = useCallback(
    async (index) => {
      const q = questions[index];
      const ans = results[index]?.answer || answers[index] || "";
      if (!q || !sessionId) return;
      const qText = typeof q === "string" ? q : (q?.questionText || q?.title || "");
      const qId = typeof q === "object" ? (q?.id || q?._id) : undefined;
      try {
        showToast("info", `Re-evaluating question ${index + 1}...`);
        const res = await API.post("/result/evaluate", {
          sessionId,
          role,
          level,
          question: qText,
          questionId: qId,
          questionIndex: index,
          answer: ans,
          submissionSource: "retry"
        });
        const evalData = res.data?.data || res.data || {};
        setResults((prev) => ({
          ...prev,
          [index]: { ...evalData, answer: evalData.answer || ans }
        }));
        showToast("success", `Question ${index + 1} re-evaluated successfully!`);
      } catch (err) {
        showToast("error", err?.response?.data?.message || "Retry evaluation failed. Please try again.");
      }
    },
    [questions, results, answers, sessionId, role, level, showToast]
  );

  useEffect(() => {
    if (
      isTimedInterview &&
      timeLeft === 0 &&
      questions.length > 0
    ) {
      submitInterview("auto");
    }
  }, [timeLeft, isTimedInterview, questions, submitInterview]);

  const generateQuestions = async (options = {}) => {
    if (!role.trim() || !level) {
      showToast("error", "Select Role and Level");
      return;
    }

    try {
      setLoading(true);

      const res = await API.post(
        "/interview/generate",
        {
          role: role.trim(),
          level,
          isTimedInterview,
          duration,
          interviewMode: options.interviewMode || "technical",
          company: options.company || company || searchParams.get("company") || undefined
        }
      );

      const payload = res.data?.data || res.data;
      setSessionId(payload.sessionId || "");
      const generatedQuestions = Array.isArray(payload.questions) ? payload.questions : [];
      setQuestions(generatedQuestions);
      setResults({});
      setCurrentQuestionIndex(0);

      const savedDraft = localStorage.getItem(
        `interview:draft:${payload.sessionId}`
      );

      if (savedDraft) {
        try {
          setAnswers(JSON.parse(savedDraft));
        } catch {
          setAnswers({});
        }
      } else {
        setAnswers({});
      }

      if (isTimedInterview) {
        setStartTime(Date.now());
        setTimeLeft(duration * 60);
      } else {
        setStartTime(null);
      }

      setSearchParams(prev => {
        prev.set("session", payload.sessionId);
        return prev;
      });

      showToast("success", "Questions generated successfully");
    } catch (error) {
      console.error(error);
      showToast("error", error?.response?.data?.message || "Question generation failed");
    } finally {
      setLoading(false);
    }
  };

  const startNewInterview = () => {
    if (sessionId) {
      localStorage.removeItem(`interview:draft:${sessionId}`);
      localStorage.removeItem(`interview:completed:${sessionId}`);
    }

    setQuestions([]);
    setAnswers({});
    setResults({});
    setSessionId("");
    setTimeLeft(0);
    setIsTimedInterview(false);
    setDuration(30);
    setSubmitting(false);
    setLoading(false);
    setCurrentQuestionIndex(0);
    
    setSearchParams(prev => {
      prev.delete("session");
      return prev;
    });
  };

  const step = hasResults ? "RESULTS" : questionsGenerated ? "ACTIVE" : "SETUP";

  return {
    step,
    currentQuestionIndex,
    setCurrentQuestionIndex,
    role,
    setRole,
    level,
    setLevel,
    company,
    setCompany,
    questions,
    answers,
    setAnswers,
    results,
    loading,
    submitting,
    isTimedInterview,
    setIsTimedInterview,
    duration,
    setDuration,
    timeLeft,
    toast,
    hasResults,
    questionsGenerated,
    generateQuestions,
    submitInterview,
    startNewInterview,
    sessionId,
    retryEvaluation
  };
}
