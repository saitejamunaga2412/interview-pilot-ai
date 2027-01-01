import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ShieldCheck, Sparkles, Terminal, Bot } from "lucide-react";

export default function LandingCTA() {
  return (
    <section className="py-28 bg-bg-subtle relative overflow-hidden border-t border-border">
      {/* Editorial grid & subtle coral focal bloom */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[680px] sm:w-[920px] h-[420px] bg-primary-500/8 rounded-full blur-[130px] pointer-events-none -z-10" />
      <div className="absolute inset-0 bg-visual-grid opacity-65 -z-10" />

      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center relative z-10">
        
        {/* Top Intelligence Pill */}
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-surface border border-primary-500/30 text-xs font-mono text-primary-700 dark:text-primary-300 mb-6 shadow-xs">
          <Sparkles className="w-3.5 h-3.5" />
          <span>InterviewPilot AI · Placement Command Center</span>
        </div>

        {/* User Required Headline */}
        <h2 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-text-primary leading-[1.1] mb-6">
          Start Building Your Placement Readiness Today
        </h2>

        {/* Supporting Statement */}
        <p className="text-text-secondary text-base sm:text-lg max-w-2xl mx-auto mb-10 leading-relaxed font-normal">
          Assess your skills, build a personalized preparation plan, practice coding, improve your resume, and prepare for interviews with AI-powered guidance.
        </p>

        {/* Action Button: "Get Started" */}
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-10">
          <Link
            to="/register"
            className="w-full sm:w-auto px-9 py-4 rounded-xl font-bold text-sm text-white bg-primary-600 hover:bg-primary-700 shadow-lg shadow-primary-600/25 active:scale-95 transition-all flex items-center justify-center gap-2 group cursor-pointer"
          >
            <span>Get Started</span>
            <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
          </Link>

          <Link
            to="/login"
            className="w-full sm:w-auto px-7 py-4 rounded-xl font-semibold text-sm text-text-primary bg-surface hover:bg-surface-hover border border-border transition-colors flex items-center justify-center gap-2"
          >
            <span>Sign In</span>
          </Link>
        </div>

        {/* Trust Badges */}
        <div className="flex flex-wrap items-center justify-center gap-4 text-xs font-mono text-text-muted">
          <span className="flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
            Zero Data Fabrication
          </span>
          <span className="opacity-40">&bull;</span>
          <span className="flex items-center gap-1.5">
            <Terminal className="w-3.5 h-3.5 text-primary-600 dark:text-cyan-400" />
            Judge0 Algorithmic Sandbox
          </span>
          <span className="opacity-40">&bull;</span>
          <span className="flex items-center gap-1.5">
            <Bot className="w-3.5 h-3.5 text-purple-400" />
            Gemini AI Feedback
          </span>
        </div>

      </div>

    </section>
  );
}
