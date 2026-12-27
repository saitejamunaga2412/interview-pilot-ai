import React from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ArrowRight, CheckCircle2 } from 'lucide-react';
import { cn } from '../../utils/cn';

export default function TopicCard({ topic }) {
  if (!topic) return null;

  const progress = topic.progress || {};
  const mastery = progress.masteryPercentage || 0;
  const level = progress.status || 'Not Started';
  const domain = topic.domainType || (topic.category === 'Reasoning' ? 'Reasoning' : 'Aptitude');
  const targetRoute = domain === 'Reasoning' ? `/reasoning/${topic.topicId}` : `/aptitude/${topic.topicId}`;

  const getMasteryBadgeClass = (lvl, pct) => {
    if (pct >= 85 || lvl === 'Mastered' || lvl === 'Strong') {
      return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
    }
    if (pct >= 50 || lvl === 'Developing' || lvl === 'Beginner') {
      return 'bg-primary-500/10 text-primary-400 border-primary-500/20';
    }
    if (lvl === 'Needs Revision') {
      return 'bg-rose-500/10 text-rose-400 border-rose-500/20';
    }
    return 'bg-surface-2 text-text-muted border-border';
  };

  return (
    <div className="bg-surface rounded-2xl p-5 border border-border hover:border-primary-500/40 hover:shadow-md transition-all flex flex-col justify-between group">
      <div className="space-y-3">
        {/* Category & Mastery Badge */}
        <div className="flex justify-between items-start gap-2">
          <span className="text-[10px] font-mono font-semibold uppercase tracking-wider text-text-muted bg-surface-2 px-2 py-0.5 rounded border border-border truncate max-w-[160px]">
            {topic.subCategory || domain}
          </span>
          <span
            className={cn(
              'text-[10px] font-mono font-semibold px-2 py-0.5 rounded-full border shrink-0',
              getMasteryBadgeClass(level, mastery)
            )}
          >
            {level} • {mastery}%
          </span>
        </div>

        {/* Title & Description */}
        <div>
          <h3 className="text-base font-bold text-text-primary group-hover:text-primary-400 transition-colors font-display line-clamp-1">
            {topic.title}
          </h3>
          <p className="text-text-secondary text-xs line-clamp-2 mt-1 leading-relaxed">
            {topic.placementImportance || topic.definition || 'Core campus recruitment topic.'}
          </p>
        </div>

        {/* Progress Bar */}
        <div className="space-y-1 pt-1">
          <div className="w-full bg-surface-2 h-1.5 rounded-full overflow-hidden border border-border/50">
            <div
              className={cn(
                'h-full rounded-full transition-all duration-500',
                mastery >= 85
                  ? 'bg-emerald-500'
                  : mastery >= 50
                  ? 'bg-primary-500'
                  : 'bg-primary-600/60'
              )}
              style={{ width: `${mastery}%` }}
            />
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex items-center gap-2 pt-4 mt-3 border-t border-border">
        <Link
          to={`${targetRoute}?tab=learn`}
          className="flex-1 py-2 px-3 bg-surface-2 hover:bg-surface-hover border border-border text-text-primary font-semibold text-xs rounded-xl flex items-center justify-center gap-1.5 transition-colors"
        >
          <BookOpen className="w-3.5 h-3.5 text-primary-400" />
          <span>Learn</span>
        </Link>

        <Link
          to={targetRoute}
          className="flex-1 py-2 px-3 bg-primary-600 hover:bg-primary-500 text-white font-bold text-xs rounded-xl flex items-center justify-center gap-1.5 shadow-sm shadow-primary-500/20 active:scale-[0.98] transition-all"
        >
          <span>Practice</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>
    </div>
  );
}

