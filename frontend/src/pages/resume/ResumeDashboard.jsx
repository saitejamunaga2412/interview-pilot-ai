import React from 'react';
import { Container } from '../../components/layout';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import {
  FileText, FileUp, Sparkles, CheckCircle2, AlertTriangle,
  FileSearch, HelpCircle, ArrowRight, Code2, BookOpen,
  MessageSquare, ShieldCheck, History, ExternalLink, Trash2
} from 'lucide-react';

export default function ResumeDashboard({ dataHook }) {
  const { resumeData, uploadedAt, atsAnalysis, atsHistory, navigateTo, deleteResume } = dataHook;
  const hasResume = !!resumeData;
  const hasAts = !!atsAnalysis;

  const analysis = atsAnalysis?.analysis || null;
  const overallScore = atsAnalysis?.overallScore ?? analysis?.overall_score ?? null;
  const keywordScore = analysis?.category_scores?.keyword_match ?? null;
  const detectedKeywords = analysis?.detected_keywords || resumeData?.skills || [];
  const missingKeywords = analysis?.missing_keywords || [];
  const topIssues = analysis?.issues || [];

  return (
    <Container className="py-6 space-y-6">

      {/* Header section with view tabs */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-primary-500/10 border border-primary-500/20 text-primary-500 dark:text-primary-400 text-xs font-mono font-semibold mb-1.5">
            <Sparkles className="w-3.5 h-3.5" />
            <span>PLACEMENT OPERATING SYSTEM • RESUME ENGINE</span>
          </div>
          <h1 className="text-2xl font-bold text-text-primary tracking-tight font-display">
            Resume & Career Readiness
          </h1>
          <p className="text-text-secondary text-xs sm:text-sm mt-0.5">
            Manage your resume, verify ATS keyword compatibility, and bridge skill gaps with targeted practice.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {hasResume && (
            <Button
              variant="primary"
              onClick={() => window.location.href = `/interview?role=${encodeURIComponent(atsAnalysis?.targetRole || "Software Engineer")}&mode=resume&fromResume=true`}
              leftIcon={<Sparkles className="w-4 h-4 text-cyan-300" />}
              className="cursor-pointer shadow-md shadow-primary-500/20 text-xs font-bold"
            >
              Practice Interview
            </Button>
          )}
          <Button
            variant="outline"
            onClick={() => navigateTo('ats')}
            leftIcon={<FileSearch className="w-4 h-4 text-primary-500 dark:text-primary-400" />}
            className="cursor-pointer text-xs"
          >
            ATS Scanner
          </Button>
          <Button
            variant={hasResume ? "outline" : "primary"}
            onClick={() => navigateTo('upload')}
            leftIcon={<FileUp className="w-4 h-4" />}
            className="cursor-pointer text-xs"
          >
            {hasResume ? "Upload New Version" : "Upload Resume"}
          </Button>
        </div>
      </div>

      {/* Main Stats Cards - Truthful verified candidate metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: "ATS Compatibility",
            value: overallScore !== null ? overallScore : "--",
            suffix: overallScore !== null ? "%" : "",
            desc: overallScore !== null ? "Weighted algorithmic score" : "No scan performed",
            icon: FileText,
            color: "text-primary-500 dark:text-primary-400"
          },
          {
            label: "Keyword Alignment",
            value: keywordScore !== null ? keywordScore : "--",
            suffix: keywordScore !== null ? "%" : "",
            desc: keywordScore !== null ? "Role keyword density" : "Run scan to calibrate",
            icon: FileSearch,
            color: "text-cyan-500 dark:text-cyan-400"
          },
          {
            label: "Extracted Skills",
            value: detectedKeywords.length,
            suffix: "",
            desc: "Identified technologies",
            icon: CheckCircle2,
            color: "text-emerald-500 dark:text-emerald-400"
          },
          {
            label: "Identified Gaps",
            value: missingKeywords.length > 0 ? missingKeywords.length : (hasAts ? "0" : "--"),
            suffix: "",
            desc: "Missing role keywords",
            icon: AlertTriangle,
            color: "text-amber-500 dark:text-amber-400"
          }
        ].map((stat, i) => {
          const Icon = stat.icon;
          return (
            <div key={i} className="p-4 rounded-xl border border-border bg-surface flex flex-col justify-between h-28">
              <div className="flex justify-between items-start">
                <span className="text-[10px] font-mono text-text-muted uppercase tracking-wider">{stat.label}</span>
                <Icon className={`w-4 h-4 ${stat.color}`} />
              </div>
              <div>
                <p className="text-2xl font-extrabold font-mono text-text-primary mt-1">
                  {stat.value}{stat.suffix}
                </p>
                <p className="text-[10px] text-text-muted mt-1 leading-normal">{stat.desc}</p>
              </div>
            </div>
          );
        })}
      </div>

      {/* Main content grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Left Column: Analysis findings */}
        <div className="lg:col-span-2 space-y-4">
          {hasAts ? (
            <div className="space-y-4">
              <div className="p-5 rounded-xl border border-border bg-surface space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-bold text-text-primary uppercase tracking-wider font-mono text-primary-600 dark:text-primary-400">
                      ATS Audit Findings ({atsAnalysis.targetRole || "Software Engineer"})
                    </h3>
                    <p className="text-[11px] text-text-muted mt-0.5">
                      Evaluated on {atsAnalysis.createdAt ? new Date(atsAnalysis.createdAt).toLocaleDateString() : "Latest run"}
                    </p>
                  </div>
                  <span className="text-xs font-mono font-bold text-primary-600 dark:text-primary-400 bg-primary-500/10 px-2.5 py-1 rounded-lg border border-primary-500/20">
                    Compatibility: {overallScore}%
                  </span>
                </div>

                <div className="space-y-3">
                  {topIssues.slice(0, 3).map((issue, idx) => (
                    <div key={idx} className="space-y-1.5 bg-surface-2/60 p-4 rounded-lg border border-border text-xs">
                      <div className="flex items-center gap-2 font-semibold text-text-primary">
                        <span className={`w-2 h-2 rounded-full shrink-0 ${issue.severity === "high" ? "bg-rose-500" : "bg-amber-500"}`} />
                        <span>{issue.title}</span>
                      </div>
                      {issue.evidence && (
                        <p className="text-[11px] text-text-secondary pl-4 leading-relaxed font-mono">
                          Evidence: {issue.evidence}
                        </p>
                      )}
                      <div className="flex items-center gap-1.5 text-text-muted pt-1">
                        <HelpCircle className="w-3.5 h-3.5 shrink-0" />
                        <span className="text-[11px]">Why it matters:</span>
                      </div>
                      <p className="text-[11px] text-text-secondary pl-5 leading-relaxed">
                        {issue.why_it_matters}
                      </p>
                      <div className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400 pt-1">
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                        <span className="text-[11px] font-semibold">How to improve:</span>
                      </div>
                      <p className="text-[11px] text-emerald-700 dark:text-emerald-300 pl-5 leading-relaxed font-medium">
                        {issue.how_to_fix}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                  <Button variant="primary" onClick={() => navigateTo('ats')} size="sm" className="text-xs">
                    View Full ATS Breakdown
                  </Button>
                  <Button variant="outline" onClick={() => navigateTo('improve')} size="sm" className="text-xs">
                    Guided Resume Improve
                  </Button>
                </div>
              </div>
            </div>
          ) : hasResume ? (
            <Card className="border-border bg-surface p-6 text-center space-y-3">
              <div className="w-12 h-12 rounded-2xl bg-primary-500/10 text-primary-500 dark:text-primary-400 flex items-center justify-center mx-auto">
                <FileSearch className="w-6 h-6" />
              </div>
              <h3 className="text-base font-bold text-text-primary">Resume Document Active • ATS Scan Pending</h3>
              <p className="text-xs text-text-secondary max-w-md mx-auto">
                Your resume is uploaded and parsed. Run the ATS Compatibility Analyzer to calibrate keyword match density and formatting checks against your target engineering role.
              </p>
              <Button variant="primary" onClick={() => navigateTo('ats')} className="cursor-pointer text-xs">
                Launch ATS Scanner
              </Button>
            </Card>
          ) : (
            <Card className="border-border border-dashed bg-surface/50 min-h-[260px] flex items-center justify-center">
              <CardContent className="p-8 text-center flex flex-col items-center max-w-md space-y-3">
                <div className="w-12 h-12 bg-primary-500/10 text-primary-500 dark:text-primary-400 rounded-full flex items-center justify-center">
                  <FileText className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-text-primary">No resume on file</h3>
                <p className="text-xs text-text-secondary leading-relaxed">
                  Upload your professional PDF resume to extract technical skills, check ATS compatibility, and connect your profile to personalized practice tasks.
                </p>
                <Button variant="primary" onClick={() => navigateTo('upload')} className="mt-2 text-xs">
                  Upload Resume Now
                </Button>
              </CardContent>
            </Card>
          )}

          {/* Practice Ecosystem Bridges */}
          <div className="p-5 rounded-xl border border-border bg-surface space-y-3">
            <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider font-mono flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-primary-500 dark:text-primary-400" />
              <span>Practice Readiness Bridges</span>
            </h3>
            <p className="text-xs text-text-secondary">
              Use verified gaps from your resume to focus your preparation across the placement ecosystem.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
              <a
                href="/arena"
                className="p-3 rounded-lg border border-border bg-surface-2/40 hover:bg-surface-2 transition-colors flex flex-col justify-between space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <Code2 className="w-4 h-4 text-indigo-500 dark:text-indigo-400" />
                  <ArrowRight className="w-3.5 h-3.5 text-text-muted group-hover:translate-x-0.5 transition-transform" />
                </div>
                <div>
                  <p className="text-xs font-bold text-text-primary">Coding Arena</p>
                  <p className="text-[10px] text-text-muted mt-0.5">Practice DSA & Core Algorithms</p>
                </div>
              </a>

              <a
                href="/learning"
                className="p-3 rounded-lg border border-border bg-surface-2/40 hover:bg-surface-2 transition-colors flex flex-col justify-between space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <BookOpen className="w-4 h-4 text-emerald-500 dark:text-emerald-400" />
                  <ArrowRight className="w-3.5 h-3.5 text-text-muted group-hover:translate-x-0.5 transition-transform" />
                </div>
                <div>
                  <p className="text-xs font-bold text-text-primary">Learning Hub</p>
                  <p className="text-[10px] text-text-muted mt-0.5">Study CS Fundamentals & System Design</p>
                </div>
              </a>

              <a
                href={`/interview?role=${encodeURIComponent(atsAnalysis?.targetRole || "Software Engineer")}&mode=resume&fromResume=true`}
                className="p-3 rounded-lg border border-border bg-surface-2/40 hover:bg-surface-2 transition-colors flex flex-col justify-between space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <ShieldCheck className="w-4 h-4 text-cyan-500 dark:text-cyan-400" />
                  <ArrowRight className="w-3.5 h-3.5 text-text-muted group-hover:translate-x-0.5 transition-transform" />
                </div>
                <div>
                  <p className="text-xs font-bold text-text-primary">Mock Interview</p>
                  <p className="text-[10px] text-text-muted mt-0.5">Resume-tailored technical rounds</p>
                </div>
              </a>
            </div>
          </div>

        </div>

        {/* Right Column: Active document & tips */}
        <div className="space-y-4">

          {/* Active resume summary */}
          {hasResume ? (
            <div className="p-5 rounded-xl border border-border bg-surface space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono text-text-muted uppercase">ACTIVE DOCUMENT</span>
                <span className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-bold">
                  VERIFIED
                </span>
              </div>
              <div>
                <h4 className="text-sm font-bold text-text-primary truncate">{resumeData.name || "Candidate Resume"}</h4>
                <p className="text-[11px] text-text-muted mt-0.5">
                  Uploaded: {uploadedAt ? uploadedAt.toLocaleDateString() : "Active"}
                </p>
                {resumeData.email && (
                  <p className="text-[11px] text-text-secondary mt-0.5 font-mono truncate">{resumeData.email}</p>
                )}
              </div>

              <div className="pt-2 border-t border-border flex items-center justify-between gap-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => navigateTo('analysis')}
                  className="text-xs text-primary-600 dark:text-primary-400 p-0"
                >
                  View Details →
                </Button>
                <button
                  onClick={() => {
                    if (window.confirm("Are you sure you want to delete your active resume? This will clear extracted data.")) {
                      deleteResume();
                    }
                  }}
                  className="text-[11px] text-rose-500 hover:text-rose-600 flex items-center gap-1 font-medium transition cursor-pointer"
                  title="Delete active resume"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Delete</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="p-5 rounded-xl border border-border bg-surface text-center space-y-2">
              <FileUp className="w-8 h-8 text-text-muted mx-auto" />
              <p className="text-xs font-semibold text-text-primary">No resume active</p>
              <p className="text-[11px] text-text-muted">Upload a PDF file (up to 5MB).</p>
            </div>
          )}

          {/* Educational ATS Guidelines Card (Theme Adaptive) */}
          <div className="p-5 rounded-xl border border-border bg-surface-2/60 space-y-2.5">
            <h4 className="text-xs font-bold text-text-primary flex items-center gap-2 font-display">
              <Sparkles className="text-amber-500 dark:text-amber-400 w-4 h-4 shrink-0" />
              <span>ATS Integrity Principles</span>
            </h4>
            <p className="text-[11px] text-text-secondary leading-relaxed">
              Standard corporate screeners look for clear section headers (Skills, Education, Projects, Experience) and action-verb metric statements.
            </p>
            <p className="text-[10px] text-text-muted italic border-t border-border/70 pt-2">
              Disclaimer: The InterviewPilot AI ATS score is an objective evaluation simulation and does not guarantee employer shortlisting.
            </p>
          </div>

        </div>

      </div>

    </Container>
  );
}
