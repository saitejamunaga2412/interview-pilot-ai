import {
  FaArrowUp,
  FaLightbulb,
  FaCheckCircle,
  FaExclamationTriangle,
  FaBookOpen,
  FaBullseye,
  FaRunning
} from "react-icons/fa";

function RecommendationCard({
  profile = {},
  totalInterviews = 0,
  avgScore = 0,
  insights = null,
  loading = false
}) {
  const defaultRecs = [];
  if ((profile.completion || 0) < 80) {
    defaultRecs.push("Complete your profile to improve placement readiness.");
  }
  if (!profile.resumeUploaded) {
    defaultRecs.push("Upload your resume to get AI-powered feedback.");
  }
  if (avgScore < 60 && totalInterviews > 0) {
    defaultRecs.push("Practice more mock interviews to improve your score.");
  }
  if (totalInterviews === 0) {
    defaultRecs.push("Start your first mock interview to get custom insights.");
  }

  if (loading) {
    return (
      <div className="bg-surface rounded-2xl border border-border p-6 animate-pulse">
        <div className="h-6 bg-surface-2 rounded w-1/3 mb-4"></div>
        <div className="space-y-3">
          <div className="h-4 bg-surface-2 rounded w-full"></div>
          <div className="h-4 bg-surface-2 rounded w-5/6"></div>
          <div className="h-4 bg-surface-2 rounded w-4/5"></div>
        </div>
      </div>
    );
  }

  // If no detailed insights are available yet (no completed interviews or resume), show basic setup reminders
  if (!insights || (totalInterviews === 0 && !profile.resumeUploaded)) {
    return (
      <div className="bg-surface rounded-2xl border border-border p-6 shadow-sm">
        <h2 className="text-xl font-semibold mb-4 text-text-primary flex items-center gap-2">
          <FaLightbulb className="text-amber-500" />
          AI Recommendations
        </h2>
        <ul className="space-y-3 text-text-secondary">
          {(defaultRecs ?? []).map((item, index) => (
            <li key={index} className="flex items-start gap-3">
              <span className="text-primary-500 mt-1">&bull;</span>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  const { strengths, weaknesses, studyPlan, topicRecommendations, performanceTrends } = insights;

  return (
    <div className="space-y-6">
      {/* Overview stats block */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {performanceTrends?.mostPracticedRole && performanceTrends.mostPracticedRole !== "None" && (
          <div className="bg-primary-500/10 rounded-2xl p-5 border border-primary-500/25 flex items-center gap-4">
            <div className="p-3 bg-primary-600 text-white rounded-xl">
              <FaBullseye size={20} />
            </div>
            <div>
              <p className="text-xs text-primary-700 dark:text-primary-300 font-semibold uppercase tracking-wider">Most Practiced</p>
              <p className="text-lg font-bold text-text-primary">{performanceTrends.mostPracticedRole}</p>
            </div>
          </div>
        )}

        {performanceTrends?.improvementRate !== undefined && totalInterviews >= 2 && (
          <div className="bg-emerald-500/10 rounded-2xl p-5 border border-emerald-500/25 flex items-center gap-4">
            <div className="p-3 bg-emerald-600 text-white rounded-xl">
              <FaArrowUp size={20} />
            </div>
            <div>
              <p className="text-xs text-emerald-700 dark:text-emerald-400 font-semibold uppercase tracking-wider">Score Progression</p>
              <p className="text-lg font-bold text-text-primary">
                {performanceTrends.improvementRate >= 0 ? "+" : ""}
                {performanceTrends.improvementRate}% improvement rate
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Main Insights Panel */}
      <div className="bg-surface rounded-2xl border border-border p-6 shadow-sm">
        <h2 className="text-xl font-bold text-text-primary mb-6 flex items-center gap-2 border-b border-border pb-4">
          <FaLightbulb className="text-amber-500" />
          AI Career &amp; Prep Insights
        </h2>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Strengths */}
          <div className="bg-emerald-500/8 rounded-xl p-5 border border-emerald-500/25">
            <h3 className="text-md font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-2 mb-3">
              <FaCheckCircle className="text-emerald-600 dark:text-emerald-400" />
              Key Strengths
            </h3>
            {strengths && strengths.length > 0 ? (
              <ul className="space-y-2 text-sm text-text-primary">
                {(strengths ?? []).map((str, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-emerald-600 dark:text-emerald-400 font-bold">&bull;</span>
                    <span>{str}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted italic">No strengths observed yet. Keep practicing!</p>
            )}
          </div>

          {/* Weaknesses */}
          <div className="bg-rose-500/8 rounded-xl p-5 border border-rose-500/25">
            <h3 className="text-md font-bold text-rose-700 dark:text-rose-300 flex items-center gap-2 mb-3">
              <FaExclamationTriangle className="text-rose-600 dark:text-rose-400" />
              Areas to Improve
            </h3>
            {weaknesses && weaknesses.length > 0 ? (
              <ul className="space-y-2 text-sm text-text-primary">
                {(weaknesses ?? []).map((weak, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-rose-600 dark:text-rose-400 font-bold">&bull;</span>
                    <span>{weak}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-text-muted italic">No specific weaknesses identified yet.</p>
            )}
          </div>
        </div>

        {/* Topic Recommendations */}
        {topicRecommendations && topicRecommendations.length > 0 && (
          <div className="mt-6">
            <h3 className="text-md font-bold text-text-primary mb-3 flex items-center gap-2">
              <FaBookOpen className="text-primary-600 dark:text-primary-400" />
              Next Recommended Topics to Practice
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {(topicRecommendations ?? []).map((rec, i) => (
                <div key={i} className="border border-border rounded-xl p-3 bg-surface-2 hover:bg-surface-hover transition">
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-bold text-sm text-text-primary">{rec?.topic}</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                      rec?.priority === "High"
                        ? "bg-rose-500/15 text-rose-700 dark:text-rose-300"
                        : "bg-blue-500/15 text-blue-700 dark:text-blue-300"
                    }`}>
                      {rec?.priority} Priority
                    </span>
                  </div>
                  <p className="text-xs text-text-secondary">{rec?.reason}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Study Plan Section */}
        {studyPlan && (
          <div className="mt-6 border-t border-border pt-5">
            <h3 className="text-md font-bold text-text-primary mb-3 flex items-center gap-2">
              <FaRunning className="text-primary-600 dark:text-primary-400" />
              Personalized Practice Plan
            </h3>
            <div className="bg-primary-500/10 border-l-4 border-primary-500 p-4 rounded-r-xl">
              <p className="text-sm text-text-primary leading-relaxed font-medium">
                {studyPlan}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default RecommendationCard;