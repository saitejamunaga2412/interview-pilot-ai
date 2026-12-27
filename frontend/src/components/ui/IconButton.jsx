import React from 'react';
import { cn } from '../../utils/cn';
import { Spinner } from './Spinner';

export const IconButton = React.forwardRef(({
  icon,
  children,
  className,
  variant = 'ghost',
  size = 'md',
  isLoading = false,
  disabled,
  'aria-label': ariaLabel,
  ...props
}, ref) => {
  const baseStyles = "inline-flex items-center justify-center transition-all duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-primary-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg active:scale-[0.96] shrink-0";
  
  const variants = {
    primary: "bg-primary-600 text-white hover:bg-primary-700 shadow-sm",
    secondary: "bg-secondary-100 text-secondary-900 hover:bg-secondary-200 dark:bg-secondary-800 dark:text-secondary-100 dark:hover:bg-secondary-700",
    outline: "border border-border bg-transparent hover:bg-surface-hover text-text-primary",
    ghost: "bg-transparent hover:bg-surface-hover text-text-secondary hover:text-text-primary",
    danger: "bg-error-500 text-white hover:bg-error-600 shadow-sm",
  };

  const sizes = {
    sm: "w-7 h-7 p-1 text-xs",
    md: "w-9 h-9 p-2 text-sm",
    lg: "w-10 h-10 p-2.5 text-base",
  };

  const content = icon || children;

  return (
    <button
      ref={ref}
      type="button"
      disabled={disabled || isLoading}
      className={cn(baseStyles, variants[variant] || variants.ghost, sizes[size] || sizes.md, className)}
      aria-label={ariaLabel}
      {...props}
    >
      {isLoading ? <Spinner className="w-4 h-4" /> : content}
    </button>
  );
});

IconButton.displayName = "IconButton";
