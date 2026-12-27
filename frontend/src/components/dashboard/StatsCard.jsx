import React from "react";

function StatsCard({
  icon: Icon,
  title,
  value,
  subtitle,
  accent = "indigo",
}) {
  const accentStyles = {
    indigo: {
      bg: "bg-indigo-500/15",
      text: "text-indigo-700 dark:text-indigo-400",
    },
    amber: {
      bg: "bg-amber-500/15",
      text: "text-amber-700 dark:text-amber-400",
    },
    emerald: {
      bg: "bg-emerald-500/15",
      text: "text-emerald-700 dark:text-emerald-400",
    },
    sky: {
      bg: "bg-sky-500/15",
      text: "text-sky-700 dark:text-sky-400",
    },
  };

  const style = accentStyles[accent] || accentStyles.indigo;

  return (
    <div className="bg-surface rounded-xl border border-border p-5 shadow-sm hover:shadow-md transition">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-text-secondary">{title}</p>

          <h3 className="text-2xl font-bold text-text-primary mt-1">
            {value}
          </h3>

          {subtitle && (
            <p className="text-xs text-text-muted mt-1">
              {subtitle}
            </p>
          )}
        </div>

        <div
          className={`w-12 h-12 rounded-full flex items-center justify-center ${style.bg}`}
        >
          {Icon && <Icon className={`text-xl ${style.text}`} />}
        </div>
      </div>
    </div>
  );
}

export default StatsCard;