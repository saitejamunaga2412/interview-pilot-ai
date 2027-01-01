import React from "react";
import { cn } from "../../utils/cn";

export function RadarCenterIllustration({ className = "", size = 120 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("select-none", className)}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="radGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#5146E5" stopOpacity="0.8" />
          <stop offset="100%" stopColor="#35C9BD" stopOpacity="0.8" />
        </linearGradient>
        <radialGradient id="centerPulse" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#818CF8" stopOpacity="0.4" />
          <stop offset="100%" stopColor="#818CF8" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Outer concentric rings */}
      <circle cx="60" cy="60" r="54" stroke="currentColor" strokeWidth="1" strokeDasharray="3 3" className="text-border" />
      <circle cx="60" cy="60" r="42" stroke="currentColor" strokeWidth="1.2" className="text-border" />
      <circle cx="60" cy="60" r="28" stroke="currentColor" strokeWidth="1.5" className="text-border-strong" />
      <circle cx="60" cy="60" r="14" stroke="url(#radGrad)" strokeWidth="2" />

      {/* Axis crosshairs */}
      <line x1="60" y1="4" x2="60" y2="116" stroke="currentColor" strokeWidth="1" strokeDasharray="2 4" className="text-border" />
      <line x1="4" y1="60" x2="116" y2="60" stroke="currentColor" strokeWidth="1" strokeDasharray="2 4" className="text-border" />

      {/* Center Radar Scanner Sweep (Polygon) */}
      <polygon
        points="60,60 95,25 105,45"
        fill="url(#radGrad)"
        fillOpacity="0.18"
      />

      {/* Signal Points */}
      <circle cx="85" cy="38" r="3.5" fill="#35C9BD" />
      <circle cx="38" cy="45" r="3" fill="#818CF8" />
      <circle cx="78" cy="82" r="3.5" fill="#5146E5" />
      <circle cx="42" cy="76" r="2.5" fill="#35C9BD" />

      {/* Core Node Pulse */}
      <circle cx="60" cy="60" r="18" fill="url(#centerPulse)" />
      <circle cx="60" cy="60" r="5" fill="#818CF8" />
      <circle cx="60" cy="60" r="2" fill="#FFFFFF" />
    </svg>
  );
}

export function EmptyDiagnosticIllustration({ className = "", size = 96 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 96 96"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("select-none", className)}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="diagGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#818CF8" />
          <stop offset="100%" stopColor="#35C9BD" />
        </linearGradient>
      </defs>

      {/* Hex Target Background */}
      <path
        d="M48 8L82 28V68L48 88L14 68V28L48 8Z"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeDasharray="4 4"
        className="text-border"
      />
      <path
        d="M48 20L72 34V62L48 76L24 62V34L48 20Z"
        fill="currentColor"
        className="text-surface-2"
        stroke="url(#diagGrad)"
        strokeWidth="1.5"
      />

      {/* Target Cross */}
      <circle cx="48" cy="48" r="16" stroke="currentColor" strokeWidth="1.5" className="text-border-strong" />
      <circle cx="48" cy="48" r="8" fill="url(#diagGrad)" fillOpacity="0.2" stroke="url(#diagGrad)" strokeWidth="1.5" />
      <circle cx="48" cy="48" r="3" fill="#35C9BD" />

      {/* Calibration Dots */}
      <circle cx="48" cy="20" r="2" fill="#818CF8" />
      <circle cx="72" cy="34" r="2" fill="#818CF8" />
      <circle cx="72" cy="62" r="2" fill="#35C9BD" />
      <circle cx="48" cy="76" r="2" fill="#35C9BD" />
      <circle cx="24" cy="62" r="2" fill="#818CF8" />
      <circle cx="24" cy="34" r="2" fill="#818CF8" />
    </svg>
  );
}

export function TargetCompanyIllustration({ className = "", size = 64 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn("select-none", className)}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="compGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#5146E5" />
          <stop offset="100%" stopColor="#818CF8" />
        </linearGradient>
      </defs>

      <rect x="8" y="16" width="48" height="40" rx="8" fill="currentColor" className="text-surface-2" stroke="currentColor" strokeWidth="1.5" />
      <path d="M22 16V10C22 8.89543 22.8954 8 24 8H40C41.1046 8 42 8.89543 42 10V16" stroke="url(#compGrad)" strokeWidth="2" />
      <path d="M18 28H46" stroke="currentColor" strokeWidth="1.5" strokeDasharray="3 3" className="text-border" />
      <circle cx="24" cy="38" r="4" fill="#35C9BD" />
      <path d="M34 38H44" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="text-border-strong" />
      <path d="M24 48H44" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="text-border" />
    </svg>
  );
}
