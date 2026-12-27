// frontend/src/pages/company/CompanyList.jsx
import React, { useState, useEffect, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import {
  Search,
  Building2,
  Star,
  FileText,
  Code2,
  HelpCircle,
  Filter,
  X,
  RotateCcw,
  ArrowRight,
  GraduationCap,
  Sparkles,
  Layers,
  Briefcase
} from "lucide-react";
import { getCompanies } from "../../services/companyService";
import { Button } from "../../components/ui/Button";
import { Badge } from "../../components/ui/Badge";
import { LoadingState, EmptyState } from "../../components/ui/States";

export default function CompanyList() {
  const [companies, setCompanies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState("all");
  const [difficultyFilter, setDifficultyFilter] = useState("all");
  const [sortBy, setSortBy] = useState("name-asc");
  const navigate = useNavigate();

  useEffect(() => {
    loadCompanies();
  }, []);

  const loadCompanies = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getCompanies();
      // Filter out legacy artifact 'list' if present
      const valid = (data || []).filter(c => c && c.name && c.name.toLowerCase() !== "list");
      setCompanies(valid);
    } catch (err) {
      console.error("Failed to load companies:", err);
      setError("Unable to connect to company directory. Please check your connection and retry.");
    } finally {
      setLoading(false);
    }
  };

  // Extract actual unique tiers from real stored company records
  const availableTiers = useMemo(() => {
    const set = new Set();
    companies.forEach(c => {
      if (c.tier) set.add(c.tier);
    });
    return Array.from(set).sort();
  }, [companies]);

  // Client-side filtering and sorting for instant responsiveness
  const filteredAndSortedCompanies = useMemo(() => {
    let result = [...companies];

    // Search by name or required skill
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      result = result.filter(c =>
        c.name.toLowerCase().includes(q) ||
        (c.requiredSkills && c.requiredSkills.some(s => s.toLowerCase().includes(q)))
      );
    }

    // Filter by tier
    if (tierFilter !== "all") {
      result = result.filter(c => c.tier === tierFilter);
    }

    // Filter by difficulty
    if (difficultyFilter !== "all") {
      if (difficultyFilter === "easy") {
        result = result.filter(c => (c.difficultyLevel || 5) <= 5);
      } else if (difficultyFilter === "medium") {
        result = result.filter(c => (c.difficultyLevel || 5) >= 6 && (c.difficultyLevel || 5) <= 7);
      } else if (difficultyFilter === "hard") {
        result = result.filter(c => (c.difficultyLevel || 5) >= 8);
      }
    }

    // Sorting
    result.sort((a, b) => {
      if (sortBy === "name-asc") return a.name.localeCompare(b.name);
      if (sortBy === "name-desc") return b.name.localeCompare(a.name);
      if (sortBy === "diff-asc") return (a.difficultyLevel || 0) - (b.difficultyLevel || 0);
      if (sortBy === "diff-desc") return (b.difficultyLevel || 0) - (a.difficultyLevel || 0);
      return 0;
    });

    return result;
  }, [companies, search, tierFilter, difficultyFilter, sortBy]);

  const hasActiveFilters = search.trim() !== "" || tierFilter !== "all" || difficultyFilter !== "all";

  const clearAllFilters = () => {
    setSearch("");
    setTierFilter("all");
    setDifficultyFilter("all");
    setSortBy("name-asc");
  };

  const getDifficultyBadge = (level = 5) => {
    if (level >= 8) {
      return (
        <span className="px-2 py-0.5 rounded-md font-mono text-[11px] font-bold bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/25">
          Level {level}/10 • Rigorous
        </span>
      );
    }
    if (level >= 6) {
      return (
        <span className="px-2 py-0.5 rounded-md font-mono text-[11px] font-bold bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/25">
          Level {level}/10 • Moderate
        </span>
      );
    }
    return (
      <span className="px-2 py-0.5 rounded-md font-mono text-[11px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25">
        Level {level}/10 • Standard
      </span>
    );
  };

  return (
    <div className="min-h-screen bg-bg-base text-text-primary py-8 sm:py-10 px-4 sm:px-6 lg:px-8 transition-colors">
      <div className="max-w-7xl mx-auto space-y-8">

        {/* Header Section */}
        <header className="max-w-3xl space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-mono font-semibold bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/20 uppercase tracking-wider">
            <GraduationCap className="w-3.5 h-3.5" />
            <span>Placement Operating System • Company Hub</span>
          </div>
          <h1 className="text-3xl sm:text-4xl md:text-5xl font-extrabold tracking-tight font-display">
            Company <span className="text-primary-600 dark:text-primary-400">Preparation Hub</span>
          </h1>
          <p className="text-sm sm:text-base text-text-secondary leading-relaxed">
            Targeted preparation for top recruiters with authentic exam patterns, verified aptitude banks, coding problem suites, and customized roadmaps.
          </p>
        </header>

        {/* Filter & Search Bar */}
        <div className="bg-surface rounded-2xl p-4 sm:p-5 shadow-sm border border-border space-y-4">
          <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center">

            {/* Search Input */}
            <div className="relative flex-1">
              <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-text-muted w-4 h-4" />
              <input
                type="text"
                value={search}
                onChange={e => setSearch(e.target.value)}
                placeholder="Search by company name or skill (e.g., Google, Amazon, React)..."
                className="w-full pl-10 pr-9 py-2.5 rounded-xl border border-border bg-surface-2/60 text-text-primary placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary-500 text-sm transition-all"
              />
              {search && (
                <button
                  onClick={() => setSearch("")}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-primary p-1 cursor-pointer"
                  aria-label="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {/* Filter Group */}
            <div className="flex flex-wrap sm:flex-nowrap items-center gap-2.5">
              {/* Tier Filter */}
              <div className="flex items-center gap-1.5 flex-1 sm:flex-initial">
                <span className="text-xs font-semibold text-text-muted whitespace-nowrap font-mono">Tier:</span>
                <select
                  id="tier-filter"
                  value={tierFilter}
                  onChange={e => setTierFilter(e.target.value)}
                  className="w-full sm:w-auto py-2 px-3 rounded-xl border border-border bg-surface-2 text-text-primary text-xs font-medium focus:outline-none focus:ring-2 focus:ring-primary-500 cursor-pointer"
                >
                  <option value="all">All Tiers</option>
                  {availableTiers.map(t => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
              </div>

              {/* Difficulty Filter */}
              <div className="flex items-center gap-1.5 flex-1 sm:flex-initial">
                <span className="text-xs font-semibold text-text-muted whitespace-nowrap font-mono">Difficulty:</span>
                <select
                  id="difficulty-filter"
                  value={difficultyFilter}
                  onChange={e => setDifficultyFilter(e.target.value)}
                  className="w-full sm:w-auto py-2 px-3 rounded-xl border border-border bg-surface-2 text-text-primary text-xs font-medium focus:outline-none focus:ring-2 focus:ring-primary-500 cursor-pointer"
                >
                  <option value="all">All Levels</option>
                  <option value="easy">Standard (1-5)</option>
                  <option value="medium">Moderate (6-7)</option>
                  <option value="hard">Rigorous (8-10)</option>
                </select>
              </div>

              {/* Sort Filter */}
              <div className="flex items-center gap-1.5 flex-1 sm:flex-initial">
                <span className="text-xs font-semibold text-text-muted whitespace-nowrap font-mono">Sort:</span>
                <select
                  id="sort-filter"
                  value={sortBy}
                  onChange={e => setSortBy(e.target.value)}
                  className="w-full sm:w-auto py-2 px-3 rounded-xl border border-border bg-surface-2 text-text-primary text-xs font-medium focus:outline-none focus:ring-2 focus:ring-primary-500 cursor-pointer"
                >
                  <option value="name-asc">Name (A-Z)</option>
                  <option value="name-desc">Name (Z-A)</option>
                  <option value="diff-desc">Difficulty (High → Low)</option>
                  <option value="diff-asc">Difficulty (Low → High)</option>
                </select>
              </div>
            </div>
          </div>

          {/* Active Filter Indicators & Clear */}
          {hasActiveFilters && (
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border text-xs">
              <div className="flex items-center gap-2 text-text-muted">
                <Filter className="w-3.5 h-3.5 text-primary-500" />
                <span>
                  Showing <strong className="text-text-primary font-mono">{filteredAndSortedCompanies.length}</strong> of <strong className="text-text-primary font-mono">{companies.length}</strong> companies
                </span>
              </div>
              <button
                onClick={clearAllFilters}
                className="text-primary-600 dark:text-primary-400 hover:underline font-semibold flex items-center gap-1 cursor-pointer"
              >
                <X className="w-3 h-3" /> Clear all filters
              </button>
            </div>
          )}
        </div>

        {/* Content Area */}
        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {[1, 2, 3, 4, 5, 6].map(i => (
              <div
                key={i}
                className="bg-surface rounded-2xl p-6 border border-border shadow-sm animate-pulse space-y-4"
              >
                <div className="flex justify-between items-start">
                  <div className="w-12 h-12 bg-surface-2 rounded-xl" />
                  <div className="w-20 h-6 bg-surface-2 rounded-full" />
                </div>
                <div className="space-y-2">
                  <div className="w-36 h-6 bg-surface-2 rounded" />
                  <div className="w-24 h-4 bg-surface-2 rounded" />
                </div>
                <div className="space-y-2 pt-2 border-t border-border">
                  <div className="w-full h-3 bg-surface-2 rounded" />
                  <div className="w-3/4 h-3 bg-surface-2 rounded" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="bg-surface rounded-2xl p-8 border border-rose-500/30 text-center max-w-lg mx-auto shadow-sm space-y-4">
            <div className="w-12 h-12 rounded-full bg-rose-500/10 text-rose-500 flex items-center justify-center mx-auto text-xl">
              <X className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-text-primary font-display">Directory Connection Issue</h3>
            <p className="text-xs text-text-secondary leading-relaxed">{error}</p>
            <Button
              variant="primary"
              size="sm"
              onClick={loadCompanies}
              leftIcon={<RotateCcw className="w-3.5 h-3.5" />}
              className="text-xs"
            >
              Try Again
            </Button>
          </div>
        ) : filteredAndSortedCompanies.length === 0 ? (
          <div className="bg-surface rounded-2xl p-10 border border-border text-center max-w-md mx-auto shadow-sm space-y-4">
            <div className="w-12 h-12 rounded-full bg-surface-2 text-text-muted flex items-center justify-center mx-auto">
              <Search className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-text-primary font-display">No Companies Match Criteria</h3>
            <p className="text-xs text-text-secondary leading-relaxed">
              No company records found for the selected search query and filter options.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={clearAllFilters}
              className="text-xs"
            >
              Reset Filters
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredAndSortedCompanies.map(company => (
              <div
                key={company._id || company.name}
                onClick={() => navigate(`/company/${encodeURIComponent(company.name)}`)}
                className="group bg-surface rounded-2xl p-6 border border-border shadow-xs hover:shadow-md hover:border-primary-500/50 cursor-pointer transition-all duration-200 flex flex-col justify-between"
              >
                <div className="space-y-4">
                  {/* Top Bar: Icon + Tier */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="w-12 h-12 rounded-xl bg-primary-500/10 border border-primary-500/20 flex items-center justify-center text-primary-600 dark:text-primary-400 group-hover:scale-105 transition-transform">
                      <Building2 className="w-6 h-6" />
                    </div>
                    <span className="text-[11px] px-2.5 py-0.5 rounded-full font-mono font-bold bg-surface-2 text-text-secondary border border-border">
                      {company.tier || "Recruiter"}
                    </span>
                  </div>

                  {/* Company Name & Difficulty */}
                  <div>
                    <h3 className="text-xl font-bold text-text-primary group-hover:text-primary-600 dark:group-hover:text-primary-400 transition-colors font-display">
                      {company.name}
                    </h3>
                    <div className="mt-2">
                      {getDifficultyBadge(company.difficultyLevel || 5)}
                    </div>
                  </div>

                  {/* Preparation Resources Availability */}
                  <div className="pt-3 border-t border-border space-y-2">
                    <div className="text-[10px] font-mono font-bold text-text-muted uppercase tracking-wider">
                      Verified Catalog Content
                    </div>
                    <div className="flex flex-wrap gap-1.5 text-xs">
                      {company.hasExamPattern ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 text-[11px] font-medium font-mono">
                          <FileText className="w-3 h-3" /> Exam Pattern
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-surface-2 text-text-muted border border-border text-[11px] font-mono">
                          General Prep
                        </span>
                      )}

                      {company.codingProblemCount > 0 && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-primary-500/10 text-primary-600 dark:text-primary-400 border border-primary-500/25 text-[11px] font-medium font-mono">
                          <Code2 className="w-3 h-3" /> {company.codingProblemCount} Coding
                        </span>
                      )}

                      {company.questionCount > 0 && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/25 text-[11px] font-medium font-mono">
                          <HelpCircle className="w-3 h-3" /> {company.questionCount} Questions
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Required Skills Preview */}
                  {company.requiredSkills && company.requiredSkills.length > 0 && (
                    <div className="pt-2 text-xs text-text-secondary">
                      <span className="text-[11px] font-mono text-text-muted uppercase block mb-1">Target Skills:</span>
                      <div className="flex flex-wrap gap-1">
                        {company.requiredSkills.slice(0, 4).map((skill, sIdx) => (
                          <span key={sIdx} className="px-2 py-0.5 rounded bg-surface-2 border border-border text-[10px] font-mono text-text-primary">
                            {skill}
                          </span>
                        ))}
                        {company.requiredSkills.length > 4 && (
                          <span className="px-1.5 py-0.5 text-[10px] font-mono text-text-muted">
                            +{company.requiredSkills.length - 4}
                          </span>
                        )}
                      </div>
                    </div>
                  )}
                </div>

                {/* Footer Action */}
                <div className="mt-6 pt-4 border-t border-border flex items-center justify-between text-xs font-bold text-primary-600 dark:text-primary-400 group-hover:translate-x-0.5 transition-transform">
                  <span>Open Preparation Workspace</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
