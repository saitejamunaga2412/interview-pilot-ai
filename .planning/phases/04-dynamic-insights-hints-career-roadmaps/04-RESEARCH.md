---
phase: 04-dynamic-insights-hints-career-roadmaps
type: research
completed: "2026-12-20"
requirements:
  - API-01
  - API-02
  - API-03
  - API-04
---

# Phase 4 Research — Dynamic Insights, Hints & Career Roadmaps

## 1. Current Placeholder Audit

| Requirement | Endpoint | Current State | Frontend Consumers |
|-------------|----------|---------------|--------------------|
| `API-01` | `GET /api/result/insights` (`backend/routers/interview.py:146`) | Returns hardcoded `strengths`, `growthAreas`, and `completionRate: "100%"` | `frontend/src/hooks/useDashboardData.js:188` |
| `API-02` | `GET /api/dashboard/adaptive-difficulty` (`backend/routers/dashboard.py:51`) | Calls `intelligence_service.get_weakness_analysis(user_id)` for `diff`, but returns hardcoded `tiers: {"Easy": {"attempts": 2, "accuracy": 100}, "Medium": {"attempts": 1, "accuracy": 100}, "Hard": {"attempts": 0, "accuracy": 0}}` | Dashboard adaptive difficulty consumer |
| `API-03` | `POST /api/coding/hint` (`backend/routers/coding.py:77`) | Returns hardcoded `"Analyze potential edge cases..."` string | Coding Arena hint caller |
| `API-04` | `POST /api/career-advisor/roadmap`, `/seed`, `/api/career-intelligence/sync` (`backend/routers/career.py:18-75`) | `roadmap` returns hardcoded 2-week stub; `/seed` and `/sync` are no-op stubs | `frontend/src/hooks/useCareerData.js:45` and `frontend/src/pages/career/CareerAdvisor.jsx:23-29` call `POST /career-advisor/seed`; zero callers found for `/career-intelligence/sync` |

## 2. Reusable Existing Infrastructure

- `backend/services_py/ai_provider.py`: `ai_provider.generate(...)` and `ai_provider.generate_json(...)` (already hardened with `x-goog-api-key` header and `redact_secrets` in Phase 1).
- `backend/services_py/dashboard_service.py`: `intelligence_service.get_readiness_report(user_id)` and `get_weakness_analysis(user_id)`.
- `backend/services_py/mistake_service.py`: `CareerAdvisorService.get_dashboard(user_id)` and mistake/topic stats.
- `backend/services_py/coding_service.py`: problem lookup (`questions` / `problems`) and `submissions` queries.
- `backend/core/rate_limiter.py`: `/api/coding/hint` is already rate-limited at 45 req/min.

## 3. Deterministic Rules & Contracts

- **`API-01`:** Aggregate strictly from user-scoped `interviewsessions`, `results`, and `assessmentattempts` (`completionRate = round(completed / total_started * 100)` when `total_started > 0`, else `0`). Enforce minimum-data thresholds before emitting strengths/growth areas, return explicit empty-history state when absent, and never treat self-reported profile skills as assessment-verified skills.
- **`API-02`:** Aggregate strictly from user-scoped coding `submissions` joined with problem difficulty (`Easy`, `Medium`, `Hard`), computing `attempts` and `accuracy = round(accepted / attempts * 100)` when `attempts > 0`, else `0`, with zeroed empty-history tiers when `attempts == 0`.
- **`API-03`:** Require auth + rate limit, look up problem metadata, call `ai_provider.generate(...)` with `hintLevel` (1–3), and degrade cleanly to a deterministic problem- and level-aware heuristic when Gemini is unavailable.
- **`API-04`:** Generate tailored roadmaps from target role, verified skill gaps, and readiness signals via `ai_provider.generate_json(...)` with deterministic fallback; update `useCareerData.js` and `CareerAdvisor.jsx` off `/career-advisor/seed` before retiring `/api/career-advisor/seed` and `/api/career-intelligence/sync` with documented HTTP `410 Gone` deprecation responses.
