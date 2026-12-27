import React, { useState, useEffect, useMemo } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import {
  LayoutDashboard,
  Map,
  Code2,
  Brain,
  Bot,
  Award,
  ClipboardCheck,
  BookOpen,
  Building2,
  Compass,
  FileText,
  BookmarkCheck,
  FolderGit2,
  BarChart3,
  Database,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Sparkles,
  Activity,
  Scale
} from "lucide-react";
import { cn } from "../../utils/cn";
import { Tooltip } from "../ui/Tooltip";

export const navGroups = [
  {
    category: "Dashboard",
    id: "dashboard",
    items: [
      {
        icon: LayoutDashboard,
        label: "Dashboard",
        path: "/dashboard",
        description: "Placement control panel & daily 3-step loop",
        aliases: ["/dashboard"]
      },
      {
        icon: Map,
        label: "My Journey",
        path: "/journey",
        description: "Milestones, revision & learning roadmap",
        aliases: ["/journey"]
      }
    ]
  },
  {
    category: "Learn",
    id: "learn",
    items: [
      {
        icon: BookOpen,
        label: "Learning Hub",
        path: "/learning",
        description: "Paths, structured lessons, exercises & quizzes",
        aliases: ["/learning", "/patterns"]
      }
    ]
  },
  {
    category: "Practice",
    id: "practice",
    items: [
      {
        icon: Sparkles,
        label: "Practice Hub",
        path: "/practice",
        description: "Unified coding, SQL, aptitude & reasoning workspace",
        aliases: ["/practice"]
      },
      {
        icon: Database,
        label: "SQL Playground",
        path: "/learning/sql-l1-fundamentals",
        description: "10-level SQL Mastery & interactive SQLite IDE",
        aliases: ["/learning/sql-", "/sql-playground"]
      },
      {
        icon: Code2,
        label: "Coding Arena",
        path: "/arena",
        description: "DSA & algorithm problem solving",
        aliases: ["/arena"]
      },
      {
        icon: Brain,
        label: "Aptitude & Reasoning",
        path: "/aptitude",
        description: "Quantitative, logical & reasoning practice",
        aliases: ["/aptitude", "/reasoning"]
      }
    ]
  },
  {
    category: "Assess",
    id: "assess",
    items: [
      {
        icon: ClipboardCheck,
        label: "Assessments",
        path: "/assessment",
        description: "Baseline diagnostics & topic tests",
        aliases: ["/assessment"]
      },
      {
        icon: Bot,
        label: "Mock Interview",
        path: "/interview",
        description: "Timed AI technical & behavioral sessions",
        aliases: ["/interview", "/result"]
      },
      {
        icon: Award,
        label: "Placement Simulation",
        path: "/simulation",
        description: "Full 5-round corporate drive rehearsal",
        aliases: ["/simulation"]
      },
      {
        icon: BarChart3,
        label: "Interview History",
        path: "/history",
        description: "Past sessions, scorecards & analytics",
        aliases: ["/history"]
      }
    ]
  },
  {
    category: "Improve",
    id: "improve",
    items: [
      {
        icon: BookmarkCheck,
        label: "Mistake Book",
        path: "/mistakes",
        description: "Review errors, learn concepts & reassess",
        aliases: ["/mistakes"]
      },
      {
        icon: FileText,
        label: "Resume & ATS",
        path: "/resume",
        description: "ATS analysis, evidence skills & versioned updates",
        aliases: ["/resume"]
      }
    ]
  },
  {
    category: "Placement",
    id: "placement",
    items: [
      {
        icon: Building2,
        label: "Company Preparation",
        path: "/company",
        description: "Company-specific patterns, roadmaps & prep",
        aliases: ["/company", "/company-preparation"]
      },
      {
        icon: Compass,
        label: "Career Advisor",
        path: "/advisor",
        description: "Role targeting, skill graph & guidance",
        aliases: ["/advisor", "/career-advisor", "/career-assessment", "/career/assessment"]
      },
      {
        icon: FolderGit2,
        label: "Projects",
        path: "/projects",
        description: "Portfolio projects synced with resume updates",
        aliases: ["/projects"]
      }
    ]
  }
];

export const navItems = navGroups.reduce((acc, g) => [...acc, ...g.items], []);

export function isItemActive(item, currentPath) {
  if (item.path === "/dashboard") {
    return currentPath === "/dashboard" || currentPath === "/";
  }
  if (item.path === "/learning") {
    return (
      currentPath === "/learning" ||
      (currentPath.startsWith("/learning/") && !currentPath.startsWith("/learning/sql-")) ||
      currentPath.startsWith("/patterns")
    );
  }
  return item.aliases.some((alias) =>
    alias.endsWith("-")
      ? currentPath.startsWith(alias)
      : alias === "/dashboard"
        ? currentPath === "/dashboard"
        : currentPath === alias || currentPath.startsWith(alias + "/")
  );
}

export default function CommandRail() {
  const location = useLocation();
  const { user } = useAuth();
  const userRole = (user?.role || "").toLowerCase();
  const isReviewerOrAdmin = ["reviewer", "admin", "superadmin"].includes(userRole);
  const isAdmin = ["admin", "superadmin"].includes(userRole);

  const visibleNavGroups = useMemo(() => {
    const groups = [...navGroups];
    if (isReviewerOrAdmin) {
      const adminItems = [];
      if (isAdmin) {
        adminItems.push({
          icon: Activity,
          label: "Admin Dashboard",
          path: "/admin",
          description: "Platform telemetry, shadow LLM & calibration",
          aliases: ["/admin"]
        });
      }
      adminItems.push({
        icon: Scale,
        label: "Reviewer Portal",
        path: "/simulation/reviewer",
        description: "Double-blind qualitative evaluations",
        aliases: ["/simulation/reviewer"]
      });
      groups.push({
        category: "Administration",
        id: "admin",
        items: adminItems
      });
    }
    return groups;
  }, [isAdmin, isReviewerOrAdmin]);

  const [collapsed, setCollapsed] = useState(() => {
    return localStorage.getItem("sidebar_collapsed") === "true";
  });

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem("sidebar_collapsed", String(next));
      return next;
    });
  };

  // Keyboard shortcut: [ to toggle sidebar
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.key === "[" || (e.ctrlKey && e.key === "b")) && !["INPUT", "TEXTAREA"].includes(e.target.tagName)) {
        e.preventDefault();
        toggleCollapsed();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <aside
      className={cn(
        "hidden lg:flex flex-col justify-between bg-surface/95 border-r border-border backdrop-blur-xl z-40 shrink-0 sticky top-16 h-[calc(100vh-4rem)] transition-all duration-200 select-none",
        collapsed ? "w-20 px-2 py-4" : "w-64 px-3.5 py-4"
      )}
      aria-label="InterviewPilot AI Primary Navigation"
    >
      {/* Top Header / Collapsed Control */}
      <div className="flex items-center justify-between pb-3 mb-2 border-b border-border/60">
        {!collapsed ? (
          <div className="flex items-center gap-2 px-2">
            <span className="w-2 h-2 rounded-full bg-primary-600 dark:bg-primary-400" />
            <span className="text-[11px] font-semibold tracking-wide text-text-muted uppercase">
              Workspace
            </span>
          </div>
        ) : (
          <div className="w-full flex justify-center">
            <span className="w-2 h-2 rounded-full bg-primary-600 dark:bg-primary-400" />
          </div>
        )}

        <button
          type="button"
          onClick={toggleCollapsed}
          className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-surface-2 transition-colors cursor-pointer"
          aria-label={collapsed ? "Expand navigation rail (Press [)" : "Collapse navigation rail (Press [)"}
          title={collapsed ? "Expand navigation rail (Press [)" : "Collapse navigation rail (Press [)"}
        >
          {collapsed ? (
            <ChevronRight className="w-4 h-4" />
          ) : (
            <ChevronLeft className="w-4 h-4" />
          )}
        </button>
      </div>

      {/* Nav Groups */}
      <nav className="flex-1 space-y-4 overflow-y-auto overflow-x-hidden pr-0.5 scrollbar-thin">
        {visibleNavGroups.map((group) => (
          <div key={group.id} className="space-y-1">
            {!collapsed && (
              <span className="text-[10px] font-semibold text-text-muted/90 tracking-wider px-2.5 uppercase block">
                {group.category}
              </span>
            )}

            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = isItemActive(item, location.pathname);

                const linkContent = (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={cn(
                      "group relative flex items-center rounded-xl transition-all duration-150 cursor-pointer text-[13px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500",
                      collapsed
                        ? "justify-center p-2.5"
                        : "gap-3 px-3 py-2",
                      active
                        ? "bg-primary-600/12 text-primary-700 dark:text-primary-300 font-semibold border border-primary-500/25 shadow-xs"
                        : "text-text-secondary hover:text-text-primary hover:bg-surface-hover font-medium border border-transparent"
                    )}
                    aria-current={active ? "page" : undefined}
                  >
                    {/* Active Left Accent Pill */}
                    {active && (
                      <span
                        className={cn(
                          "absolute bg-primary-500 rounded-r-full",
                          collapsed
                            ? "left-0 top-2 bottom-2 w-1"
                            : "left-0 top-1.5 bottom-1.5 w-1"
                        )}
                      />
                    )}

                    <Icon
                      className={cn(
                        "w-4 h-4 shrink-0 transition-colors",
                        active
                          ? "text-primary-600 dark:text-primary-400"
                          : "text-text-muted group-hover:text-text-secondary"
                      )}
                      aria-hidden="true"
                    />

                    {!collapsed && (
                      <span className="truncate">{item.label}</span>
                    )}
                  </Link>
                );

                if (collapsed) {
                  return (
                    <Tooltip key={item.path} content={item.label} position="right">
                      {linkContent}
                    </Tooltip>
                  );
                }

                return linkContent;
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Brand / Platform Status Node */}
      <div className="pt-3 border-t border-border/60">
        {!collapsed ? (
          <div className="px-2 py-1 flex items-center justify-between text-[11px] font-mono text-text-muted">
            <div className="flex items-center gap-1.5 truncate">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-500 dark:text-emerald-400 shrink-0" />
              <span className="truncate">Placement OS Active</span>
            </div>
            <span className="w-2 h-2 rounded-full bg-emerald-500 dark:bg-emerald-400 shrink-0" title="System Operational" />
          </div>
        ) : (
          <div className="flex justify-center py-1">
            <Tooltip content="Placement OS Operational" position="right">
              <span className="w-2 h-2 rounded-full bg-emerald-500 dark:bg-emerald-400" />
            </Tooltip>
          </div>
        )}
      </div>
    </aside>
  );
}
