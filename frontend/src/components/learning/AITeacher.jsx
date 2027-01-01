import React, { useState, useRef, useEffect } from "react";
import api from "../../services/api";
import {
  Bot, User, Send, Trash2, Sparkles, RefreshCw, Copy, Check, BookOpen,
  HelpCircle, CheckCircle2, ChevronRight, AlertCircle
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import AIMessageRenderer from "./AIMessageRenderer";

const LESSON_QUICK_ACTIONS = [
  { label: "Explain this concept", step: "explain", prompt: (t) => `Explain "${t}" clearly with simple language and structure.` },
  { label: "Explain line by line", step: "dry_run", prompt: (t) => `Explain the code/query example for "${t}" line by line.` },
  { label: "Give another example", step: "example", prompt: (t) => `Give another practical worked example for "${t}".` },
  { label: "Show a real-world use case", step: "analogy", prompt: (t) => `Show a realistic production use case for "${t}".` },
  { label: "Give a practice question", step: "quiz", prompt: (t) => `Give me one realistic practice exercise or problem on "${t}".` },
  { label: "Explain my incorrect answer", step: "quiz", prompt: (t) => `Help me understand why my answer or query in "${t}" was incorrect and how to fix it.` },
  { label: "Summarize this lesson", step: "summary", prompt: (t) => `Summarize the key concepts, common mistakes, and interview takeaways for "${t}".` },
  { label: "Ask a follow-up question", step: "understand", prompt: (t) => `Ask me one targeted follow-up question on "${t}" to check my understanding.` },
];

const SQL_QUICK_ACTIONS = [
  { label: "Explain this query", step: "explain", prompt: (t, q) => `Explain how this SQL query works in "${t}":\n\`\`\`sql\n${q || "SELECT * FROM students;"}\n\`\`\`` },
  { label: "Explain the error", step: "quiz", prompt: (t, q) => `Explain common SQL syntax/logic errors and how to debug my query for "${t}":\n\`\`\`sql\n${q || ""}\n\`\`\`` },
  { label: "Show another example", step: "example", prompt: (t) => `Show another practical SQL table query example for "${t}".` },
  { label: "Give a similar exercise", step: "quiz", prompt: (t) => `Give a similar hands-on SQL query exercise for "${t}" using the students/departments/employees/orders tables.` },
];

export default function AITeacher({ topicId, topicTitle, courseContext = null }) {
  const { user } = useAuth();
  const userId = user?.id || user?._id || "guest";
  const storageKey = `chat_history_${userId}_learning_tutor_${topicId || "general"}`;

  const initialGreeting = `Hi! I'm your Socratic AI Learning Tutor for **${topicTitle || topicId}**.
To get started, what is your current understanding of this concept, or where would you like to begin?`;

  const [messages, setMessages] = useState([
    { role: "assistant", content: initialGreeting, assistantType: "learning_tutor", topicId: topicId }
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const [confirmClear, setConfirmClear] = useState(false);
  const [lastFailedMsg, setLastFailedMsg] = useState(null);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState(null);

  const messagesEndRef = useRef(null);
  const loadedKeyRef = useRef(null);
  const pollRef = useRef(null);
  const abortControllerRef = useRef(null);
  const requestIdRef = useRef(0);

  const steps = [
    "understand", "explain", "analogy", "example", "dry_run",
    "quiz", "hint_1", "hint_2", "solution", "summary", "complete"
  ];

  const stepLabels = {
    understand: "1. Understand",
    explain: "2. Explain",
    analogy: "3. Analogy",
    example: "4. Example",
    dry_run: "5. Dry Run",
    quiz: "6. Quiz Check",
    hint_1: "7. Hint 1",
    hint_2: "8. Hint 2",
    solution: "9. Solution",
    summary: "10. Summary",
    complete: "11. Complete"
  };

  // Cleanup active requests and polling on unmount
  useEffect(() => {
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, []);

  // When topicId changes: cancel pending requests, clear intervals, reset loading, sequence request ID
  useEffect(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    requestIdRef.current++;
    setLoading(false);
  }, [topicId]);

  // Load history scoped by user and topicId
  useEffect(() => {
    setLastFailedMsg(null);
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setMessages(parsed);
          loadedKeyRef.current = storageKey;
          return;
        }
      }
    } catch (e) {}
    setMessages([
      { role: "assistant", content: initialGreeting, assistantType: "learning_tutor", topicId: topicId }
    ]);
    loadedKeyRef.current = storageKey;
  }, [storageKey, topicTitle, topicId]);

  // Persist history scoped by user and topicId (skip transient error cards)
  useEffect(() => {
    if (loadedKeyRef.current === storageKey && messages.length > 0) {
      try {
        const cleanMessages = messages.filter((m) => !m.isError);
        localStorage.setItem(storageKey, JSON.stringify(cleanMessages.slice(-30)));
      } catch (e) {}
    }
  }, [messages, storageKey]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const handleClear = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    requestIdRef.current++;
    const initial = [
      { role: "assistant", content: initialGreeting, assistantType: "learning_tutor", topicId: topicId }
    ];
    setMessages(initial);
    setStepIndex(0);
    setConfirmClear(false);
    setLastFailedMsg(null);
    setLoading(false);
    try {
      localStorage.removeItem(storageKey);
    } catch (e) {}
  };

  const handleSend = async (e, customMsg, customStep) => {
    if (e && e.preventDefault) e.preventDefault();
    const textToSend = typeof customMsg === "string" ? customMsg : input;
    if (!textToSend.trim() || loading) return;

    const userMessage = textToSend.trim();
    if (typeof customMsg !== "string") setInput("");
    setLastFailedMsg(null);

    // Abort previous in-flight request if any
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const currentReqId = ++requestIdRef.current;

    const userMsgObj = { role: "user", content: userMessage, assistantType: "learning_tutor", topicId: topicId };

    // Prevent duplicate user message in history when retrying
    setMessages((prev) => {
      const cleaned = prev.filter((m) => !m.isError);
      if (cleaned.length > 0 && cleaned[cleaned.length - 1].role === "user" && cleaned[cleaned.length - 1].content === userMessage) {
        return cleaned;
      }
      return [...cleaned, userMsgObj];
    });
    setLoading(true);

    const targetStep = customStep || steps[Math.min(stepIndex, steps.length - 1)];

    try {
      const activeHistory = messages.filter((m) => !m.isError);
      const response = await api.post("/learning/teacher/chat", {
        assistantType: "learning_tutor",
        topicId: topicId,
        history: activeHistory,
        currentMessage: userMessage,
        step: targetStep,
        ...(courseContext ? { contextMeta: { courseContext } } : {}),
      }, {
        signal: controller.signal
      });

      // Discard response if request was superseded by a newer one or topic changed
      if (currentReqId !== requestIdRef.current) return;

      const resData = response.data?.data || response.data || {};

      if (resData.status === 'generating' && resData.chatId) {
        const chatId = resData.chatId;

        let attempts = 0;
        pollRef.current = setInterval(async () => {
          if (currentReqId !== requestIdRef.current) {
            if (pollRef.current) {
              clearInterval(pollRef.current);
              pollRef.current = null;
            }
            return;
          }
          attempts++;
          if (attempts > 40) { // Max 120 seconds
            if (pollRef.current) {
              clearInterval(pollRef.current);
              pollRef.current = null;
            }
            setMessages((prev) => [
              ...prev.filter((m) => !m.isError),
              { role: "assistant", content: "Sorry, the explanation took too long to generate. Please try again.", isError: true, assistantType: "learning_tutor", topicId: topicId }
            ]);
            setLastFailedMsg(userMessage);
            setLoading(false);
            return;
          }

          try {
            const statusRes = await api.get(`/learning/teacher/chat/${chatId}`, { signal: controller.signal });
            if (currentReqId !== requestIdRef.current) {
              if (pollRef.current) {
                clearInterval(pollRef.current);
                pollRef.current = null;
              }
              return;
            }
            const payload = statusRes.data?.data || statusRes.data || {};
            if (payload.status === 'ready') {
              if (pollRef.current) {
                clearInterval(pollRef.current);
                pollRef.current = null;
              }
              setMessages((prev) => [
                ...prev.filter((m) => !m.isError),
                {
                  role: "assistant",
                  content: payload.reply || "I've reviewed your question. Let's continue!",
                  sources: payload.sources || [],
                  assistantType: "learning_tutor",
                  topicId: topicId
                }
              ]);
              setLoading(false);

              if (stepIndex < steps.length - 1) {
                setStepIndex((prev) => Math.min(prev + 1, steps.length - 1));
              }
            } else if (payload.status === 'error') {
              if (pollRef.current) {
                clearInterval(pollRef.current);
                pollRef.current = null;
              }
              setMessages((prev) => [
                ...prev.filter((m) => !m.isError),
                { role: "assistant", content: "Sorry, I encountered an issue. Please try asking again.", isError: true, assistantType: "learning_tutor", topicId: topicId }
              ]);
              setLastFailedMsg(userMessage);
              setLoading(false);
            }
          } catch (e) {
            if (e?.name === "CanceledError" || e?.code === "ERR_CANCELED") return;
            console.error("Polling error", e);
          }
        }, 3000);
      } else {
        const reply = resData.reply || "I've reviewed your question. What would you like to explore next?";
        setMessages((prev) => [
          ...prev.filter((m) => !m.isError),
          {
            role: "assistant",
            content: reply,
            sources: resData?.sources || [],
            assistantType: "learning_tutor",
            topicId: topicId
          }
        ]);
        setLoading(false);
        if (stepIndex < steps.length - 1) {
          setStepIndex((prev) => Math.min(prev + 1, steps.length - 1));
        }
      }
    } catch (error) {
      if (error?.name === "CanceledError" || error?.code === "ERR_CANCELED" || error?.message === "canceled") {
        return;
      }
      if (currentReqId !== requestIdRef.current) return;
      console.error("AI Teacher chat failed", error);
      let errorMsg = "AI Tutor is temporarily unavailable. Please click retry in a moment.";
      if (typeof navigator !== "undefined" && !navigator.onLine) {
        errorMsg = "You appear to be offline. Please check your internet connection.";
      } else if (error.response?.status === 429) {
        errorMsg = "You're sending questions too quickly. Please wait a moment before trying again.";
      } else if (error.response?.status === 401 || error.response?.status === 403) {
        errorMsg = "Session expired or unauthorized. Please refresh or log in again.";
      } else if (error.response?.status === 400) {
        errorMsg = error.response.data?.detail?.message || error.response.data?.message || "Invalid question format.";
      }
      setMessages((prev) => [
        ...prev.filter((m) => !m.isError),
        { role: "assistant", content: errorMsg, isError: true, assistantType: "learning_tutor", topicId: topicId }
      ]);
      setLastFailedMsg(userMessage);
      setLoading(false);
    }
  };

  const handleStepJump = (stepName, idx) => {
    setStepIndex(idx);
    const friendlyName = stepName.replace('_', ' ');
    handleSend(null, `Can you explain the ${friendlyName} for ${topicTitle || topicId}?`, stepName);
  };

  const renderMessageContent = (content, msgIdx) => {
    return <AIMessageRenderer content={content} msgIdx={msgIdx} />;
  };

  return (
    <div className="bg-surface rounded-2xl p-5 sm:p-6 shadow-sm border border-border mt-8 h-[650px] flex flex-col">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-border shrink-0">
        <div>
          <h3 className="text-lg sm:text-xl font-bold flex items-center gap-2 text-text-primary font-display">
            <Bot className="w-5 h-5 text-primary-600 dark:text-primary-400" />
            <span>AI Interactive Tutor</span>
          </h3>
          <div className="text-xs text-text-muted mt-0.5 flex flex-wrap items-center gap-2 font-mono">
            <span>Topic: <strong className="text-text-primary">{topicTitle || topicId}</strong></span>
            {courseContext?.courseTitle && (
              <>
                <span>•</span>
                <span className="text-text-secondary">{courseContext.courseTitle}</span>
              </>
            )}
            {courseContext?.explanationLevel && (
              <span className="px-1.5 py-0.5 rounded bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20 text-[10px] font-semibold uppercase">
                {courseContext.explanationLevel}
              </span>
            )}
            <span>•</span>
            <span className="font-semibold text-emerald-600 dark:text-emerald-400">
              Step {stepIndex + 1}/11: {steps[stepIndex].replace('_', ' ').toUpperCase()}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {!confirmClear ? (
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              title="Reset topic conversation"
              className="text-xs flex items-center gap-1.5 px-3 py-1.5 text-text-muted hover:text-rose-500 bg-surface-2 hover:bg-rose-500/10 rounded-lg border border-border transition-colors cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear Chat</span>
            </button>
          ) : (
            <div className="flex items-center gap-1.5 bg-rose-500/10 border border-rose-500/30 px-2 py-1 rounded-lg text-xs text-rose-600 dark:text-rose-300">
              <span>Reset chat?</span>
              <button
                type="button"
                onClick={handleClear}
                className="px-2 py-0.5 bg-rose-600 hover:bg-rose-500 text-white rounded font-medium text-[11px] cursor-pointer transition-colors"
              >
                Yes
              </button>
              <button
                type="button"
                onClick={() => setConfirmClear(false)}
                className="px-2 py-0.5 bg-surface-2 hover:bg-surface-hover text-text-secondary rounded text-[11px] cursor-pointer transition-colors"
              >
                No
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Lesson-Aware Quick Actions (incl. SQL-specific helpers on SQL lessons) */}
      <div className="flex flex-wrap gap-1.5 pt-2.5 pb-1 shrink-0">
        {((topicId && topicId.startsWith("sql-")) || courseContext?.domainTitle === "Databases" ? SQL_QUICK_ACTIONS : []).map((qa) => (
          <button
            key={qa.label}
            type="button"
            disabled={loading}
            onClick={() => handleSend(null, qa.prompt(topicTitle || topicId, courseContext?.currentExercise), qa.step)}
            className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25 hover:bg-emerald-500/20 transition-colors cursor-pointer disabled:opacity-50"
          >
            <Sparkles className="w-3 h-3 inline mr-1" />
            {qa.label}
          </button>
        ))}
        {LESSON_QUICK_ACTIONS.map((qa) => (
          <button
            key={qa.label}
            type="button"
            disabled={loading}
            onClick={() => handleSend(null, qa.prompt(topicTitle || topicId), qa.step)}
            className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-primary-500/10 text-primary-700 dark:text-primary-300 border border-primary-500/25 hover:bg-primary-500/20 transition-colors cursor-pointer disabled:opacity-50"
          >
            <Sparkles className="w-3 h-3 inline mr-1" />
            {qa.label}
          </button>
        ))}
      </div>

      {/* 11-Step Quick Actions Bar */}
      <div className="flex gap-1.5 overflow-x-auto py-2.5 shrink-0 no-scrollbar border-b border-border">
        {steps.map((st, sIdx) => {
          const isActive = sIdx === stepIndex;
          return (
            <button
              key={st}
              type="button"
              onClick={() => handleStepJump(st, sIdx)}
              disabled={loading}
              className={`text-[11px] font-medium px-3 py-1 rounded-lg whitespace-nowrap transition-all cursor-pointer border ${
                isActive
                  ? "bg-primary-600 text-white border-primary-500 font-semibold shadow-xs"
                  : "bg-surface-2 text-text-secondary hover:text-text-primary hover:bg-surface-hover border-border"
              }`}
            >
              {stepLabels[st]}
            </button>
          );
        })}
      </div>

      {/* Messages Feed */}
      <div className="flex-1 overflow-y-auto space-y-3.5 my-3 p-4 bg-bg-base/40 rounded-xl border border-border/80">
        {messages.map((msg, idx) => (
          <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl px-4 py-3 shadow-xs ${
              msg.role === 'user'
                ? 'bg-primary-600 text-white rounded-br-xs'
                : 'bg-surface-2 border border-border text-text-primary rounded-bl-xs'
            }`}>
              <div className="flex items-center justify-between gap-2 mb-1 opacity-85 text-[10px] uppercase font-mono tracking-wider font-semibold">
                <div className="flex items-center gap-1.5">
                  {msg.role === 'user' ? (
                    <><User className="w-3 h-3"/> You</>
                  ) : (
                    <><Bot className="w-3 h-3 text-primary-500"/> Socratic Tutor</>
                  )}
                </div>
                {msg.role === 'assistant' && !msg.isError && msg.content && (
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(msg.content);
                      setCopiedMsgIdx(idx);
                      setTimeout(() => setCopiedMsgIdx(null), 2000);
                    }}
                    className="inline-flex items-center gap-1 normal-case text-text-muted hover:text-text-primary cursor-pointer"
                    title="Copy response"
                  >
                    {copiedMsgIdx === idx ? <Check className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
                    <span>{copiedMsgIdx === idx ? "Copied" : "Copy"}</span>
                  </button>
                )}
              </div>
              <div className="text-xs sm:text-sm leading-relaxed">{renderMessageContent(msg.content, idx)}</div>
              {msg.role === 'assistant' && Array.isArray(msg.sources) && msg.sources.length > 0 && (
                <div className="mt-2 pt-2 border-t border-border/60 flex flex-wrap items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 text-[10px] font-mono text-text-muted">
                    <BookOpen className="w-3 h-3" /> Sources:
                  </span>
                  {msg.sources.map((src, sIdx) => (
                    <span key={sIdx} className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border text-text-secondary">
                      {src.title}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-surface-2 border border-border rounded-2xl rounded-bl-xs px-4 py-3 shadow-xs flex items-center gap-2 text-text-muted">
              <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" />
              <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" style={{animationDelay: '0.15s'}} />
              <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" style={{animationDelay: '0.3s'}} />
              <span className="text-xs text-text-muted font-mono ml-1">Tutor reasoning...</span>
            </div>
          </div>
        )}

        {lastFailedMsg && !loading && (
          <div className="flex justify-center pt-1">
            <button
              type="button"
              onClick={() => handleSend(null, lastFailedMsg)}
              className="text-xs px-3 py-1 bg-amber-500/10 hover:bg-amber-500/20 text-amber-600 dark:text-amber-400 border border-amber-500/30 rounded-lg transition-colors cursor-pointer flex items-center gap-1.5"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Question failed to send. Click to retry.</span>
            </button>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <form onSubmit={handleSend} className="relative shrink-0 pt-1">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={`Ask your AI Tutor about ${topicTitle || topicId}...`}
          disabled={loading}
          className="w-full pl-4 pr-12 py-3 text-xs sm:text-sm rounded-xl border border-border bg-bg-base text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary-500 focus:ring-1 focus:ring-primary-500 transition-colors"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="absolute right-1.5 top-2.5 p-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg disabled:opacity-40 transition-all cursor-pointer shadow-xs"
          title="Send message"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
