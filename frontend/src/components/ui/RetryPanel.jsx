import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { cn } from '../../utils/cn';
import { Button } from './Button';
import { Card, CardContent } from './Card';

export const RetryPanel = ({
  title = "Connection Error",
  message = "Failed to load data",
  onRetry,
  className
}) => {
  return (
    <Card className={cn("border border-error-200 dark:border-error-800/40 bg-error-50/50 dark:bg-error-950/30 w-full max-w-md mx-auto my-6 shadow-sm", className)}>
      <CardContent className="flex flex-col items-center text-center p-6 space-y-3">
        <div className="w-10 h-10 rounded-full bg-error-100 dark:bg-error-900/40 flex items-center justify-center text-error-600 dark:text-error-400">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <div>
          <h4 className="font-semibold text-error-900 dark:text-error-100 text-sm">{title}</h4>
          <p className="text-xs text-error-700 dark:text-error-300 mt-1 leading-relaxed">{message}</p>
        </div>
        {onRetry && (
          <div className="pt-1">
            <Button variant="danger" size="sm" onClick={onRetry}>
              Try Again
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
