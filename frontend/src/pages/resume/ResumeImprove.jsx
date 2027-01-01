import React, { useState, useEffect, useCallback } from 'react';
import { Container } from '../../components/layout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { EmptyState, LoadingState, ErrorState } from '../../components/ui/States';
import API from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import {
  ChevronLeft, Sparkles, Check, X, Edit3, Download, History,
  RotateCcw, AlertCircle, FileText, ShieldCheck, Layers, Eye, RefreshCw
} from 'lucide-react';

export default function ResumeImprove({ dataHook }) {
  const { user } = useAuth();
  const { resumeData, loading, resumeError, fetchResume, navigateTo } = dataHook;

  const [targetRole, setTargetRole] = useState(user?.career?.targetRole || 'Software Engineer');
  const [additionalContext, setAdditionalContext] = useState('');
  const [generating, setGenerating] = useState(false);
  const [applying, setApplying] = useState(false);
  const [plan, setPlan] = useState(null);
  const [decisions, setDecisions] = useState({}); // id -> { action: 'pending'|'accepted'|'edited'|'rejected', finalText }
  const [editingId, setEditingId] = useState(null);
  const [versions, setVersions] = useState([]);
  const [versionLabel, setVersionLabel] = useState('');
  const [template, setTemplate] = useState('classic');
  const [showPreview, setShowPreview] = useState(false);
  const [regeneratingSec, setRegeneratingSec] = useState(null);
  const [statusMsg, setStatusMsg] = useState(null);

  const loadVersions = useCallback(async () => {
    try {
      const res = await API.get('/resume/versions');
      setVersions(res.data?.data || []);
    } catch {
      // silent
    }
  }, []);

  useEffect(() => {
    loadVersions();
  }, [loadVersions]);

  if (loading && !resumeData) {
    return (
      <Container className="py-12">
        <LoadingState text="Loading resume improvement studio..." />
      </Container>
    );
  }

  if (resumeError && !resumeData) {
    return (
      <Container className="py-12">
        <ErrorState
          title="Could Not Load Resume"
          message={resumeError}
          onRetry={fetchResume}
        />
      </Container>
    );
  }

  if (!resumeData) {
    return (
      <Container className="py-12">
        <EmptyState
          icon={FileText}
          title="Upload a Resume First"
          description="Upload your existing PDF or DOCX resume to unlock evidence-based AI improvement and versioned updates."
          action={<Button onClick={() => navigateTo('upload')} size="sm">Upload Resume</Button>}
        />
      </Container>
    );
  }

  const handleGenerate = async (markAllForReview = false) => {
    try {
      setGenerating(true);
      setStatusMsg(null);
      const res = await API.post('/resume/improve/suggest', {
        targetRole,
        additionalContext
      });
      const data = res.data?.data;
      setPlan(data);
      const initDecisions = {};
      (data?.suggestions || []).forEach(s => {
        initDecisions[s.id] = {
          action: markAllForReview ? 'accepted' : 'pending',
          finalText: s.suggestedText || ''
        };
      });
      setDecisions(initDecisions);
      if (markAllForReview) {
        setStatusMsg({
          type: 'success',
          text: 'All reviewable issues staged for inspection. Review side-by-side cards below and click Save Approved as New Version when ready.'
        });
      }
    } catch (err) {
      setStatusMsg({
        type: 'error',
        text: err?.response?.data?.detail?.message || 'Failed to generate improvement suggestions.'
      });
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerateSection = async (sug) => {
    try {
      setRegeneratingSec(sug.id);
      const res = await API.post('/resume/improve/suggest', {
        targetRole,
        additionalContext,
        section: sug.section
      });
      const updatedList = res.data?.data?.suggestions || [];
      const replacement = updatedList.find(item => item.section === sug.section && item.fieldLabel === sug.fieldLabel) || updatedList[0];
      if (replacement) {
        setPlan(prev => ({
          ...prev,
          suggestions: (prev?.suggestions || []).map(item => item.id === sug.id ? { ...replacement, id: sug.id } : item)
        }));
        setDecisions(prev => ({
          ...prev,
          [sug.id]: { action: 'pending', finalText: replacement.suggestedText || '' }
        }));
      }
    } catch {
      setStatusMsg({ type: 'error', text: `Could not regenerate ${sug.fieldLabel}.` });
    } finally {
      setRegeneratingSec(null);
    }
  };

  const setDecision = (id, action, textOverride) => {
    setDecisions(prev => ({
      ...prev,
      [id]: {
        action,
        finalText: textOverride !== undefined ? textOverride : (prev[id]?.finalText || '')
      }
    }));
    if (action !== 'edited') setEditingId(null);
  };

  const approvedCount = Object.values(decisions).filter(d => d.action === 'accepted' || d.action === 'edited').length;

  const handleApplyVersion = async () => {
    if (!plan?.suggestions?.length || approvedCount === 0) return;
    try {
      setApplying(true);
      setStatusMsg(null);
      const approvedSuggestions = plan.suggestions.map(s => ({
        id: s.id,
        section: s.section,
        fieldLabel: s.fieldLabel,
        action: decisions[s.id]?.action || 'rejected',
        finalText: decisions[s.id]?.finalText || s.suggestedText
      }));

      const res = await API.post('/resume/improve/apply', {
        approvedSuggestions,
        label: versionLabel.trim() || undefined
      });
      const createdVer = res.data?.data;
      setStatusMsg({
        type: 'success',
        text: `Saved "${createdVer?.label || 'New Version'}" without overwriting your original uploaded resume.`
      });
      setVersionLabel('');
      await Promise.all([fetchResume(), loadVersions()]);
    } catch (err) {
      setStatusMsg({
        type: 'error',
        text: err?.response?.data?.detail?.message || 'Could not save new version.'
      });
    } finally {
      setApplying(false);
    }
  };

  const handleRestore = async (versionId) => {
    try {
      setStatusMsg(null);
      const res = await API.post(`/resume/versions/${versionId}/restore`);
      setStatusMsg({
        type: 'success',
        text: `Restored ${res.data?.data?.label || 'selected version'}.`
      });
      await fetchResume();
    } catch (err) {
      setStatusMsg({
        type: 'error',
        text: err?.response?.data?.detail?.message || 'Failed to restore version.'
      });
    }
  };

  const handleExport = async (fmt, versionId = null) => {
    try {
      const params = new URLSearchParams({ format: fmt, template });
      if (versionId) params.set('versionId', versionId);
      const url = `/resume/export?${params.toString()}`;
      const res = await API.get(url, { responseType: 'blob' });
      const blobUrl = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = blobUrl;
      link.setAttribute('download', `resume_${template}.${fmt}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(blobUrl);
    } catch {
      setStatusMsg({ type: 'error', text: `Failed to export ${fmt.toUpperCase()} resume.` });
    }
  };

  return (
    <Container className="py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div className="flex items-center gap-3">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigateTo("dashboard")}
            leftIcon={<ChevronLeft className="w-4 h-4" />}
          >
            Dashboard
          </Button>
          <div className="h-4 w-px bg-border hidden sm:block" />
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-text-primary tracking-tight font-display">
              AI Resume Improvement &amp; Guided Update
            </h1>
            <p className="text-text-secondary text-xs mt-0.5">
              Connect verified skills, saved projects, and real achievements. Review every edit side-by-side before saving a new version.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={template}
            onChange={(e) => setTemplate(e.target.value)}
            aria-label="Resume export template"
            className="rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-text-primary"
          >
            <option value="classic">Classic ATS Template</option>
            <option value="modern">Modern Executive Template</option>
          </select>
          <Button variant="outline" size="sm" onClick={() => setShowPreview(prev => !prev)} leftIcon={<Eye className="w-3.5 h-3.5" />} className="text-xs">
            {showPreview ? 'Hide Preview' : 'Preview Resume'}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleExport('pdf')} leftIcon={<Download className="w-3.5 h-3.5" />} className="text-xs">
            Export PDF
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleExport('docx')} leftIcon={<Download className="w-3.5 h-3.5" />} className="text-xs">
            Export DOCX
          </Button>
        </div>
      </div>

      {/* Zero-fabrication banner */}
      <div className="p-4 rounded-xl border border-emerald-500/25 bg-emerald-500/8 text-xs text-text-secondary flex items-start gap-3">
        <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold text-text-primary">Evidence-Only Safeguard Active</p>
          <p className="text-[11px] mt-0.5">
            InterviewPilot AI will never invent experience, projects, metrics, or certifications, and never overwrites your original resume. Only suggestions you explicitly accept or edit are saved to a new version.
          </p>
        </div>
      </div>

      {statusMsg && (
        <div className={`p-3.5 rounded-xl border text-xs font-medium ${
          statusMsg.type === 'success'
            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-300'
            : 'bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-300'
        }`}>
          {statusMsg.text}
        </div>
      )}

      {/* Generator Controls */}
      <Card className="border border-border bg-surface shadow-sm">
        <CardHeader className="bg-surface-2/50 border-b border-border p-4">
          <CardTitle className="text-sm font-bold text-text-primary flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-primary-600 dark:text-primary-400" />
            Configure Guided Improvement
          </CardTitle>
        </CardHeader>
        <CardContent className="p-5 space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block font-semibold text-text-secondary mb-1">Target Role</label>
              <input
                type="text"
                value={targetRole}
                onChange={e => setTargetRole(e.target.value)}
                placeholder="e.g. Software Engineer"
                className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
              />
            </div>
            <div>
              <label className="block font-semibold text-text-secondary mb-1">
                Provide Missing Real Contribution / Metrics (Optional)
              </label>
              <input
                type="text"
                value={additionalContext}
                onChange={e => setAdditionalContext(e.target.value)}
                placeholder="e.g. Built FastAPI auth & caching for 500 users in capstone project"
                className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-[11px] text-text-muted">
              Uses verified profile skills, saved portfolio projects, certifications, and learning progress.
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => handleGenerate(true)} isLoading={generating}>
                Fix All Reviewable Issues
              </Button>
              <Button variant="primary" size="sm" onClick={() => handleGenerate(false)} isLoading={generating} leftIcon={<Sparkles className="w-3.5 h-3.5" />}>
                Generate Guided Suggestions
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Live Complete Resume Builder Preview */}
      {showPreview && (
        <Card className={`border bg-surface shadow-sm ${template === 'modern' ? 'border-primary-500/40' : 'border-border'}`}>
          <CardHeader className="bg-surface-2/60 border-b border-border p-4 flex flex-row items-center justify-between">
            <CardTitle className="text-sm font-bold text-text-primary">
              Complete Resume Preview ({template === 'modern' ? 'Modern Executive' : 'Classic ATS'})
            </CardTitle>
            <span className="text-[11px] text-text-muted">Reflects current resume + approved edits</span>
          </CardHeader>
          <CardContent className="p-6 space-y-4 text-xs">
            <div className={template === 'modern' ? 'border-b-2 border-primary-500 pb-3' : 'border-b border-border pb-3'}>
              <h2 className="text-xl font-bold text-text-primary">{resumeData.name || user?.name || 'Candidate Resume'}</h2>
              <p className="text-text-secondary mt-1">
                {[resumeData.location, resumeData.email, resumeData.phone, resumeData.linkedin, resumeData.github].filter(Boolean).join(' | ')}
              </p>
            </div>
            {(decisions['sug_summary']?.action === 'accepted' || decisions['sug_summary']?.action === 'edited'
              ? decisions['sug_summary']?.finalText
              : resumeData.summary) && (
              <div>
                <h3 className="font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-1">Professional Summary</h3>
                <p className="text-text-primary leading-relaxed">
                  {decisions['sug_summary']?.action === 'accepted' || decisions['sug_summary']?.action === 'edited'
                    ? decisions['sug_summary'].finalText
                    : resumeData.summary}
                </p>
              </div>
            )}
            {(decisions['sug_skills']?.action === 'accepted' || decisions['sug_skills']?.action === 'edited'
              ? decisions['sug_skills']?.finalText
              : (Array.isArray(resumeData.skills) ? resumeData.skills.filter(Boolean).map(s => typeof s === 'string' ? s : (s.name || '')).join(', ') : '')) && (
              <div>
                <h3 className="font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-1">Technical Skills</h3>
                <p className="text-text-primary">
                  {decisions['sug_skills']?.action === 'accepted' || decisions['sug_skills']?.action === 'edited'
                    ? decisions['sug_skills'].finalText
                    : (Array.isArray(resumeData.skills) ? resumeData.skills.filter(Boolean).map(s => typeof s === 'string' ? s : (s.name || '')).join(', ') : '')}
                </p>
              </div>
            )}
            {Array.isArray(resumeData.projects) && resumeData.projects.filter(Boolean).length > 0 && (
              <div>
                <h3 className="font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-1">Projects</h3>
                <ul className="space-y-1.5">
                  {resumeData.projects.filter(Boolean).map((p, idx) => (
                    <li key={idx} className="text-text-primary">
                      <strong>{typeof p === 'string' ? p : (p?.title || `Project ${idx + 1}`)}</strong>{typeof p === 'object' && p?.description ? `: ${p.description}` : ''}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {Array.isArray(resumeData.education) && resumeData.education.filter(Boolean).length > 0 && (
              <div>
                <h3 className="font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 mb-1">Education</h3>
                <ul className="space-y-1 text-text-primary">
                  {resumeData.education.filter(Boolean).map((edu, idx) => (
                    <li key={idx}>{typeof edu === 'string' ? edu : [edu?.degree, edu?.institution].filter(Boolean).join(' - ') || 'Degree'}</li>
                  ))}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Missing Info Prompts */}
      {plan?.missingInfoQuestions?.length > 0 && (
        <Card className="border border-amber-500/30 bg-amber-500/8">
          <CardContent className="p-4 space-y-2 text-xs">
            <div className="font-bold text-amber-700 dark:text-amber-300 flex items-center gap-1.5">
              <AlertCircle className="w-4 h-4" />
              Information Needed From You (We Do Not Guess Missing Details)
            </div>
            <ul className="list-disc pl-5 space-y-1 text-text-secondary">
              {plan.missingInfoQuestions.map((q, idx) => <li key={idx}>{q}</li>)}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Side-by-Side Suggestions */}
      {plan?.suggestions?.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h2 className="text-base font-bold text-text-primary flex items-center gap-2">
              <Layers className="w-4 h-4 text-primary-600 dark:text-primary-400" />
              Side-by-Side Review ({approvedCount} approved)
            </h2>
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={versionLabel}
                onChange={e => setVersionLabel(e.target.value)}
                placeholder="Optional version label..."
                className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-text-primary"
              />
              <Button
                variant="primary"
                size="sm"
                onClick={handleApplyVersion}
                isLoading={applying}
                disabled={approvedCount === 0}
              >
                Save Approved as New Version ({approvedCount})
              </Button>
            </div>
          </div>

          {plan.suggestions.map(sug => {
            const state = decisions[sug.id] || { action: 'pending', finalText: sug.suggestedText };
            const isEditing = editingId === sug.id;
            return (
              <Card key={sug.id} className={`border bg-surface shadow-sm ${
                state.action === 'accepted' || state.action === 'edited'
                  ? 'border-emerald-500/40'
                  : state.action === 'rejected'
                  ? 'border-border opacity-65'
                  : 'border-border'
              }`}>
                <CardHeader className="bg-surface-2/60 border-b border-border p-4 flex flex-row items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-sm font-bold text-text-primary">{sug.fieldLabel}</CardTitle>
                    <p className="text-[11px] text-text-secondary mt-0.5">{sug.reason}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                    <Button
                      size="xs"
                      variant="ghost"
                      isLoading={regeneratingSec === sug.id}
                      onClick={() => handleRegenerateSection(sug)}
                      leftIcon={<RefreshCw className="w-3 h-3" />}
                    >
                      Regenerate
                    </Button>
                    <Button
                      size="xs"
                      variant={state.action === 'accepted' ? 'success' : 'secondary'}
                      onClick={() => setDecision(sug.id, 'accepted', state.finalText)}
                      leftIcon={<Check className="w-3 h-3" />}
                    >
                      Accept
                    </Button>
                    <Button
                      size="xs"
                      variant={isEditing || state.action === 'edited' ? 'primary' : 'secondary'}
                      onClick={() => {
                        setEditingId(sug.id);
                        setDecision(sug.id, 'edited', state.finalText);
                      }}
                      leftIcon={<Edit3 className="w-3 h-3" />}
                    >
                      Edit
                    </Button>
                    <Button
                      size="xs"
                      variant={state.action === 'rejected' ? 'danger' : 'ghost'}
                      onClick={() => setDecision(sug.id, 'rejected')}
                      leftIcon={<X className="w-3 h-3" />}
                    >
                      Reject
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="p-4 space-y-3 text-xs">
                  {(sug.detectedIssue || sug.whyItMatters) && (
                    <div className="p-3 rounded-xl bg-amber-500/8 border border-amber-500/25 space-y-1">
                      {sug.detectedIssue && (
                        <p className="text-amber-800 dark:text-amber-300 font-semibold">
                          Detected Issue: {sug.detectedIssue}
                        </p>
                      )}
                      {sug.whyItMatters && (
                        <p className="text-text-secondary">
                          Why It Needs Improvement: {sug.whyItMatters}
                        </p>
                      )}
                    </div>
                  )}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-3 rounded-xl bg-surface-2 border border-border">
                      <span className="text-[10px] font-mono font-bold uppercase text-text-muted block mb-1">
                        Original Content
                      </span>
                      <p className="text-text-secondary whitespace-pre-wrap leading-relaxed">{sug.originalText}</p>
                    </div>
                    <div className="p-3 rounded-xl bg-primary-500/5 border border-primary-500/25">
                      <span className="text-[10px] font-mono font-bold uppercase text-primary-700 dark:text-primary-400 block mb-1">
                        {state.action === 'edited' ? 'Your Edited Version' : 'Evidence-Based Suggestion'}
                      </span>
                      {isEditing ? (
                        <textarea
                          rows={4}
                          value={state.finalText}
                          onChange={e => setDecision(sug.id, 'edited', e.target.value)}
                          className="w-full rounded-lg border border-border bg-surface p-2 text-text-primary text-xs"
                        />
                      ) : (
                        <p className="text-text-primary whitespace-pre-wrap leading-relaxed">{state.finalText}</p>
                      )}
                    </div>
                  </div>
                  {(sug.missingInfoPrompt || sug.evidenceUsed?.length > 0) && (
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px]">
                      {sug.evidenceUsed?.length > 0 && (
                        <span className="text-text-muted font-mono">
                          Evidence: {sug.evidenceUsed.join(', ')}
                        </span>
                      )}
                      {sug.missingInfoPrompt && (
                        <span className="text-amber-700 dark:text-amber-400 font-medium">
                          Tip: {sug.missingInfoPrompt}
                        </span>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Version History */}
      <Card className="border border-border bg-surface shadow-sm">
        <CardHeader className="bg-surface-2/50 border-b border-border p-4">
          <CardTitle className="text-sm font-bold text-text-primary flex items-center gap-2">
            <History className="w-4 h-4 text-primary-600 dark:text-primary-400" />
            Resume Version History ({versions.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4">
          {versions.length === 0 ? (
            <p className="text-xs text-text-muted">
              No saved improvement versions yet. When you apply approved suggestions, your original uploaded resume is preserved as Version 1.
            </p>
          ) : (
            <div className="space-y-2.5">
              {versions.map(v => (
                <div key={v._id} className="p-3 rounded-xl bg-surface-2 border border-border flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-text-primary">v{v.versionNumber}: {v.label}</span>
                      {v.isOriginal && (
                        <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 text-[10px] font-mono font-bold">
                          ORIGINAL PRESERVED
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-text-muted mt-0.5">
                      {v.createdAt ? new Date(v.createdAt).toLocaleString() : ''} &middot; {v.appliedChanges?.length || 0} change(s)
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button size="xs" variant="secondary" onClick={() => handleExport('pdf', v._id)} leftIcon={<Download className="w-3 h-3" />}>
                      PDF
                    </Button>
                    <Button size="xs" variant="secondary" onClick={() => handleExport('docx', v._id)} leftIcon={<Download className="w-3 h-3" />}>
                      DOCX
                    </Button>
                    <Button size="xs" variant="outline" onClick={() => handleRestore(v._id)} leftIcon={<RotateCcw className="w-3 h-3" />}>
                      Restore
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </Container>
  );
}
