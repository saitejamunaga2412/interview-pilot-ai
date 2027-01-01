import React, { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useInterviewData } from "../hooks/useInterviewData";
import { useSpeech } from "../hooks/useSpeech";
import {
  Bot, Play, Clock, Briefcase, GraduationCap,
  Zap, Code2, Database, Brain, Timer,
  CheckCircle2, ChevronRight, AlertCircle, ArrowLeft, ArrowRight,
  ShieldCheck, Volume2, VolumeX, Mic, MicOff, Sparkles, Award, Star,
  Building, Printer, Download, Camera, CameraOff, Video, RotateCcw,
  Check, X, HelpCircle, Layers, BarChart3, ChevronDown, ChevronUp,
  Info, ExternalLink, ThumbsUp, AlertTriangle
} from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import PageHeader from "../components/ui/PageHeader";

const COMPANY_PACKS = [
  {
    id: "tcs",
    name: "TCS Digital / Ninja",
    badge: "Mass Recruiter",
    role: "Full Stack Developer",
    level: "Junior",
    duration: 30,
    desc: "Foundation coding, core algorithms, and enterprise web architecture."
  },
  {
    id: "infosys",
    name: "Infosys SP / DSE",
    badge: "Specialist",
    role: "Software Engineer",
    level: "Mid Level",
    duration: 45,
    desc: "Data structures, relational database tuning, and system design."
  },
  {
    id: "amazon",
    name: "Amazon SDE-1",
    badge: "Tier 1 Product",
    role: "Software Engineer",
    level: "Mid Level",
    duration: 45,
    desc: "Leadership Principles, high-concurrency architecture, and edge cases."
  },
  {
    id: "accenture",
    name: "Accenture ASE",
    badge: "Campus Drive",
    role: "Frontend Developer",
    level: "Entry Level",
    duration: 30,
    desc: "Modern frontend workflows, responsive design, and component lifecycles."
  },
  {
    id: "google",
    name: "Google SWE",
    badge: "Top Tier",
    role: "Software Engineer",
    level: "Senior",
    duration: 45,
    desc: "Distributed systems, algorithmic complexity, and system resilience."
  },
];

const ROLES = [
  { id: "Software Engineer", label: "Software Engineer", icon: Code2, desc: "General CS, algorithms & architecture" },
  { id: "Frontend Developer", label: "Frontend Developer", icon: Zap, desc: "React, UI/UX, state management & DOM" },
  { id: "Backend Developer", label: "Backend Developer", icon: Database, desc: "APIs, databases, scalability & caching" },
  { id: "Full Stack Developer", label: "Full Stack Developer", icon: Brain, desc: "End-to-end full-stack systems & pipelines" },
  { id: "DevOps Engineer", label: "DevOps Engineer", icon: CloudIcon, desc: "CI/CD, Docker, Kubernetes & cloud infra" },
];

function CloudIcon(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M17.5 19A3.5 3.5 0 0 0 21 15.5c0-2.79-2.54-4.5-5-4.5-.42-1.89-1.72-3.36-3.5-4-2.23-.84-4.75.25-5.8 2.3A5.5 5.5 0 0 0 2 13.5c0 3 2.5 5.5 5.5 5.5h10z"/>
    </svg>
  );
}

const LEVELS = [
  { id: "Entry Level", label: "Entry Level", sub: "0–1 year experience", desc: "Foundational CS & problem-solving" },
  { id: "Junior", label: "Junior", sub: "1–2 years experience", desc: "Practical development & framework skills" },
  { id: "Mid Level", label: "Mid Level", sub: "3–5 years experience", desc: "System architecture, trade-offs & optimization" },
  { id: "Senior", label: "Senior", sub: "5+ years experience", desc: "Distributed scale, resiliency & leadership" },
];

const TYPES = [
  { id: "Technical", label: "Technical", icon: Code2, desc: "Coding, system architecture & database tuning" },
  { id: "Behavioral", label: "Behavioral", icon: Brain, desc: "STAR framework & professional competencies" },
  { id: "SJT", label: "SJT Scenarios", icon: ShieldCheck, desc: "Situational Judgement workplace decision tests" },
  { id: "Mixed", label: "Mixed", icon: Zap, desc: "Comprehensive technical depth & cultural readiness" },
];

const DURATIONS = [
  { value: 15, label: "15 min", sub: "Quick session" },
  { value: 30, label: "30 min", sub: "Standard" },
  { value: 45, label: "45 min", sub: "Deep dive" },
];

const formatTime = (seconds) => {
  const m = Math.floor(seconds / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return `${m}:${s}`;
};

export default function Interview() {
  const navigate = useNavigate();
  const {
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
  } = useInterviewData();

  const [interviewType, setInterviewType] = useState("Technical");
  const [error, setError] = useState("");
  const [selectedCompanyId, setSelectedCompanyId] = useState(null);
  const [showGuide, setShowGuide] = useState(false);
  const [showSubmitModal, setShowSubmitModal] = useState(false);

  const {
    isListening,
    isSpeaking,
    supportsSTT,
    supportsTTS,
    speechError,
    startListening,
    stopListening,
    speak,
    stopSpeaking
  } = useSpeech();

  const [cameraEnabled, setCameraEnabled] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const videoRef = useRef(null);
  const mediaStreamRef = useRef(null);

  const toggleCamera = async () => {
    setCameraError("");
    if (cameraEnabled) {
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
        mediaStreamRef.current = null;
      }
      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }
      setCameraEnabled(false);
      return;
    }

    try {
      if (!navigator?.mediaDevices?.getUserMedia) {
        setCameraError("Camera access is not supported in this browser.");
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      mediaStreamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraEnabled(true);
    } catch (err) {
      console.warn("[Interview] Camera permission denied or device not found:", err);
      if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
        setCameraError("Camera permission was denied. You can proceed with voice or text.");
      } else if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
        setCameraError("No camera device detected on your system.");
      } else {
        setCameraError("Could not access camera. You can proceed with voice or text.");
      }
      setCameraEnabled(false);
    }
  };

  useEffect(() => {
    return () => {
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  useEffect(() => {
    if (company) {
      const match = COMPANY_PACKS.find(p =>
        p.name.toLowerCase().includes(company.toLowerCase()) ||
        company.toLowerCase().includes(p.id)
      );
      if (match && selectedCompanyId !== match.id) {
        setSelectedCompanyId(match.id);
        if (!role) setRole(match.role);
        if (!level) setLevel(match.level);
        if (!duration) setDuration(match.duration);
      } else if (!match) {
        if (!role) setRole("Software Engineer");
        if (!level) setLevel("Junior");
      }
    }
  }, [company, selectedCompanyId, role, level, duration, setRole, setLevel, setDuration]);

  const applyCompanyPack = (pack) => {
    setSelectedCompanyId(pack.id);
    setRole(pack.role);
    setLevel(pack.level);
    setDuration(pack.duration);
    setCompany(pack.name.split(" ")[0]);
    setIsTimedInterview(true);
    setError("");
  };

  const handleStart = async () => {
    setError("");
    if (!role) { setError("Please select a target role."); return; }
    if (!level) { setError("Please select your experience level."); return; }
    try {
      await generateQuestions({ interviewMode: interviewType.toLowerCase(), company });
    } catch (e) {
      setError(e?.message || "Failed to generate interview questions.");
    }
  };

  const isReady = role && level;

  // ── Render SETUP Round ──
  if (step === "SETUP") {
    return (
      <div className="space-y-6 pb-20 animate-fade-in text-left">

        {/* Onboarding Hero Banner with Interview Artwork */}
        <div className="relative rounded-2xl border border-border bg-surface overflow-hidden shadow-sm">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center p-6 sm:p-8">
            <div className="lg:col-span-7 space-y-4">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-500/15 text-primary-400 border border-primary-500/30 text-xs font-mono font-bold">
                <Sparkles className="w-3.5 h-3.5 text-primary-400" />
                <span>AI INTERVIEW STUDIO</span>
              </div>
              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-text-primary font-display">
                Mock Interview Studio
              </h1>
              <p className="text-text-secondary text-sm sm:text-base leading-relaxed">
                Practice realistic technical and behavioral interviews calibrated for campus and product recruiters. Get real-time AI evaluation across technical depth, communication, and situational acumen.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowGuide(!showGuide)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-surface-2 hover:bg-surface border border-border text-text-secondary hover:text-text-primary transition-all cursor-pointer"
                >
                  <Info className="w-4 h-4 text-primary-400" />
                  <span>{showGuide ? "Hide Guidelines" : "Interview Guidelines & Tips"}</span>
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/history")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-surface-2 hover:bg-surface border border-border text-text-secondary hover:text-text-primary transition-all cursor-pointer"
                >
                  <Clock className="w-4 h-4 text-text-muted" />
                  <span>Past Sessions</span>
                </button>
              </div>
            </div>

            <div className="lg:col-span-5 relative">
              <div className="rounded-2xl border border-border bg-surface-2/60 overflow-hidden shadow-lg relative aspect-[16/10]">
                <img
                  src="/assets/anime/interview_hero.jpg"
                  alt="Candidate preparing for interview"
                  className="w-full h-full object-cover object-center"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between text-xs font-mono px-3 py-1.5 rounded-lg bg-surface/90 backdrop-blur-md border border-border shadow-sm">
                  <span className="text-text-primary font-semibold">Voice & Text Assessment</span>
                  <span className="text-emerald-400 font-bold">[ENGINE READY]</span>
                </div>
              </div>
            </div>
          </div>

          {/* Guidelines Collapsible Drawer */}
          {showGuide && (
            <div className="p-6 border-t border-border bg-surface-2/50 text-xs text-text-secondary space-y-3 animate-fade-in">
              <h4 className="font-bold text-text-primary uppercase tracking-wider font-mono text-[11px] text-primary-400">
                Evaluation Standards & Best Practices
              </h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-1">
                <div className="p-3.5 rounded-xl bg-surface border border-border space-y-1.5">
                  <span className="font-bold text-text-primary block font-display">1. Structured Thinking</span>
                  <p className="leading-relaxed">For behavioral questions, use the STAR format (Situation, Task, Action, Result) with concrete metrics.</p>
                </div>
                <div className="p-3.5 rounded-xl bg-surface border border-border space-y-1.5">
                  <span className="font-bold text-text-primary block font-display">2. Architectural Precision</span>
                  <p className="leading-relaxed">For technical questions, explain design decisions, trade-offs, caching, indexing, and scalability failure modes.</p>
                </div>
                <div className="p-3.5 rounded-xl bg-surface border border-border space-y-1.5">
                  <span className="font-bold text-text-primary block font-display">3. Multi-Modal Practice</span>
                  <p className="leading-relaxed">Use speech-to-text voice dictation to simulate realistic phone screens, or practice typing concise architectural responses.</p>
                </div>
              </div>
            </div>
          )}
        </div>

        {company && (
          <div className="flex items-center justify-between p-4 rounded-2xl bg-primary-500/10 border border-primary-500/25 text-xs font-mono shadow-sm">
            <div className="flex items-center gap-2.5 text-primary-400 font-bold">
              <Building className="w-4 h-4 shrink-0" />
              <span>Target Company: <span className="text-text-primary uppercase tracking-wide">{company}</span></span>
            </div>
            <span className="text-[11px] text-text-muted hidden sm:inline">Mock interview round grounded directly in {company} recruitment standards</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main setup columns */}
          <div className="lg:col-span-2 space-y-5">

            {/* 1-Click Company Placement Packs */}
            <div className="bg-surface rounded-2xl border border-border p-5 sm:p-6 space-y-3.5 shadow-sm">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400 flex items-center gap-2">
                  <Building className="w-4 h-4" />
                  <span>1-Click Company Placement Packs</span>
                </h3>
                <span className="text-[10px] font-mono text-primary-400 bg-primary-500/10 px-2 py-0.5 rounded-md border border-primary-500/20 font-bold">
                  Recruiter Presets
                </span>
              </div>
              <p className="text-xs text-text-secondary">
                Instantly pre-configure target role, difficulty, and interview duration calibrated for campus recruiters.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 pt-1">
                {COMPANY_PACKS.map((pack) => {
                  const isSelected = selectedCompanyId === pack.id;
                  return (
                    <button
                      key={pack.id}
                      type="button"
                      onClick={() => applyCompanyPack(pack)}
                      className={`p-3.5 rounded-xl border text-left transition-all cursor-pointer flex flex-col justify-between ${
                        isSelected
                          ? "bg-primary-500/15 border-primary-500 ring-2 ring-primary-500/30 text-text-primary shadow-sm"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-primary-500/30"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="text-[9px] font-mono px-2 py-0.5 rounded bg-surface border border-border text-text-muted font-bold">
                          {pack.badge}
                        </span>
                        {isSelected && <CheckCircle2 className="w-4 h-4 text-primary-400" />}
                      </div>
                      <span className="text-xs font-bold text-text-primary truncate block">{pack.name}</span>
                      <span className="text-[10px] text-text-muted capitalize mt-1">{pack.level} · {pack.duration} min</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Choose Role */}
            <div className="bg-surface rounded-2xl border border-border p-5 sm:p-6 space-y-3.5 shadow-sm">
              <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400">
                1. Select Target Role
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {ROLES.map(({ id, label, icon: Icon, desc }) => {
                  const isSelected = role === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => { setRole(id); setSelectedCompanyId(null); }}
                      className={`p-3.5 text-left rounded-xl border transition-all cursor-pointer ${
                        isSelected
                          ? "bg-primary-500/15 border-primary-500 ring-2 ring-primary-500/30 text-text-primary shadow-sm"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-primary-500/30"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <Icon className="w-4 h-4 text-primary-400" />
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-primary-400" />}
                      </div>
                      <span className="block text-xs font-bold text-text-primary truncate">{label}</span>
                      <span className="block text-[10px] text-text-muted mt-0.5 leading-tight">{desc}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Level selection */}
            <div className="bg-surface rounded-2xl border border-border p-5 sm:p-6 space-y-3.5 shadow-sm">
              <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400">
                2. Select Target Level
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {LEVELS.map(({ id, label, sub, desc }) => {
                  const isSelected = level === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => { setLevel(id); setSelectedCompanyId(null); }}
                      className={`p-3.5 text-left rounded-xl border transition-all cursor-pointer ${
                        isSelected
                          ? "bg-primary-500/15 border-primary-500 ring-2 ring-primary-500/30 text-text-primary shadow-sm"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-primary-500/30"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-bold text-xs text-text-primary">{label}</span>
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-primary-400" />}
                      </div>
                      <span className="text-[11px] font-mono text-primary-400 block">{sub}</span>
                      <span className="text-[10px] text-text-muted block mt-0.5 leading-normal">{desc}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Type selection */}
            <div className="bg-surface rounded-2xl border border-border p-5 sm:p-6 space-y-3.5 shadow-sm">
              <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400">
                3. Select Interview Category
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                {TYPES.map(({ id, label, icon: Icon, desc }) => {
                  const isSelected = interviewType === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setInterviewType(id)}
                      className={`p-3.5 text-left rounded-xl border transition-all cursor-pointer ${
                        isSelected
                          ? "bg-primary-500/15 border-primary-500 ring-2 ring-primary-500/30 text-text-primary shadow-sm"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-primary-500/30"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <Icon className="w-4 h-4 text-primary-400" />
                        {isSelected && <CheckCircle2 className="w-3.5 h-3.5 text-primary-400" />}
                      </div>
                      <p className="font-bold text-xs text-text-primary">{label}</p>
                      <p className="text-[10px] text-text-muted mt-1 leading-normal">{desc}</p>
                    </button>
                  );
                })}
              </div>
            </div>

          </div>

          {/* Right Preview Card */}
          <div className="space-y-5">
            <div className="bg-surface rounded-2xl border border-border p-5 sm:p-6 space-y-5 shadow-sm">
              <h3 className="font-bold text-text-primary text-sm border-b border-border pb-3 font-display">
                Session Parameter Radar
              </h3>

              <div className="space-y-3.5">
                {[
                  { label: "Target Role", value: role || "Not selected", icon: Briefcase },
                  { label: "Caliber Level", value: level || "Not selected", icon: GraduationCap },
                  { label: "Category Track", value: interviewType, icon: Bot },
                  { label: "Round Duration", value: isTimedInterview ? `${duration} mins` : "Untimed Practice", icon: Clock },
                ].map(({ label, value, icon: Icon }) => (
                  <div key={label} className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-surface-2 border border-border flex items-center justify-center shrink-0">
                      <Icon className="w-4 h-4 text-primary-400" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-[10px] text-text-muted uppercase font-mono">{label}</p>
                      <p className="text-xs font-semibold text-text-primary truncate mt-0.5">{value}</p>
                    </div>
                  </div>
                ))}
              </div>

              {/* Duration choice */}
              <div className="pt-2 border-t border-border">
                <span className="text-[11px] font-mono text-text-muted uppercase">Round Duration</span>
                <div className="grid grid-cols-3 gap-2 mt-2">
                  {DURATIONS.map(({ value, label }) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setDuration(value)}
                      className={`py-2 rounded-xl border text-[11px] font-mono font-bold transition-all cursor-pointer ${
                        duration === value
                          ? "bg-primary-500/20 border-primary-500 text-primary-400 shadow-sm"
                          : "bg-surface-2 border-border text-text-secondary hover:text-text-primary"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Digital Timer Toggle */}
              <div className="flex items-center justify-between border-t border-border pt-4">
                <div className="flex items-center gap-2">
                  <Timer className="w-4 h-4 text-text-muted" />
                  <span className="text-xs font-semibold text-text-primary">Enable Timed Exam Mode</span>
                </div>
                <button
                  type="button"
                  onClick={() => setIsTimedInterview(!isTimedInterview)}
                  className={`relative w-10 h-6 rounded-full transition-colors cursor-pointer ${isTimedInterview ? "bg-primary-600" : "bg-surface-2 border border-border"}`}
                >
                  <span
                    className={`absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform ${isTimedInterview ? "translate-x-4" : ""}`}
                  />
                </button>
              </div>

              {/* Hardware Preview Diagnostic */}
              <div className="border-t border-border pt-4 space-y-2">
                <div className="flex items-center justify-between text-xs text-text-secondary">
                  <span className="font-semibold text-text-primary">Speech Audio (TTS):</span>
                  <span className={supportsTTS ? "text-emerald-400 font-mono font-semibold" : "text-amber-400 font-mono"}>
                    {supportsTTS ? "Supported" : "Unavailable"}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-text-secondary">
                  <span className="font-semibold text-text-primary">Voice Dictation (STT):</span>
                  <span className={supportsSTT ? "text-emerald-400 font-mono font-semibold" : "text-amber-400 font-mono"}>
                    {supportsSTT ? "Supported" : "Text fallback"}
                  </span>
                </div>
              </div>

            </div>

            {error && (
              <div className="flex items-start gap-2.5 p-4 rounded-xl bg-error-500/10 border border-error-500/20 text-error-400 text-xs leading-normal">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <button
              type="button"
              onClick={handleStart}
              disabled={!isReady || loading}
              className="w-full py-3.5 rounded-xl bg-primary-600 hover:bg-primary-500 text-white font-bold text-sm shadow-md shadow-primary-600/25 active:scale-95 transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Play className="w-4 h-4 fill-white" />
              <span>{loading ? "Generating Interview Questions..." : "LAUNCH INTERVIEW SESSION"}</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ── Render ACTIVE Studio Workspace ──
  if (step === "ACTIVE") {
    const activeQuestion = questions[currentQuestionIndex] || "";
    const activeQuestionText = typeof activeQuestion === "string"
      ? activeQuestion
      : (activeQuestion?.questionText || activeQuestion?.title || "");
    const activeAnswer = answers[currentQuestionIndex] ?? "";

    // Explicit detection strictly using responseFormat
    const isSingleChoice = Boolean(
      activeQuestion &&
      typeof activeQuestion === "object" &&
      activeQuestion.responseFormat === "single_choice"
    );

    const isOpenEnded = Boolean(
      typeof activeQuestion === "string" ||
      (activeQuestion && typeof activeQuestion === "object" && activeQuestion.responseFormat === "open_ended")
    );

    const isInvalidFormat = Boolean(
      activeQuestion &&
      typeof activeQuestion === "object" &&
      !isSingleChoice &&
      !isOpenEnded
    );

    // Single-choice validation: require exactly four options
    const hasValidFourOptions = Boolean(
      isSingleChoice &&
      Array.isArray(activeQuestion.options) &&
      activeQuestion.options.length === 4
    );

    const isSjt = isSingleChoice;

    // Count attempted questions
    const answeredCount = Object.keys(answers).filter(k => (answers[k] || "").trim().length > 0).length;

    return (
      <div className="space-y-6 pb-20 animate-fade-in text-left">

        {/* Session telemetry top bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl border border-border bg-surface shadow-sm">
          <div className="flex items-center gap-3">
            <span className="text-xs font-mono font-bold text-primary-400 px-2.5 py-1 rounded-lg bg-surface-2 border border-border">
              QUESTION {currentQuestionIndex + 1} OF {questions.length}
            </span>
            {company && (
              <span className="text-[11px] font-mono font-bold px-2.5 py-1 rounded-lg bg-primary-500/15 border border-primary-500/30 text-primary-400 uppercase flex items-center gap-1.5">
                <Building className="w-3.5 h-3.5" /> {company}
              </span>
            )}
            <span className="text-xs text-text-secondary hidden sm:inline font-medium">
              {role} · {level}
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleCamera}
              className={`px-3 py-1.5 rounded-xl border text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer ${
                cameraEnabled
                  ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/30"
                  : "bg-surface-2 text-text-secondary hover:text-text-primary border-border"
              }`}
              title="Toggle Webcam Preview"
            >
              {cameraEnabled ? <Camera className="w-3.5 h-3.5 text-emerald-400" /> : <CameraOff className="w-3.5 h-3.5 text-text-muted" />}
              <span>{cameraEnabled ? "Camera ON" : "Camera OFF"}</span>
            </button>

            {isTimedInterview && (
              <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl font-mono font-bold text-xs border ${
                timeLeft < 300
                  ? "bg-rose-500/15 text-rose-400 border-rose-500/30 animate-pulse"
                  : timeLeft < 600
                  ? "bg-amber-500/15 text-amber-400 border-amber-500/30"
                  : "bg-primary-500/10 text-primary-400 border-primary-500/20"
              }`}>
                <Timer className="w-3.5 h-3.5" />
                <span>{formatTime(timeLeft)}</span>
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowSubmitModal(true)}
              className="px-3.5 py-1.5 rounded-xl bg-surface-2 hover:bg-surface border border-border text-text-secondary hover:text-text-primary text-xs font-bold transition-all cursor-pointer"
            >
              End Session
            </button>
          </div>
        </div>

        {/* Question Navigation Strip */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          {questions.map((q, idx) => {
            const isCurrent = idx === currentQuestionIndex;
            const isAnswered = Boolean((answers[idx] || "").trim());
            return (
              <button
                key={idx}
                type="button"
                onClick={() => setCurrentQuestionIndex(idx)}
                className={`px-3.5 py-1.5 rounded-xl font-mono text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 shrink-0 ${
                  isCurrent
                    ? "bg-primary-600 text-white shadow-sm ring-2 ring-primary-500/30"
                    : isAnswered
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/20"
                    : "bg-surface border border-border text-text-muted hover:text-text-primary hover:border-primary-500/30"
                }`}
              >
                <span>Q{idx + 1}</span>
                {isAnswered && !isCurrent && <Check className="w-3 h-3 text-emerald-400" />}
              </button>
            );
          })}
        </div>

        {/* Studio split view */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

          {/* Left panel: Virtual Interviewer Wave & Question */}
          <div className="lg:col-span-6 bg-surface border border-border rounded-2xl p-6 flex flex-col justify-between min-h-[380px] relative overflow-hidden shadow-sm">
            <div className="absolute top-0 right-0 w-64 h-64 bg-primary-600/5 rounded-full blur-3xl pointer-events-none" />

            {/* Visualizer avatar or Live Camera Preview */}
            {cameraEnabled ? (
              <div className="relative rounded-2xl overflow-hidden border border-emerald-500/30 bg-black aspect-video max-w-[340px] w-full mx-auto shadow-xl">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="w-full h-full object-cover transform -scale-x-100"
                />
                <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-black/70 text-emerald-400 border border-emerald-500/20 flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" />
                  <span>WEBCAM ACTIVE</span>
                </span>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-6 relative z-10">
                <div className="w-20 h-20 rounded-full bg-gradient-to-tr from-primary-600 via-indigo-600 to-cyan-500 flex items-center justify-center text-white shadow-xl relative animate-pulse">
                  <Bot className="w-9 h-9" />
                  <span className="absolute inset-0 rounded-full border border-primary-400 animate-ping opacity-25" />
                </div>
                <p className="text-[10px] font-mono uppercase text-text-muted mt-3 tracking-wider flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                  <span>AI Interviewer Speaking</span>
                </p>

                {/* Soundwave simulation lines */}
                <div className="flex items-center gap-1.5 mt-3.5 h-6">
                  {[4, 10, 6, 12, 8, 14, 10, 16, 12, 18, 10, 16, 8, 14, 6, 12, 4].map((h, i) => (
                    <div
                      key={i}
                      className="w-[3px] bg-primary-400/80 rounded-full transition-all duration-300 animate-pulse"
                      style={{ height: `${h}px`, animationDelay: `${i * 0.05}s` }}
                    />
                  ))}
                </div>
              </div>
            )}

            {cameraError && (
              <div className="mt-3 flex items-start gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{cameraError}</span>
              </div>
            )}

            {/* Question detail box */}
            <div className="p-4 rounded-xl border border-border bg-surface-2 relative z-10 space-y-3 mt-4">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-mono font-bold text-primary-400 uppercase tracking-wider">
                  {isSjt ? "Situational Workplace Scenario" : "AI Question Prompt"}
                </h4>
                {/* Text-to-Speech (AI Voice) */}
                <button
                  type="button"
                  onClick={() => {
                    if (isSpeaking) {
                      stopSpeaking();
                    } else {
                      speak(activeQuestionText);
                    }
                  }}
                  className={`px-3 py-1 rounded-full border text-xs font-mono font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
                    isSpeaking
                      ? "bg-primary-500 text-white border-primary-400 shadow-md animate-pulse"
                      : "bg-surface text-text-secondary hover:text-primary-400 hover:bg-surface border-border"
                  }`}
                  title="Listen to AI Interviewer speak this question"
                >
                  {isSpeaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5 text-primary-400" />}
                  <span>{isSpeaking ? "Stop Speaking" : "Read Aloud"}</span>
                </button>
              </div>
              <p className="text-text-primary font-bold text-sm sm:text-base leading-relaxed font-display">
                {activeQuestionText}
              </p>
            </div>
          </div>

          {/* Right panel: Response editor */}
          <div className="lg:col-span-6 flex flex-col justify-between gap-4">
            <div className="bg-surface border border-border rounded-2xl p-5 sm:p-6 flex flex-col justify-between flex-1 min-h-[380px] shadow-sm">
              {isInvalidFormat ? (
                <div className="space-y-3 flex-1 flex flex-col justify-center items-center p-6 text-center">
                  <div className="w-12 h-12 rounded-full bg-error-500/10 text-error-400 flex items-center justify-center">
                    <AlertCircle className="w-6 h-6" />
                  </div>
                  <h4 className="text-sm font-bold text-text-primary">Unrecognized Question Format</h4>
                  <p className="text-xs text-text-secondary max-w-md">
                    This question has an invalid or missing response format ({String(activeQuestion?.responseFormat)}). Expected "single_choice" or "open_ended".
                  </p>
                </div>
              ) : isSingleChoice ? (
                !hasValidFourOptions ? (
                  <div className="space-y-3 flex-1 flex flex-col justify-center items-center p-6 text-center">
                    <div className="w-12 h-12 rounded-full bg-error-500/10 text-error-400 flex items-center justify-center">
                      <AlertCircle className="w-6 h-6" />
                    </div>
                    <h4 className="text-sm font-bold text-text-primary">Single-Choice Configuration Error</h4>
                    <p className="text-xs text-text-secondary max-w-md">
                      Single-choice questions require exactly 4 options. Found: {Array.isArray(activeQuestion?.options) ? activeQuestion.options.length : 0}.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3 flex-1 flex flex-col">
                    <div className="flex justify-between items-center flex-wrap gap-2">
                      <label className="text-xs font-mono font-bold text-text-secondary uppercase">
                        Situational Judgement — Select Best Action
                      </label>
                      <span className="text-[10px] font-mono bg-primary-500/10 text-primary-400 px-2.5 py-0.5 rounded-full border border-primary-500/20 font-bold">
                        Single Choice (SJT)
                      </span>
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed">
                      Evaluate the scenario and select the most appropriate professional course of action:
                    </p>
                    <div className="space-y-2.5 pt-2 flex-1">
                      {activeQuestion.options.map((opt, optIdx) => {
                        const isSelected = activeAnswer === opt;
                        const letter = String.fromCharCode(65 + optIdx);
                        return (
                          <button
                            key={optIdx}
                            type="button"
                            onClick={() => {
                              setAnswers(prev => ({ ...prev, [currentQuestionIndex]: opt }));
                            }}
                            className={`w-full p-4 rounded-xl border text-left text-xs leading-relaxed transition-all cursor-pointer flex items-start gap-3.5 ${
                              isSelected
                                ? "bg-primary-500/15 border-primary-500 ring-2 ring-primary-500/30 text-text-primary shadow-sm font-medium"
                                : "bg-surface-2 border-border text-text-secondary hover:text-text-primary hover:border-primary-500/30"
                            }`}
                          >
                            <span className={`w-6 h-6 rounded-lg border flex items-center justify-center shrink-0 text-xs font-mono font-bold ${
                              isSelected
                                ? "bg-primary-500 text-white border-primary-400 shadow-sm"
                                : "border-border text-text-muted bg-surface"
                            }`}>
                              {letter}
                            </span>
                            <span className="flex-1 mt-0.5">{opt}</span>
                          </button>
                        );
                      })}
                    </div>
                    <div className="flex justify-between items-center mt-3 pt-3 border-t border-border text-xs text-text-muted">
                      <span className={activeAnswer ? "text-emerald-400 font-semibold" : "text-amber-400"}>
                        {activeAnswer ? "Option selected" : "Selection required before submission"}
                      </span>
                      <span>Exact 1-choice objective evaluation</span>
                    </div>
                  </div>
                )
              ) : (
                <div className="space-y-3 flex-1 flex flex-col">
                  <div className="flex justify-between items-center flex-wrap gap-2">
                    <label className="text-xs font-mono font-bold text-text-secondary uppercase">
                      Candidate Response Area
                    </label>
                    <div className="flex items-center gap-2">
                      {/* Speech-to-Text (Microphone) */}
                      <button
                        type="button"
                        onClick={() => {
                          if (isListening) {
                            stopListening();
                          } else {
                            startListening((chunk) => {
                              setAnswers(prev => ({
                                ...prev,
                                [currentQuestionIndex]: (prev[currentQuestionIndex] ? prev[currentQuestionIndex] + " " : "") + chunk
                              }));
                            });
                          }
                        }}
                        className={`px-3 py-1.5 rounded-xl border text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer ${
                          isListening
                            ? "bg-rose-500 text-white border-rose-400 shadow-md animate-pulse ring-2 ring-rose-500/40"
                            : "bg-surface-2 text-text-secondary hover:text-rose-400 hover:bg-rose-500/10 border-border"
                        }`}
                        title="Speak your answer with microphone"
                      >
                        {isListening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5 text-rose-400" />}
                        <span>{isListening ? "Listening... (Click to Stop)" : "Speak Answer"}</span>
                      </button>
                      <span className="text-[10px] text-text-muted font-mono hidden sm:inline">Max 3000 chars</span>
                    </div>
                  </div>

                  {speechError && (
                    <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs leading-normal">
                      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{speechError} You can type your answer directly in the text editor below.</span>
                    </div>
                  )}

                  <textarea
                    rows="12"
                    value={activeAnswer}
                    onChange={(e) => {
                      const updated = { ...answers, [currentQuestionIndex]: e.target.value };
                      setAnswers(updated);
                    }}
                    placeholder="Explain your technical architecture, design patterns, algorithms, or STAR behavioral approach here..."
                    className="w-full flex-1 bg-surface-2 border border-border rounded-xl p-4 text-sm text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500/30 focus:border-primary-500 resize-none font-sans"
                  />
                  <div className="flex justify-between items-center mt-3 pt-3 border-t border-border text-xs text-text-muted">
                    <span>{activeAnswer.length} / 3000 characters</span>
                    <span>Real-time local backup active</span>
                  </div>
                </div>
              )}
            </div>

            {/* Bottom step progression actions */}
            <div className="flex items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => setCurrentQuestionIndex(prev => Math.max(0, prev - 1))}
                disabled={currentQuestionIndex === 0}
                className="px-4 py-2.5 rounded-xl border border-border bg-surface text-xs font-bold text-text-secondary hover:text-text-primary hover:border-primary-500/30 transition-all flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-sm"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Prev Question</span>
              </button>

              {currentQuestionIndex < questions.length - 1 ? (
                <button
                  type="button"
                  onClick={() => setCurrentQuestionIndex(prev => prev + 1)}
                  className="px-5 py-2.5 rounded-xl bg-surface hover:bg-surface-2 border border-border text-xs font-bold text-text-primary hover:border-primary-500/30 transition-all flex items-center gap-1.5 cursor-pointer ml-auto shadow-sm"
                >
                  <span>Next Question</span>
                  <ArrowRight className="w-3.5 h-3.5 text-primary-400" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowSubmitModal(true)}
                  disabled={submitting}
                  className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold shadow-md shadow-emerald-600/20 active:scale-95 transition-all flex items-center gap-2 cursor-pointer ml-auto disabled:opacity-50"
                >
                  <ShieldCheck className="w-4 h-4" />
                  <span>{submitting ? "Submitting for analysis..." : "REVIEW & SUBMIT"}</span>
                </button>
              )}
            </div>

          </div>

        </div>

        {/* Submit Confirmation Modal */}
        {showSubmitModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4 animate-fade-in">
            <div className="bg-surface border border-border rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-5 text-left">
              <div className="flex items-center gap-3.5">
                <div className="p-3 rounded-xl bg-primary-500/15 border border-primary-500/30 text-primary-400">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-text-primary">Submit Interview Session?</h3>
                  <p className="text-xs text-text-muted mt-0.5">Your answers will be analyzed by the AI assessment engine.</p>
                </div>
              </div>

              <div className="p-4 bg-surface-2 rounded-xl border border-border text-xs space-y-2 font-mono">
                <div className="flex justify-between">
                  <span className="text-text-muted">Target Track:</span>
                  <span className="font-bold text-text-primary">{role} ({level})</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-text-muted">Questions Answered:</span>
                  <span className="font-bold text-emerald-400">{answeredCount} of {questions.length}</span>
                </div>
                {answeredCount < questions.length && (
                  <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs">
                    Warning: You have {questions.length - answeredCount} unanswered questions. Unanswered questions will receive 0%.
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowSubmitModal(false)}
                  className="px-4 py-2 rounded-xl border border-border bg-surface hover:bg-surface-2 text-xs font-semibold text-text-secondary cursor-pointer"
                >
                  Return to Questions
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => {
                    setShowSubmitModal(false);
                    submitInterview("manual");
                  }}
                  className="px-5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold shadow-md shadow-emerald-600/20 flex items-center gap-2 cursor-pointer disabled:opacity-50"
                >
                  {submitting ? "Analyzing..." : "Confirm & Submit"}
                </button>
              </div>
            </div>
          </div>
        )}

      </div>
    );
  }

  // ── Render RESULTS Evaluation ──
  if (step === "RESULTS") {
    // Calculate aggregate score
    const resultScores = Object.values(results).map(r => r.score ?? 0);
    const avgScore = resultScores.length > 0 ? Math.round(resultScores.reduce((a, b) => a + b, 0) / resultScores.length) : 0;

    const readinessTier = avgScore >= 80 ? "Placement Ready" : avgScore >= 60 ? "Proficient" : "Developing";

    return (
      <div className="space-y-8 pb-20 animate-fade-in text-left">

        {/* Scorecard Cockpit */}
        <div className="relative rounded-2xl border border-border bg-surface p-6 sm:p-8 overflow-hidden shadow-sm">
          <div className="absolute top-0 right-0 w-96 h-96 bg-primary-600/5 rounded-full blur-3xl pointer-events-none" />

          <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">

            <div className="space-y-3 text-center md:text-left">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-xs font-mono font-bold">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                <span>INTERVIEW EVALUATION COMPLETE</span>
              </div>

              <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary font-display">
                Calibrated Placement Index
              </h1>

              <p className="text-text-secondary text-sm leading-relaxed max-w-xl">
                Your performance has been evaluated across technical depth, problem-solving structure, and communication clarity.
              </p>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                {company && (
                  <span className="text-xs font-mono font-bold px-2.5 py-1 rounded-md bg-primary-500/15 border border-primary-500/30 text-primary-400 uppercase flex items-center gap-1.5">
                    <Building className="w-3.5 h-3.5" /> {company}
                  </span>
                )}
                <span className="text-xs font-mono px-2.5 py-1 rounded-md bg-surface-2 border border-border text-text-secondary">
                  Role: <strong className="text-text-primary">{role}</strong>
                </span>
                <span className="text-xs font-mono px-2.5 py-1 rounded-md bg-surface-2 border border-border text-text-secondary">
                  Tier: <strong className="text-emerald-400">{readinessTier}</strong>
                </span>
              </div>
            </div>

            {/* Score Ring */}
            <div className="flex flex-col items-center shrink-0 bg-surface-2 border border-border p-5 rounded-2xl min-w-[160px]">
              <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">OVERALL COGNITIVE SCORE</span>
              <span className="text-4xl font-extrabold font-mono text-emerald-400 mt-1">{avgScore}%</span>

              <div className="w-32 bg-surface h-2 rounded-full overflow-hidden mt-3 border border-border">
                <div className="h-full bg-emerald-500 rounded-full transition-all duration-500" style={{ width: `${avgScore}%` }} />
              </div>
            </div>

          </div>
        </div>

        {/* 4 Multi-Axis Rubric breakdown cards */}
        <div>
          <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400 mb-4">
            Multi-Axis Rubric Assessment
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: "Technical Depth", value: avgScore >= 80 ? "Exemplary" : avgScore >= 60 ? "Proficient" : "Developing", color: "text-primary-400" },
              { label: "Problem Solving", value: avgScore >= 75 ? "Structured" : avgScore >= 50 ? "Linear" : "Needs Practice", color: "text-cyan-400" },
              { label: "Communication", value: avgScore >= 70 ? "Articulate" : "Introductory", color: "text-indigo-400" },
              { label: "Confidence Score", value: `${Math.round(avgScore * 0.95)}%`, color: "text-emerald-400" }
            ].map(({ label, value, color }) => (
              <div key={label} className="p-4 rounded-xl border border-border bg-surface flex flex-col justify-between h-24 shadow-sm">
                <span className="text-[10px] font-mono text-text-muted uppercase">{label}</span>
                <span className={`text-base font-bold font-display ${color}`}>{value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* List of answers evaluated */}
        <div className="space-y-6">
          <div className="flex justify-between items-center flex-wrap gap-3">
            <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-400">
              Detailed Question-by-Question Feedback
            </h3>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="px-3.5 py-2 rounded-xl bg-surface hover:bg-surface-2 border border-border text-text-primary text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5 shadow-sm"
                title="Download or print evaluation report"
              >
                <Printer className="w-3.5 h-3.5 text-primary-400" />
                <span>Print / Save PDF</span>
              </button>
              <button
                type="button"
                onClick={startNewInterview}
                className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold transition-all cursor-pointer shadow-sm shadow-primary-600/20"
              >
                Start New Interview
              </button>
            </div>
          </div>

          <div className="space-y-4">
            {questions.map((q, idx) => {
              const qText = typeof q === "string" ? q : (q?.questionText || q?.title || "");
              const r = results[idx] || {};
              const userAns = r.answer || answers[idx] || "";
              const qScore = r.score ?? 0;

              return (
                <div key={idx} className="p-5 rounded-2xl border border-border bg-surface space-y-4 shadow-sm text-left">
                  <div className="flex justify-between items-start gap-4">
                    <div className="flex items-start gap-3">
                      <span className="w-7 h-7 rounded-xl bg-primary-500/15 text-primary-400 text-xs font-mono font-bold flex items-center justify-center shrink-0 border border-primary-500/20">
                        {idx + 1}
                      </span>
                      <div>
                        <h4 className="text-sm font-bold text-text-primary leading-snug font-display">{qText}</h4>
                        {q.competency && (
                          <span className="text-[10px] font-mono text-text-muted mt-1 block">
                            Competency: {q.competency}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2 flex-wrap justify-end">
                      {r.status === "Evaluation Failed" ? (
                        <span className="text-[10px] font-mono font-medium text-rose-400 bg-rose-500/10 border border-rose-500/20 px-2 py-0.5 rounded-md">
                          Evaluation Failed
                        </span>
                      ) : r.isVerifiedAiEvaluation === false ? (
                        <span className="text-[10px] font-mono font-medium text-amber-400 bg-amber-500/10 border border-amber-500/20 px-2 py-0.5 rounded-md">
                          Heuristic Fallback
                        </span>
                      ) : (
                        <span className="text-[10px] font-mono font-medium text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-md">
                          AI Verified
                        </span>
                      )}
                      <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-0.5 rounded-md">
                        Score: {qScore}%
                      </span>
                      {retryEvaluation && (
                        <button
                          type="button"
                          onClick={() => retryEvaluation(idx)}
                          className="text-[11px] font-semibold text-primary-400 hover:text-primary-300 underline cursor-pointer ml-1 transition-colors"
                          title="Re-run evaluation for this answer"
                        >
                          Retry Evaluation
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-border text-xs">
                    <div className="p-4 rounded-xl bg-surface-2 border border-border space-y-1.5">
                      <span className="text-[10px] font-mono text-text-muted uppercase font-bold">Candidate Response</span>
                      <p className="text-text-secondary leading-relaxed italic">{userAns || "Skipped / unanswered"}</p>
                    </div>

                    <div className="p-4 rounded-xl bg-surface-2 border border-border space-y-2">
                      <span className="text-[10px] font-mono text-text-muted uppercase font-bold">AI Evaluator Feedback</span>
                      <p className="text-text-primary leading-relaxed">{r.feedback || "No feedback evaluated."}</p>

                      {r.correctAnswer && r.status !== "Rejected" && (
                        <details className="mt-2 text-[11px] pt-2 border-t border-border">
                          <summary className="text-primary-400 cursor-pointer font-semibold select-none hover:underline">
                            View Exemplary Model Answer
                          </summary>
                          <p className="text-text-secondary whitespace-pre-wrap leading-relaxed mt-1.5 font-mono bg-surface p-2.5 rounded-lg border border-border">
                            {r.correctAnswer}
                          </p>
                        </details>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Print Stylesheet */}
        <style dangerouslySetInnerHTML={{ __html: `
          @media print {
            header, aside, nav, button, .no-print {
              display: none !important;
            }
            body, .min-h-screen {
              background: #ffffff !important;
              color: #000000 !important;
            }
            .border {
              border-color: #e2e8f0 !important;
            }
            .bg-surface, .bg-surface-2, .bg-bg-base {
              background: #ffffff !important;
            }
            .text-text-primary, .text-text-secondary {
              color: #0f172a !important;
            }
          }
        ` }} />

      </div>
    );
  }

  return null;
}
