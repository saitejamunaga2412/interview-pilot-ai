import { useState, useEffect, useCallback } from "react";
import API from "../../services/api";
import { FaBuilding, FaSpinner, FaBriefcase, FaChartLine, FaRobot, FaExclamationTriangle } from "react-icons/fa";

function CareerAdvisor() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const fetchAdvisorData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await API.get("/career-advisor/dashboard");
      setData(res.data?.data || null);
    } catch (err) {
      console.error(err);
      setError("Failed to load career advisor data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAdvisorData();
  }, [fetchAdvisorData]);

  const handleRefresh = useCallback(async () => {
    if (refreshing) return;
    try {
      setRefreshing(true);
      setError(null);
      await API.post("/career-intelligence/assessment/trigger");
      await fetchAdvisorData();
    } catch (e) {
      console.error(e);
      setError("Failed to refresh career intelligence.");
    } finally {
      setRefreshing(false);
    }
  }, [refreshing, fetchAdvisorData]);

  if (loading) {
    return (
      <div className="min-h-screen bg-bg-base flex flex-col">
        <div className="flex-1 flex flex-col items-center justify-center text-text-muted">
          <FaSpinner className="animate-spin text-4xl mb-4 text-primary-500" />
          <p>AI Career Advisor is analyzing your profile...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg-base text-text-primary flex flex-col">
      <div className="max-w-6xl mx-auto px-6 py-8 w-full flex-1">
        
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-text-primary flex items-center gap-2">
              <FaChartLine className="text-primary-600 dark:text-primary-400" /> AI Career Advisor
            </h1>
            <p className="text-text-secondary mt-1">
              Your personalized opportunity engine and placement roadmap based on your CareerMemory.
            </p>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="bg-primary-600 text-white px-4 py-2 rounded-lg font-medium hover:bg-primary-700 disabled:opacity-60 cursor-pointer"
          >
            {refreshing ? "Refreshing..." : "Refresh Career Intelligence"}
          </button>
        </div>

        {error && (
          <div role="alert" className="mb-6 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* Left/Main Column: Company Readiness */}
          <div className="lg:col-span-2 space-y-6">
            <h2 className="text-xl font-bold text-text-primary flex items-center gap-2">
              <FaBuilding className="text-primary-600 dark:text-primary-400" /> Target Company Analysis
            </h2>
            
            {data?.readinessReports?.map((report, idx) => (
              <div key={idx} className="bg-surface rounded-xl shadow-sm border border-border p-6">
                <div className="flex justify-between items-start mb-4 border-b border-border pb-4">
                  <div>
                    <h3 className="text-2xl font-bold text-text-primary">{report.company}</h3>
                    <p className="text-sm text-text-secondary mt-1 flex items-center gap-1">
                      <FaRobot className="text-primary-600 dark:text-primary-400"/> AI Predicted Readiness
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-3xl font-black text-primary-600 dark:text-primary-400">{report.companyReadinessScore}%</div>
                    <div className="text-xs text-text-muted font-medium uppercase tracking-wide mt-1">Match Score</div>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4">
                  <div className="bg-rose-500/8 rounded-lg p-4 border border-rose-500/25">
                    <h4 className="font-bold text-rose-700 dark:text-rose-300 flex items-center gap-2 mb-2">
                      <FaExclamationTriangle /> Missing Skills
                    </h4>
                    {report.missingSkills?.length > 0 ? (
                      <ul className="list-disc pl-5 text-sm text-text-primary space-y-1">
                        {report.missingSkills.map((skill, i) => <li key={i}>{skill}</li>)}
                      </ul>
                    ) : (
                      <p className="text-sm text-rose-700 dark:text-rose-300">None detected!</p>
                    )}
                  </div>
                  
                  <div className="bg-primary-500/8 rounded-lg p-4 border border-primary-500/25">
                    <h4 className="font-bold text-primary-700 dark:text-primary-300 mb-2">Recommended Plan</h4>
                    <p className="text-xs text-primary-700 dark:text-primary-400 font-medium mb-3 uppercase tracking-wider">
                      Est. Time: {report.daysRequired} Days
                    </p>
                    <ul className="space-y-2">
                      {report.recommendedPlan?.map((step, i) => (
                        <li key={i} className="flex gap-2 text-sm text-text-primary">
                          <span className="font-bold text-primary-600 dark:text-primary-400">{i + 1}.</span> {step}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            ))}

            {(!data?.readinessReports || data.readinessReports.length === 0) && (
              <div className="bg-surface p-8 rounded-xl text-center border border-border shadow-sm">
                <p className="text-text-muted">No company readiness analysis available yet. Click Refresh Career Intelligence to generate insights.</p>
              </div>
            )}
          </div>

          {/* Right Column: Opportunities & Profile */}
          <div className="space-y-6">
            
            <div className="bg-surface rounded-xl p-6 text-text-primary border border-border shadow-sm">
              <h2 className="text-lg font-bold mb-4 border-b border-border pb-2">Your Career Profile</h2>
              <div className="space-y-3">
                <div className="flex justify-between items-center">
                  <span className="text-text-secondary text-sm">Overall Readiness</span>
                  <span className="font-bold text-emerald-700 dark:text-emerald-400">{data?.memoryStats?.placementReadinessScore}%</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-text-secondary text-sm">Resume Score</span>
                  <span className="font-bold text-amber-700 dark:text-amber-400">{data?.memoryStats?.resumeScore}%</span>
                </div>
                
                <div className="pt-3 border-t border-border">
                  <span className="text-text-secondary text-sm block mb-2">Strong Concepts</span>
                  <div className="flex flex-wrap gap-2">
                    {data?.memoryStats?.strongTopics?.length > 0 ? 
                      data.memoryStats.strongTopics.map(t => (
                        <span key={t} className="text-xs bg-surface-2 border border-border px-2 py-1 rounded text-text-primary">{t}</span>
                      )) : <span className="text-xs text-text-muted">None yet</span>
                    }
                  </div>
                </div>
              </div>
            </div>

            <div className="bg-surface rounded-xl p-6 border border-border shadow-sm">
              <h2 className="text-lg font-bold text-text-primary mb-4 flex items-center gap-2">
                <FaBriefcase className="text-primary-600 dark:text-primary-400"/> Recommended Opportunities
              </h2>
              <div className="space-y-3">
                {data?.opportunities?.map((opp, idx) => (
                  <div key={idx} className="bg-surface-2 p-4 rounded-lg border border-border hover:border-primary-500/40 transition cursor-pointer">
                    <div className="flex justify-between items-start mb-1">
                      <h3 className="font-bold text-text-primary">{opp.title}</h3>
                      <span className="bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 text-xs font-bold px-2 py-0.5 rounded">
                        {opp.matchScore}% Match
                      </span>
                    </div>
                    <p className="text-sm text-text-secondary">{opp.company} &bull; {opp.type}</p>
                  </div>
                ))}
              </div>
            </div>

          </div>
        </div>
      </div>
    </div>
  );
}

export default CareerAdvisor;
