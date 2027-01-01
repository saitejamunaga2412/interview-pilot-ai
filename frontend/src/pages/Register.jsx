import React, { useState, useMemo } from "react";
import { useNavigate, Link } from "react-router-dom";
import { User as UserIcon, Mail, Lock, Eye, EyeOff, ShieldCheck, AlertCircle, CheckCircle2 } from "lucide-react";
import API from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { Button, Input, Card, Toast, Badge } from "../components/ui";
import authWorkspaceImg from "../assets/auth/register-study-desk.webp";

const onboardingSteps = [
  { step: "01", title: "Identity", desc: "Target role & profile" },
  { step: "02", title: "Target", desc: "Company & curriculum sync" },
  { step: "03", title: "Diagnostic", desc: "Skill gap baseline" },
  { step: "04", title: "Journey", desc: "Adaptive daily missions" },
];

export default function Register() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirmPassword: "" });
  const [showPwd, setShowPwd] = useState(false);
  const [showConfirmPwd, setShowConfirmPwd] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const pwdStrength = useMemo(() => {
    const p = form.password;
    if (!p) return { label: "Empty", variant: "secondary" };
    let score = 0;
    if (p.length >= 6) score++;
    if (p.length >= 10) score++;
    if (/[A-Z]/.test(p)) score++;
    if (/[0-9]/.test(p)) score++;
    if (score <= 2) return { label: "Basic", variant: "danger" };
    if (score <= 3) return { label: "Good", variant: "warning" };
    return { label: "Strong", variant: "success" };
  }, [form.password]);

  const handleGoogleLogin = () => {
    const apiBase = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || "/api";
    window.location.href = `${apiBase}/auth/google`;
  };

  const handleRegister = async (e) => {
    e?.preventDefault();
    setError("");
    if (!form.name.trim() || !form.email.trim() || !form.password || !form.confirmPassword) {
      setError("Please fill in all fields.");
      return;
    }
    if (form.password.length < 6) {
      setError("Password must contain at least 6 characters.");
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    const cleanName = form.name.trim();
    const cleanEmail = form.email.trim().toLowerCase();
    try {
      setLoading(true);
      const res = await API.post("/auth/register", { name: cleanName, email: cleanEmail, password: form.password });
      login(res.data.data);
      navigate("/dashboard");
    } catch (err) {
      let msg = "Registration failed. Please check your details.";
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

        <Card className="p-6 bg-surface-2/80 border border-border shadow-sm my-auto space-y-5 relative z-10">
          <div className="relative aspect-[3/2] rounded-xl overflow-hidden border border-border bg-[#FAF7F2]">
            <img
              src={authWorkspaceImg}
              alt="Young South Asian female engineering student sketching notes beside her laptop in golden daylight"
              width={960}
              height={640}
              loading="eager"
              className="w-full h-full object-cover object-left block"
              onError={(e) => {
                e.currentTarget.style.display = "none";
              }}
            />
            <div className="hidden xl:flex flex-col gap-1.5 absolute top-3.5 right-3.5 w-44">
              {onboardingSteps.slice(0, 3).map((s) => (
                <div
                  key={s.step}
                  className="px-2.5 py-1.5 rounded-lg bg-[#0E1014]/82 border border-white/15 backdrop-blur-md text-[10px] text-white flex items-center justify-between gap-2 shadow-sm"
                >
                  <span className="font-mono font-bold text-primary-400">{s.step}</span>
                  <span className="truncate font-medium">{s.title}</span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h2 className="text-2xl font-bold tracking-tight text-text-primary mb-1.5 font-display">
              Engineer Your Readiness Step by Step.
            </h2>
            <p className="text-text-secondary text-sm leading-relaxed max-w-md">
              Create your placement profile to unlock adaptive study plans, SQL &amp; DSA labs, ATS resume verification, and AI mock rounds.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            {onboardingSteps.map((s) => (
              <div key={s.step} className="p-2.5 rounded-xl bg-surface border border-border text-xs">
                <span className="text-primary-600 dark:text-primary-400 font-mono font-bold block text-[10px]">
                  {s.step}. {s.title}
                </span>
                <span className="text-text-muted text-[11px]">{s.desc}</span>
              </div>
            ))}
          </div>
        </Card>

        <div className="relative z-10 flex items-center gap-4 text-xs text-text-muted font-mono">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> Verified Placement Workspace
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
          <h1 className="text-2xl font-extrabold tracking-tight text-text-primary font-display uppercase">Create Your Placement Profile</h1>
          <p className="text-text-secondary text-sm mt-1.5">Your account becomes the foundation for your personalized preparation journey.</p>
          {error && <Toast variant="error" className="text-xs">{error}</Toast>}
          <Button onClick={handleGoogleLogin} variant="secondary" className="w-full flex items-center justify-center gap-3">
            <svg className="w-4 h-4" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/></svg>
            Sign up with Google
          </Button>
          <form onSubmit={handleRegister} className="space-y-4">
            <Input label="Full Name" type="text" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} required placeholder="Jane Doe" leftIcon={<UserIcon size={16} />} />
            <Input label="Email" type="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} required placeholder="candidate@example.com" leftIcon={<Mail size={16} />} />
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
            {form.password && <Badge variant={pwdStrength.variant} className="ml-1">{pwdStrength.label}</Badge>}
            <Input
              label="Confirm Password"
              type={showConfirmPwd ? "text" : "password"}
              value={form.confirmPassword}
              onChange={e => setForm({ ...form, confirmPassword: e.target.value })}
              required
              placeholder="••••••••"
              leftIcon={<Lock size={16} />}
              rightIcon={showConfirmPwd ? <EyeOff size={16} /> : <Eye size={16} />}
              rightIconLabel={showConfirmPwd ? "Hide confirm password" : "Show confirm password"}
              rightIconPressed={showConfirmPwd}
              onRightIconClick={() => setShowConfirmPwd((prev) => !prev)}
            />
            <Button type="submit" variant="primary" isLoading={loading}>Create Account</Button>
          </form>
        </div>
      </div>
    </div>
  );
}
