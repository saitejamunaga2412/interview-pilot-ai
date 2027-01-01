import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Award, Clock, CheckCircle2, AlertTriangle, ArrowRight, ArrowLeft,
  Check, X, Sparkles, BookOpen, Layers, BookmarkCheck, TrendingUp
} from 'lucide-react';
import API from '../../services/api';
import { useToast } from '../../components/ui/Toast';

export default function AssessmentResult() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();

  useEffect(() => {
    fetchResult();
  }, [id]);

  const fetchResult = async () => {
    try {
      const res = await API.get(`/assessments/attempt/${id}`);
      const data = res.data?.data || res.data;
      setResult(data);
    } catch (err) {
      console.error(err);
      addToast('Failed to load assessment dossier', 'error');
    } finally {
      setLoading(false);
    }
  };

  if (loading || !result) {
    return (
      <div className="max-w-6xl mx-auto py-12 px-4 text-center">
        <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
        <p className="text-sm font-mono text-text-muted">Evaluating Assessment Dossier...</p>
      </div>
    );
  }

  const accuracyVal = result.accuracy !== undefined ? result.accuracy : 0;
  const overallScoreVal = result.overallScore !== undefined ? result.overallScore : Math.round(accuracyVal);
  const maxScoreVal = result.maxScore || 100;
  const durationSecs = result.duration || 0;
  const durationMins = Math.floor(durationSecs / 60);
  const durationRemainderSecs = durationSecs % 60;

  let verdictText = "Needs Revision";
  let verdictColor = "text-rose-400 border-rose-500/30 bg-rose-500/10";
  if (accuracyVal >= 80) {
    verdictText = "Placement Ready";
    verdictColor = "text-emerald-400 border-emerald-500/30 bg-emerald-500/10";
  } else if (accuracyVal >= 60) {
    verdictText = "Competitive Candidate";
    verdictColor = "text-primary-400 border-primary-500/30 bg-primary-500/10";
  } else if (accuracyVal >= 40) {
    verdictText = "Developing Foundation";
    verdictColor = "text-amber-400 border-amber-500/30 bg-amber-500/10";
  }

  return (
    <div className="max-w-6xl mx-auto py-8 px-4 sm:px-6 space-y-8 animate-fade-in text-left">

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border/60 pb-5">
        <div className="space-y-1">
          <button
            onClick={() => navigate('/assessment')}
            className="inline-flex items-center gap-1.5 text-xs font-mono font-medium text-text-muted hover:text-text-primary transition-colors cursor-pointer mb-1"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>BACK TO ASSESSMENT PORTAL</span>
          </button>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-500/15 border border-primary-500/30 font-mono text-[10px] font-bold text-primary-400 uppercase tracking-wider">
              <Award className="w-3.5 h-3.5 text-primary-400" />
              OFFICIAL EVALUATION DOSSIER
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
            ASSESSMENT REPORT & DIAGNOSTICS
          </h1>
          <p className="text-xs text-text-secondary">
            Candidate calibration, domain breakdown, and personalized remedial trajectory.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/assessment')}
            className="px-4 py-2 bg-surface-2 hover:bg-surface-hover border border-border rounded-xl font-mono text-xs font-bold text-text-primary transition-colors cursor-pointer"
          >
            Retake Assessment
          </button>
          <button
            onClick={() => navigate('/mistakes')}
            className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-xl font-mono text-xs font-bold transition-colors cursor-pointer flex items-center gap-1.5 shadow-sm"
          >
            <BookmarkCheck className="w-3.5 h-3.5" />
            <span>View Mistake Book</span>
          </button>
        </div>
      </div>

      {/* Top 4 KPI Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 font-mono">
        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm flex flex-col justify-between space-y-2">
          <span className="text-[10px] text-text-muted uppercase tracking-wider">Overall OA Score</span>
          <div>
            <div className="text-3xl font-black text-primary-400">
              {overallScoreVal} <span className="text-xs text-text-muted font-normal">/ {maxScoreVal}</span>
            </div>
          </div>
          <span className="text-[10px] text-text-secondary">Placement Benchmark</span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm flex flex-col justify-between space-y-2">
          <span className="text-[10px] text-text-muted uppercase tracking-wider">Accuracy</span>
          <div>
            <div className="text-3xl font-black text-emerald-400">
              {accuracyVal.toFixed(1)}%
            </div>
          </div>
          <span className="text-[10px] text-text-secondary">Verified correct selections</span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm flex flex-col justify-between space-y-2">
          <span className="text-[10px] text-text-muted uppercase tracking-wider">Time Invested</span>
          <div>
            <div className="text-3xl font-black text-text-primary">
              {durationMins}m {durationRemainderSecs}s
            </div>
          </div>
          <span className="text-[10px] text-text-secondary">Pacing calibration</span>
        </div>

        <div className="bg-surface p-5 rounded-2xl border border-border shadow-sm flex flex-col justify-between space-y-2">
          <span className="text-[10px] text-text-muted uppercase tracking-wider">Placement Verdict</span>
          <div>
            <span className={`inline-block px-3 py-1 rounded-full text-xs font-bold border uppercase tracking-wider ${verdictColor}`}>
              {verdictText}
            </span>
          </div>
          <span className="text-[10px] text-text-secondary">Hiring probability</span>
        </div>
      </div>

      {/* AI Analysis & Strong/Weak Domains */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

        {/* AI Performance Analysis */}
        <div className="bg-surface p-6 rounded-2xl border border-border space-y-4 shadow-sm">
          <div className="flex items-center gap-2 border-b border-border/60 pb-3">
            <Sparkles className="w-4 h-4 text-primary-400" />
            <h2 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
              AI Placement Diagnostics
            </h2>
          </div>

          <div className="space-y-3.5 text-xs leading-relaxed">
            <div>
              <span className="text-[10px] font-mono text-text-muted uppercase font-bold block mb-1">
                Executive Feedback
              </span>
              <p className="text-text-primary bg-surface-2 p-3.5 rounded-xl border border-border">
                {result.aiFeedback || "Candidate demonstrated consistent reasoning with strong problem decomposition."}
              </p>
            </div>

            <div>
              <span className="text-[10px] font-mono text-text-muted uppercase font-bold block mb-1">
                Domain Calibration
              </span>
              <p className="text-text-secondary bg-surface-2 p-3 rounded-xl border border-border">
                {result.topicAnalysis || "Balanced performance across screening categories."}
              </p>
            </div>

            <div>
              <span className="text-[10px] font-mono text-text-muted uppercase font-bold block mb-1">
                Readiness Evaluation
              </span>
              <p className="text-text-secondary bg-surface-2 p-3 rounded-xl border border-border">
                {result.difficultyAnalysis || "Candidate is primed for standard Tier-2 technical interviews."}
              </p>
            </div>
          </div>
        </div>

        {/* Strong & Weak Areas */}
        <div className="bg-surface p-6 rounded-2xl border border-border space-y-5 shadow-sm flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center gap-2 border-b border-border/60 pb-3">
              <Layers className="w-4 h-4 text-emerald-400" />
              <h2 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
                Domain Competency Graph
              </h2>
            </div>

            {/* Strong Topics */}
            <div className="space-y-2">
              <span className="text-xs font-mono font-bold text-emerald-400 flex items-center gap-1.5 uppercase">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Demonstrated Strengths</span>
              </span>
              {result.strongTopics?.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {result.strongTopics.map((topic, i) => (
                    <span key={i} className="px-3 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 rounded-lg text-xs font-mono font-medium">
                      {topic}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-text-muted text-xs italic">Continue taking tests to calibrate specific strengths.</p>
              )}
            </div>

            {/* Weak Topics */}
            <div className="space-y-2 pt-2">
              <span className="text-xs font-mono font-bold text-rose-400 flex items-center gap-1.5 uppercase">
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Target Remediation Areas</span>
              </span>
              {result.weakTopics?.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {result.weakTopics.map((topic, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => navigate('/mistakes')}
                      className="px-3 py-1 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 rounded-lg text-xs font-mono font-medium flex items-center gap-1 cursor-pointer transition-colors"
                      title="Click to review in Mistake Book"
                    >
                      <span>{topic}</span>
                      <ArrowRight className="w-3 h-3" />
                    </button>
                  ))}
                </div>
              ) : (
                <p className="text-text-muted text-xs italic">No critical weak concepts identified in this attempt.</p>
              )}
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-surface-2 border border-border/80 text-[11px] text-text-secondary flex flex-wrap items-center justify-between gap-3">
            <span>Weak areas have been linked to your <strong>Mistake Book</strong> and Learning Hub for targeted revision.</span>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => navigate('/learning')}
                className="px-3 py-1 bg-surface hover:bg-surface-hover border border-border text-text-primary rounded-lg text-xs font-mono font-semibold cursor-pointer"
              >
                Study Lessons
              </button>
              <button
                type="button"
                onClick={() => navigate('/practice')}
                className="px-3 py-1 bg-surface hover:bg-surface-hover border border-border text-text-primary rounded-lg text-xs font-mono font-semibold cursor-pointer"
              >
                Practice Hub
              </button>
              <button
                type="button"
                onClick={() => navigate('/mistakes')}
                className="px-3 py-1 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-xs font-mono font-bold cursor-pointer"
              >
                Open Mistakes
              </button>
            </div>
          </div>
        </div>

      </div>

      {/* AI Recommendations & Next Steps */}
      <div className="bg-surface p-6 rounded-2xl border border-border space-y-4 shadow-sm">
        <div className="flex items-center gap-2 border-b border-border/60 pb-3">
          <TrendingUp className="w-4 h-4 text-primary-400" />
          <h2 className="text-sm font-bold uppercase font-mono tracking-wider text-text-primary">
            AI Action Plan & Placement Trajectory
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-4 bg-surface-2 border border-border rounded-xl space-y-2 flex flex-col justify-between">
            <div>
              <h3 className="font-mono text-[10px] text-text-muted uppercase font-bold tracking-wider">
                Company Readiness Impact
              </h3>
              <p className="text-text-primary leading-relaxed mt-1">
                {result.companyReadinessImpact || "Your score qualifies you for initial technical screens at prominent campus recruiters."}
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/profile')}
              className="mt-2 text-xs font-mono font-bold text-primary-400 hover:text-primary-300 flex items-center gap-1 cursor-pointer"
            >
              <span>View Target Companies</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          <div className="p-4 bg-surface-2 border border-border rounded-xl space-y-2 flex flex-col justify-between">
            <div>
              <h3 className="font-mono text-[10px] text-text-muted uppercase font-bold tracking-wider">
                Recommended Concepts
              </h3>
              <ul className="list-disc list-inside space-y-1 text-text-secondary leading-relaxed mt-1">
                {result.recommendedLearningTopics?.length > 0
                  ? result.recommendedLearningTopics.map((t, idx) => <li key={idx} className="text-text-primary">{t}</li>)
                  : <li>Review fundamental formulas and edge-case patterns in Learning Module.</li>}
              </ul>
            </div>
            <button
              type="button"
              onClick={() => navigate('/aptitude')}
              className="mt-2 text-xs font-mono font-bold text-emerald-400 hover:text-emerald-300 flex items-center gap-1 cursor-pointer"
            >
              <span>Practice Aptitude</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          <div className="p-4 bg-surface-2 border border-border rounded-xl space-y-2 flex flex-col justify-between">
            <div>
              <h3 className="font-mono text-[10px] text-text-muted uppercase font-bold tracking-wider">
                Recommended Coding Practice
              </h3>
              <ul className="list-disc list-inside space-y-1 text-text-secondary leading-relaxed mt-1">
                {result.recommendedCodingProblems?.length > 0
                  ? result.recommendedCodingProblems.map((p, idx) => <li key={idx} className="text-text-primary">{p}</li>)
                  : <li>Solve 2 medium problems on Two Pointers and Binary Trees in the Coding Arena.</li>}
              </ul>
            </div>
            <button
              type="button"
              onClick={() => navigate('/arena')}
              className="mt-2 text-xs font-mono font-bold text-indigo-400 hover:text-indigo-300 flex items-center gap-1 cursor-pointer"
            >
              <span>Launch Coding Arena</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>
        </div>
      </div>

      {/* Detailed Section & Question Review */}
      <div className="bg-surface p-6 rounded-2xl border border-border space-y-6 shadow-sm">
        <div className="flex items-center justify-between border-b border-border/60 pb-4">
          <div>
            <h2 className="text-base font-bold text-text-primary font-display">
              Detailed Question Review
            </h2>
            <p className="text-xs text-text-muted font-mono">
              Post-examination solution key and candidate response evaluation.
            </p>
          </div>
          <span className="text-xs font-mono text-text-secondary">
            {result.sections?.reduce((sum, s) => sum + (s.questions?.length || 0), 0) || 0} Questions
          </span>
        </div>

        <div className="space-y-6">
          {result.sections?.map((section, sIdx) => (
            <div key={sIdx} className="space-y-3">
              <div className="flex items-center gap-2 border-b border-border/40 pb-2">
                <span className="text-xs font-mono font-bold text-primary-400 uppercase">
                  Section {sIdx + 1}: {section.name}
                </span>
              </div>

              <div className="space-y-3">
                {section.questions?.map((q, qIdx) => {
                  const qInfo = q.questionId || {};
                  const isCorrect = q.status === 'Correct' || (q.userAnswer && q.correctAnswer && q.userAnswer.toLowerCase() === q.correctAnswer.toLowerCase());
                  const isIncorrect = q.status === 'Incorrect' || (q.userAnswer && q.correctAnswer && q.userAnswer.toLowerCase() !== q.correctAnswer.toLowerCase());

                  return (
                    <div
                      key={q._id || qIdx}
                      className="p-4 rounded-xl bg-surface-2 border border-border space-y-3"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-mono font-bold text-primary-400">
                              Q{qIdx + 1}.
                            </span>
                            <span className="text-xs font-medium text-text-primary">
                              {qInfo.questionText || qInfo.title || "Question"}
                            </span>
                          </div>
                        </div>

                        <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold border ${
                          isCorrect
                            ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                            : isIncorrect
                            ? 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                            : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                        }`}>
                          {isCorrect ? 'Correct' : isIncorrect ? 'Incorrect' : 'Skipped'}
                        </span>
                      </div>

                      {/* Answers Breakdown */}
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono bg-surface p-3 rounded-lg border border-border">
                        <div>
                          <span className="text-[10px] text-text-muted block">Your Submitted Answer:</span>
                          <span className={isCorrect ? "text-emerald-400 font-bold" : "text-rose-400 font-medium"}>
                            {q.userAnswer || <span className="text-text-muted italic">Skipped</span>}
                          </span>
                        </div>

                        <div>
                          <span className="text-[10px] text-text-muted block">Official Solution:</span>
                          <span className="text-emerald-400 font-bold">
                            {q.correctAnswer || qInfo.correctAnswer || "Available in solution key"}
                          </span>
                        </div>
                      </div>

                      {/* Explanation Callout if available */}
                      {(qInfo.explanation || q.explanation) && (
                        <div className="p-3 bg-surface rounded-lg border border-border/80 text-xs text-text-secondary leading-relaxed">
                          <span className="font-mono text-[10px] uppercase font-bold text-text-primary block mb-1">
                            Solution Explanation:
                          </span>
                          <p>{qInfo.explanation || q.explanation}</p>
                        </div>
                      )}

                      {/* Targeted Practice Shortcut for Incorrect questions */}
                      {isIncorrect && (
                        <div className="flex items-center justify-between pt-1 text-xs font-mono">
                          <span className="text-text-muted text-[11px]">Recorded in your Mistake Book</span>
                          <button
                            type="button"
                            onClick={() => navigate('/mistakes')}
                            className="text-primary-400 hover:text-primary-300 font-bold flex items-center gap-1 cursor-pointer"
                          >
                            <span>Review Recovery Steps</span>
                            <ArrowRight className="w-3 h-3" />
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
}
