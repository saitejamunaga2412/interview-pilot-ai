import API from "./api";

/**
 * Service for Stage 8.5.5 Reviewer Portal and Stage 8.6.7 Admin & Observability Workspace
 */
export const reviewerService = {
  // Reviewer Methods
  getReviewQueue: async (limit = 30) => {
    const res = await API.get(`/simulation/reviewer/queue?limit=${limit}`);
    return res.data?.data || [];
  },

  getReviewSubmission: async (simId) => {
    const res = await API.get(`/simulation/reviewer/${simId}`);
    return res.data?.data || null;
  },

  submitHumanReview: async (simId, payload) => {
    const res = await API.post(`/simulation/reviewer/${simId}/review`, payload);
    return res.data?.data || null;
  },

  getMyReviews: async (limit = 100) => {
    const res = await API.get(`/simulation/reviewer/my-reviews?limit=${limit}`);
    return res.data?.data || [];
  },

  // Admin & Observability Methods
  getCalibrationDashboard: async () => {
    const res = await API.get(`/simulation/admin/calibration-dashboard`);
    return res.data?.data || null;
  },

  getCalibrationMetrics: async () => {
    const res = await API.get(`/simulation/admin/calibration-metrics`);
    return res.data?.data || null;
  },

  getShadowObservability: async (hours = null, evaluationType = null) => {
    let url = `/simulation/admin/shadow-observability`;
    const params = [];
    if (hours) params.push(`hours=${hours}`);
    if (evaluationType) params.push(`evaluation_type=${encodeURIComponent(evaluationType)}`);
    if (params.length > 0) url += `?${params.join("&")}`;
    const res = await API.get(url);
    return res.data?.data || null;
  },

  getShadowStatus: async (simId) => {
    const res = await API.get(`/simulation/${simId}/shadow-status`);
    return res.data?.data || null;
  },

  getEmailStats: async () => {
    const res = await API.get(`/notifications/email-stats`);
    return res.data?.data || null;
  },

  getSystemHealth: async () => {
    const res = await API.get(`/health`);
    return res.data || null;
  }
};

export default reviewerService;
