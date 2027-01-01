import React from 'react';
import { cn } from '../../utils/cn';

export const StatusIndicator = ({
  status = 'offline',
  label,
  size = 'md',
  className
}) => {
  const statusConfig = {
    online: { bg: 'bg-success-500 dark:bg-success-400', ring: 'bg-success-400/50', labelText: 'Online' },
    offline: { bg: 'bg-secondary-400 dark:bg-secondary-500', ring: 'bg-secondary-400/30', labelText: 'Offline' },
    busy: { bg: 'bg-error-500 dark:bg-error-400', ring: 'bg-error-400/50', labelText: 'Busy' },
    away: { bg: 'bg-warning-500 dark:bg-warning-400', ring: 'bg-warning-400/50', labelText: 'Away' },
  };

  const config = statusConfig[status] || statusConfig.offline;
  const displayLabel = label === true ? config.labelText : label;

  const sizeClasses = {
    sm: 'h-2 w-2',
    md: 'h-2.5 w-2.5',
    lg: 'h-3.5 w-3.5',
  };

  return (
    <span className={cn("inline-flex items-center gap-2", className)} aria-label={`Status: ${displayLabel || status}`}>
      <span className={cn("relative flex shrink-0", sizeClasses[size] || sizeClasses.md)}>
        {status === 'online' && (
          <span className={cn("animate-ping absolute inline-flex h-full w-full rounded-full opacity-75", config.ring)} />
        )}
        <span className={cn("relative inline-flex rounded-full border border-surface shadow-xs", sizeClasses[size] || sizeClasses.md, config.bg)} />
      </span>
      {displayLabel && (
        <span className="text-xs font-medium text-text-secondary">{displayLabel}</span>
      )}
    </span>
  );
};
