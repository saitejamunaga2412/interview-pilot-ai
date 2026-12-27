import { useState, useEffect, useCallback, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import API from "../services/api";

const MAX_FILE_SIZE = 5 * 1024 * 1024; // 5MB

export function useResumeData() {
  const [resumeData, setResumeData] = useState(null);
  const [uploadedAt, setUploadedAt] = useState(null);
  const [loading, setLoading] = useState(true);
  const [resumeError, setResumeError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();

  // ATS State
  const [atsAnalysis, setAtsAnalysis] = useState(null);
  const [atsHistory, setAtsHistory] = useState([]);
  const [atsLoading, setAtsLoading] = useState(false);
  const [atsAnalyzing, setAtsAnalyzing] = useState(false);
  const [atsStep, setAtsStep] = useState(0);
  const [atsError, setAtsError] = useState(null);

  // Toast setup
  const [toast, setToast] = useState(null);
  const toastTimeoutRef = useRef(null);

  const showToast = useCallback((type, message) => {
    if (toastTimeoutRef.current) clearTimeout(toastTimeoutRef.current);
    setToast({ type, message });
    toastTimeoutRef.current = setTimeout(() => setToast(null), 4000);
  }, []);

  useEffect(() => {
    return () => {
      if (toastTimeoutRef.current) clearTimeout(toastTimeoutRef.current);
    };
  }, []);

  const fetchResume = useCallback(async () => {
    try {
      setLoading(true);
      setResumeError(null);
      const res = await API.get("/resume");
      const payload = res.data?.data;
      if (payload?.resumeData) {
        setResumeData(payload.resumeData);
        setUploadedAt(payload.uploadedAt ? new Date(payload.uploadedAt) : null);
      } else {
        setResumeData(null);
      }
    } catch (err) {
      if (err?.response?.status !== 404) {
        const msg = err?.response?.data?.detail?.message || err?.response?.data?.message || "Could not load resume data right now.";
        setResumeError(msg);
      }
      console.error("Resume fetch notice:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchLatestAts = useCallback(async () => {
    try {
      setAtsLoading(true);
      setAtsError(null);
      const res = await API.get("/resume/ats/latest");
      const data = res.data?.data;
      if (data) {
        setAtsAnalysis(data);
      } else {
        setAtsAnalysis(null);
      }
    } catch (err) {
      console.warn("ATS latest fetch:", err);
    } finally {
      setAtsLoading(false);
    }
  }, []);

  const fetchAtsHistory = useCallback(async () => {
    try {
      const res = await API.get("/resume/ats/history");
      if (res.data?.data) {
        setAtsHistory(res.data.data);
      }
    } catch (err) {
      console.warn("ATS history fetch:", err);
    }
  }, []);

  useEffect(() => {
    fetchResume();
    fetchLatestAts();
    fetchAtsHistory();
  }, [fetchResume, fetchLatestAts, fetchAtsHistory]);

  const navigateTo = (view, extraParams = {}) => {
    setSearchParams(prev => {
      const next = new URLSearchParams(prev);
      next.set("view", view);
      Object.entries(extraParams).forEach(([k, v]) => {
        if (v) next.set(k, v);
        else next.delete(k);
      });
      return next;
    });
  };

  const uploadResume = async (file) => {
    if (!file) {
      showToast("error", "Please select a file to upload.");
      return;
    }

    const isDocx = file.name.toLowerCase().endsWith(".docx") || file.type.includes("word") || file.type.includes("officedocument");
    const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
    if (!isPdf && !isDocx) {
      showToast("error", "Only PDF and DOCX resumes are supported.");
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      showToast("error", "Maximum file size is 5MB.");
      return;
    }

    try {
      setUploading(true);
      const formData = new FormData();
      formData.append("file", file);
      formData.append("resume", file);

      const res = await API.post("/resume/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });

      const payload = res.data?.data;
      setResumeData(payload?.resumeData || null);
      setUploadedAt(payload?.uploadedAt ? new Date(payload.uploadedAt) : new Date());
      showToast("success", "Resume uploaded successfully");
      
      navigateTo("ats");
    } catch (error) {
      console.error("Resume Upload Error:", error);
      const errMsg = error?.response?.data?.detail?.message || error?.response?.data?.message || "Resume upload failed";
      showToast("error", errMsg);
    } finally {
      setUploading(false);
    }
  };

  const verifyResumeFields = async (updates) => {
    try {
      setLoading(true);
      const res = await API.put("/resume/verify", updates);
      const updated = res.data?.data?.resumeData;
      if (updated) {
        setResumeData(updated);
      }
      showToast("success", "Extracted resume fields verified and saved.");
      return updated;
    } catch (err) {
      const msg = err?.response?.data?.detail?.message || err?.response?.data?.message || "Failed to save verified fields.";
      showToast("error", msg);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const runAtsAnalysis = async (file, targetRole, jobDescription = null) => {
    if (!file && !resumeData) {
      showToast("error", "Please select or upload a resume to analyze.");
      return;
    }

    try {
      setAtsAnalyzing(true);
      setAtsError(null);
      setAtsStep(1); // Uploading & extracting

      const formData = new FormData();
      if (file) {
        formData.append("file", file);
        formData.append("resume", file);
      }
      if (targetRole) {
        formData.append("targetRole", targetRole);
      }
      if (jobDescription && jobDescription.trim()) {
        formData.append("jobDescription", jobDescription.trim());
      }

      // Step progression animation
      const stepTimer1 = setTimeout(() => setAtsStep(2), 700);
      const stepTimer2 = setTimeout(() => setAtsStep(3), 1600);

      const res = await API.post("/resume/ats/analyze", formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });

      clearTimeout(stepTimer1);
      clearTimeout(stepTimer2);
      setAtsStep(4);

      const analysisDoc = res.data?.data;
      setAtsAnalysis(analysisDoc);
      fetchAtsHistory();
      fetchResume();
      showToast("success", "ATS compatibility analysis completed!");
    } catch (err) {
      console.error("ATS Analysis error:", err);
      const msg = err?.response?.data?.detail?.message || err?.response?.data?.message || "Resume analysis is temporarily unavailable. Please try again.";
      setAtsError(msg);
      showToast("error", msg);
    } finally {
      setAtsAnalyzing(false);
      setAtsStep(0);
    }
  };

  const deleteResume = async () => {
    try {
      setLoading(true);
      await API.delete("/resume");
      setResumeData(null);
      setUploadedAt(null);
      setAtsAnalysis(null);
      showToast("success", "Resume deleted successfully.");
      navigateTo("dashboard");
    } catch (err) {
      console.error("Delete resume error:", err);
      showToast("error", err?.response?.data?.message || "Failed to delete resume.");
    } finally {
      setLoading(false);
    }
  };

  const activeView = searchParams.get("view") || "dashboard";

  return {
    resumeData,
    uploadedAt,
    loading,
    resumeError,
    uploading,
    activeView,
    navigateTo,
    uploadResume,
    verifyResumeFields,
    fetchResume,
    deleteResume,
    toast,
    // ATS specific
    atsAnalysis,
    setAtsAnalysis,
    atsHistory,
    atsLoading,
    atsAnalyzing,
    atsStep,
    atsError,
    runAtsAnalysis,
    fetchLatestAts,
    fetchAtsHistory
  };
}
