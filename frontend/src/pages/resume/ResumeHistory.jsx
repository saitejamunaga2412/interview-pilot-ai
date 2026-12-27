import React, { useState } from 'react';
import { Container } from '../../components/layout';
import { Button } from '../../components/ui/Button';
import { EmptyState } from '../../components/ui/States';
import {
  ChevronLeft, History, FileSearch, Sparkles, CheckCircle2,
  AlertTriangle, Calendar, ArrowRight, ShieldCheck, FileText
} from 'lucide-react';

export default function ResumeHistory({ dataHook }) {
  const { atsHistory, setAtsAnalysis, navigateTo } = dataHook;
  const [selectedItem, setSelectedItem] = useState(null);

  const getScoreColor = (score) => {
    if (score === null || score === undefined || score === "INSUFFICIENT_DATA") return "text-text-muted";
    if (score >= 80) return "text-emerald-500 dark:text-emerald-400";
    if (score >= 65) return "text-cyan-500 dark:text-cyan-400";
    if (score >= 50) return "text-amber-500 dark:text-amber-400";
    return "text-rose-500 dark:text-rose-400";
  };

  return (
    <Container className="py-8 max-w-4xl space-y-6">

      {/* Top Breadcrumb & Controls */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div className="flex items-center gap-3">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigateTo("dashboard")}
            leftIcon={<ChevronLeft className="w-4 h-4" />}
            className="cursor-pointer"
          >
            Dashboard
          </Button>
          <div className="h-4 w-px bg-border hidden sm:block" />
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-text-primary tracking-tight font-display">
              ATS Analysis History
            </h1>
            <p className="text-text-secondary text-xs mt-0.5">
              Review and compare your historical resume scans and target role evaluations.
            </p>
          </div>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={() => navigateTo('ats')}
          leftIcon={<FileSearch className="w-4 h-4" />}
          className="text-xs"
        >
          New ATS Scan
        </Button>
      </div>

      {/* History List or Empty State */}
      {!atsHistory || atsHistory.length === 0 ? (
        <div className="p-8 border border-border rounded-2xl bg-surface">
          <EmptyState
            icon={History}
            title="No Past ATS Analyses Recorded"
            description="Run an ATS scan against a target role to record your first compatibility audit."
            action={<Button onClick={() => navigateTo('ats')} size="sm">Launch ATS Scanner</Button>}
          />
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-xs text-text-muted font-mono px-1">
            <span>SAVED ANALYSES ({atsHistory.length})</span>
            <span>Strictly Scoped To Your Profile</span>
          </div>

          <div className="divide-y divide-border rounded-2xl border border-border bg-surface overflow-hidden">
            {atsHistory.map((item, idx) => {
              const isSelected = selectedItem?._id === item._id;
              const dateStr = item.createdAt ? new Date(item.createdAt).toLocaleString() : "Recorded";
              const detectedKws = item.analysis?.detected_keywords || [];
              const missingKws = item.analysis?.missing_keywords || [];
              const recs = item.analysis?.recommendations || [];

              return (
                <div key={item._id || idx} className="p-5 transition-colors hover:bg-surface-2/40">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-text-primary">
                          {item.targetRole || "Software Engineer"}
                        </span>
                        <span className="text-[10px] font-mono text-text-muted bg-surface-2 px-2 py-0.5 rounded border border-border">
                          {item.filename || "resume.pdf"}
                        </span>
                      </div>
                      <div className="flex items-center gap-3 text-xs text-text-muted">
                        <span className="flex items-center gap-1">
                          <Calendar className="w-3.5 h-3.5" />
                          <span>{dateStr}</span>
                        </span>
                        {item.jobDescription && (
                          <span className="text-primary-500 font-mono text-[10px]">
                            • Custom Job Description Attached
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-4 self-end sm:self-auto">
                      <div className="text-right">
                        <span className="text-[10px] font-mono uppercase text-text-muted block">Score</span>
                        <span className={`text-2xl font-black font-mono ${getScoreColor(item.overallScore)}`}>
                          {item.overallScore}%
                        </span>
                      </div>
                      <Button
                        variant={isSelected ? "primary" : "outline"}
                        size="sm"
                        onClick={() => setSelectedItem(isSelected ? null : item)}
                        className="text-xs"
                      >
                        {isSelected ? "Hide Details" : "Inspect"}
                      </Button>
                    </div>
                  </div>

                  {/* Expanded Detail View */}
                  {isSelected && (
                    <div className="mt-4 pt-4 border-t border-border space-y-4 text-xs animate-fade-in">

                      {/* Keywords Breakdown */}
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div className="p-3 rounded-xl bg-surface-2/50 border border-border space-y-1.5">
                          <span className="text-[10px] font-mono uppercase text-emerald-600 dark:text-emerald-400 font-bold block">
                            Detected Keywords ({detectedKws.length})
                          </span>
                          <div className="flex flex-wrap gap-1">
                            {detectedKws.slice(0, 8).map((kw, i) => (
                              <span key={i} className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-mono text-[10px]">
                                {kw}
                              </span>
                            ))}
                            {detectedKws.length === 0 && (
                              <span className="text-text-muted text-[11px] italic">None detected</span>
                            )}
                          </div>
                        </div>

                        <div className="p-3 rounded-xl bg-surface-2/50 border border-border space-y-1.5">
                          <span className="text-[10px] font-mono uppercase text-amber-600 dark:text-amber-400 font-bold block">
                            Missing Role Keywords ({missingKws.length})
                          </span>
                          <div className="flex flex-wrap gap-1">
                            {missingKws.slice(0, 8).map((kw, i) => (
                              <span key={i} className="px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-600 dark:text-amber-400 font-mono text-[10px]">
                                {kw}
                              </span>
                            ))}
                            {missingKws.length === 0 && (
                              <span className="text-emerald-500 text-[11px]">All baseline keywords present</span>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Top recommendations */}
                      {recs.length > 0 && (
                        <div className="p-3 rounded-xl bg-surface-2/40 border border-border space-y-1.5">
                          <span className="text-[10px] font-mono uppercase text-text-muted font-bold block">
                            Top Recommendations
                          </span>
                          <ul className="space-y-1 text-text-secondary pl-4 list-disc text-[11px]">
                            {recs.slice(0, 3).map((r, i) => (
                              <li key={i}>{typeof r === "string" ? r : r.recommendation || JSON.stringify(r)}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      <div className="flex items-center justify-end gap-2 pt-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => {
                            if (setAtsAnalysis) setAtsAnalysis(item);
                            navigateTo('ats');
                          }}
                          className="text-xs"
                        >
                          Open in ATS Scanner →
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => window.location.href = `/interview?role=${encodeURIComponent(item.targetRole || "Software Engineer")}&mode=resume&fromResume=true`}
                          className="text-xs text-primary-500"
                        >
                          Practice Interview for {item.targetRole} →
                        </Button>
                      </div>

                    </div>
                  )}

                </div>
              );
            })}
          </div>
        </div>
      )}

    </Container>
  );
}
