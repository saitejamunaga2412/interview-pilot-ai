import React from 'react';

export default function ScoreCard({ score = 0, maxScore = 100, label = "Readiness Score", subtitle = "Aggregate placement readiness calibration" }) {
  const percentage = Math.min(100, Math.max(0, Math.round((score / maxScore) * 100)));

  // Calculate SVG circular stroke
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (percentage / 100) * circumference;

  let tier = "Foundational";
  let tierColor = "text-amber-500 border-amber-500/30 bg-amber-500/10";
  let strokeColor = "#f59e0b"; // amber-500

  if (percentage >= 85) {
    tier = "Placement Ready";
    tierColor = "text-emerald-500 border-emerald-500/30 bg-emerald-500/10";
    strokeColor = "#10b981"; // emerald-500
  } else if (percentage >= 70) {
    tier = "Competitive Candidate";
    tierColor = "text-primary-500 border-primary-500/30 bg-primary-500/10";
    strokeColor = "#6366f1"; // primary-500
  } else if (percentage >= 50) {
    tier = "Developing Proficiency";
    tierColor = "text-cyan-500 border-cyan-500/30 bg-cyan-500/10";
    strokeColor = "#06b6d4"; // cyan-500
  }

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-6 p-6 rounded-2xl bg-surface border border-border shadow-sm">
      <div className="flex items-center gap-5">
        <div className="relative w-28 h-28 shrink-0 flex items-center justify-center">
          <svg className="w-full h-full transform -rotate-90" viewBox="0 0 100 100">
            <circle
              cx="50"
              cy="50"
              r={radius}
              className="text-surface-2 stroke-current"
              strokeWidth="8"
              fill="transparent"
            />
            <circle
              cx="50"
              cy="50"
              r={radius}
              stroke={strokeColor}
              strokeWidth="8"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              fill="transparent"
              className="transition-all duration-1000 ease-out"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="text-2xl font-black font-mono tracking-tight text-text-primary">
              {percentage}%
            </span>
            <span className="text-[10px] font-mono text-text-muted uppercase">
              {score}/{maxScore}
            </span>
          </div>
        </div>

        <div className="space-y-1 text-left">
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono font-bold text-text-muted uppercase tracking-wider">
              {label}
            </span>
            <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold border uppercase tracking-wider ${tierColor}`}>
              {tier}
            </span>
          </div>
          <h3 className="text-lg font-bold text-text-primary font-display">
            {percentage >= 80 ? "High Placement Probability" : percentage >= 60 ? "Competitive Benchmark" : "Structured Practice Recommended"}
          </h3>
          <p className="text-xs text-text-secondary max-w-md">
            {subtitle}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-1 gap-2.5 w-full sm:w-auto font-mono text-xs">
        <div className="px-3 py-2 rounded-xl bg-surface-2 border border-border/80 text-left">
          <span className="text-[10px] text-text-muted block">Calibration Model</span>
          <span className="text-xs font-bold text-text-primary">Standard OA Scale</span>
        </div>
        <div className="px-3 py-2 rounded-xl bg-surface-2 border border-border/80 text-left">
          <span className="text-[10px] text-text-muted block">Target Threshold</span>
          <span className="text-xs font-bold text-emerald-500">75% Passing</span>
        </div>
      </div>
    </div>
  );
}
