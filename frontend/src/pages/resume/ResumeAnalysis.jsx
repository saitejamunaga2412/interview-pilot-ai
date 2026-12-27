import React, { useState, useEffect } from 'react';
import { Container, Grid } from '../../components/layout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { EmptyState, LoadingState, ErrorState } from '../../components/ui/States';
import {
  ChevronLeft, User, GraduationCap, Briefcase, Code,
  FileText, ExternalLink, Info, Trash2, FileSearch, Sparkles,
  CheckCircle2, AlertTriangle, Edit3, Save, X, Award, BookOpen
} from 'lucide-react';

const STATUS_BADGES = {
  FOUND: { label: 'FOUND', cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30' },
  PARTIALLY_FOUND: { label: 'PARTIALLY FOUND', cls: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30' },
  NOT_FOUND_IN_DOCUMENT: { label: 'NOT FOUND IN DOCUMENT', cls: 'bg-surface-2 text-text-muted border-border' },
  EXTRACTION_OR_VERIFICATION_FAILED: { label: 'EXTRACTION FAILED', cls: 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30' }
};

function FieldStatusTag({ status }) {
  const cfg = STATUS_BADGES[status] || STATUS_BADGES.NOT_FOUND_IN_DOCUMENT;
  return (
    <span className={`px-2 py-0.5 rounded border text-[10px] font-mono font-bold ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

const toDisplayString = (val) => {
  if (val === null || val === undefined) return '';
  if (typeof val === 'string') return val;
  if (typeof val === 'number' || typeof val === 'boolean') return String(val);
  if (typeof val === 'object') {
    const parts = [val.title || val.name || val.degree || val.role, val.company || val.institution || val.issuer, val.duration || val.year, val.description].filter(Boolean);
    return parts.join(' — ') || JSON.stringify(val);
  }
  return String(val);
};

const toSafeArray = (val) => {
  if (Array.isArray(val)) return val.filter(v => v !== null && v !== undefined && toDisplayString(v).trim() !== '');
  if (typeof val === 'string' && val.trim()) return [val.trim()];
  return [];
};

export default function ResumeAnalysis({ dataHook }) {
  const { resumeData, loading, resumeError, fetchResume, verifyResumeFields, deleteResume, navigateTo } = dataHook;
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [saving, setSaving] = useState(false);
  const [editForm, setEditForm] = useState({
    name: '',
    email: '',
    phone: '',
    linkedin: '',
    github: '',
    summary: '',
    skillsText: '',
    educationText: '',
    certificationsText: ''
  });

  useEffect(() => {
    if (resumeData) {
      setEditForm({
        name: toDisplayString(resumeData.name),
        email: toDisplayString(resumeData.email),
        phone: toDisplayString(resumeData.phone),
        linkedin: toDisplayString(resumeData.linkedin),
        github: toDisplayString(resumeData.github),
        summary: toDisplayString(resumeData.summary),
        skillsText: toSafeArray(resumeData.skills).map(toDisplayString).join(', '),
        educationText: toSafeArray(resumeData.education).map(toDisplayString).join('\n'),
        certificationsText: toSafeArray(resumeData.certifications || resumeData.certificates).map(toDisplayString).join('\n')
      });
    }
  }, [resumeData]);

  if (loading && !resumeData) {
    return (
      <Container className="py-12">
        <LoadingState text="Loading extracted resume data..." />
      </Container>
    );
  }

  if (resumeError && !resumeData) {
    return (
      <Container className="py-12">
        <ErrorState
          title="Could Not Load Resume Data"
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
          title="No Extracted Resume Data"
          description="Upload a PDF or DOCX resume to view extracted skills, evidence, and section completeness."
          action={<Button onClick={() => navigateTo('upload')} size="sm">Upload Resume</Button>}
        />
      </Container>
    );
  }

  const fieldStatuses = resumeData.fieldStatuses && typeof resumeData.fieldStatuses === 'object' ? resumeData.fieldStatuses : {};
  const categorizedSkills = resumeData.categorizedSkills && typeof resumeData.categorizedSkills === 'object' ? resumeData.categorizedSkills : {};
  const nonEmptyCategories = Object.entries(categorizedSkills).filter(([, list]) => Array.isArray(list) && list.length > 0);
  const skillEvidence = Array.isArray(resumeData.skillEvidence) ? resumeData.skillEvidence.filter(Boolean) : [];
  const inferredSkills = Array.isArray(resumeData.inferredSkills) ? resumeData.inferredSkills.filter(Boolean) : [];
  const certifications = toSafeArray(resumeData.certifications || resumeData.certificates);
  const achievements = toSafeArray(resumeData.achievements);
  const publications = toSafeArray(resumeData.publications);
  const workExp = toSafeArray(resumeData.workExperience);
  const internships = toSafeArray(resumeData.internships);
  const fallbackExp = workExp.length === 0 && internships.length === 0 ? toSafeArray(resumeData.experience) : [];
  const safeSkills = toSafeArray(resumeData.skills).map(toDisplayString);
  const safeProjects = Array.isArray(resumeData.projects) ? resumeData.projects.filter(Boolean) : [];
  const safeEducation = toSafeArray(resumeData.education);

  const handleSaveVerification = async (e) => {
    e?.preventDefault();
    try {
      setSaving(true);
      await verifyResumeFields({
        name: editForm.name,
        email: editForm.email,
        phone: editForm.phone,
        linkedin: editForm.linkedin,
        github: editForm.github,
        summary: editForm.summary,
        skills: editForm.skillsText.split(',').map(s => s.trim()).filter(Boolean),
        education: editForm.educationText.split('\n').map(s => s.trim()).filter(Boolean),
        certifications: editForm.certificationsText.split('\n').map(s => s.trim()).filter(Boolean),
      });
      setEditMode(false);
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmInferred = async (skillName) => {
    await verifyResumeFields({ confirmInferredSkills: [skillName] });
  };

  return (
    <Container className="py-8 space-y-6">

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
              Extracted Resume Data &amp; Verification
            </h1>
            <p className="text-text-secondary text-xs mt-0.5">
              Review evidence-backed extraction across sections, verify skills, or correct fields before running AI improvement.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setEditMode(prev => !prev)}
            leftIcon={editMode ? <X className="w-4 h-4" /> : <Edit3 className="w-4 h-4" />}
            className="text-xs"
          >
            {editMode ? 'Cancel Edit' : 'Review & Edit Fields'}
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigateTo('improve')}
            leftIcon={<Sparkles className="w-4 h-4" />}
            className="text-xs"
          >
            Improve Resume with AI
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigateTo('ats')}
            leftIcon={<FileSearch className="w-4 h-4" />}
            className="text-xs"
          >
            Run ATS Scan
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirmDelete(true)}
            leftIcon={<Trash2 className="w-4 h-4 text-rose-500" />}
            className="text-xs text-rose-600 dark:text-rose-400 border-rose-500/25 hover:bg-rose-500/10"
          >
            Delete
          </Button>
        </div>
      </div>

      {/* Confirmation Dialog for Deletion */}
      {confirmDelete && (
        <div className="p-4 rounded-xl border border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300 text-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 animate-fade-in">
          <div>
            <p className="font-bold text-rose-700 dark:text-rose-300">Confirm Resume Deletion</p>
            <p className="text-[11px] mt-0.5">
              This will remove your uploaded document and clear extracted skills from your profile.
            </p>
          </div>
          <div className="flex items-center gap-2 self-end sm:self-auto">
            <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(false)} className="text-xs">
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                setConfirmDelete(false);
                deleteResume();
              }}
              className="text-xs bg-rose-600 hover:bg-rose-500 text-white"
            >
              Confirm Delete
            </Button>
          </div>
        </div>
      )}

      {/* Extraction Diagnostics & 4-State Field Completeness Matrix */}
      <Card className="border border-border bg-surface shadow-sm">
        <CardHeader className="bg-surface-2/60 border-b border-border p-4 flex flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
            <Info className="w-4 h-4 text-primary-600 dark:text-primary-400" />
            Section Extraction Status
          </CardTitle>
          {resumeData.extractionDiagnostics && (
            <span className="text-[11px] font-mono text-text-muted">
              {(resumeData.extractionDiagnostics.fileType || 'pdf').toUpperCase()} &middot; {resumeData.extractionDiagnostics.pageCount || 1} page(s)
              {resumeData.extractionDiagnostics.isMultiColumn ? ' · Multi-column layout handled' : ''}
            </span>
          )}
        </CardHeader>
        <CardContent className="p-4">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
            {Object.entries(fieldStatuses).map(([fieldKey, st]) => (
              <div key={fieldKey} className="p-2.5 rounded-xl bg-surface-2 border border-border flex flex-col gap-1">
                <span className="text-[11px] font-semibold text-text-primary capitalize">
                  {fieldKey.replace(/([A-Z])/g, ' $1').trim()}
                </span>
                <div><FieldStatusTag status={st} /></div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Inline Review & Correction Form */}
      {editMode && (
        <Card className="border border-primary-500/40 bg-surface shadow-md">
          <CardHeader className="bg-primary-500/10 border-b border-primary-500/20 p-4">
            <CardTitle className="text-sm font-bold text-text-primary flex items-center gap-2">
              <Edit3 className="w-4 h-4 text-primary-600 dark:text-primary-400" />
              Review &amp; Correct Extracted Fields
            </CardTitle>
          </CardHeader>
          <CardContent className="p-5">
            <form onSubmit={handleSaveVerification} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="block font-semibold text-text-secondary mb-1">Full Name</label>
                  <input
                    type="text"
                    value={editForm.name}
                    onChange={e => setEditForm({ ...editForm, name: e.target.value })}
                    className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-text-secondary mb-1">Email</label>
                  <input
                    type="email"
                    value={editForm.email}
                    onChange={e => setEditForm({ ...editForm, email: e.target.value })}
                    className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-text-secondary mb-1">Phone</label>
                  <input
                    type="text"
                    value={editForm.phone}
                    onChange={e => setEditForm({ ...editForm, phone: e.target.value })}
                    className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                  />
                </div>
              </div>
              <div>
                <label className="block font-semibold text-text-secondary mb-1">Professional Summary</label>
                <textarea
                  rows={3}
                  value={editForm.summary}
                  onChange={e => setEditForm({ ...editForm, summary: e.target.value })}
                  className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                />
              </div>
              <div>
                <label className="block font-semibold text-text-secondary mb-1">Verified Skills (comma-separated)</label>
                <input
                  type="text"
                  value={editForm.skillsText}
                  onChange={e => setEditForm({ ...editForm, skillsText: e.target.value })}
                  className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block font-semibold text-text-secondary mb-1">Education (one per line)</label>
                  <textarea
                    rows={3}
                    value={editForm.educationText}
                    onChange={e => setEditForm({ ...editForm, educationText: e.target.value })}
                    className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-text-secondary mb-1">Certifications (one per line)</label>
                  <textarea
                    rows={3}
                    value={editForm.certificationsText}
                    onChange={e => setEditForm({ ...editForm, certificationsText: e.target.value })}
                    className="w-full rounded-lg border border-border bg-bg-base px-3 py-2 text-text-primary"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={() => setEditMode(false)}>Cancel</Button>
                <Button type="submit" variant="primary" size="sm" isLoading={saving} leftIcon={<Save className="w-3.5 h-3.5" />}>
                  Save Verified Fields
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Grid cols={2} gap="lg">
        {/* Personal & Links */}
        <Card className="border border-border bg-surface shadow-sm h-full">
          <CardHeader className="bg-surface-2/50 border-b border-border p-4 flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
              <User className="w-4 h-4 text-primary-600 dark:text-primary-400" /> Personal Details &amp; Links
            </CardTitle>
            <FieldStatusTag status={fieldStatuses.personalDetails || 'FOUND'} />
          </CardHeader>
          <CardContent className="p-5 space-y-3">
            <div className="grid grid-cols-3 gap-2 text-xs border-b border-border/70 pb-2">
              <span className="font-semibold text-text-secondary">Name</span>
              <span className="col-span-2 text-text-primary font-medium">{resumeData.name || "Not found in document"}</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs border-b border-border/70 pb-2">
              <span className="font-semibold text-text-secondary">Email</span>
              <span className="col-span-2 text-text-primary font-mono">{resumeData.email || "Not found in document"}</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-xs border-b border-border/70 pb-2">
              <span className="font-semibold text-text-secondary">Phone</span>
              <span className="col-span-2 text-text-primary font-mono">{resumeData.phone || "Not found in document"}</span>
            </div>
            {resumeData.summary && (
              <div className="text-xs border-b border-border/70 pb-2">
                <span className="font-semibold text-text-secondary block mb-1">Summary</span>
                <p className="text-text-secondary leading-relaxed">{resumeData.summary}</p>
              </div>
            )}
            <div className="pt-1 flex flex-wrap gap-3">
              {resumeData.linkedin && (
                <a href={resumeData.linkedin} target="_blank" rel="noreferrer" className="text-xs font-semibold flex items-center gap-1 text-primary-600 dark:text-primary-400 hover:underline">
                  LinkedIn <ExternalLink className="w-3 h-3" />
                </a>
              )}
              {resumeData.github && (
                <a href={resumeData.github} target="_blank" rel="noreferrer" className="text-xs font-semibold flex items-center gap-1 text-text-primary hover:underline">
                  GitHub <ExternalLink className="w-3 h-3" />
                </a>
              )}
              {resumeData.portfolio && (
                <a href={resumeData.portfolio} target="_blank" rel="noreferrer" className="text-xs font-semibold flex items-center gap-1 text-primary-600 dark:text-primary-400 hover:underline">
                  Portfolio <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Categorized Skills & Evidence */}
        <Card className="border border-border bg-surface shadow-sm h-full">
          <CardHeader className="bg-surface-2/50 border-b border-border p-4 flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
              <Code className="w-4 h-4 text-primary-600 dark:text-primary-400" /> Categorized Skills ({resumeData.skills?.length || 0})
            </CardTitle>
            <FieldStatusTag status={fieldStatuses.skills || (resumeData.skills?.length ? 'FOUND' : 'NOT_FOUND_IN_DOCUMENT')} />
          </CardHeader>
          <CardContent className="p-5 space-y-4">
            {nonEmptyCategories.length > 0 ? (
              <div className="space-y-3">
                {nonEmptyCategories.map(([category, list]) => (
                  <div key={category}>
                    <span className="text-[10px] font-mono uppercase tracking-wider font-bold text-text-muted block mb-1.5">
                      {category}
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {toSafeArray(list).map((skill, idx) => (
                        <span key={idx} className="px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-xs font-mono font-medium text-text-primary">
                          {toDisplayString(skill)}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ) : safeSkills.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {safeSkills.map((skill, idx) => (
                  <span key={idx} className="px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-xs font-mono font-medium text-text-primary">
                    {skill}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-text-muted">No verified technical skills found in the document.</p>
            )}

            {inferredSkills.length > 0 && (
              <div className="pt-3 border-t border-border space-y-2">
                <span className="text-[11px] font-semibold text-amber-700 dark:text-amber-400 flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5" /> Potentially Implied Skills (Confirm if accurate)
                </span>
                <div className="flex flex-wrap gap-2">
                  {inferredSkills.map((inf, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleConfirmInferred(inf.skill)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-700 dark:text-amber-300 text-xs font-medium hover:bg-amber-500/20 cursor-pointer"
                      title={inf.evidence}
                    >
                      <span>+ Confirm {inf.skill}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </Grid>

      {/* Skill Evidence Table */}
      {skillEvidence.length > 0 && (
        <Card className="border border-border bg-surface shadow-sm">
          <CardHeader className="bg-surface-2/50 border-b border-border p-4">
            <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" /> Skill Extraction Evidence
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {skillEvidence.slice(0, 12).map((item, idx) => (
                <div key={idx} className="p-3 rounded-xl bg-surface-2 border border-border text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-text-primary">{item.skill}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                      item.sourceType === 'project_or_experience'
                        ? 'bg-primary-500/10 text-primary-700 dark:text-primary-300'
                        : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                    }`}>
                      {item.sourceType === 'project_or_experience' ? 'Supported by Project/Exp' : 'Explicitly Listed'}
                    </span>
                  </div>
                  <p className="text-[11px] text-text-secondary truncate" title={item.evidence}>
                    &ldquo;{item.evidence}&rdquo;
                  </p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Experience, Internships & Projects */}
      <Card className="border border-border bg-surface shadow-sm">
        <CardHeader className="bg-surface-2/50 border-b border-border p-4 flex flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
            <Briefcase className="w-4 h-4 text-amber-600 dark:text-amber-400" /> Work Experience, Internships &amp; Projects
          </CardTitle>
          <FieldStatusTag status={fieldStatuses.projects || (resumeData.projects?.length ? 'FOUND' : 'NOT_FOUND_IN_DOCUMENT')} />
        </CardHeader>
        <CardContent className="p-0">
          <div className="divide-y divide-border">
            {workExp.map((exp, idx) => (
              <div key={`w-${idx}`} className="p-5 text-xs">
                <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/25 text-[10px] font-mono uppercase font-bold inline-block mb-2">
                  Work Experience
                </span>
                <p className="text-text-primary whitespace-pre-wrap leading-relaxed">{toDisplayString(exp)}</p>
              </div>
            ))}
            {internships.map((exp, idx) => (
              <div key={`i-${idx}`} className="p-5 text-xs">
                <span className="px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-700 dark:text-cyan-400 border border-cyan-500/25 text-[10px] font-mono uppercase font-bold inline-block mb-2">
                  Internship
                </span>
                <p className="text-text-primary whitespace-pre-wrap leading-relaxed">{toDisplayString(exp)}</p>
              </div>
            ))}
            {fallbackExp.map((exp, idx) => (
              <div key={`e-${idx}`} className="p-5 text-xs">
                <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/25 text-[10px] font-mono uppercase font-bold inline-block mb-2">
                  Experience
                </span>
                <p className="text-text-primary whitespace-pre-wrap leading-relaxed">{toDisplayString(exp)}</p>
              </div>
            ))}
            {safeProjects.map((proj, idx) => {
              const pObj = typeof proj === 'string' ? { title: proj } : proj;
              return (
                <div key={`p-${idx}`} className="p-5 text-xs">
                  <span className="px-2 py-0.5 rounded bg-primary-500/10 text-primary-700 dark:text-primary-400 border border-primary-500/25 text-[10px] font-mono uppercase font-bold inline-block mb-1.5">
                    Project
                  </span>
                  <h4 className="font-bold text-text-primary mb-1">{toDisplayString(pObj.title) || `Project ${idx + 1}`}</h4>
                  {pObj.description && (
                    <p className="text-text-secondary leading-relaxed mb-2">{toDisplayString(pObj.description)}</p>
                  )}
                  {Array.isArray(pObj.highlights) && pObj.highlights.length > 0 && (
                    <ul className="list-disc pl-5 space-y-1 text-text-secondary">
                      {pObj.highlights.map((h, i) => (
                        <li key={i}>{toDisplayString(h)}</li>
                      ))}
                    </ul>
                  )}
                  {Array.isArray(pObj.technologies) && pObj.technologies.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {pObj.technologies.map((tech, tIdx) => (
                        <span key={tIdx} className="px-2 py-0.5 rounded bg-surface-2 border border-border text-[10px] font-mono text-text-secondary">
                          {toDisplayString(tech)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          {(!workExp.length && !internships.length && !fallbackExp.length && !safeProjects.length) && (
            <div className="p-8 text-center text-xs text-text-muted">No experience or projects found in the document.</div>
          )}
        </CardContent>
      </Card>

      {/* Education, Certifications, Achievements & Publications */}
      <Grid cols={2} gap="lg">
        <Card className="border border-border bg-surface shadow-sm">
          <CardHeader className="bg-surface-2/50 border-b border-border p-4 flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
              <GraduationCap className="w-4 h-4 text-emerald-600 dark:text-emerald-400" /> Education
            </CardTitle>
            <FieldStatusTag status={fieldStatuses.education || (safeEducation.length ? 'FOUND' : 'NOT_FOUND_IN_DOCUMENT')} />
          </CardHeader>
          <CardContent className="p-5 space-y-2.5">
            {safeEducation.length > 0 ? (
              safeEducation.map((edu, idx) => (
                <div key={idx} className="bg-surface-2 rounded-xl p-3.5 border border-border text-xs">
                  <h4 className="font-bold text-text-primary">
                    {typeof edu === "string" ? edu : toDisplayString(edu.degree || edu)}
                  </h4>
                  {typeof edu === "object" && edu?.institution && (
                    <p className="text-text-secondary mt-1">{toDisplayString(edu.institution)}</p>
                  )}
                </div>
              ))
            ) : (
              <div className="text-xs text-text-muted">Not found in document.</div>
            )}
          </CardContent>
        </Card>

        <Card className="border border-border bg-surface shadow-sm">
          <CardHeader className="bg-surface-2/50 border-b border-border p-4">
            <CardTitle className="flex items-center gap-2 text-sm font-bold text-text-primary">
              <Award className="w-4 h-4 text-primary-600 dark:text-primary-400" /> Certifications, Achievements &amp; Publications
            </CardTitle>
          </CardHeader>
          <CardContent className="p-5 space-y-3 text-xs">
            <div>
              <span className="font-semibold text-text-secondary block mb-1">Certifications</span>
              {certifications.length > 0 ? (
                <ul className="list-disc pl-4 space-y-1 text-text-primary">
                  {certifications.map((c, i) => <li key={i}>{toDisplayString(c)}</li>)}
                </ul>
              ) : <span className="text-text-muted">Not found in document</span>}
            </div>
            <div>
              <span className="font-semibold text-text-secondary block mb-1">Achievements</span>
              {achievements.length > 0 ? (
                <ul className="list-disc pl-4 space-y-1 text-text-primary">
                  {achievements.map((a, i) => <li key={i}>{toDisplayString(a)}</li>)}
                </ul>
              ) : <span className="text-text-muted">Not found in document</span>}
            </div>
            {publications.length > 0 && (
              <div>
                <span className="font-semibold text-text-secondary block mb-1">Publications</span>
                <ul className="list-disc pl-4 space-y-1 text-text-primary">
                  {publications.map((p, i) => <li key={i}>{toDisplayString(p)}</li>)}
                </ul>
              </div>
            )}
          </CardContent>
        </Card>
      </Grid>

    </Container>
  );
}
