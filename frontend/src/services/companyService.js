// frontend/src/services/companyService.js
import api from "./api";

/**
 * Service for Company Preparation & Placement Readiness module.
 * Strictly adheres to backend contracts:
 * - GET  /company/all (supports search, tier, difficulty filters)
 * - GET  /company/:name
 * - GET  /company/:name/resources
 * - POST /company/roadmap
 * - POST /company/mentor-chat
 */

export const getCompanies = async (params = {}) => {
  const queryParams = new URLSearchParams();
  if (params.search && params.search.trim()) {
    queryParams.append("search", params.search.trim());
  }
  if (params.tier && params.tier !== "all") {
    queryParams.append("tier", params.tier);
  }
  if (params.difficulty && params.difficulty !== "all") {
    queryParams.append("difficulty", params.difficulty);
  }

  const queryString = queryParams.toString();
  const url = queryString ? `/company/all?${queryString}` : "/company/all";
  const res = await api.get(url);
  return res.data?.data?.companies || [];
};

export const getCompanyDetails = async (companyName) => {
  if (!companyName) throw new Error("Company name is required");
  const res = await api.get(`/company/${encodeURIComponent(companyName)}`);
  return res.data?.data || null;
};

export const getCompanyResources = async (companyName) => {
  if (!companyName) throw new Error("Company name is required");
  const res = await api.get(`/company/${encodeURIComponent(companyName)}/resources`);
  return res.data?.data || null;
};

export const generateCompanyRoadmap = async ({ companyId, timeframeDays = 30, studentLevel = "Junior" }) => {
  if (!companyId) throw new Error("Company ID is required");
  const res = await api.post("/company/roadmap", {
    companyId,
    timeframeDays: Number(timeframeDays),
    studentLevel
  });
  return res.data?.data?.roadmap || [];
};

export const sendCompanyMentorMessage = async ({ companyName, userLevel = "Junior", history = [], currentMessage }) => {
  if (!currentMessage || !currentMessage.trim()) throw new Error("Message cannot be empty");
  const res = await api.post("/company/mentor-chat", {
    companyName: companyName || "Target Company",
    userLevel,
    history,
    currentMessage: currentMessage.trim()
  });
  return res.data?.data?.reply || "";
};

export default {
  getCompanies,
  getCompanyDetails,
  getCompanyResources,
  generateCompanyRoadmap,
  sendCompanyMentorMessage
};

