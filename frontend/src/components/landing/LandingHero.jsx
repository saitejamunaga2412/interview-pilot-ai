import React, { Suspense, lazy, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Award,
  BookOpen,
  Box,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  FileCheck2,
  Monitor,
  ShieldCheck,
} from "lucide-react";
import heroWorkspaceImg from "../../assets/landing/hero-student-workspace.webp";
import dashboardPreviewImg from "../../assets/landing/product-dashboard-journey.webp";

const LandingJourneyHero3D = lazy(() => import("./LandingJourneyHero3D"));

const JOURNEY_PILLS = [
  { step: "01", label: "Assess", icon: ClipboardCheck },
  { step: "02", label: "Learn", icon: BookOpen },
  { step: "03", label: "Practise", icon: Code2 },
  { step: "04", label: "Improve", icon: FileCheck2 },
  { step: "05", label: "Placement Ready", icon: Award },
];

export default function LandingHero() {
  const [heroMode, setHeroMode] = useState("product"); // "product" | "3d"

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: { staggerChildren: 0.1, delayChildren: 0.08 },
    },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 14 },
    visible: {
      opacity: 1,
      y: 0,
      transition: { type: "spring", stiffness: 120, damping: 20 },
    },
  };

  return (
    <section className="relative min-h-[92vh] pt-28 sm:pt-32 pb-16 sm:pb-20 flex flex-col justify-center items-center overflow-hidden bg-bg-base text-text-primary">
      {/* Subtle Editorial Backdrop Grid & Warm Coral Glow */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[680px] sm:w-[980px] h-[420px] bg-primary-500/8 rounded-full blur-[130px] pointer-events-none -z-10" />
      <div className="absolute inset-0 bg-visual-grid opacity-65 -z-10" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full relative z-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-10 items-center">
          {/* LEFT COLUMN: Clear Editorial Headline & Immediate CTAs */}
          <motion.div
            variants={containerVariants}
            initial="hidden"
            animate="visible"
            className="lg:col-span-5 text-center lg:text-left space-y-6"
          >
            <motion.div
              variants={itemVariants}
              className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-surface border border-primary-500/30 shadow-xs"
            >
              <span className="w-2 h-2 rounded-full bg-primary-600 dark:bg-primary-400" />
              <span className="text-[11px] font-mono font-semibold text-primary-700 dark:text-primary-300 tracking-wider uppercase">
                AI-Powered Placement Command Center
              </span>
            </motion.div>

            <motion.h1
              variants={itemVariants}
              className="text-4xl sm:text-5xl lg:text-[3.2rem] font-extrabold tracking-tight text-text-primary leading-[1.08] font-display"
            >
              Your Placement Journey,{" "}
              <span className="text-primary-600 dark:text-primary-400">
                Engineered Around You.
              </span>
            </motion.h1>

            <motion.p
              variants={itemVariants}
              className="text-text-secondary text-sm sm:text-base max-w-xl mx-auto lg:mx-0 leading-relaxed font-normal"
            >
              Assess your skills, build a personalized preparation plan, practise coding, improve your resume and prepare confidently for interviews with AI-powered guidance.
            </motion.p>

            <motion.div
              variants={itemVariants}
              className="flex flex-wrap items-center justify-center lg:justify-start gap-3.5 pt-1"
            >
              <Link
                to="/register"
                className="px-7 py-3.5 bg-primary-600 hover:bg-primary-700 text-white rounded-xl font-bold text-sm shadow-lg shadow-primary-600/25 flex items-center gap-2 transition-all hover:-translate-y-0.5 cursor-pointer"
              >
                <span>Start Your Preparation</span>
                <ArrowRight className="w-4 h-4" />
              </Link>

              <a
                href="#features"
                className="px-7 py-3.5 bg-surface hover:bg-surface-hover border border-border text-text-primary rounded-xl font-bold text-sm transition-all cursor-pointer"
              >
                Explore Features
              </a>
            </motion.div>

            <motion.div
              variants={itemVariants}
              className="pt-5 border-t border-border grid grid-cols-3 gap-3 max-w-lg mx-auto lg:mx-0"
            >
              <div className="flex items-center gap-2 text-xs text-text-secondary">
                <CheckCircle2 className="w-4 h-4 text-primary-600 dark:text-primary-400 shrink-0" />
                <span>Zero Fake Metrics</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-text-secondary">
                <CheckCircle2 className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />
                <span>Real Code Sandbox</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-text-secondary">
                <CheckCircle2 className="w-4 h-4 text-teal-600 dark:text-teal-400 shrink-0" />
                <span>Adaptive Roadmaps</span>
              </div>
            </motion.div>
          </motion.div>

          {/* RIGHT COLUMN: Realistic Student Workspace Photography + Actual Product Preview */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: 0.15 }}
            className="lg:col-span-7 relative"
            data-testid="landing-hero-showcase"
          >
            <div className="rounded-2xl border border-border bg-surface shadow-xl overflow-hidden">
              {/* Showcase Header */}
              <div className="px-4 sm:px-5 py-3 bg-surface-2 border-b border-border flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-primary-600 dark:bg-primary-400" />
                  <span className="text-[11px] font-mono font-semibold text-text-secondary">
                    InterviewPilot AI · Placement Workspace
                  </span>
                </div>

                {/* Switch between Realistic Photography + Live UI vs Optional 3D Architecture */}
                <div className="inline-flex p-0.5 rounded-lg bg-bg-base border border-border text-[11px] font-mono">
                  <button
                    type="button"
                    onClick={() => setHeroMode("product")}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                      heroMode === "product"
                        ? "bg-primary-600 text-white"
                        : "text-text-secondary hover:text-text-primary"
                    }`}
                  >
                    <Monitor className="w-3 h-3" />
                    <span>Workspace View</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setHeroMode("3d")}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md font-semibold transition-colors cursor-pointer ${
                      heroMode === "3d"
                        ? "bg-primary-600 text-white"
                        : "text-text-secondary hover:text-text-primary"
                    }`}
                  >
                    <Box className="w-3 h-3" />
                    <span>3D Pipeline</span>
                  </button>
                </div>
              </div>

              {heroMode === "3d" ? (
                <div className="p-4 sm:p-5">
                  <Suspense
                    fallback={
                      <div className="h-[290px] rounded-xl border border-border bg-surface-2 flex items-center justify-center text-xs font-mono text-text-muted">
                        Loading Interactive 3D Pipeline...
                      </div>
                    }
                  >
                    <LandingJourneyHero3D />
                  </Suspense>
                </div>
              ) : (
                <div className="p-4 sm:p-5 space-y-3.5">
                  {/* Editorial Workstation Photography + Non-Obscuring Module Stack */}
                  <div className="relative rounded-2xl overflow-hidden border border-border bg-[#0E1014]">
                    <img
                      src={heroWorkspaceImg}
                      alt="South Asian male engineering student with headphones preparing software code at a sunlit laptop workstation"
                      width={1280}
                      height={720}
                      loading="eager"
                      fetchPriority="high"
                      className="w-full h-[230px] sm:h-[290px] object-cover object-right block"
                    />
                    <div className="absolute inset-0 bg-gradient-to-r from-[#0E1014]/65 via-transparent to-transparent pointer-events-none" />

                    {/* Clean Edge-Aligned Capability Pills in Left Negative Space (Never Occludes Subject) */}
                    <div className="hidden sm:flex flex-col gap-1.5 absolute top-3.5 left-3.5 max-w-[175px]">
                      {[
                        { tag: "Learn", label: "SQL & DSA Labs" },
                        { tag: "Practise", label: "Coding Arena" },
                        { tag: "Improve", label: "ATS & Resume" },
                        { tag: "Assess", label: "AI Mock Rounds" },
                      ].map((chip) => (
                        <div
                          key={chip.label}
                          className="px-2.5 py-1.5 rounded-xl bg-[#0E1014]/82 border border-white/15 backdrop-blur-md text-[10px] text-white flex items-center justify-between gap-2 shadow-sm"
                        >
                          <span className="font-semibold truncate">{chip.label}</span>
                          <span className="text-[9px] font-mono text-primary-400 uppercase shrink-0">
                            {chip.tag}
                          </span>
                        </div>
                      ))}
                    </div>

                    {/* Bottom-Left Verified Marker in Clean Negative Space */}
                    <div className="absolute bottom-3.5 left-3.5 px-2.5 py-1 rounded-full bg-[#0E1014]/85 border border-white/15 text-[10px] font-mono text-white flex items-center gap-1.5 backdrop-blur-md">
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                      <span>Placement Command Center</span>
                    </div>
                  </div>

                  {/* Sleek Below-Image Command Center Strip (All Viewports, Zero Overlap) */}
                  <div className="rounded-xl border border-border bg-surface-2 p-2.5 flex items-center justify-between gap-3">
                    <img
                      src={dashboardPreviewImg}
                      alt="Actual InterviewPilot AI Dashboard Product Preview showing Readiness Index and preparation pillars"
                      width={960}
                      height={360}
                      loading="eager"
                      className="w-24 sm:w-32 h-11 sm:h-12 object-cover object-top rounded-lg border border-border shrink-0"
                    />
                    <div className="min-w-0 flex-1 text-left">
                      <div className="text-[11px] font-bold text-text-primary truncate">
                        Actual App UI · Unified Readiness Dashboard
                      </div>
                      <div className="text-[10px] text-text-secondary truncate">
                        Diagnostic calibration, daily workspace, coding telemetry &amp; resume checks
                      </div>
                    </div>
                    <Link
                      to="/dashboard"
                      className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface border border-border text-[11px] font-semibold text-primary-600 dark:text-primary-400 hover:border-primary-500/40 shrink-0"
                    >
                      <span>Preview</span>
                      <ArrowRight className="w-3 h-3" />
                    </Link>
                  </div>

                  {/* Subtle 5-Stage Preparation Journey Indicator Strip */}
                  <div
                    className="grid grid-cols-5 gap-1.5"
                    aria-label="Five stages of placement readiness"
                  >
                    {JOURNEY_PILLS.map((st, idx) => {
                      const Icon = st.icon;
                      return (
                        <div
                          key={st.label}
                          className={`px-2 py-2 rounded-xl border text-left ${
                            idx === 4
                              ? "bg-primary-500/10 border-primary-500/35 text-text-primary"
                              : "bg-surface-2 border-border text-text-secondary"
                          }`}
                        >
                          <div className="flex items-center justify-between text-[9px] font-mono opacity-80">
                            <span>{st.step}</span>
                            <Icon className={`w-3 h-3 ${idx === 4 ? "text-primary-600 dark:text-primary-400" : ""}`} />
                          </div>
                          <div className="text-[10px] font-bold text-text-primary truncate mt-0.5">
                            {st.label}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
