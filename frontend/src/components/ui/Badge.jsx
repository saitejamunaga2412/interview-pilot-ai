import React from 'react';
import { cn } from '../../utils/cn';

export const Badge = React.forwardRef(({
  className,
  variant = 'primary',
  pill = false,
  dot = false,
  glow = false,
  icon,
  children,
  ...props
}, ref) => {
  const baseStyles = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 text-xs font-semibold transition-colors';

  const variants = {
    primary: 'bg-primary-50 text-primary-800 border border-primary-200 dark:bg-primary-950/50 dark:text-primary-300 dark:border-primary-800/40',
    secondary: 'bg-secondary-100 text-secondary-800 border border-secondary-200 dark:bg-secondary-900/40 dark:text-secondary-300 dark:border-secondary-700/40',
    success: 'bg-success-50 text-success-800 border border-success-200 dark:bg-success-950/50 dark:text-success-300 dark:border-success-800/40',
    warning: 'bg-warning-50 text-warning-800 border border-warning-200 dark:bg-warning-950/50 dark:text-warning-300 dark:border-warning-800/40',
    error: 'bg-error-50 text-error-800 border border-error-200 dark:bg-error-950/50 dark:text-error-300 dark:border-error-800/40',
    info: 'bg-info-50 text-info-800 border border-info-200 dark:bg-info-950/50 dark:text-info-300 dark:border-info-800/40',
    outline: 'border border-border text-text-secondary bg-transparent dark:text-text-secondary',
    ghost: 'bg-transparent text-text-muted',
  };

  const glowMap = {
    primary: '0 0 10px rgba(99, 102, 241, 0.35)',
    success: '0 0 10px rgba(16, 185, 129, 0.35)',
    warning: '0 0 10px rgba(245, 158, 11, 0.35)',
    error: '0 0 10px rgba(239, 68, 68, 0.35)',
  };

  const dotColors = {
    primary: 'bg-primary-500 dark:bg-primary-400',
    success: 'bg-success-500 dark:bg-success-400',
    warning: 'bg-warning-500 dark:bg-warning-400',
    error: 'bg-error-500 dark:bg-error-400',
    info: 'bg-info-500 dark:bg-info-400',
    secondary: 'bg-secondary-500 dark:bg-secondary-400',
  };

  return (
    <span
      ref={ref}
      role="status"
      className={cn(
        baseStyles,
        variants[variant] || variants.primary,
        pill ? 'rounded-full' : 'rounded-md',
        className
      )}
      style={glow ? { boxShadow: glowMap[variant] } : {}}
      {...props}
    >
      {dot && (
        <span className={cn('w-1.5 h-1.5 rounded-full shrink-0', dotColors[variant] || dotColors.primary)} aria-hidden="true" />
      )}
      {icon && (
        <span className="shrink-0 -ml-0.5" aria-hidden="true">{icon}</span>
      )}
      <span>{children}</span>
    </span>
  );
});

Badge.displayName = 'Badge';
