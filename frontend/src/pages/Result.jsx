import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Award, Clock, CheckCircle2, AlertTriangle, ArrowRight,
  FileText, Download, Sparkles, BookOpen, Layers, Check
} from "lucide-react";
import API from "../services/api";
import ScoreCard from "../components/ScoreCard";
import { downloadInterviewReport } from "../services/reportService";
import { useToast } from "../components/ui/Toast";

export default function Result() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [history, setHistory] = useState([]);
  const [averageScore, setAverageScore] = useState(0);
  const [strengths, setStrengths] = useState([]);
  const [weaknesses, setWeaknesses] = useState([]);
  const [downloading, setDownloading] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadHistory();
  }, []);

  const loadHistory = async () => {
    try {
      setLoading(true);
      const response = await API.get("/result/history");
      const payload = response.data?.data;
      const records = payload?.sessions ?? payload ?? [];
      const sessionList = Array.isArray(records) ? records : [];
      setHistory(sessionList);

      if (sessionList.length > 0) {
        const total = sessionList.reduce(
          (sum, item) => sum + (item.overallScore || 0),
          0
        );
        const avg = Math.round(total / sessionList.length);
        setAverageScore(avg);

        if (avg >= 70) {
          setStrengths([
            "Strong communication clarity and structured thought process",
            "Effective use of STAR method for behavioral responses",
            "Solid core technical and architectural understanding"
          ]);
          setWeaknesses([
            "Elaborate more on distributed system edge cases",
            "Include more quantitative metrics and concrete KPIs in responses"
          ]);
        } else {
          setStrengths([
            "Addressed key conceptual questions with good effort",
            "Demonstrated enthusiasm and good domain familiarity"
          ]);
          setWeaknesses([
            "Need deeper technical explanation of core principles",
            "Structure answers more methodically using STAR framework",
            "Practice pacing and time management for timed responses"
          ]);
        }
      }
    } catch (error) {
      console.error("History fetch error:", error);
      addToast("Failed to load interview history", "error");
    } finally {
      setLoading(false);
    }
  };

  const downloadLatestReport = async () => {
    const latestSession = history[0];
    const sessionId = latestSession?._id;

    if (!sessionId) {
      addToast("No completed interview session found to download", "warning");
      return;
    }

    try {
      setDownloading(true);
      await downloadInterviewReport(sessionId, {
        session: latestSession,
        questions: []
      });
      addToast("Interview dossier downloaded successfully!", "success");
    } catch (error) {
      console.error("Download failed:", error);
      addToast("Failed to generate report PDF", "error");
    } finally {
      setDownloading(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto py-12 px-4 text-center">
        <div className="w-8 h-8 border-2 border-primary-500 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
        <p className="text-sm font-mono text-text-muted">Loading Performance Dossier...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg-base text-text-primary p-6 sm:p-8 animate-fade-in text-left">
      <div className="max-w-5xl mx-auto space-y-8">

        {/* Header */}
        <div className="bg-surface border border-border rounded-2xl shadow-sm p-6 sm:p-8 space-y-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-primary-500/15 border border-primary-500/30 font-mono text-[10px] font-bold text-primary-400 uppercase tracking-wider">
              <Award className="w-3.5 h-3.5 text-primary-400" />
              INTERVIEW DOSSIER
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-text-primary font-display">
            Interview Performance Report
          </h1>
          <p className="text-text-secondary text-xs sm:text-sm">
            Detailed aggregate analytics and historical breakdown of your mock interview performance.
          </p>
        </div>

        {/* Overall Score */}
        <div className="bg-surface border border-border rounded-2xl shadow-sm overflow-hidden">
          <ScoreCard
            score={averageScore}
            label="Average Readiness Index"
            subtitle="Calculated across all completed mock interviews"
          />
        </div>

        {/* Strengths and Weaknesses */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

          {/* Strengths */}
          <div className="bg-surface border border-emerald-500/25 rounded-2xl shadow-sm p-6 relative overflow-hidden space-y-4">
            <div className="flex items-center gap-2 border-b border-border/60 pb-3">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <h2 className="text-sm font-bold text-text-primary font-mono uppercase tracking-wider">
                Demonstrated Strengths
              </h2>
            </div>

            <div className="space-y-2.5">
              {strengths.map((item, index) => (
                <div
                  key={index}
                  className="bg-surface-2 border border-border rounded-xl p-3.5 flex items-start gap-3 text-xs text-text-primary"
                >
                  <Check className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{item}</span>
                </div>
              ))}
              {strengths.length === 0 && (
                <p className="text-xs text-text-muted italic">Complete your first mock interview to calibrate strengths.</p>
              )}
            </div>
          </div>

          {/* Weaknesses */}
          <div className="bg-surface border border-amber-500/25 rounded-2xl shadow-sm p-6 relative overflow-hidden space-y-4">
            <div className="flex items-center gap-2 border-b border-border/60 pb-3">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              <h2 className="text-sm font-bold text-text-primary font-mono uppercase tracking-wider">
                Target Growth Areas
              </h2>
            </div>

            <div className="space-y-2.5">
              {weaknesses.map((item, index) => (
                <div
                  key={index}
                  className="bg-surface-2 border border-border rounded-xl p-3.5 flex items-start gap-3 text-xs text-text-primary"
                >
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                  <span>{item}</span>
                </div>
              ))}
              {weaknesses.length === 0 && (
                <p className="text-xs text-text-muted italic">No critical weak areas identified yet.</p>
              )}
            </div>
          </div>

        </div>

        {/* PDF Download Dossier Card */}
        <div className="bg-surface border border-border rounded-2xl shadow-sm p-6 sm:p-8 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-primary-500/10 border border-primary-500/20 text-primary-400 flex items-center justify-center mx-auto">
            <FileText className="w-6 h-6" />
          </div>

          <div className="space-y-1">
            <h2 className="text-lg font-bold text-text-primary font-display">
              Official Evaluation Dossier
            </h2>
            <p className="text-text-muted text-xs max-w-md mx-auto">
              Export a comprehensive evaluation dossier containing detailed transcript answers, rubric scores, and AI recruiter feedback.
            </p>
          </div>

          <div className="pt-2">
            <button
              onClick={downloadLatestReport}
              disabled={downloading || history.length === 0}
              className={`px-8 py-3 rounded-xl font-mono text-xs font-bold inline-flex items-center justify-center gap-2 shadow-sm transition-all cursor-pointer ${
                downloading || history.length === 0
                  ? "bg-surface-2 text-text-muted cursor-not-allowed border border-border"
                  : "bg-primary-600 hover:bg-primary-500 text-white shadow-primary-500/20 active:scale-95"
              }`}
            >
              <Download className="w-4 h-4" />
              <span>{downloading ? "Generating PDF Dossier..." : "Download Official PDF Dossier"}</span>
            </button>
          </div>
        </div>

      </div>
    </div>
  );
}
