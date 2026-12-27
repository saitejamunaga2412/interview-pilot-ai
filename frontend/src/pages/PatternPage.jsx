import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { codingService } from '../services/codingService';
import { LoadingState, ErrorState } from '../components/ui/States';
import { BookOpen, CheckCircle2, AlertTriangle, Code2, ChevronRight, Sparkles, Layers } from 'lucide-react';
import TopicPractice from '../components/learning/TopicPractice';

export default function PatternPage() {
  const { patternId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchPattern = async () => {
      setLoading(true);
      try {
        const res = await codingService.getPatternDetails(patternId);
        setData(res.data);
      } catch (err) {
        setError(err.response?.data?.message || err.message);
      } finally {
        setLoading(false);
      }
    };
    fetchPattern();
  }, [patternId]);

  if (loading) return <LoadingState text="Loading Algorithmic Pattern Engine..." />;
  if (error) return <ErrorState message={error} onRetry={() => window.location.reload()} />;
  if (!data || !data.pattern) return <ErrorState message="Pattern specification not found" />;

  const { pattern, problems } = data;

  return (
    <div className="p-6 md:p-10 max-w-6xl mx-auto space-y-10 pb-32">
      {/* Header */}
      <div className="space-y-4">
        <div className="flex items-center gap-2 text-xs font-mono font-medium text-text-muted">
          <Link to="/arena" className="hover:text-primary-600 transition-colors">Coding Arena</Link>
          <ChevronRight size={14} />
          <span className="text-primary-600 dark:text-primary-400">{pattern.name}</span>
        </div>
        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20 uppercase tracking-wider">
          <Sparkles className="w-3 h-3" />
          <span>Algorithmic Design Pattern</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-text-primary font-display">{pattern.name} Pattern</h1>
        <p className="text-base sm:text-lg text-text-secondary max-w-3xl leading-relaxed">{pattern.description}</p>
      </div>

      <div className="grid lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2 space-y-8">

          {/* When to Use */}
          <section className="bg-surface rounded-2xl p-6 sm:p-8 border border-border shadow-xs space-y-4">
            <h2 className="text-xl font-bold flex items-center gap-2 text-text-primary font-display">
              <BookOpen className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>When to Apply This Pattern</span>
            </h2>
            <ul className="space-y-2.5">
              {pattern.whenToUse?.map((tip, idx) => (
                <li key={idx} className="flex items-start gap-3 text-xs sm:text-sm text-text-secondary leading-relaxed">
                  <span className="mt-2 w-1.5 h-1.5 rounded-full bg-primary-500 shrink-0" />
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
          </section>

          {/* Visual Intuition */}
          <section className="space-y-3">
            <h2 className="text-xl font-bold text-text-primary font-display flex items-center gap-2">
              <Layers className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>Visual Intuition & Structural Invariant</span>
            </h2>
            <div className="bg-surface-2/60 p-6 rounded-2xl border border-border shadow-xs font-mono text-xs text-text-primary overflow-x-auto leading-relaxed">
              <pre className="whitespace-pre-wrap">{pattern.visualExample}</pre>
            </div>
          </section>

          {/* Practice Section */}
          <section className="pt-6">
            <h2 className="text-xl font-bold mb-6 flex items-center gap-2 text-text-primary font-display">
              <Code2 className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>Target Practice Problems</span>
            </h2>
            <TopicPractice questions={problems} />
          </section>
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          <div className="bg-surface border border-border p-6 rounded-2xl shadow-xs space-y-4">
            <h3 className="font-bold text-sm text-text-primary flex items-center gap-2 font-display">
              <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              <span>Pattern Recognition Cues</span>
            </h3>
            <ul className="space-y-3">
              {pattern.recognitionTips?.map((tip, idx) => (
                <li key={idx} className="text-xs text-text-secondary border-b border-border/60 pb-2.5 last:border-0 last:pb-0 leading-relaxed">
                  {tip}
                </li>
              ))}
            </ul>
          </div>

          <div className="bg-rose-500/5 dark:bg-rose-500/10 border border-rose-500/20 p-6 rounded-2xl shadow-xs space-y-4">
            <h3 className="font-bold text-sm text-rose-600 dark:text-rose-400 flex items-center gap-2 font-display">
              <AlertTriangle className="w-4 h-4" />
              <span>Common Pitfalls & Bugs</span>
            </h3>
            <ul className="space-y-2.5">
              {pattern.commonMistakes?.map((mistake, idx) => (
                <li key={idx} className="text-xs text-text-secondary leading-relaxed flex items-start gap-2">
                  <span className="text-rose-500 font-bold">•</span>
                  <span>{mistake}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
