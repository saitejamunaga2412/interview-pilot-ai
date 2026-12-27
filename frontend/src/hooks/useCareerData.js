import { useState, useEffect, useCallback, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import API from "../services/api";

export function useCareerData() {
  const [data, setData] = useState(null);
  const [roadmapData, setRoadmapData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [roadmapLoading, setRoadmapLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [roadmapError, setRoadmapError] = useState(null);
  const [timelineWeeks, setTimelineWeeks] = useState(4);
  const [searchParams, setSearchParams] = useSearchParams();

  const refreshingRef = useRef(false);
  const roadmapRequestSeqRef = useRef(0);
  const timelineWeeksRef = useRef(timelineWeeks);
  timelineWeeksRef.current = timelineWeeks;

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

  const fetchRoadmap = useCallback(async (roleHint, weeks = timelineWeeksRef.current) => {
    const requestSeq = ++roadmapRequestSeqRef.current;
    try {
      setRoadmapLoading(true);
      setRoadmapError(null);
      const payload = { timelineWeeks: weeks };
      if (roleHint && typeof roleHint === "string" && roleHint.trim()) {
        payload.targetRole = roleHint.trim();
      }
      const res = await API.post("/career-advisor/roadmap", payload);
      if (requestSeq !== roadmapRequestSeqRef.current) return false;
      setRoadmapData(res.data?.data || null);
      return true;
    } catch (err) {
      if (requestSeq !== roadmapRequestSeqRef.current) return false;
      console.error(err);
      setRoadmapData(null);
      setRoadmapError("Failed to load personalized roadmap.");
      return false;
    } finally {
      if (requestSeq === roadmapRequestSeqRef.current) {
        setRoadmapLoading(false);
      }
    }
  }, []);

  const fetchDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await API.get("/career-advisor/dashboard");
      const dash = res.data?.data || null;
      setData(dash);
      setLoading(false);
      const roleHint = dash?.careerGoal?.targetRole || dash?.targetRole || "";
      void fetchRoadmap(roleHint, timelineWeeksRef.current);
    } catch (err) {
      console.error(err);
      setData(null);
      setRoadmapData(null);
      setRoadmapLoading(false);
      setError("Failed to load career data.");
      showToast("error", "Failed to load career data.");
      setLoading(false);
    }
  }, [fetchRoadmap, showToast]);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  const handleRefresh = useCallback(async () => {
    if (refreshingRef.current) return;
    refreshingRef.current = true;
    setRefreshing(true);
    setError(null);
    setRoadmapError(null);
    try {
      const trigRes = await API.post("/career-intelligence/assessment/trigger");
      const triggeredAdvisor = trigRes?.data?.data?.advisor;
      let latestDash = triggeredAdvisor || null;
      if (!latestDash) {
        const dashRes = await API.get("/career-advisor/dashboard");
        latestDash = dashRes.data?.data || null;
      }
      setData(latestDash);

      const roleHint = latestDash?.careerGoal?.targetRole || latestDash?.targetRole || "";
      const roadmapOk = await fetchRoadmap(roleHint, timelineWeeksRef.current);
      if (roadmapOk) {
        showToast("success", "Career intelligence and roadmap refreshed.");
      } else {
        setRoadmapError("Failed to refresh personalized roadmap.");
        showToast("error", "Failed to refresh personalized roadmap.");
      }
    } catch (e) {
      console.error(e);
      setError("Failed to refresh career intelligence.");
      showToast("error", "Failed to refresh career intelligence.");
    } finally {
      refreshingRef.current = false;
      setRefreshing(false);
    }
  }, [fetchRoadmap, showToast]);

  const navigateTo = (view, extraParams = {}) => {
    setSearchParams(prev => {
      prev.set("view", view);
      Object.entries(extraParams).forEach(([k, v]) => {
        if (v) prev.set(k, v);
        else prev.delete(k);
      });
      return prev;
    });
  };

  const activeView = searchParams.get("view") || "dashboard";

  return {
    data,
    roadmapData,
    loading,
    roadmapLoading,
    refreshing,
    error,
    roadmapError,
    timelineWeeks,
    setTimelineWeeks,
    activeView,
    navigateTo,
    handleRefresh,
    handleSeed: handleRefresh,
    toast,
  };
}
