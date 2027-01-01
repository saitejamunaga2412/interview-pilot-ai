import React, { useState, useEffect } from "react";
import api from "../../services/api";
import { Calendar, CheckCircle2, Loader2, Sparkles, Compass, Target, ArrowRight } from "lucide-react";
import { Button } from "../ui/Button";

export default function CompanyRoadmap({ companyId, companyName, initialRoadmap }) {
  const [timeframe, setTimeframe] = useState(30);
  const [studentLevel, setStudentLevel] = useState("Intermediate");
  const [roadmap, setRoadmap] = useState(initialRoadmap || null);
  const [generating, setGenerating] = useState(false);

  useEffect(() => {
    if (initialRoadmap && Array.isArray(initialRoadmap) && initialRoadmap.length > 0) {
      setRoadmap(initialRoadmap);
    } else if (companyName) {
      api.get(`/company/${encodeURIComponent(companyName)}/roadmap`)
        .then(res => {
          const r = res.data?.data?.roadmap;
          if (r && Array.isArray(r) && r.length > 0) {
            setRoadmap(r);
          }
        })
        .catch(() => {
          // Silent fallback
        });
    }
  }, [initialRoadmap, companyName]);

  const generate = async () => {
    setGenerating(true);
    try {
      const url = companyName ? `/company/${encodeURIComponent(companyName)}/roadmap` : "/company/roadmap";
      const res = await api.post(url, {
        companyId,
        timeframeDays: timeframe,
        studentLevel,
        regenerate: true
      });
      const r = res.data?.data?.roadmap;
      if (r) {
        setRoadmap(r);
      }
    } catch (error) {
      console.error("Failed to generate roadmap", error);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-surface p-6 sm:p-8 rounded-2xl shadow-xs border border-border">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
          <div>
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20 uppercase tracking-wider mb-2">
              <Sparkles className="w-3 h-3" />
              <span>AI Study Planner</span>
            </div>
            <h3 className="text-xl font-bold text-text-primary flex items-center gap-2 font-display">
              <Compass className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>Personalized {companyName || "Company"} Roadmap</span>
            </h3>
            <p className="text-xs text-text-secondary mt-1">
              Curated phase milestones calibrated for {companyName || "recruiter"} recruitment benchmarks.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 items-center">
            <select
              value={timeframe}
              onChange={e => setTimeframe(Number(e.target.value))}
              className="py-2 px-3 rounded-xl border border-border bg-surface-2 text-text-primary text-xs font-mono font-medium focus:outline-none focus:ring-2 focus:ring-primary-500 cursor-pointer"
            >
              <option value={30}>30 Days Plan</option>
              <option value={60}>60 Days Plan</option>
              <option value={90}>90 Days Plan</option>
            </select>

            <select
              value={studentLevel}
              onChange={e => setStudentLevel(e.target.value)}
              className="py-2 px-3 rounded-xl border border-border bg-surface-2 text-text-primary text-xs font-mono font-medium focus:outline-none focus:ring-2 focus:ring-primary-500 cursor-pointer"
            >
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>

            <Button
              variant="primary"
              size="sm"
              onClick={generate}
              disabled={generating}
              isLoading={generating}
              leftIcon={!generating && <Sparkles className="w-3.5 h-3.5" />}
              className="text-xs"
            >
              {generating ? "Generating..." : "Generate Dynamic Plan"}
            </Button>
          </div>
        </div>

        {generating && (
          <div className="text-center py-16 text-text-muted space-y-3">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-primary-500" />
            <p className="text-xs font-mono">Synthesizing candidate profile with {companyName} recruitment history...</p>
          </div>
        )}

        {!generating && roadmap && roadmap.length > 0 && (
          <div className="space-y-6 relative before:absolute before:inset-0 before:left-4 before:h-full before:w-0.5 before:bg-border">
            {roadmap.map((phase, idx) => (
              <div key={idx} className="relative pl-10 group">
                {/* Circle marker */}
                <div className="absolute left-1.5 top-1.5 -translate-x-1/2 w-7 h-7 rounded-full border-2 border-surface bg-primary-600 text-white font-mono font-bold text-xs flex items-center justify-center shadow-xs">
                  {idx + 1}
                </div>

                <div className="p-5 rounded-xl border border-border bg-surface-2/40 hover:bg-surface-2/70 transition-colors space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <span className="text-[10px] font-mono font-bold text-primary-600 dark:text-primary-400 uppercase tracking-wider">
                        {phase.week || `Phase ${idx + 1}`}
                      </span>
                      <h4 className="text-base font-bold text-text-primary font-display mt-0.5">
                        {phase.title || phase.phase || `Sprint ${idx + 1}`}
                      </h4>
                    </div>
                    {phase.estimatedHours && (
                      <span className="text-[11px] font-mono text-text-muted bg-surface px-2.5 py-1 rounded-md border border-border self-start sm:self-auto">
                        ~{phase.estimatedHours} hrs
                      </span>
                    )}
                  </div>

                  {phase.description && (
                    <p className="text-xs text-text-secondary leading-relaxed">
                      {phase.description}
                    </p>
                  )}

                  {/* Tasks / Topics Checklist */}
                  {phase.topics && phase.topics.length > 0 && (
                    <div className="space-y-1.5 pt-2 border-t border-border/60">
                      <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider block">
                        Focus Areas & Topics
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {phase.topics.map((top, tIdx) => (
                          <span key={tIdx} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-surface border border-border text-[11px] font-mono text-text-primary">
                            <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                            <span>{top}</span>
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {phase.actionItems && phase.actionItems.length > 0 && (
                    <div className="space-y-1 pt-2 border-t border-border/60">
                      <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider block">
                        Recommended Action Items
                      </span>
                      <ul className="space-y-1 text-xs text-text-secondary">
                        {phase.actionItems.map((item, aIdx) => (
                          <li key={aIdx} className="flex items-start gap-2">
                            <ArrowRight className="w-3 h-3 text-primary-500 mt-1 shrink-0" />
                            <span>{item}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {!generating && (!roadmap || roadmap.length === 0) && (
          <div className="text-center py-12 text-text-muted space-y-2 border border-dashed border-border rounded-xl">
            <Target className="w-8 h-8 text-text-muted mx-auto" />
            <p className="text-xs font-medium text-text-primary">No customized roadmap generated yet.</p>
            <p className="text-[11px] text-text-secondary max-w-sm mx-auto">
              Select your available timeline and self-assessed preparation level, then click "Generate Dynamic Plan".
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
