import React, { useState, useRef, useEffect, useCallback, useMemo } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Target,
  Sun,
  Moon,
  Bell,
  LogOut,
  User,
  Settings,
  Menu,
  X,
  ChevronDown,
  CheckCircle2,
  Code2,
  Brain,
  BookOpen,
  FileText,
  Award,
  Clock,
  ArrowRight,
  CheckCheck,
  ChevronRight,
  Sparkles,
  Compass,
  Activity,
  Scale
} from "lucide-react";
import { useTheme } from "../../contexts/ThemeProvider";
import { useAuth } from "../../hooks/useAuth";
import GlobalSearch from "../GlobalSearch";
import { cn } from "../../utils/cn";
import { Tooltip } from "../ui/Tooltip";
import { BrandLogo } from "../brand/BrandLogo";
import {
  fetchNotifications,
  fetchUnreadCount,
  markAllNotificationsAsRead,
  markNotificationAsRead
} from "../../services/notificationApi";

const ROUTE_CONTEXT_MAP = [
  { prefix: "/dashboard", group: "Dashboard", label: "Control Panel" },
  { prefix: "/journey", group: "Dashboard", label: "My Journey" },
  { prefix: "/learning/sql-", group: "Practice", label: "SQL Interactive IDE" },
  { prefix: "/learning", group: "Learn", label: "Learning Hub" },
  { prefix: "/patterns", group: "Learn", label: "Design Patterns" },
  { prefix: "/practice", group: "Practice", label: "Practice Hub" },
  { prefix: "/arena", group: "Practice", label: "Coding Arena" },
  { prefix: "/aptitude", group: "Practice", label: "Aptitude & Reasoning" },
  { prefix: "/reasoning", group: "Practice", label: "Reasoning Drills" },
  { prefix: "/assessment", group: "Assess", label: "Assessments" },
  { prefix: "/interview", group: "Assess", label: "Mock Interview" },
  { prefix: "/result", group: "Assess", label: "Mock Interview Result" },
  { prefix: "/simulation/reviewer", group: "Quality", label: "Reviewer Portal" },
  { prefix: "/simulation", group: "Assess", label: "Placement Simulation" },
  { prefix: "/history", group: "Assess", label: "Interview History" },
  { prefix: "/admin", group: "Administration", label: "Admin Dashboard" },
  { prefix: "/mistakes", group: "Improve", label: "Mistake Book" },
  { prefix: "/resume", group: "Improve", label: "Resume & ATS" },
  { prefix: "/company", group: "Placement", label: "Company Preparation" },
  { prefix: "/company-preparation", group: "Placement", label: "Company Preparation" },
  { prefix: "/advisor", group: "Placement", label: "Career Advisor" },
  { prefix: "/career-advisor", group: "Placement", label: "Career Advisor" },
  { prefix: "/career-assessment", group: "Placement", label: "Career Assessment" },
  { prefix: "/career/assessment", group: "Placement", label: "Career Assessment" },
  { prefix: "/projects", group: "Placement", label: "Projects" },
  { prefix: "/profile", group: "Account", label: "Placement Identity" },
  { prefix: "/settings", group: "Account", label: "Settings" },
  { prefix: "/notifications", group: "Account", label: "Notification Center" }
];

export default function TopProductBar({ onMobileMenuToggle, isMobileMenuOpen }) {
  const { user, isAuthenticated, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const [profileOpen, setProfileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState([]);
  const [loadingNotifs, setLoadingNotifs] = useState(false);
  const profileRef = useRef(null);
  const notifRef = useRef(null);

  // Derive current breadcrumb context
  const currentContext = useMemo(() => {
    const match = ROUTE_CONTEXT_MAP.find((entry) =>
      entry.prefix === "/dashboard"
        ? location.pathname === "/dashboard"
        : location.pathname.startsWith(entry.prefix)
    );
    return match || { group: "InterviewPilot", label: "Placement Prep" };
  }, [location.pathname]);

  const loadUnreadCount = useCallback(async () => {
    if (!user || !isAuthenticated) {
      setUnreadCount(0);
      return;
    }
    try {
      const count = await fetchUnreadCount();
      setUnreadCount(count);
    } catch {
      // silent fallback
    }
  }, [user, isAuthenticated]);

  const loadLatestNotifications = useCallback(async () => {
    if (!user || !isAuthenticated) {
      setNotifications([]);
      return;
    }
    try {
      setLoadingNotifs(true);
      const data = await fetchNotifications({ limit: 5 });
      setNotifications(data?.notifications || []);
      if (typeof data?.unreadCount === "number") {
        setUnreadCount(data.unreadCount);
      }
    } catch {
      // silent fallback
    } finally {
      setLoadingNotifs(false);
    }
  }, [user, isAuthenticated]);

  useEffect(() => {
    if (!user) {
      setUnreadCount(0);
      setNotifications([]);
      return;
    }
    loadUnreadCount();
    const interval = setInterval(loadUnreadCount, 45000);
    return () => clearInterval(interval);
  }, [loadUnreadCount, user]);

  useEffect(() => {
    if (notifOpen) {
      loadLatestNotifications();
    }
  }, [notifOpen, loadLatestNotifications]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (profileRef.current && !profileRef.current.contains(e.target)) setProfileOpen(false);
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const handleMarkAllRead = async () => {
    try {
      await markAllNotificationsAsRead();
      setUnreadCount(0);
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
    } catch {
      // silent fallback
    }
  };

  const handleNotificationClick = async (notif) => {
    const notifId = notif._id || notif.id;
    if (!notif.read && notifId) {
      markNotificationAsRead(notifId).catch(() => {});
      setNotifications((prev) =>
        prev.map((n) => ((n._id || n.id) === notifId ? { ...n, read: true } : n))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    }
    if (notif.actionRoute) {
      setNotifOpen(false);
      navigate(notif.actionRoute);
    }
  };

  const formatRelativeTime = (dateStr) => {
    if (!dateStr) return "";
    const seconds = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
    if (seconds < 60) return "just now";
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    if (days < 7) return `${days}d ago`;
    return new Date(dateStr).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  };

  const getTypeIcon = (type) => {
    switch (type) {
      case "coding":
        return <Code2 className="w-3.5 h-3.5 text-primary-400" />;
      case "aptitude":
        return <Brain className="w-3.5 h-3.5 text-amber-400" />;
      case "interview":
        return <Sparkles className="w-3.5 h-3.5 text-cyan-400" />;
      case "resume":
        return <FileText className="w-3.5 h-3.5 text-emerald-400" />;
      case "learning":
        return <BookOpen className="w-3.5 h-3.5 text-purple-400" />;
      case "achievement":
        return <Award className="w-3.5 h-3.5 text-yellow-400" />;
      case "reminder":
        return <Clock className="w-3.5 h-3.5 text-blue-400" />;
      default:
        return <Sparkles className="w-3.5 h-3.5 text-primary-400" />;
    }
  };

  const getInitials = (name) => {
    if (!name) return "IP";
    const parts = name.trim().split(" ");
    return parts.length > 1
      ? (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
      : parts[0].slice(0, 2).toUpperCase();
  };

  return (
    <header className="h-16 bg-surface/95 border-b border-border sticky top-0 z-50 backdrop-blur-xl flex items-center justify-between px-3 sm:px-6 w-full select-none">
      {/* Left: Mobile Trigger, Brand Logo & Breadcrumb Context */}
      <div className="flex items-center gap-2.5 sm:gap-4 min-w-0">
        {/* Mobile Menu Trigger */}
        <button
          type="button"
          onClick={onMobileMenuToggle}
          className="lg:hidden p-2 rounded-xl bg-surface-2 border border-border text-text-secondary hover:text-text-primary hover:bg-surface-hover cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
          aria-label={isMobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
        >
          {isMobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
        </button>

        {/* Brand Logo */}
        <BrandLogo size="sm" showSubtitle={true} subtitleText="Placement OS" />

        {/* Dynamic Context Breadcrumb */}
        <div className="hidden md:flex items-center gap-1.5 text-xs text-text-muted border-l border-border/80 pl-4 ml-1">
          <span className="text-text-muted font-medium">{currentContext.group}</span>
          <ChevronRight className="w-3.5 h-3.5 text-text-muted/60" />
          <span className="text-text-primary font-semibold">{currentContext.label}</span>
        </div>

        {/* Target Role Chip */}
        <div className="hidden xl:flex items-center gap-2 px-3 py-1 rounded-full bg-surface-2 border border-border/80 text-xs">
          <Target className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400 shrink-0" />
          <span className="text-text-muted">Target:</span>
          <span className="font-semibold text-text-primary truncate max-w-[160px]">
            {user?.career?.targetRole || user?.targetRole || user?.targetCompany || "Software Engineer"}
          </span>
        </div>
      </div>

      {/* Center: Global Quick Search (Large viewports) */}
      <div className="hidden lg:block max-w-xs w-full mx-4">
        <GlobalSearch />
      </div>

      {/* Right Actions: Theme Toggle, Notifications, User Menu */}
      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        {/* Theme Toggle Button */}
        <Tooltip content={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"} position="bottom">
          <button
            type="button"
            onClick={toggleTheme}
            className="p-2 rounded-xl bg-surface-2 border border-border text-text-secondary hover:text-text-primary hover:bg-surface-hover transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
            aria-label={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
          >
            {theme === "dark" ? (
              <Sun className="w-4 h-4 text-amber-400 transition-transform hover:rotate-45" />
            ) : (
              <Moon className="w-4 h-4 text-primary-600 transition-transform hover:-rotate-12" />
            )}
          </button>
        </Tooltip>

        {/* Notification Bell */}
        <div className="relative" ref={notifRef}>
          <Tooltip content="Notifications" position="bottom">
            <button
              type="button"
              onClick={() => setNotifOpen(!notifOpen)}
              className="p-2 rounded-xl bg-surface-2 border border-border text-text-secondary hover:text-text-primary hover:bg-surface-hover transition-colors relative cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
              aria-label="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-primary-500 text-white text-[10px] font-bold font-mono flex items-center justify-center shadow-sm animate-pulse">
                  {unreadCount > 9 ? "9+" : unreadCount}
                </span>
              )}
            </button>
          </Tooltip>

          <AnimatePresence>
            {notifOpen && (
              <motion.div
                initial={{ opacity: 0, y: 6, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 6, scale: 0.96 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 mt-2 w-80 sm:w-96 bg-surface border border-border rounded-2xl shadow-2xl overflow-hidden z-50 divide-y divide-border"
              >
                {/* Header */}
                <div className="p-3.5 bg-surface-2 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-text-primary">Notifications</span>
                    {unreadCount > 0 ? (
                      <span className="px-1.5 py-0.5 rounded-md bg-primary-500/20 text-primary-300 font-mono text-[10px] font-bold">
                        {unreadCount} new
                      </span>
                    ) : (
                      <span className="text-[10px] font-mono text-emerald-500 font-bold">All caught up</span>
                    )}
                  </div>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={handleMarkAllRead}
                      className="text-[11px] font-medium text-text-muted hover:text-primary-400 flex items-center gap-1 cursor-pointer transition-colors"
                    >
                      <CheckCheck className="w-3.5 h-3.5" />
                      <span>Mark all read</span>
                    </button>
                  )}
                </div>

                {/* Notification List */}
                <div className="max-h-80 overflow-y-auto divide-y divide-border/60 scrollbar-thin">
                  {loadingNotifs ? (
                    <div className="p-6 text-center text-xs font-mono text-text-muted">
                      Loading notifications...
                    </div>
                  ) : notifications.length === 0 ? (
                    <div className="p-8 text-center space-y-2">
                      <div className="w-9 h-9 rounded-full bg-emerald-500/10 text-emerald-500 mx-auto flex items-center justify-center">
                        <CheckCircle2 className="w-5 h-5" />
                      </div>
                      <p className="text-xs font-bold text-text-primary">No new notifications</p>
                      <p className="text-[11px] text-text-muted">
                        You're all caught up with your daily preparation!
                      </p>
                    </div>
                  ) : (
                    notifications.map((notif) => (
                      <div
                        key={notif._id || notif.id}
                        onClick={() => handleNotificationClick(notif)}
                        className={cn(
                          "p-3 hover:bg-surface-hover transition-colors cursor-pointer text-left space-y-1 relative",
                          !notif.read && "bg-primary-500/[0.04]"
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            {getTypeIcon(notif.type)}
                            <span className="text-[11px] font-bold text-text-primary line-clamp-1">
                              {notif.title}
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <span className="text-[10px] font-mono text-text-muted">
                              {formatRelativeTime(notif.createdAt)}
                            </span>
                            {!notif.read && (
                              <span className="w-2 h-2 rounded-full bg-primary-400" />
                            )}
                          </div>
                        </div>

                        <p className="text-[11px] text-text-secondary leading-snug line-clamp-2">
                          {notif.message}
                        </p>

                        {notif.actionLabel && (
                          <div className="pt-1 flex justify-end">
                            <span className="inline-flex items-center gap-1 text-[10px] font-bold text-primary-400 hover:text-primary-300">
                              <span>{notif.actionLabel}</span>
                              <ArrowRight className="w-3 h-3" />
                            </span>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>

                {/* Footer */}
                <div className="p-2.5 bg-surface-2 text-center">
                  <button
                    type="button"
                    onClick={() => {
                      setNotifOpen(false);
                      navigate("/notifications");
                    }}
                    className="text-xs font-bold text-primary-400 hover:text-primary-300 transition-colors w-full py-1 cursor-pointer block text-center"
                  >
                    View all notifications →
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* User Profile Menu */}
        <div className="relative" ref={profileRef}>
          <button
            type="button"
            onClick={() => setProfileOpen(!profileOpen)}
            className="flex items-center gap-2 p-1 rounded-xl hover:bg-surface-2 border border-transparent hover:border-border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
            aria-label="User profile menu"
            aria-expanded={profileOpen}
          >
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-primary-600 to-indigo-500 text-white font-bold text-xs flex items-center justify-center shadow-xs">
              {getInitials(user?.name)}
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-text-muted hidden sm:block" />
          </button>

          <AnimatePresence>
            {profileOpen && (
              <motion.div
                initial={{ opacity: 0, y: 6, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 6, scale: 0.96 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 mt-2 w-64 bg-surface border border-border rounded-2xl shadow-2xl overflow-hidden z-50 divide-y divide-border"
              >
                <div className="p-3.5 bg-surface-2">
                  <p className="text-xs font-bold text-text-primary truncate">{user?.name || "Placement Candidate"}</p>
                  <p className="text-[11px] text-text-muted truncate font-mono">{user?.email || ""}</p>
                  <div className="mt-1.5 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                    <span className="text-[10px] font-mono text-emerald-500 font-semibold uppercase">
                      {user?.role ? `${user.role} Active` : "Candidate Active"}
                    </span>
                  </div>
                </div>

                <div className="p-1.5 space-y-0.5 text-xs font-medium">
                  {["admin", "superadmin"].includes((user?.role || "").toLowerCase()) && (
                    <button
                      type="button"
                      onClick={() => { setProfileOpen(false); navigate("/admin"); }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-primary-600 dark:text-primary-400 hover:bg-primary-500/10 text-left cursor-pointer transition-colors font-semibold"
                    >
                      <Activity className="w-4 h-4" />
                      <span>Admin Dashboard</span>
                    </button>
                  )}

                  {["reviewer", "admin", "superadmin"].includes((user?.role || "").toLowerCase()) && (
                    <button
                      type="button"
                      onClick={() => { setProfileOpen(false); navigate("/simulation/reviewer"); }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-cyan-600 dark:text-cyan-400 hover:bg-cyan-500/10 text-left cursor-pointer transition-colors font-semibold"
                    >
                      <Scale className="w-4 h-4" />
                      <span>Reviewer Portal</span>
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => { setProfileOpen(false); navigate("/profile"); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-text-secondary hover:text-text-primary hover:bg-surface-2 text-left cursor-pointer transition-colors"
                  >
                    <User className="w-4 h-4 text-primary-400" />
                    <span>Placement Identity</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => { setProfileOpen(false); navigate("/journey"); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-text-secondary hover:text-text-primary hover:bg-surface-2 text-left cursor-pointer transition-colors"
                  >
                    <Sparkles className="w-4 h-4 text-cyan-400" />
                    <span>My Journey</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => { setProfileOpen(false); navigate("/advisor"); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-text-secondary hover:text-text-primary hover:bg-surface-2 text-left cursor-pointer transition-colors"
                  >
                    <Compass className="w-4 h-4 text-amber-400" />
                    <span>Career Advisor</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => { setProfileOpen(false); navigate("/settings"); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-text-secondary hover:text-text-primary hover:bg-surface-2 text-left cursor-pointer transition-colors"
                  >
                    <Settings className="w-4 h-4 text-text-muted" />
                    <span>Account Settings</span>
                  </button>
                </div>

                <div className="p-1.5">
                  <button
                    type="button"
                    onClick={async () => { setProfileOpen(false); await logout(); navigate("/login"); }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-error-600 dark:text-error-400 hover:bg-error-500/10 text-left text-xs font-semibold cursor-pointer transition-colors"
                  >
                    <LogOut className="w-4 h-4" />
                    <span>Sign Out</span>
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </header>
  );
}
