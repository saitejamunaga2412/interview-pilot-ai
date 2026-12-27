import API from './api';

export const codingService = {
  getPatterns: async () => {
    const res = await API.get('/coding/patterns');
    return res.data;
  },

  getPatternDetails: async (patternId) => {
    const res = await API.get(`/coding/patterns/${patternId}`);
    return res.data;
  },

  getProblems: async (params = {}) => {
    const query = new URLSearchParams(params).toString();
    const url = query ? `/coding/problems?${query}` : '/coding/problems';
    const res = await API.get(url);
    return res.data;
  },

  getProblemDetails: async (problemId) => {
    const res = await API.get(`/coding/problems/${problemId}`);
    return res.data;
  },

  getSubmissions: async (params = {}) => {
    const query = new URLSearchParams(params).toString();
    const url = query ? `/coding/submissions?${query}` : '/coding/submissions';
    const res = await API.get(url);
    return res.data;
  },

  executeCode: async (problemId, code, language) => {
    const res = await API.post('/coding/execute', { problemId, code, language });
    return res.data;
  },

  submitCode: async (problemId, code, language, idempotencyKey = null) => {
    const payload = { problemId, code, language };
    if (idempotencyKey) {
      payload.idempotencyKey = idempotencyKey;
    }
    const headers = idempotencyKey ? { 'X-Idempotency-Key': idempotencyKey } : {};
    const res = await API.post('/coding/submit', payload, { headers });
    return res.data;
  }
};
