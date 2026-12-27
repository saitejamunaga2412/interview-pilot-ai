import React from "react";

/**
 * Reusable profile progress bar.
 * Renders completion percentage and status color.
 */
function ProfileProgressBar({ percentage }) {
  // Determine color theme based on progress
  let colorClass = "bg-rose-500";
  let textClass = "text-rose-700 dark:text-rose-400 font-semibold";
  if (percentage >= 80) {
    colorClass = "bg-emerald-500";
    textClass = "text-emerald-700 dark:text-emerald-400 font-semibold";
  } else if (percentage >= 40) {
    colorClass = "bg-amber-500";
    textClass = "text-amber-700 dark:text-amber-400 font-semibold";
  }

  return (
    <div className="w-full">
      <div className="flex justify-between items-center mb-1 text-sm font-medium">
        <span className="text-text-secondary">Profile Completion</span>
        <span className={textClass}>{percentage}%</span>
      </div>
      <div className="w-full bg-surface-2 border border-border rounded-full h-2.5 overflow-hidden">
        <div
          className={`h-2.5 rounded-full transition-all duration-500 ease-out ${colorClass}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

export default ProfileProgressBar;
