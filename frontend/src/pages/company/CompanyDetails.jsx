// frontend/src/pages/company/CompanyDetails.jsx
import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Building2,
  FileText,
  Code2,
  HelpCircle,
  Users,
  MapPin,
  Bot,
  ArrowLeft,
  Star,
  CheckCircle2,
  ExternalLink,
  Info,
  GraduationCap,
  Briefcase,
  Sparkles,
  Clock,
  Compass,
  Calendar,
  DollarSign,
  TrendingUp,
  Award,
  Layers,
  ArrowRight,
  ShieldCheck,
  RotateCcw
} from "lucide-react";
import { getCompanyDetails, getCompanyResources } from "../../services/companyService";
import CompanyRoadmap from "../../components/company/CompanyRoadmap";
import CompanyMentor from "../../components/company/CompanyMentor";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";

export default function CompanyDetails() {
  const { name } = useParams();
  const navigate = useNavigate();

  const [company, setCompany] = useState(null);
  const [progress, setProgress] = useState(null);
  const [examPattern, setExamPattern] = useState(null);
  const [recommendedLessons, setRecommendedLessons] = useState([]);
  const [resources, setResources] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    loadCompanyData();
  }, [name]);

  const loadCompanyData = async () => {
    if (!name) return;
    setLoading(true);
    setError(null);
    try {
      const [detailsData, resourcesData] = await Promise.all([
        getCompanyDetails(name),
        getCompanyResources(name).catch(err => {
          console.warn("Could not load optional resources projection:", err);
          return null;
        })
      ]);

      if (!detailsData || !detailsData.company) {
        setError(`Company '${name}' was not found in the placement catalog.`);
        return;
      }

      setCompany(detailsData.company);
      setProgress(detailsData.progress || null);
      setExamPattern(detailsData.examPattern || null);
      setRecommendedLessons(detailsData.recommendedLessons || []);
      setResources(resourcesData);
    } catch (err) {
      console.error("Failed to load company details:", err);
      if (err.response && err.response.status === 404) {
        setError(`Company '${name}' was not found in the placement catalog.`);
      } else {
        setError("Unable to load company details. Please check your network connection and retry.");
      }
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (isoString) => {
    if (!isoString) return null;
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    } catch {
      return null;
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-bg-base flex flex-col items-center justify-center p-4">
        <div className="w-10 h-10 border-3 border-primary-600 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-xs font-mono text-text-muted">Loading {name || "company"} workspace...</p>
      </div>
    );
  }

  if (error || !company) {
    return (
      <div className="min-h-screen bg-bg-base flex flex-col items-center justify-center p-4 text-center">
        <div className="max-w-md bg-surface rounded-2xl p-8 border border-border shadow-sm space-y-4">
          <div className="w-12 h-12 rounded-full bg-rose-500/10 text-rose-500 flex items-center justify-center mx-auto text-xl">
            <Building2 className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-bold text-text-primary font-display">Company Profile Not Found</h2>
          <p className="text-xs text-text-secondary leading-relaxed">{error || "The requested company does not exist in the active catalog."}</p>
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigate("/company")}
            leftIcon={<ArrowLeft className="w-4 h-4" />}
            className="text-xs"
          >
            Back to Company Directory
          </Button>
        </div>
      </div>
    );
  }

  const verifiedDate = formatDate(company.updatedAt || company.createdAt);

  const tabs = [
    { id: "overview", label: "Overview & Criteria", icon: Building2 },
    { id: "process", label: "Hiring Process", icon: Briefcase },
    { id: "resources", label: "Preparation Hub", icon: Code2 },
    { id: "roadmap", label: "Study Roadmap", icon: Compass },
    { id: "mentor", label: "Company AI Mentor", icon: Bot }
  ];

  return (
    <div className="min-h-screen bg-bg-base text-text-primary pb-20 transition-colors">
      {/* Top Banner / Header */}
      <div className="bg-surface border-b border-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">
          {/* Back Action */}
          <button
            onClick={() => navigate("/company")}
            className="inline-flex items-center gap-1.5 text-xs font-mono font-semibold text-text-muted hover:text-text-primary transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Company Directory</span>
          </button>

          {/* Main Info Header */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="flex items-start gap-4">
              <div className="w-16 h-16 rounded-2xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center text-primary-600 dark:text-primary-400 shrink-0 shadow-xs">
                <Building2 className="w-8 h-8" />
              </div>
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-2xl sm:text-3xl md:text-4xl font-extrabold tracking-tight text-text-primary font-display">
                    {company.name}
                  </h1>
                  <span className="text-xs px-2.5 py-0.5 rounded-full font-mono font-bold bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20">
                    {company.tier || "Recruiter"}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs text-text-muted font-mono">
                  <span className="flex items-center gap-1 font-bold text-amber-500">
                    <Star className="w-3.5 h-3.5 fill-amber-500" /> Difficulty {company.difficultyLevel || 5}/10
                  </span>
                  {verifiedDate && (
                    <>
                      <span>•</span>
                      <span>Catalog Archive: {verifiedDate}</span>
                    </>
                  )}
                  {company.salaryRange && (
                    <>
                      <span>•</span>
                      <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold">
                        <span>Compensation Range: {company.salaryRange}</span>
                      </span>
                    </>
                  )}
                </div>
              </div>
            </div>

            {/* Quick Action Button */}
            <div className="flex flex-wrap gap-2.5">
              {examPattern && examPattern.available && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => navigate(examPattern.assessmentRoute ? `${examPattern.assessmentRoute}?company=${encodeURIComponent(company.name)}` : `/assessment/${examPattern.patternId}?company=${encodeURIComponent(company.name)}`)}
                  leftIcon={<FileText className="w-3.5 h-3.5" />}
                  className="text-xs font-bold"
                >
                  Start Assessment
                </Button>
              )}
              <Button
                variant="outline"
                size="sm"
                onClick={() => navigate(`/interview?company=${encodeURIComponent(company.name)}`)}
                leftIcon={<Users className="w-3.5 h-3.5 text-primary-500" />}
                className="text-xs font-bold"
              >
                Mock Interview
              </Button>
            </div>
          </div>

          {/* Historical Guidance Disclaimer */}
          <div className="flex items-start gap-2.5 p-3.5 rounded-xl bg-surface-2/60 border border-border text-xs leading-relaxed text-text-secondary">
            <Info className="w-4 h-4 text-primary-500 mt-0.5 shrink-0" />
            <div>
              <strong className="text-text-primary">Curated Recruitment Profile:</strong> Selection pipelines, pattern timings, and compensation metrics are verified against historical university and off-campus placement records. Active hiring dates and specific cutoffs should be cross-referenced with official {company.name} career channels.
            </div>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex overflow-x-auto gap-1 border-t border-border no-scrollbar">
          {tabs.map(tab => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-3 border-b-2 font-medium text-xs sm:text-sm transition-colors whitespace-nowrap cursor-pointer ${
                  isActive
                    ? "border-primary-600 text-primary-600 dark:text-primary-400 font-bold"
                    : "border-transparent text-text-muted hover:text-text-primary hover:border-border"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Tab Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-8">

        {/* TAB 1: OVERVIEW & CRITERIA */}
        {activeTab === "overview" && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">

            {/* Eligibility & Criteria */}
            <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-4">
              <h2 className="text-base font-bold flex items-center gap-2 font-display text-text-primary">
                <GraduationCap className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                <span>Eligibility Criteria</span>
              </h2>
              <div className="space-y-3 text-xs">
                <div className="flex justify-between py-2 border-b border-border">
                  <span className="text-text-muted font-mono">Minimum Cutoff</span>
                  <span className="font-bold font-mono text-text-primary">
                    {company.eligibility?.minCgpa ? `${company.eligibility.minCgpa} CGPA` : "No strict minimum"}
                  </span>
                </div>
                <div className="py-2 border-b border-border space-y-1.5">
                  <span className="text-text-muted font-mono block">Target Branches</span>
                  <div className="flex flex-wrap gap-1">
                    {(company.eligibility?.allowedBranches || ["CSE", "IT", "ECE"]).map((b, idx) => (
                      <span key={idx} className="px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold bg-surface-2 text-text-secondary border border-border">
                        {b}
                      </span>
                    ))}
                  </div>
                </div>
                {company.salaryRange && (
                  <div className="flex justify-between py-2 border-b border-border">
                    <span className="text-text-muted font-mono">Package</span>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400 font-mono">{company.salaryRange}</span>
                  </div>
                )}
              </div>
            </div>

            {/* Required Skills & Preferred Projects */}
            <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-4">
              <h2 className="text-base font-bold flex items-center gap-2 font-display text-text-primary">
                <Code2 className="w-4 h-4 text-primary-600 dark:text-primary-400" />
                <span>Required Skills & Tech</span>
              </h2>
              <div className="space-y-4 text-xs">
                <div>
                  <span className="text-[10px] font-mono font-bold text-text-muted uppercase tracking-wider block mb-2">Core Technical Skills</span>
                  <div className="flex flex-wrap gap-1.5">
                    {(company.requiredSkills && company.requiredSkills.length > 0) ? (
                      company.requiredSkills.map((skill, idx) => (
                        <span key={idx} className="px-2 py-1 rounded-md text-xs font-mono font-semibold bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20">
                          {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-text-muted italic">Foundational DSA, Core CS, and Object-Oriented Design</span>
                    )}
                  </div>
                </div>

                {company.preferredProjects && company.preferredProjects.length > 0 && (
                  <div className="pt-3 border-t border-border">
                    <span className="text-[10px] font-mono font-bold text-text-muted uppercase tracking-wider block mb-2">Preferred Project Domains</span>
                    <div className="flex flex-wrap gap-1.5">
                      {company.preferredProjects.map((proj, idx) => (
                        <span key={idx} className="px-2 py-0.5 rounded-md text-[11px] font-mono bg-surface-2 text-text-secondary border border-border">
                          {proj}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Preparation Focus Weightage */}
            <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-4">
              <h2 className="text-base font-bold flex items-center gap-2 font-display text-text-primary">
                <Star className="w-4 h-4 text-amber-500" />
                <span>Recruiter Focus Weights</span>
              </h2>
              <div className="space-y-3">
                {company.focus ? (
                  Object.entries(company.focus).map(([key, weight]) => {
                    const label = key === "dsa" ? "DSA & Algorithms" : (key === "aptitude" ? "Quantitative Aptitude" : (key === "csCore" ? "Core CS (OS/DBMS/CN)" : "System Architecture"));
                    const pct = Math.min(100, Math.max(10, weight * 10));
                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span className="text-text-secondary">{label}</span>
                          <span className="font-bold font-mono text-text-primary">{weight}/10</span>
                        </div>
                        <div className="w-full bg-surface-2 h-2 rounded-full overflow-hidden border border-border/50">
                          <div className="bg-primary-600 dark:bg-primary-500 h-full rounded-full transition-all" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })
                ) : (
                  <p className="text-xs text-text-muted leading-relaxed">
                    Balanced recruitment focus across Quantitative Aptitude, Algorithmic Coding, and CS fundamentals.
                  </p>
                )}
              </div>

              {recommendedLessons.length > 0 && (
                <div className="pt-4 border-t border-border space-y-2.5">
                  <span className="text-[10px] font-mono font-bold text-text-muted uppercase tracking-wider block">
                    Recommended Learning Hub Lessons
                  </span>
                  <div className="space-y-1.5">
                    {recommendedLessons.map((lesson) => (
                      <button
                        key={lesson.topicId}
                        type="button"
                        onClick={() => navigate(lesson.route || `/learning/${lesson.topicId}`)}
                        className="w-full flex items-center justify-between p-2.5 rounded-lg bg-surface-2 hover:border-primary-500/50 border border-border text-left text-xs transition-colors cursor-pointer"
                      >
                        <span className="font-semibold text-text-primary truncate pr-2">{lesson.title}</span>
                        <ArrowRight className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400 shrink-0" />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: HIRING PROCESS */}
        {activeTab === "process" && (
          <div className="space-y-6">
            {/* Rounds Pipeline */}
            <div className="bg-surface rounded-2xl p-6 sm:p-8 border border-border shadow-xs space-y-6">
              <div>
                <h2 className="text-xl font-bold flex items-center gap-2 text-text-primary font-display">
                  <Briefcase className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                  <span>Recruitment Rounds Pipeline</span>
                </h2>
                <p className="text-xs text-text-secondary mt-1">
                  Sequential candidate evaluation stages mapped to verified selection rubrics.
                </p>
              </div>

              {company.hiringProcess && company.hiringProcess.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {company.hiringProcess.map((roundName, idx) => (
                    <div
                      key={idx}
                      className="p-5 rounded-xl border border-border bg-surface-2/40 space-y-2.5 relative"
                    >
                      <div className="flex items-center justify-between">
                        <span className="w-7 h-7 rounded-full bg-primary-500/10 text-primary-600 dark:text-primary-400 font-mono font-bold text-xs flex items-center justify-center border border-primary-500/20">
                          {idx + 1}
                        </span>
                        <span className="text-[10px] font-mono font-bold text-text-muted uppercase">Round 0{idx + 1}</span>
                      </div>
                      <h3 className="font-bold text-sm text-text-primary font-display">{roundName}</h3>
                      <p className="text-xs text-text-secondary leading-relaxed">
                        {roundName.toLowerCase().includes("aptitude")
                          ? "Online assessment evaluating quantitative reasoning, verbal aptitude, and logic puzzles."
                          : (roundName.toLowerCase().includes("technical")
                            ? "Rigorous live interview covering algorithmic problem-solving, project architecture, and core CS."
                            : "HR and behavioral round evaluating team communication, culture fit, and career alignment.")}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-text-muted">Standard 3-stage recruitment: Online Assessment, Technical Interview, and HR evaluation.</p>
              )}
            </div>

            {/* Pattern & Tips Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Pattern Info */}
              {company.pattern && (
                <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-3">
                  <h3 className="text-sm font-bold flex items-center gap-2 font-display text-text-primary">
                    <Clock className="w-4 h-4 text-amber-500" />
                    <span>Assessment Pattern Overview</span>
                  </h3>
                  <div className="p-4 rounded-xl bg-surface-2/60 border border-border text-xs text-text-secondary font-mono leading-relaxed">
                    {company.pattern}
                  </div>
                </div>
              )}

              {/* Tips */}
              {company.tips && company.tips.length > 0 && (
                <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-3">
                  <h3 className="text-sm font-bold flex items-center gap-2 font-display text-text-primary">
                    <Sparkles className="w-4 h-4 text-primary-500" />
                    <span>Interview Preparation Tips</span>
                  </h3>
                  <ul className="space-y-2">
                    {company.tips.map((tip, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-xs text-text-secondary">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 mt-0.5 shrink-0" />
                        <span>{tip}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* FAQs */}
            {company.faqs && company.faqs.length > 0 && (
              <div className="bg-surface rounded-2xl p-6 border border-border shadow-xs space-y-4">
                <h3 className="text-sm font-bold flex items-center gap-2 font-display text-text-primary">
                  <HelpCircle className="w-4 h-4 text-primary-500" />
                  <span>Frequently Asked Questions</span>
                </h3>
                <div className="space-y-3">
                  {company.faqs.map((faq, idx) => (
                    <div key={idx} className="p-4 rounded-xl bg-surface-2/40 border border-border space-y-1">
                      <div className="font-semibold text-xs text-text-primary">{faq.question}</div>
                      <div className="text-[11px] text-text-secondary leading-relaxed">{faq.answer}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: PREPARATION RESOURCES */}
        {activeTab === "resources" && (
          <div className="space-y-6">

            {/* Section A: Company-Specific Exam Pattern */}
            <div className="bg-surface rounded-2xl p-6 sm:p-8 border border-border shadow-xs space-y-4">
              <div className="flex items-start justify-between flex-wrap gap-4">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2 font-display text-text-primary">
                    <FileText className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                    <span>Company-Specific Exam Pattern</span>
                  </h2>
                  <p className="text-xs text-text-secondary mt-1">
                    Timed examination simulation calibrated to {company.name}'s specific test sections.
                  </p>
                </div>
                {examPattern && examPattern.available && (
                  <span className="px-3 py-1 rounded-full text-[11px] font-mono font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                    Preset Supported
                  </span>
                )}
              </div>

              {examPattern && examPattern.available ? (
                <div className="p-5 rounded-xl border border-primary-500/25 bg-primary-500/5 space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="space-y-1">
                      <h3 className="font-bold text-base text-text-primary font-display">{examPattern.name}</h3>
                      <div className="flex flex-wrap gap-3 text-xs text-text-secondary font-mono">
                        <span>Duration: <strong>{examPattern.totalDuration || 60} minutes</strong></span>
                        <span>•</span>
                        <span>Questions: <strong>{examPattern.totalQuestions || 30} MCQs</strong></span>
                      </div>
                    </div>
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => navigate(examPattern.assessmentRoute ? `${examPattern.assessmentRoute}?company=${encodeURIComponent(company.name)}` : `/assessment/${examPattern.patternId}?company=${encodeURIComponent(company.name)}`)}
                      leftIcon={<FileText className="w-3.5 h-3.5" />}
                      className="text-xs font-bold shrink-0"
                    >
                      Launch Timed Exam
                    </Button>
                  </div>

                  {examPattern.sections && examPattern.sections.length > 0 && (
                    <div className="pt-3 border-t border-border grid grid-cols-2 sm:grid-cols-3 gap-2">
                      {examPattern.sections.map((sec, sIdx) => (
                        <div key={sIdx} className="text-xs p-2.5 rounded-lg bg-surface border border-border">
                          <span className="font-semibold block text-text-primary">{sec.name || `Section ${sIdx + 1}`}</span>
                          <span className="text-[11px] text-text-muted font-mono">{sec.questions || 10} Questions • {sec.duration || 20}m</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-6 rounded-xl border border-border bg-surface-2/40 text-center space-y-2">
                  <Info className="w-6 h-6 text-text-muted mx-auto" />
                  <div className="text-xs font-bold text-text-primary">
                    Preset Assessment Not Configured
                  </div>
                  <p className="text-xs text-text-secondary max-w-md mx-auto leading-relaxed">
                    A dedicated pattern preset is not stored for {company.name}. You can attempt standard Placement Simulation assessments or practice dedicated topic questions below.
                  </p>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => navigate("/simulation")}
                    className="mt-2 text-xs"
                  >
                    Open Placement Simulation
                  </Button>
                </div>
              )}
            </div>

            {/* Section B: Coding Problems */}
            <div className="bg-surface rounded-2xl p-6 sm:p-8 border border-border shadow-xs space-y-4">
              <div>
                <h2 className="text-lg font-bold flex items-center gap-2 font-display text-text-primary">
                  <Code2 className="w-5 h-5 text-indigo-500 dark:text-indigo-400" />
                  <span>Coding Arena Problems</span>
                </h2>
                <p className="text-xs text-text-secondary mt-1">
                  Algorithmic problems associated with {company.name} technical interview rounds.
                </p>
              </div>

              {resources && resources.codingProblems && resources.codingProblems.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {resources.codingProblems.map((prob) => (
                    <div
                      key={prob.id}
                      className="p-5 rounded-xl border border-border bg-surface-2/40 flex flex-col justify-between space-y-3"
                    >
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                            {prob.difficulty}
                          </span>
                          {prob.pattern && (
                            <span className="text-[11px] font-mono text-text-muted font-medium">{prob.pattern}</span>
                          )}
                        </div>
                        <h4 className="font-bold text-sm text-text-primary font-display">{prob.title}</h4>
                        {prob.tags && prob.tags.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-1">
                            {prob.tags.map((tag, tIdx) => (
                              <span key={tIdx} className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface border border-border text-text-muted">
                                {tag}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => navigate(prob.arenaRoute || `/arena/${prob.id || prob.slug}`)}
                        rightIcon={<ExternalLink className="w-3.5 h-3.5" />}
                        className="w-full text-xs"
                      >
                        Solve in Coding Arena
                      </Button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="p-6 rounded-xl border border-border bg-surface-2/40 text-center space-y-2">
                  <div className="text-xs font-bold text-text-primary">
                    No Direct Coding Problems Tagged
                  </div>
                  <p className="text-xs text-text-secondary max-w-md mx-auto leading-relaxed">
                    Specific problems for {company.name} are not currently tagged. Master Sliding Window, Two Pointers, and Binary Tree patterns in the Coding Arena.
                  </p>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => navigate("/arena")}
                    className="mt-2 text-xs"
                  >
                    Open Coding Arena
                  </Button>
                </div>
              )}
            </div>

            {/* Section C: Aptitude & Reasoning Question Bank */}
            <div className="bg-surface rounded-2xl p-6 sm:p-8 border border-border shadow-xs space-y-4">
              <div className="flex items-center justify-between flex-wrap gap-4">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2 font-display text-text-primary">
                    <HelpCircle className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                    <span>Aptitude & Reasoning Question Bank</span>
                  </h2>
                  <p className="text-xs text-text-secondary mt-1">
                    Verified test bank problems with {company.name} placement context.
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => navigate(`/aptitude/quantitative-aptitude?companyName=${encodeURIComponent(company.name)}`)}
                    className="text-xs font-mono"
                  >
                    Quantitative
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => navigate(`/reasoning/logical-reasoning?companyName=${encodeURIComponent(company.name)}`)}
                    className="text-xs font-mono"
                  >
                    Reasoning
                  </Button>
                </div>
              </div>

              {resources && resources.questions && resources.questions.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {resources.questions.map((q) => (
                    <div
                      key={q.id}
                      onClick={() => navigate(q.practiceRoute || `/aptitude/${q.topicId || 'quantitative-aptitude'}?questionId=${q.id}&companyName=${encodeURIComponent(company.name)}`)}
                      className="p-4 rounded-xl border border-border bg-surface-2/40 hover:border-primary-500/50 cursor-pointer transition-all space-y-2 group"
                    >
                      <div className="flex items-center justify-between text-[11px] font-mono">
                        <span className="font-bold text-primary-600 dark:text-primary-400">{q.category}</span>
                        <span className="text-text-muted">{q.difficulty}</span>
                      </div>
                      <div className="font-medium text-xs text-text-primary line-clamp-2 group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors">
                        {q.title || "Placement Practice Question"}
                      </div>
                      <div className="text-[10px] font-mono text-text-muted flex items-center justify-between pt-1 border-t border-border">
                        <span>{q.subCategory || q.topic || "Core Topic"}</span>
                        <ArrowRight className="w-3 h-3 text-primary-500 group-hover:translate-x-0.5 transition-transform" />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="p-6 rounded-xl border border-border bg-surface-2/40 text-center text-xs text-text-muted">
                  No specific questions tagged. You can practice full Aptitude and Reasoning modules using the buttons above.
                </div>
              )}
            </div>

            {/* Section D: Mock Interview Studio Launcher */}
            <div className="bg-surface rounded-2xl p-6 sm:p-8 border border-primary-500/30 space-y-4 shadow-sm bg-gradient-to-br from-primary-500/10 via-surface to-surface">
              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-primary-500/15 text-primary-600 dark:text-primary-400 border border-primary-500/25 uppercase">
                    <Sparkles className="w-3 h-3" />
                    <span>AI Interview Studio</span>
                  </div>
                  <h3 className="text-xl font-bold text-text-primary font-display flex items-center gap-2">
                    <Users className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                    <span>{company.name} Technical Mock Interview</span>
                  </h3>
                  <p className="text-xs text-text-secondary max-w-2xl leading-relaxed">
                    Practice realistic technical and behavioral rounds grounded directly in {company.name}'s engineering expectations, system design focus, and live evaluation rubric.
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => navigate(`/interview?company=${encodeURIComponent(company.name)}`)}
                  leftIcon={<Users className="w-3.5 h-3.5" />}
                  className="text-xs font-bold shrink-0"
                >
                  Launch Mock Interview
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: STUDY ROADMAP */}
        {activeTab === "roadmap" && (
          <div className="space-y-6">
            <CompanyRoadmap
              companyId={company._id}
              companyName={company.name}
              initialRoadmap={progress?.roadmaps?.thirtyDay || progress?.roadmaps?.sixtyDay || progress?.roadmaps?.ninetyDay || null}
            />
          </div>
        )}

        {/* TAB 5: COMPANY AI MENTOR */}
        {activeTab === "mentor" && (
          <div className="space-y-6">
            <CompanyMentor companyName={company.name} />
          </div>
        )}
      </main>
    </div>
  );
}
