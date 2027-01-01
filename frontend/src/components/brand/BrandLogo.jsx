import React from "react";
import { Link } from "react-router-dom";
import { cn } from "../../utils/cn";

export function BrandIcon({ size = "md", className = "" }) {
  const sizeMap = {
    xs: "w-6 h-6",
    sm: "w-7 h-7",
    md: "w-9 h-9",
    lg: "w-11 h-11",
    xl: "w-14 h-14"
  };

  return (
    <div
      className={cn(
        "relative shrink-0 flex items-center justify-center rounded-xl bg-surface border border-border shadow-xs overflow-hidden group select-none",
        sizeMap[size] || sizeMap.md,
        className
      )}
    >
      <svg
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-full p-1"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="brandGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#5146E5" />
            <stop offset="60%" stopColor="#818CF8" />
            <stop offset="100%" stopColor="#35C9BD" />
          </linearGradient>
          <radialGradient id="nodeGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#35C9BD" stopOpacity="0.8" />
            <stop offset="100%" stopColor="#35C9BD" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Outer Hex Shield */}
        <path
          d="M32 10L50 21V43L32 54L14 43V21L32 10Z"
          stroke="url(#brandGrad)"
          strokeWidth="2.5"
          strokeLinejoin="round"
          className="opacity-40 dark:opacity-60"
        />

        {/* Inner Field */}
        <path
          d="M32 16L45 23.5V39.5L32 47L19 39.5V23.5L32 16Z"
          fill="url(#brandGrad)"
          fillOpacity="0.12"
        />

        {/* Pilot Delta Arrowhead */}
        <path
          d="M26 25L32 19L38 25L32 31L26 25Z"
          fill="#35C9BD"
        />

        {/* Core Vector Column */}
        <path
          d="M32 31V44"
          stroke="#818CF8"
          strokeWidth="3"
          strokeLinecap="round"
        />

        {/* Flight Wings */}
        <path
          d="M22 36L32 44L42 36"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-text-primary"
        />

        {/* Center Spark Pulse */}
        <circle cx="32" cy="31" r="3.5" fill="#FFFFFF" />
        <circle cx="32" cy="31" r="7" fill="url(#nodeGlow)" />
      </svg>
    </div>
  );
}

export function BrandLogo({
  size = "md",
  showSubtitle = true,
  subtitleText = "Placement Command Center",
  to = "/dashboard",
  className = ""
}) {
  const content = (
    <div className={cn("inline-flex items-center gap-2.5 group cursor-pointer", className)}>
      <BrandIcon size={size} />
      <div className="flex flex-col leading-tight">
        <div className="flex items-center gap-1.5">
          <span className="font-display font-extrabold text-sm sm:text-base tracking-tight text-text-primary group-hover:text-primary-500 transition-colors">
            InterviewPilot
          </span>
          <span className="text-xs font-mono font-bold px-1.5 py-0.5 rounded-md bg-primary-500/10 text-primary-500 dark:text-primary-400 border border-primary-500/20">
            AI
          </span>
        </div>
        {showSubtitle && (
          <span className="text-[10px] font-mono tracking-wider uppercase text-text-muted">
            {subtitleText}
          </span>
        )}
      </div>
    </div>
  );

  if (to) {
    return (
      <Link to={to} className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 rounded-lg">
        {content}
      </Link>
    );
  }

  return content;
}

export default BrandLogo;
