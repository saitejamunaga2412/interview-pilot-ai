import React, { useState, useEffect } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { Mail, Lock, Eye, EyeOff, ShieldCheck, AlertCircle, CheckCircle2 } from "lucide-react";
import API from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { Button, Input, Card, Toast } from "../components/ui";
import authWorkspaceImg from "../assets/auth/login-workspace.webp";
import authPreviewImg from "../assets/landing/product-dashboard-journey.webp";

export default function Login() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "" });
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    if (searchParams.get("reset") === "success") {
      setSuccessMsg("Your password has been reset successfully. Please sign in with your new password.");
    }
    const errorParam = searchParams.get("error");
    if (errorParam) {
      if (errorParam === "account_exists_with_password") {
        setError("An account with this email address already exists using password authentication. Please sign in with your email and password.");
      } else if (errorParam === "oauth_cancelled") {
        setError("Google authentication was cancelled.");
      } else if (errorParam === "google_not_configured") {
        setError("Google Sign-In is not configured on this server. Please sign in with your email and password.");
      } else if (errorParam === "service_unavailable") {
        setError("Google Sign-In service is currently unavailable. Please sign in with your email and password.");
      } else {
        setError(`Authentication notice: ${errorParam}`);
      }
    }
  }, [searchParams]);

  const handleGoogleLogin = () => {
    const apiBase = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || "/api";
    window.location.href = `${apiBase}/auth/google`;
  };

  const handleLogin = async (e) => {
    e?.preventDefault();
    setError("");
    const cleanEmail = form.email.trim().toLowerCase();
    if (!cleanEmail || !form.password) {
      setError("Please enter your email and password.");
      return;
    }
    try {
      setLoading(true);
      const res = await API.post("/auth/login", { email: cleanEmail, password: form.password });
      login(res.data.data);
      navigate("/dashboard");
    } catch (err) {
      let msg = "Invalid credentials. Please verify and try again.";
      if (err?.response?.data?.detail) {
        if (typeof err.response.data.detail === "string") {
          msg = err.response.data.detail;
        } else if (err.response.data.detail.message) {
          msg = err.response.data.detail.message;
        } else if (Array.isArray(err.response.data.detail) && err.response.data.detail[0]?.msg) {
          msg = err.response.data.detail[0].msg;
        }
      } else if (err?.response?.data?.message) {
        msg = err.response.data.message;
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-bg-base text-text-primary font-sans antialiased">
      {/* Left editorial workspace panel */}
      <div className="hidden lg:flex flex-col justify-between w-[48%] p-10 bg-surface border-r border-border relative overflow-hidden">
        <div className="relative z-10 flex items-center gap-3">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-primary-600 flex items-center justify-center text-white font-bold text-sm shadow-md shadow-primary-600/25">
              IP
            </div>
            <div>
              <span className="font-bold text-lg tracking-tight text-text-primary block leading-none font-display">
                InterviewPilot AI
              </span>
              <span className="text-[10px] font-mono uppercase tracking-wider text-text-muted">
                Placement Operating System
              </span>
            </div>
          </Link>
        </div>

        <div className="relative z-10 my-auto">
          <Card className="p-6 bg-surface-2/80 border border-border shadow-sm space-y-5">
            <div className="relative aspect-[3/2] rounded-xl overflow-hidden border border-border bg-[#0E1014]">
              <img
                src={authWorkspaceImg}
                alt="Focused South Asian male software engineering student coding on a laptop in a sunlit study studio"
                width={960}
                height={640}
                loading="eager"
                className="w-full h-full object-cover object-right block"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#0E1014]/70 via-transparent to-transparent pointer-events-none" />
              <div className="hidden xl:flex flex-col gap-1.5 absolute top-3 left-3 w-44">
                {[
                  { title: "Learn", desc: "Structured paths" },
                  { title: "Practise", desc: "Coding & SQL" },
                  { title: "Evaluate", desc: "Mock rounds" },
                ].map((pill) => (
                  <div
                    key={pill.title}
                    className="px-2.5 py-1.5 rounded-lg bg-[#0E1014]/82 border border-white/15 backdrop-blur-md text-[10px] text-white flex items-center justify-between gap-2"
                  >
                    <span className="font-bold text-primary-400">{pill.title}</span>
                    <span className="text-slate-200 truncate">{pill.desc}</span>
                  </div>
                ))}
              </div>
              <div className="absolute bottom-3 left-3 right-3 rounded-lg overflow-hidden border border-white/15 bg-[#0E1014]/88 p-2 flex items-center justify-between gap-3">
                <img
                  src={authPreviewImg}
                  alt="InterviewPilot AI Command Center preview"
                  width={960}
                  height={360}
                  loading="lazy"
                  className="w-24 h-9 object-cover object-top rounded border border-white/10 shrink-0"
                />
                <div className="min-w-0 text-left">
                  <div className="text-[11px] font-bold text-white truncate">
                    Personal Placement Workspace
                  </div>
                  <div className="text-[10px] text-slate-300 truncate">
                    Assess · Learn · Practise · Mock Interview · Resume ATS
                  </div>
                </div>
              </div>
            </div>

            <div className="space-y-1.5">
              <h2 className="text-2xl font-bold tracking-tight text-text-primary font-display">
                Pick Up Right Where You Left Off.
              </h2>
              <p className="text-text-secondary text-sm leading-relaxed max-w-md">
                Continue your personalized study plan, practise coding patterns, review your resume ATS score, and prepare confidently for technical interviews.
              </p>
            </div>
          </Card>
        </div>

        <div className="relative z-10 flex items-center gap-4 text-xs text-text-muted font-mono">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> Secure Sign-In
          <span className="opacity-40">•</span>
          <span>InterviewPilot AI © 2026</span>
        </div>
      </div>
      {/* Right form panel */}
      <div className="flex-1 flex flex-col justify-center items-center px-6 sm:px-12 lg:px-16 py-12">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-2.5 mb-2">
            <div className="w-9 h-9 rounded-xl bg-primary-600 flex items-center justify-center text-white font-bold text-xs">IP</div>
            <span className="font-bold text-base tracking-tight text-text-primary font-display">InterviewPilot AI</span>
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-text-primary font-display">Welcome back</h1>
          <p className="text-text-secondary text-sm mt-1.5">Enter your credentials to access your placement dashboard.</p>
          {successMsg && <Toast variant="success" className="text-xs">{successMsg}</Toast>}
          {error && <Toast variant="error" className="text-xs">{error}</Toast>}
          <Button onClick={handleGoogleLogin} variant="secondary" className="w-full flex items-center justify-center gap-3">
            <svg className="w-4 h-4" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/></svg>
            Sign in with Google
          </Button>
          <form onSubmit={handleLogin} className="space-y-4">
            <Input
              label="Email"
              type="email"
              value={form.email}
              onChange={e => setForm({ ...form, email: e.target.value })}
              required
              placeholder="candidate@example.com"
              leftIcon={<Mail size={16} />}
            />
            <Input
              label="Password"
              type={showPwd ? "text" : "password"}
              value={form.password}
              onChange={e => setForm({ ...form, password: e.target.value })}
              required
              placeholder="••••••••"
              leftIcon={<Lock size={16} />}
              rightIcon={showPwd ? <EyeOff size={16} /> : <Eye size={16} />}
              rightIconLabel={showPwd ? "Hide password" : "Show password"}
              rightIconPressed={showPwd}
              onRightIconClick={() => setShowPwd((prev) => !prev)}
            />
            <div className="flex items-center justify-end">
              <Link
                to="/forgot-password"
                className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline"
              >
                Forgot Password?
              </Link>
            </div>
            <Button type="submit" variant="primary" isLoading={loading} className="w-full">Sign In</Button>
          </form>
          <p className="text-center text-xs text-text-secondary">
            Don't have an account?{" "}
            <Link to="/register" className="font-semibold text-primary-600 dark:text-primary-400 hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
