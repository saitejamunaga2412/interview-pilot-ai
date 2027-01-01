# Requirements: Interview-Pilot-AI

**Defined:** 2026-12-17
**Core Value:** Every existing core user workflow (authentication, coding arena, placement simulation, AI tutor, mock interviews, resume ATS, and analytics) must operate securely, deterministically, and reliably end-to-end across Vercel, Render, and MongoDB Atlas.

## v1 Requirements

Requirements for this hardening milestone. Each requirement is measurable, independently verifiable, and maps to a single roadmap phase.

### Security & Auth Hardening (`SEC`)

- [ ] **SEC-01**: `POST /api/coding/submit` and `POST /api/coding/submissions` execute and validate code solely through one authoritative server-side pipeline (`coding_service.submit_code`), removing the client-trusted `status`/`topic` bypass (`backend/routers/coding.py:104-142`) and validating programming language, input size, execution time, and resource limits.
- [ ] **SEC-02**: `POST /api/auth/logout` revokes active JWTs by incrementing `tokenVersion` in MongoDB (`backend/routers/auth.py`), and frontend logout invokes `/api/auth/logout` before clearing client state (`frontend/src/contexts/AuthContext.jsx`).
- [ ] **SEC-03**: AI chat, hint, and code execution endpoints (`/api/learning/ai-teacher/ask`, `/api/learning/teacher/chat`, `/api/company/mentor-chat`, `/api/coding/execute`, `/api/coding/hint`) require authenticated callers via `get_current_user`, and `RateLimiterMiddleware` enforces limits across all singular and plural route aliases (`backend/core/rate_limiter.py`, `backend/main.py`) — without reintroducing the removed student-facing AI Tutor chatbot UI.
- [ ] **SEC-04**: Proxy IP extraction (`backend/core/rate_limiter.py`, `backend/core/oauth_security.py`, `backend/routers/auth.py` `forgot-password`) honors `X-Forwarded-For` / `X-Forwarded-Proto` only when `TRUST_PROXY_HEADERS=true` and `request.client.host` matches an explicitly configured trusted-proxy IP/CIDR allowlist, preventing client IP spoofing; all user-supplied `$regex` inputs (`backend/routers/misc.py`, `backend/routers/projects.py`) are escaped with `re.escape()` and length-bounded.
- [ ] **SEC-05**: Gemini API keys are sent via the `x-goog-api-key` HTTP header rather than `?key=` query strings in `backend/services_py/ai_provider.py` and `backend/services_py/llm_judge_service.py`, with secret redaction applied to all exception logs.
- [ ] **SEC-06**: `backend/core/config.py` and `backend/main.py` establish one canonical environment resolver (`canonical_env`), detect and fail startup on conflicting explicit `ENV` vs `ENVIRONMENT` settings, reject default/weak `JWT_SECRET` in production, and preserve local development and isolated `interview_ai_test` testing modes.

### Persistent Storage & Media Privacy (`FILE`)

- [ ] **FILE-01**: Implement a persistent-storage abstraction (`StorageProvider`) compatible with the existing configured `UPLOAD_DIR` disk setup (no forced MongoDB GridFS migration unless deployment architecture proves shared storage is required and an explicit migration + rollback plan exists), preserving existing upload/download workflows while enforcing file ownership, magic-byte/type and size validation, `is_relative_to` path containment in `POST /api/resume/ats/analyze`, and blocking client mutation of `career.resumeUrl`/`resumeUrl`/`profilePhoto` via `PUT /api/profile`.
- [ ] **FILE-02**: Serve user resumes and profile photos exclusively through authenticated, owner-verified endpoints (disabling unauthenticated public `/uploads` resume exposure while preserving authenticated preview/download compatibility in the frontend).
- [ ] **FILE-03**: `ProfileService.delete_account` removes only media whose ownership is positively verified from stored user/media metadata references (avoiding broad filename-prefix globs), runs idempotently, and guarantees another user's files remain untouched.

### Execution, Async Reliability & Bug Fixes (`FIX`)

- [ ] **FIX-01**: `ExecutionSandbox.execute_simulation_code` (`backend/services_py/execution_sandbox.py`) never executes arbitrary untrusted student code directly on the application host using an unsafe local subprocess fallback; it routes untrusted code execution through the isolated Judge0 validation/execution pipeline (production and non-Python included) or returns a structured `Execution Unavailable` (`isUnavailable: true`) error (never fake successful results), while preserving deterministic educational simulations where arbitrary user code is not executed.
- [ ] **FIX-02**: LLM Judge token aggregation in `backend/services_py/assessment_service.py` aligns with `LLMJudgeService` `token_usage` keys (`prompt_tokens`, `completion_tokens`, `total_tokens`) so token counts and estimated costs persist accurately instead of `0`.
- [ ] **FIX-03**: Synchronous SMTP dispatch (`EmailService.send_email`) is offloaded from the async FastAPI event loop (`asyncio.to_thread` / `BackgroundTasks`), `POST /api/misc/send-test-email` removes `importlib.reload`, and `Settings.get_frontend_url` is consolidated with `get_frontend_base_url` without per-request `.env` disk parsing.
- [ ] **FIX-04**: `frontend/src/components/profile/ProfileHeader.jsx` renders broken avatar fallbacks via React state rather than mutating `parentNode.innerHTML`.

### Placeholder & Stub APIs (`API`)

- [x] **API-01**: `GET /api/result/insights` computes real user-specific strengths, growth areas, and completion rate strictly from stored user-scoped `interviewsessions`, `results`, and `assessmentattempts` records using deterministic formulas (`completionRate = round(completed / total_started * 100)` when `total_started > 0`, else `0`), enforces minimum-data thresholds before emitting strengths/growth areas, returns an explicit empty-history state when records are absent, and never fabricates metrics or treats self-reported profile skills as assessment-verified skills (`backend/routers/interview.py`, `frontend/src/hooks/useDashboardData.js`).
- [x] **API-02**: `GET /api/dashboard/adaptive-difficulty` computes actual per-tier (`Easy`, `Medium`, `Hard`) `attempts` (denominator = total user coding submissions in tier) and `accuracy` (`round(accepted / attempts * 100)` when `attempts > 0`, else `0`) strictly from real user coding `submissions`, returning zeroed empty-history state when `attempts == 0` without fabricating metrics or treating self-reported skills as verified skills (`backend/routers/dashboard.py`).
- [x] **API-03**: `POST /api/coding/hint` enforces authentication and rate limiting and generates problem- and level-aware hints using problem metadata and `ai_provider` with deterministic heuristic fallback when Gemini is unavailable (`backend/routers/coding.py`).
- [x] **API-04**: `POST /api/career-advisor/roadmap` generates personalized roadmaps from user target role, skill gaps, and readiness signals with deterministic fallback when Gemini is unavailable; after verifying all codebase consumers (`frontend/src/hooks/useCareerData.js`, `frontend/src/pages/career/CareerAdvisor.jsx`), retire or replace no-op `/api/career-advisor/seed` and `/api/career-intelligence/sync` only after replacement behavior is verified, preserving backward-compatible contracts or returning documented deprecation responses.

### Testing, Linting & CI Quality Gates (`TEST`)

- [x] **TEST-01**: Every implementation phase (Phases 1–4) must create and execute its own unit, integration, and regression tests before closing (never deferring all testing to Phase 5). All backend automated tests enforce isolated `interview_ai_test` execution with a strict safety guard failing any attempt to connect to production `interview_ai`; security and regression tests cover `SEC-01..06`, `FILE-01..03`, `FIX-01..03`, and `API-01..04` with mocked Gemini, Judge0, and SMTP (requiring zero production credentials), and separately document/classify any pre-existing unrelated legacy warnings.
- [x] **TEST-02**: Configure ESLint and Vitest + React Testing Library in `frontend/` covering critical client flows (`FIX-04` `ProfileHeader.jsx` avatar fallback state regression tests, `api.js` 401/error interceptors, `AuthContext` login/logout, and core API hooks) while keeping `npm run build` clean.
- [x] **TEST-03**: Add GitHub Actions CI (`.github/workflows/ci.yml`) using pinned/reproducible Python (`backend/requirements.txt` with explicit `python-dotenv` + pinned lockfile) and Node dependencies, running frontend lint, `vitest`, `npm run build`, and backend `pytest` unit/API suites on push/PR without touching production data. (Verified by passing GitHub Actions run `52567032047` on commit `964f6309dc1038f9f2267235b74ab306f8ba6701`: https://github.com/saitejamunaga2412/interview-pilot-ai/actions/runs/52567032047)
- [x] **TEST-04**: Create automated regression coverage (using isolated test data and mocked external APIs) clearly separated across (a) backend API/integration tests (`pytest` under `interview_ai_test`, run in CI), (b) frontend component/integration tests (`vitest` + RTL, run in CI), and (c) local browser-based journey tests (Playwright run locally; Playwright CI remains deferred to v2), preserving existing Interview-Pilot-AI user journeys: registration/login/logout/password recovery, profile editing & photo management, Learning Hub topics/quizzes/progress, Coding Arena execution & submissions, SQL learning & simulation, aptitude/reasoning practice, assessments & history, resume upload/analysis/download/improvement, mock interviews & history, company prep & Career Advisor, Mistake Book & dashboard data, and Reviewer/Admin RBAC — keeping existing API contracts/routes compatible unless explicitly documented, and logging any pre-existing broken behavior separately from milestone regressions.

### Deployment & Operational Readiness (`DEP`)

- [x] **DEP-01**: Remove only confirmed generated logs (`debug.log`) and temporary test uploads in `backend/uploads/` after enforcing pytest `tmp_path` isolation—preserving all existing user files and project artifacts—and finalize `backend/requirements.txt` (including `python-dotenv`) + pinned Python dependency lockfile.
- [x] **DEP-02**: Provide a CLI MongoDB index verification and setup script with strictly read-only `--verify` mode and non-mutating `--dry-run` mode, requiring BOTH an explicit `--apply` flag and an explicit target database (`--db <name>`, never defaulting to `interview_ai`) before creating any index, never drops existing indexes automatically, preserving `interview_ai_test` protections, and keeping production database changes prohibited without separate explicit authorization — plus updated `docs/DEPLOYMENT_AND_RECOVERY.md` for Vercel + Render + MongoDB Atlas. *(Tooling & docs complete: `672caa2`, `e22df43`; not yet applied to any live Atlas database.)*
- [ ] **DEP-03**: Execute a read-only staging/deployment verification check (`GET /api/health`, Vercel/Render proxy alignment, Atlas index readiness if staging is configured) without deploying, changing env vars, modifying DNS, running migrations, or altering production infrastructure; if no staging environment is configured, document the exact manual verification checklist. *(Checklist & read-only `vercel.json` check complete: `09d06db`; nothing is deployed, live staging checks are NOT YET RUN, `TRUSTED_PROXY_IPS` is UNRESOLVED, and Cloudflare R2 is required before real users.)*

## v2 Requirements

Deferred to future milestone unless a direct dependency emerges.

- Consolidate `chart.js` / `react-chartjs-2` onto `recharts` (`frontend/package.json`, `PerformanceChart.jsx`)
- Decompose >1,000-line monolithic backend services and frontend pages into smaller modules
- Normalize historical `userId` vs `user` field polymorphism across existing MongoDB documents via audited migration script
- Multi-worker scaling (Redis rate limiter / event bus / dedicated scheduler process)
- Shared object storage / GridFS migration for multi-instance deployments (with documented migration and rollback plan)
- Playwright E2E execution inside GitHub Actions CI

## Out of Scope

| Feature | Reason |
|---------|--------|
| Major new product modules | Milestone is strictly focused on production hardening, security, bugs, stubs, and tests |
| Student-facing AI Tutor chatbot UI | Intentionally removed; securing legacy AI endpoints (`SEC-03`) must not reintroduce chatbot UI |
| Complete UI redesign | Preserve existing React 19 + Tailwind v4 UI and working routes |
| Technology stack migration | Keep existing FastAPI + MongoDB + React + Vite stack |
| Unrequested database schema changes | Avoid breaking existing collections and data contracts without demonstrated requirement |
| Microservices / Kubernetes overhaul | Target scale is a small portfolio/demonstration deployment on Vercel + Render + MongoDB Atlas |

## Dependencies, Risks & External Integrations

- **External Integrations (Mocked in CI; Required for Live Staging):** Google Gemini API (`GEMINI_API_KEY`), Judge0 (`JUDGE0_URL` / `JUDGE0_API_KEY`), Google OAuth (`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`), SMTP mailer (`SMTP_*`), MongoDB Atlas, Render, and Vercel.
- **Key Dependencies & Risks:**
  - Authenticated media endpoints (`FILE-02`) must keep existing frontend avatar `<img>` tags and resume downloads working smoothly (e.g., short-lived signed/scoped media URLs or authenticated blob fetch) without breaking UI contracts.
  - Persistent disk behavior on Render vs `UPLOAD_DIR` must be verified read-only (`DEP-03`) before assuming persistence across redeploys.
  - Index verification (`DEP-02`) must be explicit and non-destructive before OAuth or SJT runs on a fresh MongoDB Atlas database.

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| SEC-01 | Phase 1 | Pending |
| SEC-02 | Phase 1 | Pending |
| SEC-03 | Phase 1 | Pending |
| SEC-04 | Phase 1 | Pending |
| SEC-05 | Phase 1 | Pending |
| SEC-06 | Phase 1 | Pending |
| FILE-01 | Phase 2 | Pending |
| FILE-02 | Phase 2 | Pending |
| FILE-03 | Phase 2 | Pending |
| FIX-01 | Phase 3 | Pending |
| FIX-02 | Phase 3 | Pending |
| FIX-03 | Phase 3 | Pending |
| FIX-04 | Phase 3 | Pending |
| API-01 | Phase 4 | Complete |
| API-02 | Phase 4 | Complete |
| API-03 | Phase 4 | Complete |
| API-04 | Phase 4 | Complete |
| TEST-01 | Phase 5 | Complete |
| TEST-02 | Phase 5 | Complete |
| TEST-03 | Phase 5 | Complete (Run `52567032047`, commit `964f630`) |
| TEST-04 | Phase 5 | Complete |
| DEP-01 | Phase 5 | Complete |
| DEP-02 | Phase 6 | Complete (tooling & docs only; `672caa2`, `e22df43`) |
| DEP-03 | Phase 6 | Tooling/checklist complete (`09d06db`); live staging NOT YET RUN |

**Coverage:**
- v1 requirements: 24 total
- Mapped to phases: 24
- Unmapped: 0

---
*Requirements defined: 2026-12-17*
*Last updated: 2026-12-17 after roadmap creation*
