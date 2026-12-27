import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertCircle,
  ArrowRight,
  Award,
  BookOpen,
  Bot,
  Briefcase,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  Cpu,
  Database,
  Edit3,
  ExternalLink,
  FileText,
  FolderGit2,
  Globe,
  GraduationCap,
  Layers,
  Mail,
  Phone,
  Save,
  ShieldCheck,
  Target,
  User,
} from "lucide-react";
import API from "../../services/api";
import { useProfileData } from "../../hooks/useProfileData";
import { useToast } from "../../components/ui/Toast";
import { LoadingState } from "../../components/ui/States";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Progress } from "../../components/ui/Progress";
import { cn } from "../../utils/cn";
import ProfilePhotoModal from "../../components/profile/ProfilePhotoModal";
import { useAuthenticatedMediaUrl } from "../../utils/useAuthenticatedMedia";
import ResumeUpload from "../../components/profile/ResumeUpload";

const SKILL_CATEGORIES = [
  {
    id: "languages",
    label: "Programming Languages",
    icon: Code2,
    keywords: ["python", "java", "javascript", "typescript", "c++", "c#", "golang", "go", "rust", "kotlin", "swift", "php", "ruby", "c"],
  },
  {
    id: "ai_ml",
    label: "AI / Machine Learning",
    icon: Cpu,
    keywords: ["machine learning", "deep learning", "nlp", "pytorch", "tensorflow", "scikit", "langchain", "llm", "rag", "generative ai", "opencv", "pandas", "numpy", "ai"],
  },
  {
    id: "web",
    label: "Web Development",
    icon: Globe,
    keywords: ["react", "html", "css", "tailwind", "next.js", "nextjs", "vue", "angular", "vite", "redux", "dom", "frontend"],
  },
  {
    id: "backend",
    label: "Backend & APIs",
    icon: Layers,
    keywords: ["fastapi", "node", "express", "django", "flask", "spring", "rest", "graphql", "microservices", "grpc", "auth", "jwt"],
  },
  {
    id: "databases",
    label: "Databases & Tools",
    icon: Database,
    keywords: ["sql", "mysql", "postgres", "postgresql", "mongodb", "redis", "sqlite", "docker", "git", "github", "kubernetes", "aws", "linux", "vercel", "render"],
  },
  {
    id: "core_cs",
    label: "Core CS Subjects",
    icon: BookOpen,
    keywords: ["dsa", "data structures", "algorithms", "os", "operating system", "dbms", "networks", "oop", "system design", "computer networks", "compilers"],
  },
];

function categorizeTechnicalSkills(skills = []) {
  const buckets = Object.fromEntries(SKILL_CATEGORIES.map((c) => [c.id, []]));
  skills.forEach((raw) => {
    const clean = String(raw || "").trim();
    if (!clean) return;
    const lower = clean.toLowerCase();
    let matchedId = "core_cs";
    for (const cat of SKILL_CATEGORIES) {
      if (cat.keywords.some((kw) => lower === kw || (kw.length > 2 && lower.includes(kw)))) {
        matchedId = cat.id;
        break;
      }
    }
    if (!buckets[matchedId].includes(clean)) {
      buckets[matchedId].push(clean);
    }
  });
  return buckets;
}

// Drawer Edit Sub-components (preserving all existing API contracts)
function EditPersonalSection({ formData, handleFieldChange, onOpenPhotoModal }) {
  return (
    <div className="space-y-4">
      {onOpenPhotoModal && (
        <div className="flex items-center justify-between p-3 rounded-xl bg-bg-base/60 border border-border">
          <div className="flex items-center gap-2">
            <Camera className="w-4 h-4 text-primary-500" />
            <span className="text-xs font-mono text-text-primary">Profile Photo</span>
          </div>
          <button
            type="button"
            onClick={onOpenPhotoModal}
            className="px-2.5 py-1 rounded-lg bg-primary-500/15 text-primary-600 dark:text-primary-300 border border-primary-500/30 text-[10px] font-mono font-bold cursor-pointer"
          >
            UPDATE PHOTO
          </button>
        </div>
      )}
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Full Name
        </label>
        <input
          type="text"
          value={formData.name || ""}
          onChange={(e) => handleFieldChange(null, "name", e.target.value)}
          className="input-base"
          placeholder="e.g. Aarav Sharma"
        />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Phone Number
          </label>
          <input
            type="text"
            value={formData.phoneNumber || ""}
            onChange={(e) => handleFieldChange(null, "phoneNumber", e.target.value)}
            className="input-base"
            placeholder="+91 9876543210"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Gender (Optional)
          </label>
          <select
            value={formData.gender || ""}
            onChange={(e) => handleFieldChange(null, "gender", e.target.value)}
            className="input-base"
          >
            <option value="">Select Gender</option>
            <option value="Male">Male</option>
            <option value="Female">Female</option>
            <option value="Other">Other</option>
          </select>
        </div>
      </div>
    </div>
  );
}

function EditAcademicSection({ formData, handleFieldChange }) {
  const academic = formData.academic || {};
  return (
    <div className="space-y-4">
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          College / University
        </label>
        <input
          type="text"
          value={academic.college || ""}
          onChange={(e) => handleFieldChange("academic", "college", e.target.value)}
          className="input-base"
          placeholder="e.g. NIT Warangal"
        />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Degree
          </label>
          <input
            type="text"
            value={academic.degree || ""}
            onChange={(e) => handleFieldChange("academic", "degree", e.target.value)}
            className="input-base"
            placeholder="e.g. B.Tech / B.E."
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Department / Branch
          </label>
          <input
            type="text"
            value={academic.branch || ""}
            onChange={(e) => handleFieldChange("academic", "branch", e.target.value)}
            className="input-base"
            placeholder="e.g. Computer Science & Engineering"
          />
        </div>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Graduation Year
          </label>
          <input
            type="number"
            value={academic.graduationYear || ""}
            onChange={(e) =>
              handleFieldChange(
                "academic",
                "graduationYear",
                e.target.value ? parseInt(e.target.value, 10) : ""
              )
            }
            className="input-base"
            placeholder="e.g. 2026"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            CGPA / Percentage
          </label>
          <input
            type="text"
            value={academic.cgpa || ""}
            onChange={(e) => handleFieldChange("academic", "cgpa", e.target.value)}
            className="input-base"
            placeholder="e.g. 8.5 / 10.0"
          />
        </div>
      </div>
    </div>
  );
}

function EditCareerSection({ formData, handleFieldChange }) {
  const career = formData.career || {};
  const learningPrefs = formData.learningPreferences || {};
  return (
    <div className="space-y-4">
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Target Role
        </label>
        <input
          type="text"
          value={career.targetRole || ""}
          onChange={(e) => handleFieldChange("career", "targetRole", e.target.value)}
          className="input-base"
          placeholder="e.g. Full Stack Software Engineer"
        />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Experience Level
          </label>
          <select
            value={career.currentSkillLevel || ""}
            onChange={(e) => handleFieldChange("career", "currentSkillLevel", e.target.value)}
            className="input-base"
          >
            <option value="">Select Level</option>
            <option value="Fresher">Fresher</option>
            <option value="Beginner">Beginner</option>
            <option value="Intermediate">Intermediate</option>
            <option value="Advanced">Advanced</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Preferred Language
          </label>
          <select
            value={learningPrefs.preferredLanguage || career.preferredLanguage || "Python"}
            onChange={(e) => {
              handleFieldChange("learningPreferences", "preferredLanguage", e.target.value);
              handleFieldChange("career", "preferredLanguage", e.target.value);
            }}
            className="input-base"
          >
            <option value="Python">Python</option>
            <option value="JavaScript">JavaScript</option>
            <option value="Java">Java</option>
            <option value="C++">C++</option>
            <option value="SQL">SQL</option>
          </select>
        </div>
      </div>
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Target Companies (Comma separated)
        </label>
        <input
          type="text"
          value={
            Array.isArray(career.targetCompanies)
              ? career.targetCompanies.join(", ")
              : career.targetCompanies || ""
          }
          onChange={(e) => {
            const list = e.target.value
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);
            handleFieldChange("career", "targetCompanies", list);
          }}
          className="input-base"
          placeholder="Google, Amazon, TCS"
        />
      </div>
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Preferred Job Domains (Comma separated)
        </label>
        <input
          type="text"
          value={
            Array.isArray(career.preferredDomains)
              ? career.preferredDomains.join(", ")
              : career.preferredDomains || ""
          }
          onChange={(e) => {
            const list = e.target.value
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);
            handleFieldChange("career", "preferredDomains", list);
          }}
          className="input-base"
          placeholder="Backend Systems, AI Engineering, Cloud"
        />
      </div>
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Career Interests (Comma separated)
        </label>
        <input
          type="text"
          value={
            Array.isArray(learningPrefs.interests)
              ? learningPrefs.interests.join(", ")
              : learningPrefs.interests || ""
          }
          onChange={(e) => {
            const list = e.target.value
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);
            handleFieldChange("learningPreferences", "interests", list);
          }}
          className="input-base"
          placeholder="DSA, System Design, Generative AI"
        />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            GitHub URL (Optional)
          </label>
          <input
            type="url"
            value={career.githubUrl || ""}
            onChange={(e) => handleFieldChange("career", "githubUrl", e.target.value)}
            className="input-base"
            placeholder="https://github.com/username"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
            Portfolio URL (Optional)
          </label>
          <input
            type="url"
            value={career.portfolioUrl || ""}
            onChange={(e) => handleFieldChange("career", "portfolioUrl", e.target.value)}
            className="input-base"
            placeholder="https://portfolio.example.com"
          />
        </div>
      </div>
    </div>
  );
}

function EditSkillsSection({ formData, handleFieldChange }) {
  const skills =
    formData.placementProfile?.skills ||
    formData.career?.skills ||
    formData.academic?.skills ||
    [];
  const [skillInput, setSkillInput] = useState("");

  const addSkill = () => {
    const clean = skillInput.trim();
    if (!clean) return;
    const current = Array.isArray(skills) ? [...skills] : [];
    if (!current.some((s) => s.toLowerCase() === clean.toLowerCase())) {
      current.push(clean);
      handleFieldChange("placementProfile", "skills", current);
      handleFieldChange("career", "skills", current);
    }
    setSkillInput("");
  };

  const removeSkill = (s) => {
    const current = skills.filter((item) => item !== s);
    handleFieldChange("placementProfile", "skills", current);
    handleFieldChange("career", "skills", current);
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-xs font-semibold text-text-secondary uppercase mb-1.5 font-mono">
          Self-Reported Technical Skills
        </label>
        <p className="text-[11px] text-text-muted mb-2.5">
          Self-reported skills help personalize roadmaps. Verified proficiency is tracked separately via Coding Arena &amp; Assessments.
        </p>
        <div className="flex gap-2 mb-3">
          <input
            type="text"
            value={skillInput}
            onChange={(e) => setSkillInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addSkill();
              }
            }}
            className="input-base"
            placeholder="e.g. Python, React, PostgreSQL, OS"
          />
          <button
            type="button"
            onClick={addSkill}
            className="px-4 py-2 rounded-lg bg-primary-600 hover:bg-primary-500 text-white text-xs font-bold font-mono cursor-pointer"
          >
            ADD
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {Array.isArray(skills) &&
            skills.map((s, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-2 border border-border text-xs font-mono"
              >
                {s}
                <button
                  type="button"
                  onClick={() => removeSkill(s)}
                  aria-label={`Remove ${s}`}
                  className="text-text-muted hover:text-rose-500 font-bold ml-1 cursor-pointer"
                >
                  ✕
                </button>
              </span>
            ))}
        </div>
      </div>
    </div>
  );
}

export default function Profile() {
  const navigate = useNavigate();
  const { addToast, showToast: contextShowToast } = useToast();
  const showToast = useCallback(
    (msg, variant = "default") => {
      if (contextShowToast) {
        contextShowToast(msg, variant);
      } else {
        addToast({ title: msg, variant });
      }
    },
    [addToast, contextShowToast]
  );

  const { loading, user: originalUser, completion, saveProfile, loadProfile } = useProfileData();
  const { url: profilePhotoBlobUrl } = useAuthenticatedMediaUrl(originalUser?.profilePhoto);

  // Read-only Verified Placement Telemetry & Projects (from real backend endpoints)
  const [globalTelemetry, setGlobalTelemetry] = useState(null);
  const [assessmentHistory, setAssessmentHistory] = useState([]);
  const [projectsList, setProjectsList] = useState([]);
  const [latestResumeAts, setLatestResumeAts] = useState(null);

  const fetchPlacementTelemetry = useCallback(async () => {
    const [globalRes, assessRes, projRes, atsRes] = await Promise.allSettled([
      API.get("/dashboard/global"),
      API.get("/assessment/history"),
      API.get("/projects"),
      API.get("/resume/ats/latest"),
    ]);

    if (globalRes.status === "fulfilled" && globalRes.value?.data?.data) {
      setGlobalTelemetry(globalRes.value.data.data);
    }
    if (assessRes.status === "fulfilled" && assessRes.value?.data?.data) {
      const h = assessRes.value.data.data;
      setAssessmentHistory(Array.isArray(h) ? h : h.attempts || []);
    }
    if (projRes.status === "fulfilled" && projRes.value?.data) {
      const projs = projRes.value.data.projects || projRes.value.data.data || [];
      setProjectsList(Array.isArray(projs) ? projs : []);
    }
    if (atsRes.status === "fulfilled" && atsRes.value?.data?.data) {
      setLatestResumeAts(atsRes.value.data.data);
    }
  }, []);

  useEffect(() => {
    fetchPlacementTelemetry();
  }, [fetchPlacementTelemetry]);

  // Drawer & Modal states
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState("personal"); // personal | academic | career | skills
  const [photoModalOpen, setPhotoModalOpen] = useState(false);
  const [editForm, setEditForm] = useState(null);

  const handleFieldChange = (parentKey, fieldName, val) => {
    setEditForm((prev) => {
      if (!prev) return prev;
      if (parentKey) {
        return {
          ...prev,
          [parentKey]: {
            ...prev[parentKey],
            [fieldName]: val,
          },
        };
      }
      return { ...prev, [fieldName]: val };
    });
  };

  const handleDrawerSave = async () => {
    if (!editForm) return;
    const response = await saveProfile(editForm);
    if (response?.success) {
      showToast("Profile updated successfully.", "success");
      setDrawerOpen(false);
      if (loadProfile) await loadProfile();
      await fetchPlacementTelemetry();
    } else {
      showToast(response?.message || "Failed to update profile.", "error");
    }
  };

  const initEditMode = useCallback(
    (userData) => {
      const u = userData || originalUser || {};
      const academic = u.academic || {};
      const career = u.career || {};
      const prefs = u.learningPreferences || {};
      const rawSkills =
        career.skills ||
        u.placementProfile?.skills ||
        academic.skills ||
        u.skills ||
        u.resumeData?.skills ||
        [];
      const skillsList = Array.isArray(rawSkills)
        ? rawSkills
            .map((s) => (typeof s === "object" && s !== null ? s.name || s.skill || "" : String(s)))
            .filter(Boolean)
        : typeof rawSkills === "string"
          ? rawSkills
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean)
          : [];

      setEditForm({
        name: u.name || "",
        phoneNumber: u.phoneNumber || "",
        gender: u.gender || "",
        academic: {
          college: academic.college || "",
          university: academic.university || "",
          degree: academic.degree || "",
          branch: academic.branch || "",
          graduationYear: academic.graduationYear || "",
          cgpa: academic.cgpa || "",
        },
        career: {
          targetRole: career.targetRole || "",
          targetCompanies: Array.isArray(career.targetCompanies)
            ? career.targetCompanies
            : career.targetCompanies
              ? [career.targetCompanies]
              : [],
          preferredDomains: Array.isArray(career.preferredDomains)
            ? career.preferredDomains
            : career.preferredDomains
              ? [career.preferredDomains]
              : [],
          preferredLanguage: career.preferredLanguage || prefs.preferredLanguage || "Python",
          currentSkillLevel: career.currentSkillLevel || "Fresher",
          githubUrl: career.githubUrl || "",
          portfolioUrl: career.portfolioUrl || "",
          skills: skillsList,
        },
        learningPreferences: {
          ...prefs,
          preferredLanguage: prefs.preferredLanguage || career.preferredLanguage || "Python",
          interests: Array.isArray(prefs.interests) ? prefs.interests : [],
        },
        placementProfile: {
          skills: skillsList,
        },
      });
    },
    [originalUser]
  );

  useEffect(() => {
    if (originalUser) initEditMode(originalUser);
  }, [originalUser, initEditMode]);

  const user = originalUser || {};
  const academic = user.academic || {};
  const career = user.career || {};
  const placement = user.placementProfile || {};
  const prefs = user.learningPreferences || {};

  const rawSkills =
    career.skills ||
    placement.skills ||
    academic.skills ||
    user.skills ||
    user.resumeData?.skills ||
    [];
  const skillsList = useMemo(
    () =>
      Array.isArray(rawSkills)
        ? rawSkills
            .map((s) => (typeof s === "object" && s !== null ? s.name || s.skill || "" : String(s)))
            .filter(Boolean)
        : typeof rawSkills === "string"
          ? rawSkills
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean)
          : [],
    [rawSkills]
  );

  const categorizedSkills = useMemo(() => categorizeTechnicalSkills(skillsList), [skillsList]);

  // Verified Readiness Dimensions from backend (NEVER hardcoded 80/85/90 fallbacks!)
  const readinessReport = globalTelemetry?.readinessReport || {};
  const verifiedDimensions = useMemo(() => {
    const dims = Array.isArray(readinessReport?.dimensions) ? readinessReport.dimensions : [];
    const fallbackNames = [
      { name: "Coding", weight: "30%", route: "/arena" },
      { name: "Aptitude", weight: "20%", route: "/aptitude" },
      { name: "CS Fundamentals", weight: "20%", route: "/learning" },
      { name: "AI Interview", weight: "20%", route: "/interview" },
      { name: "Resume", weight: "10%", route: "/resume" },
    ];
    if (dims.length === 0) {
      return fallbackNames.map((f) => ({
        ...f,
        score: null,
        metricType: "baseline_pending",
        desc: "Not yet evaluated in backend assessments.",
      }));
    }
    return dims.map((d) => ({
      name: d.name,
      weight: d.weight,
      score: d.metricType === "baseline_pending" ? null : d.score,
      metricType: d.metricType,
      desc: d.desc,
      route:
        String(d.name).toLowerCase().includes("coding")
          ? "/arena"
          : String(d.name).toLowerCase().includes("aptitude")
            ? "/aptitude"
            : String(d.name).toLowerCase().includes("resume")
              ? "/resume"
              : String(d.name).toLowerCase().includes("interview")
                ? "/interview"
                : "/learning",
    }));
  }, [readinessReport]);

  // Exact backend required completeness criteria matching profile_service.calculate_profile_completion (100% total)
  const requiredFieldsChecklist = useMemo(() => {
    const hasResume = Boolean(career.resumeUrl || user.resumeData || user.resumeUrl);
    const hasCompanies = Array.isArray(career.targetCompanies)
      ? career.targetCompanies.length > 0
      : Boolean(career.targetCompanies);

    return [
      {
        id: "name",
        label: "Full Name",
        weight: 10,
        ok: Boolean(user.name),
        actionLabel: "Add Name",
        action: () => {
          setDrawerTab("personal");
          setDrawerOpen(true);
        },
      },
      {
        id: "email",
        label: "Email Address",
        weight: 10,
        ok: Boolean(user.email),
        actionLabel: "Verify Email",
        action: () => {
          setDrawerTab("personal");
          setDrawerOpen(true);
        },
      },
      {
        id: "phone",
        label: "Phone Number",
        weight: 10,
        ok: Boolean(user.phoneNumber),
        actionLabel: "Add Phone",
        action: () => {
          setDrawerTab("personal");
          setDrawerOpen(true);
        },
      },
      {
        id: "college",
        label: "College / University",
        weight: 15,
        ok: Boolean(academic.college),
        actionLabel: "Add College",
        action: () => {
          setDrawerTab("academic");
          setDrawerOpen(true);
        },
      },
      {
        id: "degree_branch",
        label: "Degree & Branch",
        weight: 10,
        ok: Boolean(academic.branch || academic.degree),
        actionLabel: "Add Degree",
        action: () => {
          setDrawerTab("academic");
          setDrawerOpen(true);
        },
      },
      {
        id: "target_role",
        label: "Target Role",
        weight: 15,
        ok: Boolean(career.targetRole),
        actionLabel: "Set Role",
        action: () => {
          setDrawerTab("career");
          setDrawerOpen(true);
        },
      },
      {
        id: "target_companies",
        label: "Target Companies",
        weight: 10,
        ok: hasCompanies,
        actionLabel: "Add Companies",
        action: () => {
          setDrawerTab("career");
          setDrawerOpen(true);
        },
      },
      {
        id: "skills",
        label: "Technical Skills",
        weight: 10,
        ok: skillsList.length > 0,
        actionLabel: "Add Skills",
        action: () => {
          setDrawerTab("skills");
          setDrawerOpen(true);
        },
      },
      {
        id: "resume",
        label: "Resume Document",
        weight: 10,
        ok: hasResume,
        actionLabel: "Upload Resume",
        action: () => {
          const el = document.getElementById("resume-section");
          if (el) el.scrollIntoView({ behavior: "smooth" });
          else navigate("/resume");
        },
      },
    ];
  }, [user, academic, career, skillsList.length, navigate]);

  if (loading) {
    return (
      <div className="min-h-[70vh] flex items-center justify-center">
        <LoadingState text="Loading Placement Identity..." />
      </div>
    );
  }

  const completenessPct = completion?.percentage ?? user.completionPercentage ?? 0;
  const completedRequiredWeight = requiredFieldsChecklist.reduce(
    (acc, item) => acc + (item.ok ? item.weight : 0),
    0
  );
  const missingRequiredItems = requiredFieldsChecklist.filter((i) => !i.ok);

  const userInitials = user.name
    ? user.name.trim().slice(0, 2).toUpperCase()
    : user.email
      ? user.email.slice(0, 2).toUpperCase()
      : "ME";

  const hasVerifiedActivity = Boolean(readinessReport?.hasActivity);

  return (
    <div className="space-y-6 pb-20 text-left">
      {/* Page Title */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
            Placement Identity
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-text-primary tracking-tight font-display">
            Candidate Profile
          </h1>
        </div>
        <Button
          variant="primary"
          size="sm"
          onClick={() => {
            setDrawerTab("personal");
            setDrawerOpen(true);
          }}
          leftIcon={<Edit3 className="w-3.5 h-3.5" />}
        >
          Edit Profile
        </Button>
      </div>

      {/* ======================================================== */}
      {/* 1. PROFILE HEADER (Identity + Target + Completeness Bar) */}
      {/* ======================================================== */}
      <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-start sm:items-center gap-4">
            {/* Profile Photo Trigger */}
            <div
              onClick={() => setPhotoModalOpen(true)}
              className="w-20 h-20 rounded-2xl bg-gradient-to-tr from-primary-600 to-secondary-500 flex items-center justify-center text-white font-extrabold text-2xl shadow-md border border-border shrink-0 overflow-hidden relative group cursor-pointer"
              title="Click to update profile photo"
              data-testid="profile-photo-container"
            >
              {profilePhotoBlobUrl ? (
                <img
                  src={profilePhotoBlobUrl}
                  alt={user.name || "Profile"}
                  className="w-full h-full object-cover transition duration-200 group-hover:opacity-75"
                  onError={(e) => {
                    e.currentTarget.style.display = "none";
                  }}
                />
              ) : null}
              <span className={profilePhotoBlobUrl ? "hidden" : "block"}>{userInitials}</span>

              <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity">
                <Camera className="w-5 h-5 text-white" />
              </div>

              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setPhotoModalOpen(true);
                }}
                className="absolute -bottom-1 -right-1 p-1.5 rounded-full bg-primary-600 text-white shadow-md border border-white/20 hover:bg-primary-500 transition cursor-pointer"
                title="Change photo"
                data-testid="edit-photo-btn"
                aria-label="Change profile photo"
              >
                <Camera className="w-3 h-3" />
              </button>
            </div>

            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-xl sm:text-2xl font-extrabold text-text-primary tracking-tight font-display">
                  {user.name || "Candidate"}
                </h2>
                <button
                  type="button"
                  onClick={() => setPhotoModalOpen(true)}
                  className="text-xs font-mono text-primary-600 dark:text-primary-400 hover:underline cursor-pointer"
                  data-testid="change-photo-text-btn"
                >
                  Change Photo
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-text-secondary">
                {user.email && (
                  <span className="inline-flex items-center gap-1.5">
                    <Mail className="w-3.5 h-3.5 text-text-muted" />
                    {user.email}
                  </span>
                )}
                {(academic.college || academic.degree) && (
                  <span className="inline-flex items-center gap-1.5">
                    <GraduationCap className="w-3.5 h-3.5 text-text-muted" />
                    {[academic.degree, academic.college].filter(Boolean).join(" · ")}
                    {academic.graduationYear ? ` (${academic.graduationYear})` : ""}
                  </span>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <Badge variant={career.targetRole ? "primary" : "secondary"} pill={true}>
                  Target Role: {career.targetRole || "Not Set"}
                </Badge>
                {career.currentSkillLevel && (
                  <Badge variant="outline" pill={true}>
                    {career.currentSkillLevel}
                  </Badge>
                )}
              </div>
            </div>
          </div>

          {/* Completeness Meter Summary */}
          <div className="w-full md:w-72 rounded-xl border border-border bg-surface-2/70 p-4 space-y-2 shrink-0">
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono font-bold uppercase text-text-secondary">
                Profile Completeness
              </span>
              <span className="font-mono font-extrabold text-primary-600 dark:text-primary-400 text-sm">
                {completenessPct}%
              </span>
            </div>
            <Progress value={completenessPct} max={100} size="sm" colorAuto={true} />
            <p className="text-[11px] text-text-muted leading-snug">
              Calculated strictly from required placement fields ({completedRequiredWeight}% / 100% weight). Optional links and photo are excluded.
            </p>
          </div>
        </div>
      </div>

      {/* Main 12-Col Structured Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* LEFT 8 COLS */}
        <div className="lg:col-span-8 space-y-6">
          {/* ======================================================== */}
          {/* 2. PERSONAL & ACADEMIC INFORMATION                       */}
          {/* ======================================================== */}
          <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border/70 pb-3">
              <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                <User className="w-4 h-4 text-primary-500" />
                <span>Personal &amp; Academic Information</span>
              </h3>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setDrawerTab("personal");
                    setDrawerOpen(true);
                  }}
                  className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline cursor-pointer"
                >
                  Edit Personal
                </button>
                <span className="text-text-muted">·</span>
                <button
                  type="button"
                  onClick={() => {
                    setDrawerTab("academic");
                    setDrawerOpen(true);
                  }}
                  className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline cursor-pointer"
                >
                  Edit Academic
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              {[
                { label: "Full Name", value: user.name },
                { label: "Email Address", value: user.email },
                { label: "Phone Number", value: user.phoneNumber },
                { label: "College / University", value: academic.college },
                { label: "Degree", value: academic.degree },
                { label: "Department / Branch", value: academic.branch },
                { label: "Graduation Year", value: academic.graduationYear },
                { label: "CGPA / Percentage", value: academic.cgpa },
              ].map((field) => (
                <div
                  key={field.label}
                  className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1"
                >
                  <span className="text-[10px] font-mono uppercase tracking-wider text-text-muted block">
                    {field.label}
                  </span>
                  <span
                    className={cn(
                      "font-semibold block truncate",
                      field.value ? "text-text-primary" : "text-text-muted italic font-normal"
                    )}
                    title={field.value ? String(field.value) : "Not set"}
                  >
                    {field.value || "Not specified"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* ======================================================== */}
          {/* 3. CAREER PREFERENCES                                    */}
          {/* ======================================================== */}
          <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border/70 pb-3">
              <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                <Target className="w-4 h-4 text-primary-500" />
                <span>Career Preferences</span>
              </h3>
              <button
                type="button"
                onClick={() => {
                  setDrawerTab("career");
                  setDrawerOpen(true);
                }}
                className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline cursor-pointer"
              >
                Edit Preferences
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Target Role</span>
                <span className="font-semibold text-text-primary block">
                  {career.targetRole || "Not specified"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Experience Level</span>
                <span className="font-semibold text-text-primary block">
                  {career.currentSkillLevel || "Not specified"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Preferred Language</span>
                <span className="font-semibold text-text-primary block">
                  {prefs.preferredLanguage || career.preferredLanguage || "Python"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Target Companies</span>
                <span className="font-semibold text-text-primary block">
                  {Array.isArray(career.targetCompanies) && career.targetCompanies.length > 0
                    ? career.targetCompanies.join(", ")
                    : "Not specified"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Preferred Job Domains</span>
                <span className="font-semibold text-text-primary block">
                  {Array.isArray(career.preferredDomains) && career.preferredDomains.length > 0
                    ? career.preferredDomains.join(", ")
                    : "Not specified"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                <span className="text-[10px] font-mono uppercase text-text-muted block">Career Interests</span>
                <span className="font-semibold text-text-primary block">
                  {Array.isArray(prefs.interests) && prefs.interests.length > 0
                    ? prefs.interests.join(", ")
                    : "Not specified"}
                </span>
              </div>
            </div>
          </div>

          {/* ======================================================== */}
          {/* 4. TECHNICAL SKILLS (Self-Reported vs Verified Matrix)   */}
          {/* ======================================================== */}
          <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-5" data-testid="profile-skills-matrix">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border/70 pb-3">
              <div>
                <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                  <Code2 className="w-4 h-4 text-primary-500" />
                  <span>Technical Skills &amp; Evaluation Status</span>
                </h3>
                <p className="text-[11px] text-text-muted mt-0.5">
                  Self-reported skills are displayed without artificial percentages. Verified proficiency appears only after assessments or coding checks.
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setDrawerTab("skills");
                  setDrawerOpen(true);
                }}
                className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline shrink-0 cursor-pointer"
              >
                Manage Skills ({skillsList.length})
              </button>
            </div>

            {/* A. Self-Reported Skills Grouped into 6 Clear Categories */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-text-muted">
                  A. Self-Reported Skills by Category
                </span>
                <Badge variant="outline" pill={true}>Self-Reported</Badge>
              </div>

              {skillsList.length === 0 ? (
                <div className="rounded-xl border border-dashed border-border p-4 text-center space-y-2">
                  <p className="text-xs text-text-secondary">No technical skills added yet.</p>
                  <Button
                    size="xs"
                    variant="outline"
                    onClick={() => {
                      setDrawerTab("skills");
                      setDrawerOpen(true);
                    }}
                  >
                    Add Your Technical Skills
                  </Button>
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {SKILL_CATEGORIES.map((cat) => {
                    const Icon = cat.icon;
                    const items = categorizedSkills[cat.id] || [];
                    return (
                      <div
                        key={cat.id}
                        className="p-3.5 rounded-xl bg-surface-2/60 border border-border space-y-2"
                      >
                        <div className="flex items-center gap-1.5 text-xs font-bold text-text-primary">
                          <Icon className="w-3.5 h-3.5 text-primary-500 shrink-0" />
                          <span>{cat.label}</span>
                        </div>
                        {items.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {items.map((sk) => (
                              <span
                                key={sk}
                                className="px-2 py-0.5 rounded-md bg-surface border border-border text-[11px] font-mono text-text-primary"
                              >
                                {sk}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-[11px] text-text-muted italic block">None listed</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* B & C. Assessment-Verified vs Not Yet Evaluated */}
            <div className="pt-3 border-t border-border/70 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-text-muted">
                  B. Assessment-Verified vs. Unevaluated Domains
                </span>
                <span className="text-[10px] font-mono text-text-muted">Source: Live Readiness Engine</span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {verifiedDimensions.map((dim) => {
                  const isEvaluated = dim.metricType !== "baseline_pending" && dim.score !== null;
                  return (
                    <Link
                      key={dim.name}
                      to={dim.route}
                      className="p-3 rounded-xl border border-border bg-surface-2/50 hover:border-primary-500/40 transition-colors flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-text-primary">{dim.name}</span>
                          <span
                            className={cn(
                              "px-1.5 py-0.5 rounded text-[9px] font-mono font-bold uppercase",
                              isEvaluated
                                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25"
                                : "bg-surface border border-border text-text-muted"
                            )}
                          >
                            {isEvaluated ? "Assessment-Verified" : "Not Yet Evaluated"}
                          </span>
                        </div>
                        <p className="text-[11px] text-text-muted truncate mt-0.5">{dim.desc}</p>
                      </div>
                      <span className="font-mono font-bold text-xs text-text-primary shrink-0">
                        {isEvaluated ? `${dim.score}%` : "—"}
                      </span>
                    </Link>
                  );
                })}
              </div>
            </div>
          </div>

          {/* ======================================================== */}
          {/* 5. RESUME, LINKS & PROJECTS                              */}
          {/* ======================================================== */}
          <div id="resume-section" className="space-y-4">
            {/* Existing Resume Uploader (Single Source of Truth) */}
            <ResumeUpload
              currentResumeUrl={career.resumeUrl || user.resumeUrl}
              onUploadSuccess={() => {
                showToast("Resume uploaded successfully!", "success");
                if (loadProfile) loadProfile(true);
                fetchPlacementTelemetry();
              }}
              onUploadError={(msg) => {
                showToast(msg, "error");
              }}
            />

            {/* Resume Analysis Status, Links & Projects */}
            <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-3">
                <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                  <FolderGit2 className="w-4 h-4 text-primary-500" />
                  <span>Resume Intelligence, Portfolio Links &amp; Projects</span>
                </h3>
                <div className="flex items-center gap-3 text-xs font-semibold">
                  <Link to="/resume?view=analysis" className="text-primary-600 dark:text-primary-400 hover:underline">
                    Open Resume Analyzer →
                  </Link>
                </div>
              </div>

              {/* Analysis Status + GitHub & Portfolio */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                  <span className="text-[10px] font-mono uppercase text-text-muted block">Resume Analysis Status</span>
                  <span className="font-bold text-text-primary block">
                    {latestResumeAts?.overallScore !== undefined
                      ? `ATS Evaluated (${latestResumeAts.overallScore}%)`
                      : user.resumeData
                        ? "Extracted · Run ATS Scan"
                        : career.resumeUrl || user.resumeUrl
                          ? "Uploaded · Pending Scan"
                          : "No Resume Analyzed"}
                  </span>
                </div>

                <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                  <span className="text-[10px] font-mono uppercase text-text-muted block">GitHub Profile</span>
                  {career.githubUrl ? (
                    <a
                      href={career.githubUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-primary-600 dark:text-primary-400 hover:underline inline-flex items-center gap-1 truncate max-w-full"
                    >
                      <span className="truncate">{career.githubUrl}</span>
                      <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                  ) : (
                    <button
                      type="button"
                      onClick={() => {
                        setDrawerTab("career");
                        setDrawerOpen(true);
                      }}
                      className="text-text-muted hover:text-primary-500 italic cursor-pointer"
                    >
                      + Add GitHub Link
                    </button>
                  )}
                </div>

                <div className="p-3 rounded-xl bg-surface-2/60 border border-border space-y-1">
                  <span className="text-[10px] font-mono uppercase text-text-muted block">Portfolio Website</span>
                  {career.portfolioUrl ? (
                    <a
                      href={career.portfolioUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-primary-600 dark:text-primary-400 hover:underline inline-flex items-center gap-1 truncate max-w-full"
                    >
                      <span className="truncate">{career.portfolioUrl}</span>
                      <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                  ) : (
                    <button
                      type="button"
                      onClick={() => {
                        setDrawerTab("career");
                        setDrawerOpen(true);
                      }}
                      className="text-text-muted hover:text-primary-500 italic cursor-pointer"
                    >
                      + Add Portfolio URL
                    </button>
                  )}
                </div>
              </div>

              {/* Real Projects List from /api/projects */}
              <div className="space-y-2.5 pt-2">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-text-muted">
                    Portfolio Projects ({projectsList.length})
                  </span>
                  <Link to="/projects" className="text-xs font-semibold text-primary-600 dark:text-primary-400 hover:underline">
                    Manage Projects →
                  </Link>
                </div>

                {projectsList.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-border p-4 text-center space-y-2">
                    <p className="text-xs text-text-secondary">
                      No projects added in Project Workspace yet. Track your build milestones and tech stack for interviews.
                    </p>
                    <Button size="xs" variant="outline" onClick={() => navigate("/projects")}>
                      Add Project
                    </Button>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {projectsList.slice(0, 4).map((proj, idx) => (
                      <div
                        key={proj._id || proj.id || idx}
                        className="p-3.5 rounded-xl bg-surface-2/60 border border-border space-y-2"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <h4 className="text-xs font-bold text-text-primary line-clamp-1">{proj.title}</h4>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border text-text-secondary shrink-0">
                            {proj.status || "Active"}
                          </span>
                        </div>
                        {proj.description && (
                          <p className="text-[11px] text-text-secondary line-clamp-2">{proj.description}</p>
                        )}
                        {Array.isArray(proj.techStack) && proj.techStack.length > 0 && (
                          <div className="flex flex-wrap gap-1 pt-0.5">
                            {proj.techStack.slice(0, 5).map((tech) => (
                              <span
                                key={tech}
                                className="px-1.5 py-0.5 rounded bg-surface border border-border text-[10px] font-mono text-text-muted"
                              >
                                {tech}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT 4 COLS */}
        <div className="lg:col-span-4 space-y-6">
          {/* ======================================================== */}
          {/* 6. PLACEMENT READINESS SUMMARY (Verified Data Only)      */}
          {/* ======================================================== */}
          <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border/70 pb-3">
              <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-primary-500" />
                <span>Placement Readiness</span>
              </h3>
              <Badge variant={hasVerifiedActivity ? "primary" : "secondary"} pill={true}>
                {hasVerifiedActivity ? `${readinessReport.overallReadiness || 0}%` : "Baseline Pending"}
              </Badge>
            </div>

            <div className="space-y-2.5 text-xs">
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border flex items-center justify-between">
                <span className="text-text-secondary inline-flex items-center gap-2">
                  <ClipboardCheck className="w-3.5 h-3.5 text-primary-500" /> Assessment History
                </span>
                <span className="font-mono font-bold text-text-primary">
                  {assessmentHistory.length > 0 ? `${assessmentHistory.length} Completed` : "0 Completed"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border flex items-center justify-between">
                <span className="text-text-secondary inline-flex items-center gap-2">
                  <BookOpen className="w-3.5 h-3.5 text-primary-500" /> Learning Completion
                </span>
                <span className="font-mono font-bold text-text-primary">
                  {globalTelemetry?.learningStats
                    ? `${globalTelemetry.learningStats.completedTopics} / ${globalTelemetry.learningStats.totalTopics}`
                    : "0 / —"}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border flex items-center justify-between">
                <span className="text-text-secondary inline-flex items-center gap-2">
                  <Code2 className="w-3.5 h-3.5 text-primary-500" /> Coding Accepted
                </span>
                <span className="font-mono font-bold text-text-primary">
                  {globalTelemetry?.codingStats?.problemsSolved ?? 0} Problems
                </span>
              </div>
              <div className="p-3 rounded-xl bg-surface-2/60 border border-border flex items-center justify-between">
                <span className="text-text-secondary inline-flex items-center gap-2">
                  <Bot className="w-3.5 h-3.5 text-primary-500" /> Interview Progress
                </span>
                <span className="font-mono font-bold text-text-primary">
                  {globalTelemetry?.recentInterviews?.length ?? 0} Mock(s)
                </span>
              </div>

              <div className="p-3 rounded-xl bg-amber-500/8 border border-amber-500/25 space-y-1">
                <span className="text-[10px] font-mono uppercase font-bold text-amber-600 dark:text-amber-400 flex items-center gap-1">
                  <AlertCircle className="w-3 h-3" /> Identified Skill Gaps
                </span>
                <p className="text-[11px] text-text-secondary leading-relaxed">
                  {readinessReport?.mainBlocker ||
                    "Complete a baseline assessment or coding challenge to detect specific skill gaps."}
                </p>
              </div>
            </div>

            <Button
              variant="outline"
              size="sm"
              className="w-full"
              onClick={() => navigate("/dashboard")}
              rightIcon={<ArrowRight className="w-3.5 h-3.5" />}
            >
              Open Full Readiness Dashboard
            </Button>
          </div>

          {/* ======================================================== */}
          {/* 7. PROFILE COMPLETENESS BREAKDOWN & ACTIONS              */}
          {/* ======================================================== */}
          <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-border/70 pb-3">
              <h3 className="text-sm font-bold font-display text-text-primary flex items-center gap-2">
                <Award className="w-4 h-4 text-primary-500" />
                <span>Required Profile Checklist</span>
              </h3>
              <span className="text-xs font-mono font-bold text-text-primary">
                {requiredFieldsChecklist.filter((i) => i.ok).length}/{requiredFieldsChecklist.length}
              </span>
            </div>

            {missingRequiredItems.length > 0 ? (
              <p className="text-[11px] text-text-secondary">
                Complete the remaining {missingRequiredItems.length} required item(s) below to reach 100% profile readiness:
              </p>
            ) : (
              <p className="text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">
                All required profile sections are complete.
              </p>
            )}

            <div className="space-y-2.5 text-xs">
              {requiredFieldsChecklist.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between pb-2 border-b border-border/50 last:border-0 last:pb-0 gap-2"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {item.ok ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                    ) : (
                      <AlertCircle className="w-3.5 h-3.5 text-amber-500 shrink-0" />
                    )}
                    <span className="text-text-secondary truncate">{item.label}</span>
                    <span className="text-[10px] font-mono text-text-muted">({item.weight}%)</span>
                  </div>

                  {item.ok ? (
                    <span className="text-[10px] font-mono font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 shrink-0">
                      Done
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={item.action}
                      className="text-[10px] font-mono font-bold text-primary-600 dark:text-primary-300 bg-primary-500/12 hover:bg-primary-500/25 px-2 py-0.5 rounded border border-primary-500/30 transition-colors cursor-pointer shrink-0"
                    >
                      {item.actionLabel}
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Slide-Over Profile Edit Drawer */}
      <AnimatePresence>
        {drawerOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 0.5 }}
              exit={{ opacity: 0 }}
              onClick={() => setDrawerOpen(false)}
              className="fixed inset-0 bg-black z-50 pointer-events-auto"
            />

            <motion.div
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={{ type: "spring", damping: 25, stiffness: 220 }}
              className="fixed top-0 bottom-0 right-0 w-full sm:w-[490px] bg-surface border-l border-border z-50 flex flex-col p-6 shadow-2xl overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-border pb-4 mb-4">
                <div>
                  <h3 className="font-bold text-base text-text-primary font-display uppercase">
                    Edit Placement Identity
                  </h3>
                  <span className="text-[10px] text-text-muted font-mono uppercase tracking-wider">
                    Changes persist directly to your account
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  aria-label="Close edit drawer"
                  className="p-1.5 rounded-lg bg-surface-2 hover:bg-surface-hover text-text-muted hover:text-text-primary cursor-pointer"
                >
                  ✕
                </button>
              </div>

              <div className="flex gap-1.5 border-b border-border/50 pb-2 mb-4 overflow-x-auto no-scrollbar shrink-0">
                {[
                  { id: "personal", label: "PERSONAL" },
                  { id: "academic", label: "ACADEMIC" },
                  { id: "career", label: "CAREER & LINKS" },
                  { id: "skills", label: "SKILLS" },
                ].map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setDrawerTab(t.id)}
                    className={cn(
                      "px-3 py-1.5 rounded-lg text-[10px] font-bold font-mono transition-all cursor-pointer whitespace-nowrap",
                      drawerTab === t.id
                        ? "bg-primary-500/20 border border-primary-500/35 text-primary-700 dark:text-primary-300 shadow-xs"
                        : "border border-transparent text-text-secondary hover:text-text-primary hover:bg-surface-2"
                    )}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <div className="flex-1 space-y-6">
                {editForm && (
                  <>
                    {drawerTab === "personal" && (
                      <EditPersonalSection
                        formData={editForm}
                        handleFieldChange={handleFieldChange}
                        onOpenPhotoModal={() => setPhotoModalOpen(true)}
                      />
                    )}
                    {drawerTab === "academic" && (
                      <EditAcademicSection formData={editForm} handleFieldChange={handleFieldChange} />
                    )}
                    {drawerTab === "career" && (
                      <EditCareerSection formData={editForm} handleFieldChange={handleFieldChange} />
                    )}
                    {drawerTab === "skills" && (
                      <EditSkillsSection formData={editForm} handleFieldChange={handleFieldChange} />
                    )}
                  </>
                )}
              </div>

              <div className="border-t border-border pt-4 mt-6 flex gap-3 shrink-0">
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="flex-1 py-2.5 border border-border hover:bg-surface-hover text-text-secondary rounded-xl text-xs font-bold font-mono cursor-pointer"
                >
                  CANCEL
                </button>
                <button
                  type="button"
                  onClick={handleDrawerSave}
                  className="flex-1 py-2.5 bg-primary-600 hover:bg-primary-500 text-white rounded-xl text-xs font-bold font-mono shadow-md flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <Save size={12} />
                  <span>SAVE PROFILE</span>
                </button>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* Dedicated Profile Photo Modal */}
      <ProfilePhotoModal
        isOpen={photoModalOpen}
        onClose={() => setPhotoModalOpen(false)}
        currentPhoto={user.profilePhoto}
        userName={user.name || "User"}
        onSuccess={() => {
          showToast("Profile photo updated successfully!", "success");
          if (loadProfile) loadProfile(true);
        }}
      />
    </div>
  );
}
