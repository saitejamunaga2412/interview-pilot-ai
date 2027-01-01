import React, { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot, X, Send, Sparkles, Copy, Check, RotateCcw, Minus, RefreshCw, Maximize2, Minimize2, BookOpen
} from "lucide-react";
import { useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import api from "../services/api";
import { cn } from "../utils/cn";
import AIMessageRenderer from "./learning/AIMessageRenderer";

export default function GlobalAITutor() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState(null);
  const [lastFailedMsg, setLastFailedMsg] = useState(null);
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);

  const location = useLocation();
  const { user } = useAuth();
  const endRef = useRef(null);
  const pollRef = useRef(null);

  const userName = user?.name ? user.name.split(" ")[0] : "there";

  const handleCancel = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    setLoading(false);
    setMessages((prev) => [
      ...prev,
      { role: "assistant", content: "Request cancelled." }
    ]);
  };

  const getContextDetails = () => {
    const path = location.pathname;

    if (path.startsWith("/mistakes")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "Remediation & Concept Coach",
        mode: "mistake_coach",
        contextTag: "Mistake Remediation",
        topicId: "Mistake Analysis",
        welcomeMsg: "Want me to break down your recent mistakes and explain the core underlying principles?",
        suggestions: [
          "Explain My Mistakes",
          "DSA Concepts",
          "Coding Practice",
          "Aptitude",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/learning")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "teacher",
        contextTag: "Learning Platform",
        topicId: "CS Curriculum",
        welcomeMsg: "Want me to explain this topic?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/aptitude") || path.startsWith("/reasoning")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "aptitude_coach",
        contextTag: "Aptitude & Logic",
        topicId: "Aptitude Assessment",
        welcomeMsg: "Want a hint for this question?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/arena")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "coding_coach",
        contextTag: "Coding Arena",
        topicId: "Algorithm Arena",
        welcomeMsg: "Need help with this problem?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/interview")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "interview_coach",
        contextTag: "Mock Interview",
        topicId: "Interview Studio",
        welcomeMsg: "Want feedback on your interview answer?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/resume")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "career_advisor",
        contextTag: "Resume ATS",
        topicId: "Resume & ATS",
        welcomeMsg: "Want me to explain this ATS issue?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    if (path.startsWith("/profile")) {
      return {
        roleTitle: "InterviewPilot AI",
        roleSubtitle: "AI Study & Interview Assistant",
        mode: "placement_advisor",
        contextTag: "Student Profile",
        topicId: "Placement Strategy & Profile",
        welcomeMsg: "Hey! I'm InterviewPilot AI. What do you want to work on?",
        suggestions: [
          "Coding",
          "Aptitude",
          "AI Interview",
          "Resume",
          "Study Plan"
        ]
      };
    }

    // Default / Dashboard / Journey
    return {
      roleTitle: "InterviewPilot AI",
      roleSubtitle: "AI Study & Interview Assistant",
      mode: "placement_advisor",
      contextTag: "AI Study Assistant",
      topicId: "Placement Strategy",
      welcomeMsg: "Hey! I'm InterviewPilot AI. What do you want to work on?",
      suggestions: [
        "Coding",
        "Aptitude",
        "AI Interview",
        "Resume",
        "Study Plan"
      ]
    };
  };

  const contextInfo = getContextDetails();
  const userId = user?.id || user?._id || "guest";
  const storageKey = `chat_history_${userId}_placement_assistant`;

  const loadedKeyRef = useRef(null);
  const abortControllerRef = useRef(null);
  const requestIdRef = useRef(0);

  // Unmount cleanup for timers and active requests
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

  // Listen for cross-module external requests (e.g. from Mistake Book)
  useEffect(() => {
    const handleCustomOpen = (event) => {
      const detail = event?.detail || {};
      setIsOpen(true);
      if (detail.prompt) {
        setInput(detail.prompt);
      }
      if (detail.autoSend && detail.prompt) {
        const meta = detail.contextMeta || (detail.context ? { mistakeContext: detail.context } : undefined);
        handleSend(detail.prompt, meta);
      }
    };
    window.addEventListener("ai-tutor:open", handleCustomOpen);
    return () => {
      window.removeEventListener("ai-tutor:open", handleCustomOpen);
    };
  }, []);

  useEffect(() => {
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
    setMessages([{ role: "assistant", content: contextInfo.welcomeMsg, assistantType: "placement_assistant" }]);
    loadedKeyRef.current = storageKey;
  }, [storageKey]);

  useEffect(() => {
    if (loadedKeyRef.current === storageKey && messages.length > 0) {
      try {
        const cleanMessages = messages.filter((m) => !m.isError);
        localStorage.setItem(storageKey, JSON.stringify(cleanMessages.slice(-30)));
      } catch (e) {}
    }
  }, [messages, storageKey]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleCopy = (code, idx) => {
    navigator.clipboard.writeText(code);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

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
    const initial = [{ role: "assistant", content: contextInfo.welcomeMsg, assistantType: "placement_assistant" }];
    setMessages(initial);
    setLastFailedMsg(null);
    setLoading(false);
    try {
      localStorage.removeItem(storageKey);
    } catch (e) {}
  };

  const handleSend = async (customMessage, customMeta) => {
    const textToSend = typeof customMessage === "string" ? customMessage : input;
    if (!textToSend.trim() || loading) return;

    const userMsg = textToSend.trim();
    if (typeof customMessage !== "string") setInput("");
    setLastFailedMsg(null);

    // Cancel previous in-flight request if active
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

    // Prevent duplicating the user message if retrying a failed prompt
    setMessages((prev) => {
      const cleaned = prev.filter((m) => !m.isError);
      if (cleaned.length > 0 && cleaned[cleaned.length - 1].role === "user" && cleaned[cleaned.length - 1].content === userMsg) {
        return cleaned;
      }
      return [...cleaned, { role: "user", content: userMsg, assistantType: "placement_assistant" }];
    });

    // Client-side greeting short-circuit for immediate response (<10ms)
    const cleanMsg = userMsg.toLowerCase().replace(/[.,\/#!$%\^&\*;:{}=\-_`~()?]/g,"").trim();
    const greetings = ["hi", "hello", "hey", "good morning", "good evening", "good afternoon", "howdy", "sup"];
    if (greetings.includes(cleanMsg)) {
      const reply = `Hey ${userName}! I'm InterviewPilot AI. What do you want to work on today?`;
      setMessages((prev) => [...prev.filter((m) => !m.isError), { role: "assistant", content: reply, assistantType: "placement_assistant" }]);
      return;
    }

    setLoading(true);

    try {
      const activeHistory = messages.filter((m) => !m.isError);
      const response = await api.post("/learning/teacher/chat", {
        assistantType: "placement_assistant",
        topicId: customMeta?.topicId || contextInfo.topicId,
        history: activeHistory,
        currentMessage: userMsg,
        step: "general",
        contextMeta: {
          mode: customMeta?.mode || contextInfo.mode,
          activePage: location.pathname,
          userName: userName,
          targetRole: user?.career?.targetRole || "",
          ...(customMeta?.mistakeContext ? { mistakeContext: customMeta.mistakeContext } : {})
        }
      }, {
        signal: controller.signal
      });

      if (currentReqId !== requestIdRef.current) return;

      const resData = response.data?.data || response.data;

      if (resData?.status === "generating") {
        const chatId = resData?.chatId;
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
          if (attempts > 60) {
            if (pollRef.current) {
              clearInterval(pollRef.current);
              pollRef.current = null;
            }
            setMessages((prev) => [
              ...prev.filter((m) => !m.isError),
              { role: "assistant", content: "The request took a bit too long. Please try asking again.", isError: true }
            ]);
            setLastFailedMsg(userMsg);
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
            const payload = statusRes.data?.data || statusRes.data;
            if (payload?.status === "ready") {
              if (pollRef.current) {
                clearInterval(pollRef.current);
                pollRef.current = null;
              }
              setMessages((prev) => [
                ...prev.filter((m) => !m.isError),
                {
                  role: "assistant",
                  content: payload.reply,
                  sources: payload.sources || [],
                  assistantType: "placement_assistant"
                }
              ]);
              setLoading(false);
            } else if (payload?.status === "error") {
              if (pollRef.current) {
                clearInterval(pollRef.current);
                pollRef.current = null;
              }
              setMessages((prev) => [
                ...prev.filter((m) => !m.isError),
                { role: "assistant", content: "Unable to process that question right now. Please try again.", isError: true, assistantType: "placement_assistant" }
              ]);
              setLastFailedMsg(userMsg);
              setLoading(false);
            }
          } catch (err) {
            if (err?.name === "CanceledError" || err?.code === "ERR_CANCELED") return;
            console.error("Polling error:", err);
          }
        }, 200);
      } else {
        const reply = resData?.reply || "I've reviewed your question. Let's continue!";
        setMessages((prev) => [
          ...prev.filter((m) => !m.isError),
          {
            role: "assistant",
            content: reply,
            sources: resData?.sources || [],
            assistantType: "placement_assistant"
          }
        ]);
        setLoading(false);
      }
    } catch (error) {
      if (error?.name === "CanceledError" || error?.code === "ERR_CANCELED" || error?.message === "canceled") {
        return;
      }
      if (currentReqId !== requestIdRef.current) return;
      console.error("AI Assistant Error:", error);
      let errorMsg = "AI service is temporarily unavailable. Please try again shortly.";
      if (typeof navigator !== "undefined" && !navigator.onLine) {
        errorMsg = "You appear to be offline. Please check your internet connection.";
      } else if (error.response?.status === 429) {
        errorMsg = "You're sending questions too quickly. Please wait a moment before trying again.";
      } else if (error.response?.status === 401 || error.response?.status === 403) {
        errorMsg = "Session expired or unauthorized. Please refresh or log in again.";
      } else if (error.response?.status === 400) {
        errorMsg = error.response.data?.detail?.message || error.response.data?.message || "Invalid request. Please check your input.";
      }
      setMessages((prev) => [
        ...prev.filter((m) => !m.isError),
        { role: "assistant", content: errorMsg, isError: true, assistantType: "placement_assistant" }
      ]);
      setLastFailedMsg(userMsg);
      setLoading(false);
    }
  };

  const renderMessageContent = (content, msgIdx) => {
    return <AIMessageRenderer content={content} msgIdx={msgIdx} />;
  };

  // Hide floating Placement Assistant on learning topic pages (/learning/:topicId)
  const isTopicPage = Boolean(location.pathname.match(/^\/learning\/[^\/]+$/));
  if (isTopicPage) {
    return null;
  }

  return (
    <>
      {/* Floating Single Trigger Button (Orb: 56px) */}
      <div className="fixed bottom-6 right-6 z-40">
        <AnimatePresence>
          {!isOpen && (
            <motion.button
              type="button"
              initial={{ scale: 0, opacity: 0 }}
              animate={{
                scale: 1,
                opacity: 1,
                y: [0, -4, 0]
              }}
              exit={{ scale: 0, opacity: 0 }}
              transition={{
                scale: { duration: 0.2 },
                opacity: { duration: 0.2 },
                y: {
                  duration: 4,
                  repeat: Infinity,
                  repeatType: "reverse",
                  ease: "easeInOut"
                }
              }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => setIsOpen(true)}
              className="relative w-14 h-14 rounded-full bg-gradient-to-tr from-primary-600 via-indigo-600 to-cyan-500 text-white shadow-xl shadow-primary-500/25 flex items-center justify-center cursor-pointer transition-all border border-white/10"
              aria-label="Open InterviewPilot AI Assistant"
            >
              <Bot size={22} className="relative z-10" />
              <span className="absolute -top-0.5 -right-0.5 flex h-3 w-3 z-20">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500 border-2 border-bg-base" />
              </span>
            </motion.button>
          )}
        </AnimatePresence>
      </div>

      {/* Floating AI Chat Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 15, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 15, scale: 0.96 }}
            transition={{ type: "spring", damping: 26, stiffness: 300 }}
            className={cn(
              "fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-40 max-w-[calc(100vw-1.5rem)] max-h-[85vh] bg-surface/98 border border-border rounded-2xl shadow-2xl flex flex-col overflow-hidden backdrop-blur-2xl transition-all duration-200",
              isExpanded ? "w-[560px] h-[640px]" : "w-[400px] h-[540px]"
            )}
          >
            {/* Header */}
            <div className="bg-surface-2/95 border-b border-border px-3.5 py-3 shrink-0 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-primary-600 to-indigo-500 flex items-center justify-center text-white shrink-0 shadow-sm">
                  <Bot size={15} />
                </div>
                <div>
                  <div className="flex items-center gap-1.5">
                    <h3 className="font-bold text-xs text-text-primary font-display">{contextInfo.roleTitle}</h3>
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                  </div>
                  <span className="inline-flex items-center gap-1 text-[10px] text-text-muted font-mono">
                    <Sparkles size={9} className="text-primary-600 dark:text-cyan-400" />
                    {contextInfo.roleSubtitle}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => setIsExpanded((prev) => !prev)}
                  className="hidden sm:inline-flex p-1 hover:bg-surface-hover rounded-lg text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                  title={isExpanded ? "Compact view" : "Expand chat"}
                >
                  {isExpanded ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
                </button>
                <button
                  type="button"
                  onClick={() => setShowClearConfirm(prev => !prev)}
                  className="p-1 hover:bg-surface-hover rounded-lg text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                  title="Reset conversation"
                >
                  <RotateCcw size={13} />
                </button>
                <button
                  type="button"
                  onClick={() => setIsOpen(false)}
                  className="p-1 hover:bg-surface-hover rounded-lg text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                  title="Minimize"
                >
                  <Minus size={14} />
                </button>
                <button
                  type="button"
                  onClick={() => setIsOpen(false)}
                  className="p-1 hover:bg-surface-hover rounded-lg text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                  title="Close assistant"
                >
                  <X size={15} />
                </button>
              </div>
            </div>

            {/* Clear Chat Confirmation Banner */}
            {showClearConfirm && (
              <div className="bg-rose-500/10 border-b border-rose-500/25 px-3.5 py-2 flex items-center justify-between text-xs text-rose-600 dark:text-rose-300 shrink-0">
                <span>Clear placement conversation?</span>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => { handleClear(); setShowClearConfirm(false); }}
                    className="px-2 py-0.5 bg-rose-600 hover:bg-rose-500 text-white rounded font-medium text-[11px] transition-colors cursor-pointer"
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowClearConfirm(false)}
                    className="px-2 py-0.5 bg-surface-2 hover:bg-surface-hover text-text-secondary rounded text-[11px] transition-colors cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {/* Messages Body */}
            <div className="flex-1 p-3.5 overflow-y-auto space-y-3 bg-bg-base/50">
              {messages.map((msg, i) => (
                <div key={i} className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}>
                  <div className={cn(
                    "max-w-[92%] rounded-2xl px-3.5 py-2.5 shadow-xs text-[13px]",
                    msg.role === "user"
                      ? "bg-primary-600 text-white rounded-br-xs"
                      : "bg-surface border border-border text-text-primary rounded-bl-xs"
                  )}>
                    {renderMessageContent(msg.content, i)}
                    {msg.role === "assistant" && Array.isArray(msg.sources) && msg.sources.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-border/70 flex flex-wrap items-center gap-1.5">
                        <span className="inline-flex items-center gap-1 text-[10px] font-mono text-text-muted">
                          <BookOpen size={10} /> Sources:
                        </span>
                        {msg.sources.map((src, sIdx) => (
                          <span
                            key={sIdx}
                            className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-2 border border-border text-text-secondary"
                          >
                            {src.title}
                          </span>
                        ))}
                      </div>
                    )}
                    {msg.role === "assistant" && !msg.isError && msg.content && (
                      <div className="mt-1.5 flex justify-end">
                        <button
                          type="button"
                          onClick={() => handleCopy(msg.content, `msg-${i}`)}
                          className="inline-flex items-center gap-1 text-[10px] font-mono text-text-muted hover:text-text-primary transition-colors cursor-pointer"
                          title="Copy full response"
                        >
                          {copiedIdx === `msg-${i}` ? <Check size={10} className="text-emerald-500" /> : <Copy size={10} />}
                          <span>{copiedIdx === `msg-${i}` ? "Copied" : "Copy"}</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {loading && (
                <div className="flex justify-start items-center gap-2">
                  <div className="bg-surface-2 border border-border rounded-2xl rounded-bl-xs px-3 py-2 shadow-xs flex items-center gap-2 text-text-muted text-xs">
                    <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" style={{ animationDelay: "0.15s" }} />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary-500 animate-bounce" style={{ animationDelay: "0.3s" }} />
                    <span className="text-[10px] font-mono text-primary-500 dark:text-primary-400 ml-1">Thinking...</span>
                  </div>
                  <button
                    type="button"
                    onClick={handleCancel}
                    className="px-2 py-1 text-[10px] font-bold text-rose-500 dark:text-rose-400 hover:text-rose-600 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/20 rounded-md transition-all cursor-pointer"
                  >
                    Cancel
                  </button>
                </div>
              )}

              {lastFailedMsg && !loading && (
                <div className="flex justify-center pt-1">
                  <button
                    type="button"
                    onClick={() => handleSend(lastFailedMsg)}
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-primary-500/10 border border-primary-500/25 text-primary-600 dark:text-primary-400 hover:bg-primary-500/20 text-[11px] font-mono font-bold transition-all cursor-pointer"
                  >
                    <RefreshCw size={11} />
                    <span>Retry Last Question</span>
                  </button>
                </div>
              )}

              <div ref={endRef} />
            </div>

            {/* Suggestion Chips */}
            {contextInfo.suggestions && contextInfo.suggestions.length > 0 && (
              <div className="px-3 py-1.5 bg-surface-2/80 border-t border-border flex gap-1.5 overflow-x-auto no-scrollbar shrink-0">
                {contextInfo.suggestions.map((chip, cIdx) => (
                  <button
                    key={cIdx}
                    type="button"
                    onClick={() => handleSend(chip)}
                    disabled={loading}
                    className="whitespace-nowrap text-[10px] font-medium px-2 py-0.5 rounded-full bg-surface hover:bg-primary-500/10 text-text-secondary hover:text-primary-600 dark:hover:text-primary-400 border border-border hover:border-primary-500/30 transition-all shrink-0 cursor-pointer disabled:opacity-50"
                  >
                    {chip}
                  </button>
                ))}
              </div>
            )}

            {/* Input Bar */}
            <form onSubmit={(e) => { e.preventDefault(); handleSend(); }} className="p-2.5 bg-surface-2 border-t border-border shrink-0">
              <div className="relative flex items-center">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask InterviewPilot AI..."
                  disabled={loading}
                  className="w-full bg-bg-base border border-border rounded-xl pl-3 pr-9 py-2 text-xs focus:outline-none focus:ring-1 focus:ring-primary-500/40 text-text-primary placeholder:text-text-muted transition-all"
                />
                <button
                  type="submit"
                  disabled={!input.trim() || loading}
                  className="absolute right-1 p-1.5 bg-primary-600 text-white rounded-lg hover:bg-primary-500 disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-xs"
                  aria-label="Send message"
                >
                  <Send size={12} />
                </button>
              </div>
            </form>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
