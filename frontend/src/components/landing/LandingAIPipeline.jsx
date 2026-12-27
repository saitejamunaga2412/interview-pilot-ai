import React from "react";
import { Link } from "react-router-dom";
import { 
  Bot, CheckCircle2, AlertTriangle, ArrowRight, 
  Sparkles, Layers, BookOpen, MessageSquare, Terminal, Award,
  Video, Mic
} from "lucide-react";
import mockInterviewWorkspaceImg from "../../assets/auth/register-study-desk.webp";

export default function LandingAIPipeline() {
  return (
    <section className="py-24 bg-bg-subtle border-t border-border relative overflow-hidden">
      {/* Background glow */}
      <div className="absolute top-1/2 left-1/3 -translate-y-1/2 w-[600px] h-[400px] bg-purple-600/5 rounded-full blur-[140px] pointer-events-none -z-10" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="max-w-3xl mb-16 text-center sm:text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-surface border border-purple-500/30 text-xs font-mono text-purple-700 dark:text-purple-400 mb-4">
            <Bot className="w-3.5 h-3.5" />
            <span>AI Mock Interview Studio</span>
          </div>
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-text-primary">
            Practice Real Technical &amp; Behavioral Rounds
          </h2>
          <p className="text-text-secondary text-sm sm:text-base mt-4 leading-relaxed">
            Experience role-specific interview simulations with deep technical evaluation. Every response receives structured, actionable feedback designed to help you clear real technical screenings.
          </p>
        </div>

        {/* Two-column layout: Mock interview simulation on left, Structured Feedback Rubric on right */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch">
          
          {/* LEFT: Interview Dialogue Simulator Card */}
          <div className="lg:col-span-6 rounded-2xl bg-surface border border-border p-6 sm:p-8 flex flex-col justify-between shadow-lg">
            <div className="space-y-6">
              <div className="flex items-center justify-between border-b border-border pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-700 dark:text-purple-300">
                    <Bot className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-text-primary">AI Technical Interviewer</h3>
                    <p className="text-[11px] text-text-secondary">Target: Backend Engineer &middot; System Design</p>
                  </div>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/25">
                  SESSION ACTIVE
                </span>
              </div>

              {/* Webcam-style Mock Interview Workspace Preview */}
              <div className="relative rounded-xl overflow-hidden border border-border bg-background aspect-[16/9]">
                <img
                  src={mockInterviewWorkspaceImg}
                  alt="Candidate in a live mock technical interview session at their laptop desk"
                  width={960}
                  height={640}
                  loading="lazy"
                  decoding="async"
                  className="w-full h-full object-cover object-top"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/15 to-black/35 pointer-events-none" />
                <div className="absolute top-2.5 left-2.5 right-2.5 flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-black/65 text-white border border-white/15 backdrop-blur-sm">
                    <Video className="w-3 h-3 text-emerald-400" />
                    <span>WEBCAM ACTIVE</span>
                  </span>
                  <span className="text-[10px] font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-black/65 text-white/90 border border-white/15 backdrop-blur-sm">
                    Product Preview
                  </span>
                </div>
                <div className="absolute bottom-2.5 left-2.5 right-2.5 flex items-center justify-between gap-2 text-[11px] font-mono text-white">
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-black/60 border border-white/15">
                    <Mic className="w-3 h-3 text-primary-400" />
                    <span>Audio &amp; Transcript Capture</span>
                  </span>
                  <span className="px-2 py-0.5 rounded bg-black/60 border border-white/15 text-white/90">
                    System Design Round
                  </span>
                </div>
              </div>

              {/* Chat snippet */}
              <div className="space-y-4 text-xs font-sans">
                {/* AI prompt */}
                <div className="p-4 rounded-xl bg-surface-2 border border-border text-text-primary space-y-1">
                  <p className="text-[11px] font-semibold text-purple-700 dark:text-purple-300">Interviewer Question:</p>
                  <p className="leading-relaxed">
                    "How would you handle cache stampede (thundering herd problem) in a high-traffic microservices architecture when a popular Redis key expires?"
                  </p>
                </div>

                {/* Candidate response snippet */}
                <div className="p-4 rounded-xl bg-bg-base border border-border text-text-secondary space-y-1 ml-4">
                  <p className="text-[11px] font-semibold text-primary-700 dark:text-cyan-400">Candidate Response:</p>
                  <p className="leading-relaxed italic text-text-secondary">
                    "I would use mutex locking (distributed locks with Redis Redlock) so only one worker thread regenerates the cache from the database, while other requests wait or receive stale data."
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-8 pt-4 border-t border-border flex items-center justify-between">
              <span className="text-xs text-text-muted">Evaluates depth, trade-offs, and communication clarity</span>
              <Link
                to="/interview"
                className="text-xs font-semibold text-purple-700 dark:text-purple-400 hover:underline flex items-center gap-1"
              >
                Try Interview &rarr;
              </Link>
            </div>
          </div>

          {/* RIGHT: Structured Multi-Point Feedback breakdown */}
          <div className="lg:col-span-6 rounded-2xl bg-surface border border-purple-500/30 p-6 sm:p-8 space-y-5 shadow-lg">
            <div className="flex items-center justify-between border-b border-border pb-4">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-purple-600 dark:text-purple-400" />
                <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono">
                  Structured AI Candidate Feedback
                </h3>
              </div>
              <span className="text-xs font-mono font-bold text-primary-700 dark:text-primary-400 bg-primary-500/10 px-2.5 py-1 rounded-md border border-primary-500/25">
                Illustrative Rubric Format
              </span>
            </div>

            {/* Structured feedback items */}
            <div className="space-y-4">
              {/* What went well */}
              <div className="p-3.5 rounded-xl bg-emerald-500/8 border border-emerald-500/25 space-y-1">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>What You Did Well</span>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed pl-5">
                  Correctly identified distributed mutex locks as an effective mitigation strategy and mentioned serving stale cache while recomputing.
                </p>
              </div>

              {/* What was missing */}
              <div className="p-3.5 rounded-xl bg-amber-500/8 border border-amber-500/25 space-y-1">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-700 dark:text-amber-400">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  <span>What Was Missing</span>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed pl-5">
                  Did not discuss probabilistic early expiration (XFetch algorithm) or adding random jitter to TTLs to prevent synchronized expirations.
                </p>
              </div>

              {/* Suggested Answer Structure */}
              <div className="p-3.5 rounded-xl bg-indigo-500/8 border border-indigo-500/25 space-y-1">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-700 dark:text-indigo-400">
                  <Layers className="w-3.5 h-3.5" />
                  <span>Suggested Answer Structure</span>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed pl-5">
                  1. Define the risk &rarr; 2. Primary mitigation (TTL jitter + Mutex lock) &rarr; 3. Advanced strategy (probabilistic recomputation) &rarr; 4. Trade-off analysis.
                </p>
              </div>

              {/* Concepts to Revise */}
              <div className="p-3.5 rounded-xl bg-purple-500/8 border border-purple-500/25 space-y-1">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-purple-700 dark:text-purple-400">
                  <BookOpen className="w-3.5 h-3.5" />
                  <span>Recommended Revision Topics</span>
                </div>
                <p className="text-xs text-text-secondary leading-relaxed pl-5">
                  Distributed Caching Patterns &middot; Redis Locks &middot; Cache-Aside Architecture.
                </p>
              </div>
            </div>

          </div>

        </div>

      </div>
    </section>
  );
}
