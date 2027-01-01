import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { 
  BookOpen, Code2, FolderGit2, FileText, Bot, 
  ArrowRight, Sparkles, CheckCircle2, ShieldCheck, Terminal, Cpu,
  MonitorPlay
} from "lucide-react";
import learningSqlPreviewImg from "../../assets/landing/product-learning-sql.webp";
import codingArenaPreviewImg from "../../assets/landing/product-coding-arena.webp";

const coreFeatures = [
  {
    id: "roadmaps",
    title: "Personalized Learning Roadmaps",
    category: "Learning",
    icon: BookOpen,
    color: "from-cyan-500 to-blue-600",
    borderGlow: "group-hover:border-cyan-500/40",
    badgeColor: "bg-cyan-500/10 text-cyan-700 dark:text-cyan-400 border-cyan-500/25",
    description:
      "Structured syllabus covering Data Structures, Algorithms, DBMS, Operating Systems, Computer Networks, and System Design with step-by-step visualizations and AI Teacher explanations.",
    link: "/learning",
    actionText: "Explore Roadmaps",
    highlights: ["Interactive Visualizers", "Strict Teaching Sequence", "Adaptive Difficulty"]
  },
  {
    id: "coding",
    title: "Coding Practice",
    category: "Arena",
    icon: Code2,
    color: "from-indigo-500 to-purple-600",
    borderGlow: "group-hover:border-indigo-500/40",
    badgeColor: "bg-indigo-500/10 text-indigo-700 dark:text-indigo-400 border-indigo-500/25",
    description:
      "Execute code in Python, C++, Java, and JavaScript inside our Judge0 sandbox against hidden test cases. Benchmark time and space complexity with progressive hints and mistake tracking.",
    link: "/arena",
    actionText: "Enter Coding Arena",
    highlights: ["Judge0 Multi-Language Execution", "Hidden Test Cases", "Algorithmic Patterns"]
  },
  {
    id: "projects",
    title: "Project Management",
    category: "Portfolio",
    icon: FolderGit2,
    color: "from-emerald-500 to-teal-600",
    borderGlow: "group-hover:border-emerald-500/40",
    badgeColor: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/25",
    description:
      "Manage real-world portfolio projects, organize tech stacks, track milestones, monitor completion status, and link code repositories to showcase proven engineering skills to recruiters.",
    link: "/projects",
    actionText: "Manage Projects",
    highlights: ["Milestone Tracking", "Tech Stack Architecture", "Repository & Demo Links"]
  },
  {
    id: "resume",
    title: "Resume Builder and ATS Analysis",
    category: "Career",
    icon: FileText,
    color: "from-purple-500 to-pink-600",
    borderGlow: "group-hover:border-purple-500/40",
    badgeColor: "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-purple-500/25",
    description:
      "Extract resume content, evaluate target-role compatibility, identify missing keywords, uncover formatting errors, and generate high-impact, quantifiable bullet improvements.",
    link: "/resume",
    actionText: "Scan Resume ATS",
    highlights: ["Role-Aligned Keyword Detection", "ATS Compatibility Score", "Quantified Action Verbs"]
  },
  {
    id: "interview",
    title: "AI Mock Interviews",
    category: "Simulations",
    icon: Bot,
    color: "from-blue-500 to-indigo-600",
    borderGlow: "group-hover:border-blue-500/40",
    badgeColor: "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-500/25",
    description:
      "Participate in technical and behavioral mock interview sessions. Receive structured candidate feedback detailing what was done well, missing technical concepts, and ideal answer structure.",
    link: "/interview",
    actionText: "Start Mock Interview",
    highlights: ["Role-Specific Questions", "Rubric-Based Scoring", "Structured Concept Revision"]
  }
];

export default function LandingPillars() {
  return (
    <section id="features" className="py-24 bg-bg-subtle border-t border-border relative overflow-hidden">
      {/* Ambient background glows */}
      <div className="absolute top-1/3 left-1/4 w-[600px] h-[400px] bg-cyan-600/5 rounded-full blur-[140px] pointer-events-none -z-10" />
      <div className="absolute bottom-1/4 right-1/4 w-[600px] h-[400px] bg-indigo-600/5 rounded-full blur-[140px] pointer-events-none -z-10" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="max-w-3xl mb-16 text-center sm:text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-surface border border-primary-500/30 text-xs font-mono text-primary-700 dark:text-primary-300 mb-4">
            <Cpu className="w-3.5 h-3.5" />
            <span>Five Core Engines</span>
          </div>
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-text-primary">
            Everything You Need for Campus &amp; Industry Placements
          </h2>
          <p className="text-text-secondary text-sm sm:text-base mt-4 leading-relaxed">
            Five deeply connected preparation areas working seamlessly together. Every quiz, code submission, and interview response feeds directly into your personal placement readiness.
          </p>
        </div>

        {/* 5 Core Feature Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {coreFeatures.map((feat, index) => {
            const Icon = feat.icon;
            const isWide = index === 0 || index === 3;
            return (
              <div
                key={feat.id}
                className={`group relative rounded-2xl bg-surface hover:bg-surface-elevated border border-border ${feat.borderGlow} p-6 sm:p-7 flex flex-col justify-between transition-all duration-300 shadow-sm hover:shadow-xl backdrop-blur-md ${
                  isWide ? "md:col-span-2 lg:col-span-1" : ""
                }`}
              >
                <div>
                  {/* Top Bar with Icon and Badge */}
                  <div className="flex items-center justify-between gap-3 mb-4">
                    <div className={`w-12 h-12 rounded-xl bg-gradient-to-tr ${feat.color} flex items-center justify-center text-white shadow-md`}>
                      <Icon className="w-6 h-6" />
                    </div>
                    <span className={`text-[10px] font-mono uppercase tracking-wider font-semibold px-2.5 py-1 rounded-md border ${feat.badgeColor}`}>
                      {feat.category}
                    </span>
                  </div>

                  {/* Title & Description */}
                  <h3 className="text-xl font-bold text-text-primary tracking-tight group-hover:text-primary-600 dark:group-hover:text-cyan-300 transition-colors">
                    {feat.title}
                  </h3>
                  <p className="text-text-secondary text-xs sm:text-sm mt-2 leading-relaxed">
                    {feat.description}
                  </p>

                  {/* Highlights checklist */}
                  <div className="mt-5 space-y-1.5 pt-4 border-t border-border">
                    {feat.highlights.map((h, i) => (
                      <div key={i} className="flex items-center gap-2 text-xs text-text-secondary">
                        <CheckCircle2 className="w-3.5 h-3.5 text-primary-600 dark:text-cyan-400 shrink-0" />
                        <span>{h}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Bottom Navigation Link */}
                <div className="mt-6 pt-4 border-t border-border">
                  <Link
                    to={feat.link}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-700 dark:text-cyan-400 group-hover:underline group-hover:translate-x-1 transition-all"
                  >
                    <span>{feat.actionText}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>

        {/* Inside the Workspace · Real Product Previews */}
        <div className="mt-14 pt-10 border-t border-border/80">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
            <div>
              <span className="text-[11px] font-mono uppercase tracking-[0.2em] text-primary-700 dark:text-primary-400 font-semibold block mb-1.5">
                ACTUAL APPLICATION UI
              </span>
              <h3 className="text-xl sm:text-2xl font-bold font-display text-text-primary tracking-tight">
                Inside the Learning & Coding Workspaces
              </h3>
            </div>
            <p className="text-xs sm:text-sm text-text-secondary max-w-md">
              Real visual workspaces built into InterviewPilot AI — interactive SQL execution, algorithm step traces, and guided interview prep.
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            {/* Learning Hub Preview */}
            <div className="lg:col-span-7 rounded-2xl bg-surface border border-border overflow-hidden shadow-sm flex flex-col">
              <div className="px-5 py-3.5 border-b border-border bg-surface-2/60 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 min-w-0">
                  <MonitorPlay className="w-4 h-4 text-primary-600 dark:text-primary-400 shrink-0" />
                  <span className="text-xs font-bold text-text-primary truncate">
                    Learning Hub &middot; Interactive SQL & Visual Concepts
                  </span>
                </div>
                <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-surface border border-border text-text-secondary shrink-0">
                  Product Preview
                </span>
              </div>
              <div className="relative bg-background border-b border-border overflow-hidden aspect-[16/10]">
                <img
                  src={learningSqlPreviewImg}
                  alt="InterviewPilot AI Learning Hub showing interactive SQL filtering table and state trace preview"
                  width={960}
                  height={610}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-cover object-top"
                />
              </div>
              <div className="p-5 flex items-center justify-between gap-4 mt-auto">
                <p className="text-xs text-text-secondary leading-relaxed">
                  See live source data transform into query outputs step by step before writing full assessments.
                </p>
                <Link
                  to="/learning"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-700 dark:text-primary-400 hover:underline shrink-0"
                >
                  <span>Open Learning Hub</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>

            {/* Coding Arena Preview */}
            <div className="lg:col-span-5 rounded-2xl bg-surface border border-border overflow-hidden shadow-sm flex flex-col">
              <div className="px-5 py-3.5 border-b border-border bg-surface-2/60 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 min-w-0">
                  <Terminal className="w-4 h-4 text-primary-600 dark:text-primary-400 shrink-0" />
                  <span className="text-xs font-bold text-text-primary truncate">
                    Coding Arena &middot; Execution Trace
                  </span>
                </div>
                <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-surface border border-border text-text-secondary shrink-0">
                  Product Preview
                </span>
              </div>
              <div className="relative bg-background border-b border-border overflow-hidden aspect-[16/10] lg:aspect-auto lg:h-[268px]">
                <img
                  src={codingArenaPreviewImg}
                  alt="InterviewPilot AI Coding Arena showing synchronized algorithm pointer trace and reference execution"
                  width={720}
                  height={950}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-cover object-top"
                />
              </div>
              <div className="p-5 flex items-center justify-between gap-4 mt-auto">
                <p className="text-xs text-text-secondary leading-relaxed">
                  Inspect variable states and reference traces alongside Judge0 code execution.
                </p>
                <Link
                  to="/arena"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-700 dark:text-primary-400 hover:underline shrink-0"
                >
                  <span>Open Arena</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </div>

      </div>
    </section>
  );
}
