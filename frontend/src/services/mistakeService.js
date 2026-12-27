import api from "./api";

/**
 * Mistake Book and Remediation Service
 * Provides typed, resilient access to /api/mistakes and remediation endpoints.
 */
export const mistakeService = {
  /**
   * Fetch paginated mistakes with filters & sorting.
   */
  async getMistakes(params = {}) {
    const {
      page = 1,
      limit = 20,
      domain = "all",
      status = "all",
      difficulty = "all",
      search = "",
      sort = "recent",
    } = params;

    const queryParams = {
      page,
      limit,
      domain: domain !== "all" ? domain : undefined,
      status: status !== "all" ? status : undefined,
      difficulty: difficulty !== "all" ? difficulty : undefined,
      search: search.trim() || undefined,
      sort,
    };

    const res = await api.get("/mistakes", { params: queryParams });
    const payload = res.data?.data || res.data || {};

    const mistakes = Array.isArray(payload)
      ? payload
      : payload.mistakes || [];

    const pagination = payload.pagination || res.data?.pagination || {
      page,
      limit,
      total: mistakes.length,
      totalPages: 1,
    };

    return { mistakes, pagination };
  },

  /**
   * Fetch aggregate statistics and recurring weakness data.
   */
  async getStats() {
    const res = await api.get("/mistakes/stats");
    return res.data?.data || {};
  },

  /**
   * Fetch complete mistake record with source domain enrichment.
   */
  async getMistakeDetail(mistakeId) {
    if (!mistakeId) throw new Error("Mistake ID is required");
    const res = await api.get(`/mistakes/${mistakeId}`);
    return res.data?.data || {};
  },

  /**
   * Toggle or set resolution status of a mistake.
   */
  async resolveMistake(mistakeId, resolved = true) {
    if (!mistakeId) throw new Error("Mistake ID is required");
    const res = await api.patch(`/mistakes/${mistakeId}/resolve`, { resolved });
    return res.data;
  },

  /**
   * Fetch targeted remediation plan and similar questions excluding original.
   */
  async getRemediation(mistakeId) {
    if (!mistakeId) throw new Error("Mistake ID is required");
    const res = await api.get(`/mistakes/${mistakeId}/remediation`);
    return res.data?.data || {};
  },
};

export default mistakeService;

