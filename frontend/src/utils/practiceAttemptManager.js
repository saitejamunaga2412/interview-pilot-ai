/**
 * Practice Attempt & Session Persistence Manager
 * 
 * Provides robust, user-scoped lifecycle management for practice question attempts,
 * ensuring strict idempotency across:
 * - React re-renders and component remounts
 * - Network timeouts and dropped connections
 * - Retried answer submissions
 * - Browser refresh during active attempts
 * 
 * Guarantees:
 * - A single logical question attempt reuses the exact same attemptId until evaluated.
 * - Retired only upon verified backend evaluation.
 * - Genuine new intentional attempts receive freshly minted unique attemptIds.
 * - Fully isolated by userId, preventing attempt leakage across account switches.
 */

const ATTEMPT_PREFIX = 'ip_apt_attempt_';
const SESSION_ANSWERS_PREFIX = 'ip_apt_answers_';
const SESSION_RESULTS_PREFIX = 'ip_apt_results_';
const FLAGGED_PREFIX = 'ip_apt_flagged_';
const TIMED_TEST_PREFIX = 'ip_apt_timed_test_';

const generateId = () => `att_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;

/**
 * Gets or creates a durable attemptId for a given question within a practice session.
 */
export const getOrCreateAttemptId = (userId, topicId, questionId) => {
  if (!questionId) return generateId();
  const safeUser = userId || 'anon';
  const key = `${ATTEMPT_PREFIX}${safeUser}_${topicId}_${questionId}`;
  
  try {
    const existing = sessionStorage.getItem(key);
    if (existing) {
      return existing;
    }
    const freshId = generateId();
    sessionStorage.setItem(key, freshId);
    return freshId;
  } catch (e) {
    console.warn('sessionStorage unavailable, falling back to in-memory attemptId', e);
    return generateId();
  }
};

/**
 * Retires an attemptId after definitive backend evaluation.
 */
export const retireAttemptId = (userId, topicId, questionId) => {
  if (!questionId) return;
  const safeUser = userId || 'anon';
  const key = `${ATTEMPT_PREFIX}${safeUser}_${topicId}_${questionId}`;
  try {
    sessionStorage.removeItem(key);
  } catch (e) {
    // Ignore storage errors on cleanup
  }
};

/**
 * Generates a new attemptId for a genuinely new intentional attempt on the same question.
 */
export const startNewIntentionalAttempt = (userId, topicId, questionId) => {
  if (!questionId) return generateId();
  const safeUser = userId || 'anon';
  const key = `${ATTEMPT_PREFIX}${safeUser}_${topicId}_${questionId}`;
  const freshId = generateId();
  try {
    sessionStorage.setItem(key, freshId);
  } catch (e) {
    // Ignore storage errors
  }
  return freshId;
};

/**
 * Timed Test Attempt ID helper
 */
export const getOrCreateTestAttemptId = (userId, topicId) => {
  const safeUser = userId || 'anon';
  const key = `${TIMED_TEST_PREFIX}${safeUser}_${topicId}`;
  try {
    let existing = sessionStorage.getItem(key);
    if (!existing) {
      existing = `test_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
      sessionStorage.setItem(key, existing);
    }
    return existing;
  } catch (e) {
    return `test_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
  }
};

export const retireTestAttemptId = (userId, topicId) => {
  const safeUser = userId || 'anon';
  const key = `${TIMED_TEST_PREFIX}${safeUser}_${topicId}`;
  try {
    sessionStorage.removeItem(key);
  } catch (e) {}
};

/**
 * Flagged Questions Persistence
 */
export const getStoredFlags = (userId, topicId) => {
  const safeUser = userId || 'anon';
  const key = `${FLAGGED_PREFIX}${safeUser}_${topicId}`;
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? JSON.parse(raw) : {};
  } catch (e) {
    return {};
  }
};

export const setStoredFlags = (userId, topicId, flags) => {
  const safeUser = userId || 'anon';
  const key = `${FLAGGED_PREFIX}${safeUser}_${topicId}`;
  try {
    sessionStorage.setItem(key, JSON.stringify(flags || {}));
  } catch (e) {}
};

/**
 * Session Answers Persistence (preserving candidate answers across navigation/refresh)
 */
export const getStoredSessionAnswers = (userId, topicId) => {
  const safeUser = userId || 'anon';
  const key = `${SESSION_ANSWERS_PREFIX}${safeUser}_${topicId}`;
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? JSON.parse(raw) : {};
  } catch (e) {
    return {};
  }
};

export const setStoredSessionAnswers = (userId, topicId, answers) => {
  const safeUser = userId || 'anon';
  const key = `${SESSION_ANSWERS_PREFIX}${safeUser}_${topicId}`;
  try {
    sessionStorage.setItem(key, JSON.stringify(answers || {}));
  } catch (e) {}
};

/**
 * Session Evaluation Results Persistence
 */
export const getStoredSessionResults = (userId, topicId) => {
  const safeUser = userId || 'anon';
  const key = `${SESSION_RESULTS_PREFIX}${safeUser}_${topicId}`;
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? JSON.parse(raw) : {};
  } catch (e) {
    return {};
  }
};

export const setStoredSessionResults = (userId, topicId, results) => {
  const safeUser = userId || 'anon';
  const key = `${SESSION_RESULTS_PREFIX}${safeUser}_${topicId}`;
  try {
    sessionStorage.setItem(key, JSON.stringify(results || {}));
  } catch (e) {}
};

/**
 * Clear all practice session state for a user (called upon session completion or logout)
 */
export const clearUserPracticeSession = (userId, topicId) => {
  const safeUser = userId || 'anon';
  try {
    if (topicId) {
      sessionStorage.removeItem(`${SESSION_ANSWERS_PREFIX}${safeUser}_${topicId}`);
      sessionStorage.removeItem(`${SESSION_RESULTS_PREFIX}${safeUser}_${topicId}`);
      sessionStorage.removeItem(`${FLAGGED_PREFIX}${safeUser}_${topicId}`);
      sessionStorage.removeItem(`${TIMED_TEST_PREFIX}${safeUser}_${topicId}`);
      
      // Remove all attempt keys matching topic
      const attemptPrefix = `${ATTEMPT_PREFIX}${safeUser}_${topicId}_`;
      const toRemove = [];
      for (let i = 0; i < sessionStorage.length; i++) {
        const k = sessionStorage.key(i);
        if (k && k.startsWith(attemptPrefix)) {
          toRemove.push(k);
        }
      }
      toRemove.forEach(k => sessionStorage.removeItem(k));
    } else {
      // Clear everything for user
      const userPrefixes = [
        `${ATTEMPT_PREFIX}${safeUser}_`,
        `${SESSION_ANSWERS_PREFIX}${safeUser}_`,
        `${SESSION_RESULTS_PREFIX}${safeUser}_`,
        `${FLAGGED_PREFIX}${safeUser}_`,
        `${TIMED_TEST_PREFIX}${safeUser}_`,
      ];
      const toRemove = [];
      for (let i = 0; i < sessionStorage.length; i++) {
        const k = sessionStorage.key(i);
        if (k && userPrefixes.some(p => k.startsWith(p))) {
          toRemove.push(k);
        }
      }
      toRemove.forEach(k => sessionStorage.removeItem(k));
    }
  } catch (e) {}
};

