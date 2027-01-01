---
phase: 04-dynamic-insights-hints-career-roadmaps
plan: 03
status: complete
branch: checkpoint/phase-1-4
commits:
  - 60799ea
  - a36bb00
requirements:
  - API-04
---

# Plan 04-03 Summary — Personalized Career Roadmaps & Obsolete Endpoint Retirement (`API-04`)

## Tasks Completed

1. **Implement personalized career roadmaps and dynamic dashboard (`API-04`)**
   - Implemented `CareerAdvisorService.generate_roadmap` and updated `get_dashboard` in `backend/services_py/mistake_service.py` and `backend/routers/career.py` (`POST /api/career-advisor/roadmap` with rate limiting) using target role, verified skill gaps, and readiness signals.
   - Enforced `career.targetRole` priority over `careermemories.targetRole`, sanitized target roles (`_sanitize_target_role`), normalized AI roadmap week numbers `1..N` on the server (`_validate_ai_roadmap`), and provided deterministic `_build_heuristic_roadmap` fallback when Gemini is unavailable.
   - Updated `GET /api/career-advisor/dashboard` to return `careerGoal`, `skillAssessment`, and `studyPlan` derived from actual user data while preserving existing response fields.
2. **Retire obsolete seed/sync endpoints and fix `assessment/trigger`**
   - Retired `POST /api/career-advisor/seed` and `POST /api/career-intelligence/sync` with `HTTP 410 Gone`.
   - Updated `POST /api/career-intelligence/assessment/trigger` to match existing `careermemories` records stored with either string or `ObjectId` `userId` and persist the current profile `targetRole`.
3. **Migrate frontend Career Advisor consumers and add tests**
   - Updated `frontend/src/hooks/useCareerData.js` to load dashboard data without blocking on roadmap generation, guard against stale out-of-order roadmap responses (`roadmapRequestSeqRef`), prevent duplicate concurrent refreshes (`refreshingRef`), and await `POST /api/career-intelligence/assessment/trigger` before requesting `POST /api/career-advisor/roadmap`.
   - Integrated `Personalized Career Roadmap` rendering (week, focus, tasks, reason, `Source: AI` / `Heuristic`) into the active routed `frontend/src/pages/CareerAdvisor.jsx` (and `frontend/src/pages/career/CareerAdvisor.jsx`).
   - Added backend integration tests in `backend/tests/test_phase4_dynamic_apis.py` and frontend Vitest + RTL tests in `frontend/src/pages/__tests__/CareerAdvisor.test.jsx` and `frontend/src/pages/career/__tests__/CareerAdvisor.test.jsx`.

## Files Created and Modified

- Modified: `backend/services_py/mistake_service.py`
- Modified: `backend/routers/career.py`
- Modified: `backend/core/rate_limiter.py`
- Modified: `frontend/src/hooks/useCareerData.js`
- Modified: `frontend/src/pages/CareerAdvisor.jsx`
- Modified: `frontend/src/pages/career/CareerAdvisor.jsx`
- Created: `backend/tests/test_phase4_dynamic_apis.py`
- Created: `frontend/src/pages/__tests__/CareerAdvisor.test.jsx`
- Created: `frontend/src/pages/career/__tests__/CareerAdvisor.test.jsx`

## Important Implementation Decisions

- Integrated roadmap rendering and refresh orchestration into the active routed `frontend/src/pages/CareerAdvisor.jsx` (`/advisor` and `/career-advisor` in `frontend/src/App.jsx`) after review caught that `frontend/src/pages/career/CareerAdvisor.jsx` was not routed.
- Used `roadmapRequestSeqRef` in `useCareerData.js` so stale responses/errors from superseded roadmap requests cannot overwrite newer refresh state.

## Automated Test Results

- Focused backend Phase 4 suite (`test_phase4_dynamic_apis.py`, `interview_ai_test`, post-`a36bb00`): **9 passed in 6.21s**.
- Active Career Advisor frontend suite (`npm --prefix frontend test -- src/pages/__tests__/CareerAdvisor.test.jsx`, post-`a36bb00`): **1 passed file, 5 passed tests in 3.54s**.
- Complete frontend Vitest suite (`npm --prefix frontend test`, post-`a36bb00`): **7 test files passed, 26 tests passed, 0 failed, 0 skipped in 3.83s**.
- Frontend Vite production build (`node frontend/node_modules/vite/bin/vite.js build frontend`, post-`a36bb00`): **Passed** (`built in 11.89s`).
- Full backend suite including Playwright browser tests (post-`a36bb00`, `interview_ai_test`): **835 passed, 0 failed, 1 skipped** in `398.45s`.

## Known Limitations and Deviations

- Live Gemini calls were mocked in automated tests; real-browser Playwright E2E testing of `CareerAdvisor.jsx` was not separately performed.
- Deviations from approved plan: Added `frontend/src/pages/CareerAdvisor.jsx` and `frontend/src/pages/__tests__/CareerAdvisor.test.jsx` to fix the active-route gap identified during review.
