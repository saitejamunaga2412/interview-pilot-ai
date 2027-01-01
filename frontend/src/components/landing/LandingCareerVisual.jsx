import React from "react";
import { Link } from "react-router-dom";
import { 
  BarChart3, TrendingUp, CheckCircle2, AlertCircle, 
  Target, ShieldCheck, Layers, BookOpen, Code2, FolderGit2,
  FileText
} from "lucide-react";
import resumeAnalyzerPreviewImg from "../../assets/landing/product-resume-analyzer.webp";

export default function LandingCareerVisual() {
  return (
    <section className="py-24 bg-bg-base border-t border-border relative overflow-hidden">
      {/* Background glow ambiance */}
      <div className="absolute top-1/3 left-1/4 w-[600px] h-[400px] bg-cyan-600/5 rounded-full blur-[140px] pointer-events-none -z-10" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="max-w-3xl mb-16 text-center sm:text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-surface border border-primary-500/30 text-xs font-mono text-primary-700 dark:text-cyan-400 mb-4">
            <BarChart3 className="w-3.5 h-3.5" />
            <span>Honest Placement Analytics</span>
          </div>
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-text-primary">
            Track Real Preparation Progress. Zero Fabricated Numbers.
          </h2>
          <p className="text-text-secondary text-sm sm:text-base mt-4 leading-relaxed">
            Most prep platforms show inflated 85% readiness scores that crumble during actual interviews. InterviewPilot AI computes readiness strictly from verified database records and code executions.
          </p>
        </div>

        {/* Analytics Showcase Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          
          {/* LEFT: Analytics Engine Pillars */}
          <div className="lg:col-span-6 space-y-6">
            <div className="p-5 rounded-2xl bg-surface border border-border hover:border-primary-500/40 transition-all space-y-2 shadow-sm">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-700 dark:text-cyan-400">
                  <Code2 className="w-4 h-4" />
                </div>
                <h3 className="text-base font-bold text-text-primary">Verified Algorithmic Submissions</h3>
              </div>
              <p className="text-xs text-text-secondary leading-relaxed pl-10">
                Only passing hidden edge cases in the Judge0 sandbox increases your coding accuracy. Failed attempts identify syntax and logic mistakes for targeted review.
              </p>
            </div>

            <div className="p-5 rounded-2xl bg-surface border border-border hover:border-indigo-500/40 transition-all space-y-2 shadow-sm">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-700 dark:text-indigo-400">
                  <FolderGit2 className="w-4 h-4" />
                </div>
                <h3 className="text-base font-bold text-text-primary">Project Milestone Completion</h3>
              </div>
              <p className="text-xs text-text-secondary leading-relaxed pl-10">
                Progress bars on your portfolio projects reflect actual completed milestones, verified repository commits, and active deployment links.
              </p>
            </div>

            <div className="p-5 rounded-2xl bg-surface border border-border hover:border-purple-500/40 transition-all space-y-2 shadow-sm">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-700 dark:text-purple-400">
                  <TrendingUp className="w-4 h-4" />
                </div>
                <h3 className="text-base font-bold text-text-primary">Weak Area Remediation Loop</h3>
              </div>
              <p className="text-xs text-text-secondary leading-relaxed pl-10">
                Weak concepts from quizzes and mock interviews automatically feed into your Mistake Book with spaced repetition review intervals.
              </p>
            </div>
          </div>

          {/* RIGHT: Transparent Readiness Architecture Preview Card (Zero Fake Numbers) */}
          <div className="lg:col-span-6 rounded-2xl bg-surface border border-border p-6 sm:p-7 shadow-sm space-y-6">
            <div className="flex items-center justify-between border-b border-border pb-4">
              <div>
                <span className="text-[11px] font-mono text-primary-700 dark:text-primary-400 font-semibold uppercase tracking-wider block">
                  CANDIDATE TELEMETRY MODEL
                </span>
                <h3 className="text-base font-bold text-text-primary mt-0.5 font-display">How Placement Readiness Is Calculated</h3>
              </div>
              <span className="text-[11px] font-mono px-2.5 py-1 rounded bg-surface-2 border border-border text-text-secondary">
                Zero Fake Metrics
              </span>
            </div>

            {/* Embedded Resume Intelligence Preview */}
            <div className="rounded-xl overflow-hidden border border-border bg-background">
              <div className="px-3.5 py-2 border-b border-border bg-surface-2/70 flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <FileText className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400 shrink-0" />
                  <span className="text-[11px] font-semibold text-text-primary truncate">
                    Resume Intelligence &amp; ATS Skill Extraction
                  </span>
                </div>
                <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-surface border border-border text-text-secondary shrink-0">
                  Product Preview
                </span>
              </div>
              <div className="aspect-[16/10] overflow-hidden bg-background">
                <img
                  src={resumeAnalyzerPreviewImg}
                  alt="InterviewPilot AI Resume Intelligence showing categorized skill detection and experience validation on a synthetic resume"
                  width={960}
                  height={610}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-cover object-top"
                />
              </div>
            </div>

            {/* Honest Dimension Breakdown without Invented User Counts */}
            <div className="space-y-3.5">
              {[
                {
                  name: "Data Structures & Algorithms",
                  source: "Judge0 Hidden Test Pass Rate",
                  desc: "Updated only from verified problem runs & code submissions.",
                  accent: "text-primary-700 dark:text-primary-400",
                },
                {
                  name: "CS Fundamentals, SQL & Systems",
                  source: "Curated Quiz & Sandbox Mastery",
                  desc: "Derived directly from completed topic checks & SQL validation.",
                  accent: "text-teal-700 dark:text-teal-400",
                },
                {
                  name: "Portfolio & Resume Readiness",
                  source: "Evidence-Grounded ATS Review",
                  desc: "Evaluates extracted sections, keyword gaps, & milestone tasks.",
                  accent: "text-amber-700 dark:text-amber-400",
                },
                {
                  name: "AI Mock Interviews & Mistake Book",
                  source: "Structured Rubric & Remediation",
                  desc: "Routes weak concepts straight into spaced-repetition flashcards.",
                  accent: "text-emerald-700 dark:text-emerald-400",
                },
              ].map((row) => (
                <div key={row.name} className="p-3.5 rounded-xl bg-surface-2 border border-border flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-text-primary">{row.name}</div>
                    <div className="text-[11px] text-text-secondary mt-0.5">{row.desc}</div>
                  </div>
                  <span className={`text-[11px] font-mono font-semibold whitespace-nowrap ${row.accent}`}>
                    {row.source}
                  </span>
                </div>
              ))}
            </div>

            {/* Bottom notification */}
            <div className="p-3.5 rounded-xl bg-primary-500/8 border border-primary-500/25 flex items-center justify-between text-xs">
              <span className="text-text-secondary">Every new student starts at a transparent 0% baseline until activity is verified.</span>
              <Link to="/history" className="text-primary-700 dark:text-primary-400 hover:underline font-semibold whitespace-nowrap ml-2">
                View Analytics &rarr;
              </Link>
            </div>
          </div>

        </div>

      </div>
    </section>
  );
}
