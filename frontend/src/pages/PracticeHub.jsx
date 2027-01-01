import React, { useEffect, useState, Suspense, lazy } from "react";
import { useNavigate } from "react-router-dom";
import {
  Code2,
  Calculator,
  Brain,
  ArrowRight,
  Compass,
  CheckCircle2,
  Sparkles,
  Clock,
  Layers,
  Target,
} from "lucide-react";
import api from "../services/api";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";

const DSAVisualizerEngine = lazy(() => import("../components/learning/DSAVisualizerEngine"));

export default function PracticeHub() {
  const navigate = useNavigate();
  const [recs, setRecs] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadPracticeOverview() {
      try {
        setLoading(true);
        const [recRes, dashRes] = await Promise.allSettled([
          api.get("/recommendations?context=practice"),
          api.get("/dashboard/global"),
        ]);
        if (!active) return;
        if (recRes.status === "fulfilled") {
          setRecs(recRes.value.data?.data || []);
        }
        if (dashRes.status === "fulfilled") {
          setStats(dashRes.value.data?.data || null);
        }
      } catch {
        // graceful fallback
      } finally {
        if (active) setLoading(false);
      }
    }
    loadPracticeOverview();
    return () => {
      active = false;
    };
  }, []);

  const codingSolved = stats?.codingStats?.problemsSolved || 0;
  const aptitudeSolved = stats?.aptitudeStats?.questionsSolved || 0;
  const aptitudeAccuracy = stats?.aptitudeStats?.accuracy;

  const pillars = [
    {
      id: "coding",
      title: "Coding Practice Arena",
      badge: "DSA & Algorithms",
      desc: "Topic-wise DSA challenges, difficulty filters, starter code templates, and Judge0 code execution.",
      metric: `${codingSolved} accepted submissions`,
      route: "/arena",
      cta: "Open Coding Arena",
      icon: Code2,
      highlights: ["Topic & pattern filters", "Judge0 code runner", "Submission history & Mistake sync"],
    },
    {
      id: "aptitude",
      title: "Aptitude Practice",
      badge: "Quant · Logical · Verbal",
      desc: "Company-calibrated quantitative, logical, and verbal drills with timed practice and step-by-step explanations.",
      metric: aptitudeSolved > 0 ? `${aptitudeSolved} tests (${aptitudeAccuracy || 0}% avg)` : "No timed drills recorded yet",
      route: "/aptitude",
      cta: "Open Aptitude Drills",
      icon: Calculator,
      highlights: ["Quantitative & probability", "Timed exam simulation", "Detailed answer key"],
    },
    {
      id: "reasoning",
      title: "Reasoning Practice",
      badge: "Patterns & Puzzles",
      desc: "Analytical reasoning, sequence recognition, puzzles, and speed-focused timed problem sets.",
      metric: "Interactive reasoning modules",
      route: "/reasoning",
      cta: "Open Reasoning Drills",
      icon: Brain,
      highlights: ["Sequence & puzzle drills", "Formula & pattern notes", "Mistake review queue"],
    },
  ];

  return (
    <div className="p-4 sm:p-6 max-w-6xl mx-auto space-y-6 text-text-primary">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-4">
        <div>
          <span className="text-xs font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
            Unified Practice Workspace
          </span>
          <h1 className="text-2xl sm:text-3xl font-bold font-display text-text-primary mt-1">
            Practice Technical, Aptitude & Reasoning
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            All misses automatically log to Mistake Book so you can revise the underlying Learning Hub concept.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button variant="outline" size="sm" onClick={() => navigate("/learning/sql-l1-fundamentals")}>
            SQL Sandbox Lab
          </Button>
          <Button variant="outline" size="sm" onClick={() => navigate("/mistakes")}>
            Mistake Book
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate("/assessment")}>
            Take Assessment
            <ArrowRight className="w-4 h-4 ml-1" />
          </Button>
        </div>
      </div>

      {/* Three Practice Pillars */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {pillars.map((p) => {
          const Icon = p.icon;
          return (
            <Card key={p.id} className="p-5 flex flex-col justify-between space-y-4 border border-border">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="w-10 h-10 rounded-xl bg-primary-500/10 text-primary-600 dark:text-primary-400 flex items-center justify-center border border-primary-500/20">
                    <Icon className="w-5 h-5" />
                  </div>
                  <Badge className="bg-surface-2 text-text-secondary border-border">{p.badge}</Badge>
                </div>
                <div>
                  <h2 className="text-lg font-bold text-text-primary">{p.title}</h2>
                  <p className="text-xs text-text-secondary mt-1 leading-relaxed">{p.desc}</p>
                </div>
                <div className="text-xs font-mono font-medium text-text-primary bg-surface-2 px-3 py-2 rounded-lg border border-border">
                  {p.metric}
                </div>
                <ul className="space-y-1.5 text-xs text-text-secondary">
                  {p.highlights.map((h) => (
                    <li key={h} className="flex items-center gap-2">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" />
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Button className="w-full justify-center" onClick={() => navigate(p.route)}>
                {p.cta}
                <ArrowRight className="w-4 h-4 ml-1.5" />
              </Button>
            </Card>
          );
        })}
      </div>

      {/* Personalized Practice Recommendations */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-primary-600 dark:text-primary-400" />
            Recommended Practice For Your Profile
          </h2>
          <Button variant="outline" size="sm" onClick={() => navigate("/learning")}>
            Browse Lessons
          </Button>
        </div>

        {loading ? (
          <Card className="p-6 text-sm text-text-muted">Loading practice recommendations...</Card>
        ) : recs.length === 0 ? (
          <Card className="p-6 text-sm text-text-secondary">
            Complete an initial diagnostic or coding challenge to unlock personalized practice targets.
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {recs.slice(0, 4).map((rec, idx) => (
              <Card key={rec.id || idx} className="p-4 border border-border flex flex-col justify-between gap-3">
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <Badge className="bg-primary-500/10 text-primary-600 dark:text-primary-400 border-primary-500/25">
                      {rec.domain || rec.type || "Practice"}
                    </Badge>
                    {rec.estimatedMinutes && (
                      <span className="text-xs text-text-muted flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {rec.estimatedMinutes} min
                      </span>
                    )}
                  </div>
                  <h3 className="text-sm font-bold text-text-primary">{rec.title}</h3>
                  <p className="text-xs text-text-secondary">{rec.why || rec.reason}</p>
                  {rec.expectedOutcome && (
                    <p className="text-xs text-emerald-700 dark:text-emerald-300 font-medium">
                      Outcome: {rec.expectedOutcome}
                    </p>
                  )}
                </div>
                <Button size="sm" variant="outline" onClick={() => navigate(rec.route || rec.path || "/arena")}>
                  {rec.actionLabel || rec.cta || "Start Practice"}
                  <ArrowRight className="w-3.5 h-3.5 ml-1" />
                </Button>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Embedded Interactive DSA Visualizer Lab */}
      <Suspense fallback={<Card className="p-6 text-xs text-text-muted">Loading DSA Visualizer Lab...</Card>}>
        <DSAVisualizerEngine initialAlgorithm="binary-search" />
      </Suspense>
    </div>
  );
}
