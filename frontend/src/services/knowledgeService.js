import API from './api';

/**
 * Knowledge Engine Service (Legacy wrapper aligning with backend learning and knowledge endpoints).
 */
export const knowledgeService = {
  // Global search across topics
  search: async (query) => {
    const response = await API.get(`/knowledge/search?q=${encodeURIComponent(query)}`);
    return response.data;
  },

  // Get full structured topic data (routes through learning engine)
  getTopic: async (topicId) => {
    const response = await API.get(`/learning/topic/${topicId}`);
    return response.data;
  },

  // Update learning progress
  updateProgress: async (topicId, progressData) => {
    const response = await API.post(`/learning/progress`, { topicId, ...progressData });
    return response.data;
  },

  // Get AI memory context for the user (routes through career-intelligence memory)
  getAIContext: async () => {
    const response = await API.get('/career-intelligence/memory');
    return response.data;
  }
};
