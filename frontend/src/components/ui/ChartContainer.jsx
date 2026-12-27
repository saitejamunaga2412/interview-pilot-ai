import React from 'react';
import { cn } from '../../utils/cn';
import { Card, CardHeader, CardTitle, CardContent } from './Card';
import { Skeleton } from './Skeleton';
import { ErrorState, EmptyState } from './States';
import { ResponsiveContainer } from 'recharts';

/**
 * Semantic Chart Palette matching InterviewPilot AI Theme Tokens.
 * Tested for high visual distinctiveness in both Light and Dark themes.
 */
export const CHART_PALETTE = [
  '#3B82F6', // Blue (Primary)
  '#10B981', // Emerald (Success)
  '#F59E0B', // Amber (Warning)
  '#8B5CF6', // Violet (Accent)
  '#06B6D4', // Cyan (Readiness)
  '#EF4444', // Red (Error/Risk)
];

/**
 * Reusable Theme-Aware Tooltip for Recharts.
 * Eliminates hardcoded #0F1629 dark backgrounds and adapts to Light/Dark modes.
 */
export const ChartTooltip = ({ active, payload, label, formatter }) => {
  if (active && payload && payload.length) {
    return (
      <div className="rounded-lg border border-border bg-surface px-3 py-2.5 shadow-xl text-xs font-sans backdrop-blur-md">
        {label && (
          <p className="font-semibold text-text-primary mb-1.5 border-b border-border/60 pb-1">
            {label}
          </p>
        )}
        <div className="space-y-1">
          {payload.map((entry, index) => {
            const formattedVal = formatter ? formatter(entry.value, entry.name, entry) : entry.value;
            return (
              <div key={`tooltip-item-${index}`} className="flex items-center justify-between gap-3 text-[11px]">
                <div className="flex items-center gap-1.5">
                  <span
                    className="w-2 h-2 rounded-full shrink-0 shadow-xs"
                    style={{ backgroundColor: entry.color || entry.fill || CHART_PALETTE[index % CHART_PALETTE.length] }}
                  />
                  <span className="text-text-secondary font-medium">{entry.name}:</span>
                </div>
                <span className="font-mono font-bold text-text-primary">{formattedVal}</span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }
  return null;
};

/**
 * Standardized ChartContainer Component for InterviewPilot AI.
 * Handles loading skeletons, error states with retry, empty states,
 * and wraps charts inside ResponsiveContainer.
 */
export const ChartContainer = ({
  title,
  subtitle,
  actions,
  isLoading = false,
  isError = false,
  isEmpty = false,
  emptyTitle = "No chart data available",
  emptyDescription = "Data will populate as practice challenges and mock sessions are completed.",
  onRetry,
  className,
  contentClassName,
  children,
  height = 240,
  asCard = true,
}) => {
  if (isError) {
    return (
      <div className={cn("w-full", className)}>
        <ErrorState onRetry={onRetry} message="Failed to load performance metrics." />
      </div>
    );
  }

  if (isLoading) {
    const skeletonContent = (
      <div className="flex flex-col items-center justify-center p-4" style={{ height }}>
        <Skeleton className="h-full w-full rounded-xl" />
      </div>
    );

    if (!asCard) return <div className={cn("w-full", className)}>{skeletonContent}</div>;

    return (
      <Card className={className}>
        {title && (
          <CardHeader>
            <CardTitle>{title}</CardTitle>
          </CardHeader>
        )}
        <CardContent>{skeletonContent}</CardContent>
      </Card>
    );
  }

  if (isEmpty) {
    const emptyContent = (
      <div className="flex items-center justify-center py-6" style={{ height }}>
        <EmptyState title={emptyTitle} description={emptyDescription} />
      </div>
    );

    if (!asCard) return <div className={cn("w-full", className)}>{emptyContent}</div>;

    return (
      <Card className={className}>
        {title && (
          <CardHeader>
            <CardTitle>{title}</CardTitle>
          </CardHeader>
        )}
        <CardContent>{emptyContent}</CardContent>
      </Card>
    );
  }

  const chartBody = (
    <div style={{ height }} className={cn("w-full", contentClassName)}>
      <ResponsiveContainer width="100%" height="100%">
        {children}
      </ResponsiveContainer>
    </div>
  );

  if (!asCard) {
    return <div className={cn("w-full", className)}>{chartBody}</div>;
  }

  return (
    <Card className={cn("overflow-hidden", className)}>
      {(title || subtitle || actions) && (
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <div>
            {title && <CardTitle className="text-sm font-bold">{title}</CardTitle>}
            {subtitle && <p className="text-xs text-text-secondary mt-0.5">{subtitle}</p>}
          </div>
          {actions && <div className="shrink-0">{actions}</div>}
        </CardHeader>
      )}
      <CardContent className="p-4 pt-1">{chartBody}</CardContent>
    </Card>
  );
};

