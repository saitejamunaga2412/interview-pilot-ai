import React, { useState, useEffect, useMemo } from "react";
import { Link, useLocation } from "react-router-dom";
import { motion, AnimatePresence, MotionConfig } from "framer-motion";
import { useAuth } from "../hooks/useAuth";
import CommandRail, { navGroups, isItemActive } from "../components/layout/CommandRail";
import TopProductBar from "../components/layout/TopProductBar";
import { BrandLogo } from "../components/brand/BrandLogo";
import { PageTransition } from "../components/ui/MotionPrimitives";
import { cn } from "../utils/cn";
import {
  X,
  ShieldCheck,
  LayoutDashboard,
  Code2,
  Mic,
  BookmarkCheck,
  User,
  Activity,
  Scale
} from "lucide-react";

export default function GlobalLayout({ children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();
  const { user, isAuthenticated } = useAuth();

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

  const isPublicPage = [
    "/login",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/landing",
    "/privacy",
    "/terms",
    "/"
  ].includes(location.pathname);

  // Close mobile menu on route change
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  // Handle ESC key for mobile drawer
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape" && mobileMenuOpen) {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileMenuOpen]);

  // Lock body scroll when mobile menu is open
  useEffect(() => {
    if (mobileMenuOpen) {
      document.body.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
    }
    return () => {
      document.body.style.overflow = "";
    };
  }, [mobileMenuOpen]);

  if (isPublicPage) {
    return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
  }

  const mobileNavItems = [
    { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
    { label: "Coding", path: "/arena", icon: Code2 },
    { label: "Interview", path: "/interview", icon: Mic },
    { label: "Mistakes", path: "/mistakes", icon: BookmarkCheck },
    { label: "Profile", path: "/profile", icon: User }
  ];

  return (
    <div className="min-h-screen bg-bg-base text-text-primary flex flex-col antialiased">
      {/* 1. Integrated Top Product Bar */}
      <TopProductBar
        onMobileMenuToggle={() => setMobileMenuOpen(!mobileMenuOpen)}
        isMobileMenuOpen={mobileMenuOpen}
      />

      {/* 2. Main Workspace Layout with Command Rail */}
      <div className="flex-1 flex w-full relative">
        {/* Adaptive Desktop Command Rail */}
        <CommandRail />

        {/* Mobile Slide-Over Command Drawer */}
        <AnimatePresence>
          {mobileMenuOpen && (
            <>
              {/* Backdrop */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setMobileMenuOpen(false)}
                className="fixed inset-0 bg-black/70 backdrop-blur-xs z-50 lg:hidden"
                aria-hidden="true"
              />

              {/* Drawer Sheet */}
              <motion.div
                role="dialog"
                aria-modal="true"
                aria-label="Navigation drawer"
                initial={{ x: "-100%" }}
                animate={{ x: 0 }}
                exit={{ x: "-100%" }}
                transition={{ type: "spring", stiffness: 320, damping: 32 }}
                className="fixed top-0 bottom-0 left-0 w-80 max-w-[85vw] bg-surface border-r border-border z-50 lg:hidden flex flex-col shadow-2xl p-4 sm:p-5"
              >
                {/* Drawer Header */}
                <div className="flex items-center justify-between pb-4 border-b border-border mb-3">
                  <BrandLogo size="sm" showSubtitle={true} subtitleText="Placement OS" />

                  <button
                    type="button"
                    onClick={() => setMobileMenuOpen(false)}
                    className="p-2 rounded-xl bg-surface-2 border border-border text-text-muted hover:text-text-primary cursor-pointer transition-colors"
                    aria-label="Close navigation"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                {/* Drawer Nav Groups */}
                <nav className="flex-1 space-y-4 overflow-y-auto pr-1 scrollbar-thin">
                  {visibleNavGroups.map((group) => (
                    <div key={group.id} className="space-y-1">
                      <span className="text-[10px] font-mono font-bold text-text-muted tracking-wider px-2.5 uppercase block">
                        {group.category}
                      </span>

                      <div className="space-y-1">
                        {group.items.map((item) => {
                          const Icon = item.icon;
                          const active = isItemActive(item, location.pathname);

                          return (
                            <Link
                              key={item.path}
                              to={item.path}
                              onClick={() => setMobileMenuOpen(false)}
                              className={cn(
                                "flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition-colors cursor-pointer min-h-[44px]",
                                active
                                  ? "bg-primary-500/15 text-primary-600 dark:text-primary-300 border border-primary-500/30"
                                  : "text-text-secondary hover:text-text-primary hover:bg-surface-2"
                              )}
                              aria-current={active ? "page" : undefined}
                            >
                              <Icon className={cn("w-4 h-4 shrink-0", active ? "text-primary-600 dark:text-primary-400" : "text-text-muted")} />
                              <div className="flex flex-col">
                                <span>{item.label}</span>
                                <span className="text-[10px] font-normal text-text-muted truncate">
                                  {item.description}
                                </span>
                              </div>
                            </Link>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </nav>

                {/* Drawer Footer */}
                <div className="pt-3 border-t border-border mt-2 flex items-center justify-between text-xs text-text-muted font-mono">
                  <div className="flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-500 dark:text-emerald-400" />
                    <span>InterviewPilot AI</span>
                  </div>
                  <span className="text-[10px] text-emerald-500 dark:text-emerald-400 font-bold">Online</span>
                </div>
              </motion.div>
            </>
          )}
        </AnimatePresence>

        {/* Main Contextual Workspace Canvas */}
        <main className="flex-1 min-w-0 max-w-full overflow-x-hidden p-4 sm:p-6 lg:p-8 pb-24 lg:pb-8">
          <div className="max-w-7xl mx-auto w-full">
            <MotionConfig reducedMotion="user">
              <PageTransition routeKey={location.pathname}>
                {children}
              </PageTransition>
            </MotionConfig>
          </div>
        </main>
      </div>

      {/* 3. Mobile Sticky Bottom Navigation Bar */}
      <nav
        aria-label="Mobile Bottom Navigation"
        className="lg:hidden fixed bottom-0 left-0 right-0 h-16 bg-surface/95 border-t border-border backdrop-blur-xl z-40 flex items-center justify-around px-2 py-1 shadow-lg"
      >
        {mobileNavItems.map((item) => {
          const Icon = item.icon;
          const active = location.pathname === item.path || (item.path !== "/dashboard" && location.pathname.startsWith(item.path));

          return (
            <Link
              key={item.path}
              to={item.path}
              className={cn(
                "flex flex-col items-center justify-center gap-1 px-3 py-1.5 rounded-xl transition-all select-none min-w-[56px]",
                active
                  ? "text-primary-600 dark:text-primary-400 font-bold"
                  : "text-text-muted hover:text-text-primary font-medium"
              )}
              aria-current={active ? "page" : undefined}
            >
              <Icon className={cn("w-4 h-4", active && "scale-110 transition-transform")} />
              <span className="text-[10px] tracking-tight">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
