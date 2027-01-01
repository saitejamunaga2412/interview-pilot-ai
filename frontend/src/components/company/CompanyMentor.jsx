import React, { useState, useRef, useEffect } from "react";
import api from "../../services/api";
import { Bot, User, Send, Sparkles, MessageSquare, Loader2 } from "lucide-react";
import { Button } from "../ui/Button";

export default function CompanyMentor({ companyName }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: `Hello! I'm your AI Company Mentor for ${companyName}. I can recommend targeted learning topics, high-frequency coding patterns, aptitude strategies, and technical interview rubrics expected by ${companyName}. What area would you like to focus on today?`
    }
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [userLevel, setUserLevel] = useState("Intermediate");

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    setInput("");

    if (userMessage.toLowerCase().includes("beginner")) setUserLevel("Beginner");
    if (userMessage.toLowerCase().includes("advanced")) setUserLevel("Advanced");

    const newHistory = [...messages, { role: "user", content: userMessage }];
    setMessages(newHistory);
    setLoading(true);

    try {
      const response = await api.post("/company/mentor-chat", {
        companyName,
        userLevel,
        history: messages,
        currentMessage: userMessage
      });

      setMessages([...newHistory, { role: "assistant", content: response.data?.data?.reply || response.data?.reply || "I've logged your focus area. Let's continue practicing." }]);
    } catch (error) {
      console.error("AI Mentor chat failed", error);
      setMessages([...newHistory, { role: "assistant", content: "Connection to mentor service was interrupted. Please try asking again." }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-surface rounded-2xl p-6 sm:p-8 shadow-xs border border-border h-[650px] flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary-500/10 border border-primary-500/20 text-primary-600 dark:text-primary-400 flex items-center justify-center">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-text-primary font-display flex items-center gap-1.5">
              <span>{companyName} Preparation Mentor</span>
              <Sparkles className="w-3.5 h-3.5 text-primary-500" />
            </h3>
            <p className="text-[11px] text-text-muted font-mono">
              Recruitment Invariant Guidance • {userLevel} Track
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] font-mono text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
          <span>Active</span>
        </div>
      </div>

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto space-y-3.5 my-4 p-4 bg-bg-base/50 rounded-xl border border-border">
        {messages.map((msg, idx) => (
          <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
              msg.role === 'user'
                ? 'bg-primary-600 text-white rounded-br-xs shadow-xs'
                : 'bg-surface border border-border text-text-primary rounded-bl-xs shadow-xs'
            }`}>
              <div className="flex items-center gap-1.5 mb-1 opacity-70 text-[10px] font-mono uppercase font-bold tracking-wider">
                {msg.role === 'user' ? <><User className="w-3 h-3" /> Candidate</> : <><Bot className="w-3 h-3" /> {companyName} Mentor</>}
              </div>
              <div className="whitespace-pre-wrap">{msg.content}</div>
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-surface border border-border rounded-2xl rounded-bl-xs px-4 py-3 shadow-xs text-text-muted flex items-center gap-2 text-xs">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-primary-500" />
              <span className="font-mono text-[11px]">Consulting {companyName} placement knowledge base...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <form onSubmit={handleSend} className="relative">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={`Ask about ${companyName}'s coding rounds, aptitude topics, or HR questions...`}
          disabled={loading}
          className="w-full pl-4 pr-24 py-3 rounded-xl border border-border bg-surface text-text-primary placeholder:text-text-muted text-xs focus:outline-none focus:ring-2 focus:ring-primary-500 transition-all shadow-xs"
        />
        <div className="absolute right-1.5 top-1/2 -translate-y-1/2">
          <Button
            type="submit"
            disabled={loading || !input.trim()}
            size="sm"
            className="text-xs py-1.5 px-3"
            leftIcon={<Send className="w-3 h-3" />}
          >
            Send
          </Button>
        </div>
      </form>
    </div>
  );
}
