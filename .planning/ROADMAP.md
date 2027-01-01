# Roadmap: Interview-Pilot-AI

## Overview

This hardening milestone stabilizes the existing Interview-Pilot-AI Placement Operating System across its React 19 SPA, FastAPI/Motor backend, Gemini AI services, and Judge0 execution pipeline without rewriting working architecture. Across six sequential phases, we close critical authentication, submission-bypass, proxy-IP, regex, and secret-handling vulnerabilities; lock down persistent media storage and ownership privacy; fix production simulation execution, LLM telemetry, async SMTP, and React DOM fallback bugs; replace hardcoded placeholder endpoints with user-data-driven analytics and AI hints; establish isolated backend/frontend test suites, journey regression coverage, clean artifacts, pinned lockfiles, and GitHub Actions CI; and verify Atlas index readiness and Vercel/Render deployment alignment.

## Phases

**Mandatory Per-Phase Testing Gate:** Every implementation phase (Phases 1–4) must create and execute its relevant unit, integration, and regression tests (under isolated `interview_ai_test` with mocked externals, plus `npm run build` / frontend checks when frontend files change) before that phase can be marked complete. Do not defer all testing until Phase 5. Phase 5 builds on those per-phase tests to establish comprehensive frontend test infrastructure (ESLint, Vitest + RTL), full journey regression (`TEST-04`), artifact cleanup (`DEP-01`), pinned dependencies, and GitHub Actions CI (`TEST-03`).

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Security, Auth & Environment Hardening** - Close coding submission bypass, enforce stateful logout revocation, authenticate AI/execution routes with alias-safe rate limiting, gate trusted-proxy IP checks and regex escaping, move Gemini keys to headers, and enforce canonical environment validation.
- [ ] **Phase 2: Persistent Media Storage & Ownership Privacy** - Introduce disk-compatible `StorageProvider`, close public `/uploads` resume exposure via owner-verified endpoints, enforce ATS path containment and profile upload-field locks, and verify idempotent account-deletion cleanup.
- [ ] **Phase 3: Runtime Execution, Telemetry & Reliability Fixes** - Wire Judge0 execution into simulation coding rounds, align LLM Judge token usage persistence, offload blocking SMTP and consolidate URL/config helpers, and fix `ProfileHeader` avatar fallback state.
- [ ] **Phase 4: Dynamic Insights, Hints & Career Roadmaps** - Replace hardcoded placeholder endpoints (`/result/insights`, `/dashboard/adaptive-difficulty`, `/coding/hint`, `/career-advisor/roadmap`) with user-derived data and deterministic fallbacks, and cleanly handle `/seed` and `/sync`.
- [ ] **Phase 5: Quality Gates, Journey Regression & Reproducible CI** - Enforce `interview_ai_test` & `tmp_path` isolation, purge test artifacts, pin Python deps, add backend security/journey suites and SPA ESLint/Vitest coverage, and wire GitHub Actions CI.
- [x] **Phase 6: Atlas Index Tooling & Deployment Verification** - Complete for **tooling and documents only** (`06-01` `672caa2`, `06-02` `e22df43`, `06-03` `09d06db`). Nothing is deployed; live staging checks are NOT YET RUN; `TRUSTED_PROXY_IPS` is unresolved; Cloudflare R2 is required before real users.

## Phase Details

### Phase 1: Security, Auth & Environment Hardening
**Goal**: All authentication, coding submission, AI/execution endpoints, proxy IP checks, secret handling, and environment startup checks enforce fail-closed security invariants while preserving local development and isolated testing modes.
**Depends on**: Nothing (first phase)
**Requirements**: SEC-01, SEC-02, SEC-03, SEC-04, SEC-05, SEC-06
**Success Criteria** (what must be TRUE):
  1. Submitting `{status: "Accepted", topic: ...}` to `POST /api/coding/submit` or `POST /api/coding/submissions` no longer bypasses execution or resolves mistakes; every submission validates language, input size, and resource limits and executes solely through `coding_service.submit_code`.
  2. Logging out invokes `POST /api/auth/logout`, increments `tokenVersion` in MongoDB, clears client session state, and immediately rejects previously issued JWTs with `401`.
  3. Unauthenticated calls to `/api/learning/ai-teacher/ask`, `/api/learning/teacher/chat`, `/api/company/mentor-chat`, `/api/coding/execute`, and `/api/coding/hint` fail with `401`, `RateLimiterMiddleware` enforces limits across all singular and plural route aliases, and the student-facing AI Tutor chatbot UI remains removed.
  4. `X-Forwarded-For` and `X-Forwarded-Proto` headers are honored only when `TRUST_PROXY_HEADERS=true` and `request.client.host` matches an explicit trusted-proxy IP/CIDR allowlist (including `forgot-password`), and user-supplied `$regex` inputs in `misc` and `projects` routes are escaped with `re.escape()` and length-bounded.
  5. Gemini requests pass the API key via the `x-goog-api-key` HTTP header with redacted exception logs, and startup detects `ENV` vs `ENVIRONMENT` conflicts and rejects weak/default `JWT_SECRET` in production without breaking local dev or `interview_ai_test`.
  6. Phase 1 unit, integration, and regression tests (covering `SEC-01..06` under `interview_ai_test` with mocked externals, plus `npm run build` for frontend logout changes) are created and pass before Phase 1 closes.
**Plans**: 5 plans

Plans:
**Wave 1**
- [ ] 01-01-PLAN.md — Canonical environment resolver, startup fail-closed guard, shared `proxy_utils`/`secret_redaction` helpers, and Phase 1 tracer (`SEC-06`)

**Wave 2** *(blocked on Wave 1 completion)*
- [ ] 01-02-PLAN.md — Authoritative coding submission/limits, AI/code auth guards, and alias-safe `RateLimiterMiddleware` (`SEC-01`, `SEC-03`)

**Wave 3** *(blocked on Wave 2 completion)*
- [ ] 01-03-PLAN.md — Trusted-proxy CIDR IP/scheme resolution and `$regex` escaping/bounds (`SEC-04`)

**Wave 4** *(blocked on Wave 3 completion)*
- [ ] 01-04-PLAN.md — Gemini `x-goog-api-key` header and shared `redact_secrets` log scrubbing (`SEC-05`)

**Wave 5** *(blocked on Wave 4 completion)*
- [ ] 01-05-PLAN.md — Stateful `tokenVersion` logout revocation, frontend cache/session cleanup, and Phase 1 verification gate (`SEC-02`)

### Phase 2: Persistent Media Storage & Ownership Privacy
**Goal**: User resumes and profile photos are managed through a disk-compatible `StorageProvider` abstraction, served only to verified owners, guarded against path traversal and profile-field mutation, and deleted safely on account removal.
**Depends on**: Phase 1
**Requirements**: FILE-01, FILE-02, FILE-03
**Success Criteria** (what must be TRUE):
  1. Unauthenticated requests to `/uploads/...` cannot access candidate resumes, while authenticated users can preview and download their own resumes and profile photos in the UI via owner-verified endpoints and cross-tenant access is denied.
  2. `PUT /api/profile` blocks client mutation of `career.resumeUrl`, `resumeUrl`, and `profilePhoto`, and `POST /api/resume/ats/analyze` enforces `StorageProvider` ownership, magic-byte/size validation, and `is_relative_to` path containment while preserving the configured `UPLOAD_DIR` disk setup.
  3. `ProfileService.delete_account` deletes only media positively verified as owned by the target user from stored metadata references, runs idempotently, and leaves every other user's files untouched.
  4. Phase 2 unit, integration, and regression tests (covering `FILE-01..03`, cross-tenant denial, path containment, idempotent deletion under `interview_ai_test` + `tmp_path`, and `npm run build` for frontend media changes) are created and pass before Phase 2 closes.
**Plans**: 3 plans

Plans:
- [x] `04-01-PLAN.md` — Dynamic Interview Insights & Adaptive Difficulty (`API-01`, `API-02`)
- [x] `04-02-PLAN.md` — Problem- and Level-Aware AI Coding Hints (`API-03`)
- [x] `04-03-PLAN.md` — Personalized Career Roadmaps & Obsolete Endpoint Retirement (`API-04`)
**UI hint**: yes

### Phase 3: Runtime Execution, Telemetry & Reliability Fixes
**Goal**: Simulation code execution, LLM judge token accounting, async SMTP dispatch, URL resolution, and avatar fallback rendering run reliably without event-loop stalls, silent zero metrics, unsafe host subprocess execution, or React DOM corruption.
**Depends on**: Phase 1, Phase 2
**Requirements**: FIX-01, FIX-02, FIX-03, FIX-04
**Success Criteria** (what must be TRUE):
  1. `ExecutionSandbox.execute_simulation_code` never executes arbitrary untrusted student code directly on the application host using an unsafe local subprocess fallback; it dispatches arbitrary user code (production and non-Python included) through the isolated Judge0 pipeline or returns a structured `Execution Unavailable` (`isUnavailable: true`) error (never fake passes), while preserving deterministic educational simulations where no arbitrary user code executes.
  2. Completed shadow LLM Judge evaluations persist accurate `promptTokens`, `completionTokens`, and `totalTokens` (and estimated costs) matching `LLMJudgeService` `token_usage` keys instead of recording `0`.
  3. Synchronous SMTP email dispatch runs off the async event loop (`asyncio.to_thread` / `BackgroundTasks`), `POST /api/misc/send-test-email` removes `importlib.reload`, and email/app links resolve through one consolidated allowlist-validated frontend URL helper without per-request `.env` disk reads.
  4. Broken profile photos in `ProfileHeader.jsx` render fallback avatars via React component state rather than mutating `parentNode.innerHTML`.
  5. Phase 3 unit, integration, and regression tests (covering `FIX-01..04` with mocked Judge0/SMTP and React fallback verification) are created and pass before Phase 3 closes.
**Plans**: 3 plans

Plans:
- [x] `04-01-PLAN.md` — Dynamic Interview Insights & Adaptive Difficulty (`API-01`, `API-02`)
- [x] `04-02-PLAN.md` — Problem- and Level-Aware AI Coding Hints (`API-03`)
- [x] `04-03-PLAN.md` — Personalized Career Roadmaps & Obsolete Endpoint Retirement (`API-04`)
**UI hint**: yes

### Phase 4: Dynamic Insights, Hints & Career Roadmaps
**Goal**: Dashboard insights, adaptive difficulty metrics, coding hints, and career roadmaps return real user-specific computations and AI/heuristic outputs instead of hardcoded placeholder responses.
**Depends on**: Phase 1, Phase 3
**Requirements**: API-01, API-02, API-03, API-04
**Success Criteria** (what must be TRUE):
  1. `GET /api/result/insights` computes user-specific strengths, growth areas, and completion rate strictly from stored user-scoped `interviewsessions`, `results`, and `assessmentattempts` records using explicit deterministic formulas (`completionRate = round(completed_count / total_started * 100)` when `total_started > 0`, else `0`), enforces minimum-data thresholds before emitting strengths/growth areas, returns an explicit empty-history state when no records exist, and never fabricates metrics or treats self-reported profile skills as assessment-verified skills.
  2. `GET /api/dashboard/adaptive-difficulty` computes actual `Easy`, `Medium`, and `Hard` `attempts` (denominator = total user submissions per tier) and `accuracy` (`round(accepted_count / attempts * 100)` when `attempts > 0`, else `0`) strictly from the user's real coding `submissions` (never fabricating counts or using self-reported skills), returning explicit empty-history tier zeros when `attempts == 0`.
  3. `POST /api/coding/hint` enforces authentication and rate limiting and returns problem- and level-aware hints via `ai_provider` with a deterministic heuristic fallback when Gemini is unavailable.
  4. `POST /api/career-advisor/roadmap` generates tailored roadmaps from target role, verified skill gaps, and readiness signals with deterministic fallback, and `/api/career-advisor/seed` and `/api/career-intelligence/sync` are retired or return documented deprecation responses only after verifying all Career Advisor page and hook consumers.
  5. Phase 4 unit and integration tests (covering `API-01..04` formulas, denominators, empty-history states, and mocked AI fallbacks) are created and pass before Phase 4 closes.
**Plans**: 3 plans

Plans:
- [x] `04-01-PLAN.md` — Dynamic Interview Insights & Adaptive Difficulty (`API-01`, `API-02`)
- [x] `04-02-PLAN.md` — Problem- and Level-Aware AI Coding Hints (`API-03`)
- [x] `04-03-PLAN.md` — Personalized Career Roadmaps & Obsolete Endpoint Retirement (`API-04`)
**UI hint**: yes

### Phase 5: Quality Gates, Journey Regression & Reproducible CI
**Goal**: Automated security, unit, and end-to-end journey regression suites, clean workspace artifacts, pinned dependencies, and GitHub Actions CI continuously protect all Interview-Pilot-AI workflows against regressions without touching production systems.
**Depends on**: Phase 1, Phase 2, Phase 3, Phase 4
**Requirements**: TEST-01, TEST-02, TEST-03, TEST-04, DEP-01
**Success Criteria** (what must be TRUE):
  1. Backend `pytest` suites strictly target `127.0.0.1:27017/interview_ai_test` (failing on any `interview_ai` target), isolate uploads via `tmp_path`, mock Gemini/Judge0/SMTP, and verify `SEC-01..06`, `FILE-01..03`, `FIX-01..03`, and `API-01..04` with zero production credentials (while `FIX-04` is verified by frontend regression tests).
  2. Automated regression suites clearly distinguish backend API tests (`pytest` under `interview_ai_test`, run in CI), frontend component/integration tests (`vitest` + RTL, run in CI), and local browser-based journey tests (Playwright run locally; Playwright CI remains deferred to v2), covering all existing Interview-Pilot-AI user journeys (registration/login/logout/password recovery, profile & photo management, Learning Hub, Coding Arena, SQL learning & simulation, aptitude, assessments, resume ATS/download, mock interviews, company prep & Career Advisor, Mistake Book & analytics, and Reviewer/Admin RBAC) while preserving API contracts.
  3. `frontend/` passes ESLint, Vitest + React Testing Library tests (including `FIX-04` `ProfileHeader.jsx` avatar fallback state regression tests, `api.js` interceptors, `AuthContext` login/logout, and core hooks), and `npm run build`.
  4. Confirmed generated artifacts (`debug.log` and orphaned test uploads in `backend/uploads/`) are removed without deleting real user/project files, `backend/requirements.txt` explicitly pins `python-dotenv` alongside a pinned lockfile, and `.github/workflows/ci.yml` runs lint, `vitest`, `npm run build`, and `pytest` cleanly on push and PR.
  5. *(Deferred UAT finding)* Regression tests and data-consistency fixes investigate and reconcile the `companyTags` vs `companies` and `questions` vs `problems` schema mismatch between `backend/services_py/coding_service.py` and `backend/services_py/company_service.py` (with Coding Arena & Company Preparation empty-directory coverage).
**Plans**: 3 plans

Plans:
- [x] `05-01-PLAN.md` — Test Database Safety Guard, Upload Isolation & Pinned Lockfile (`TEST-01`, `DEP-01`)
- [x] `05-02-PLAN.md` — Backend Regression Remediation, Load Tests & `Profile.jsx` Crash Fix (`TEST-01`, `TEST-04`)
- [x] `05-03-PLAN.md` — Frontend ESLint, Vitest Expansion & Reproducible GitHub Actions CI (`TEST-02`, `TEST-03`, `TEST-04`)
**UI hint**: yes

### Phase 6: Atlas Index Tooling & Deployment Verification
**Goal**: Deployment operators can safely verify or provision MongoDB indexes, follow accurate Vercel/Render/Atlas recovery docs, and verify deployment readiness in read-only mode without mutating production infrastructure.
**Depends on**: Phase 5
**Requirements**: DEP-02, DEP-03
**Success Criteria** (what must be TRUE):
  1. The MongoDB index CLI script provides strictly read-only `--verify` mode and non-mutating `--dry-run` mode, requires BOTH an explicit `--apply` flag and an explicit target database (`--db <name>`, never defaulting to `interview_ai`), hard-rejects `interview_ai` and `interview_ai_uat`, never drops existing indexes automatically, preserves `interview_ai_test` protections, and keeps production database changes prohibited without separate explicit authorization.
  2. `docs/DEPLOYMENT_AND_RECOVERY.md` provides accurate, end-to-end Vercel, Render, and MongoDB Atlas configuration, `UPLOAD_DIR` persistence notes, and index verification procedures.
  3. A read-only staging/deployment check verifies `/api/health`, Vercel/Render proxy alignment, and Atlas index readiness without altering env vars, DNS, or production databases—or documents an exact manual verification checklist if no staging target is configured.
  4. *(Deferred UAT finding)* A safe, explicit-target, idempotent catalogue seed CLI provisions reviewed static catalogue data (`companyprofiles`, `exampatterns`, `patterns`, `problems`, `questions`) under strict fail-closed rules:
     - `--dry-run` is the default; database writes require an explicit `--apply` flag.
     - `--db` is mandatory (no implicit default).
     - Hard-reject `interview_ai` (protected), `interview_ai_uat` (protected), and `interview_ai_test` (reserved exclusively for `pytest`).
     - Allowlist ONLY `interviewpilot_staging`.
     - Verify that the effective MongoDB connection targets the exact requested database; never read from, copy from, or use `interview_ai` as a seed source.
     - Never invoke `backend/scripts/build_synthetic_catalog.py`.
**Plans**: 3 plans

Plans:
- [x] `06-01-PLAN.md` — Explicit-Target Index CLI & Safe Catalogue Seeding Guardrail (`DEP-02`, commit `672caa2`)
- [x] `06-02-PLAN.md` — Upload Persistence Options, Env Var Matrix & Deployment Guide (`DEP-02`, commit `e22df43`)
- [x] `06-03-PLAN.md` — `vercel.json` Alignment, Deployment Order, Rollback & Staging Smoke Test (`DEP-03`, commit `09d06db`)

**Closure Note (Tooling & Documents Only):** Nothing is deployed; all live staging checks in `06-STAGING-CHECKLIST.md` are `NOT YET RUN`; `TRUSTED_PROXY_IPS` on Render is `UNRESOLVED`; Cloudflare R2 durable storage is required before real users (separate approved task). Verified local suites: backend `868 passed, 1 skipped, 5 deselected` (`interview_ai_test`), frontend Vitest `14 files / 53 passed`, Vite build passed (`19.84s`).

## Deferred Findings (Phase 1 UAT Investigation — 2026-12-19)

Read-only inspection of the fresh `interview_ai_uat` database confirmed that empty Coding Arena and Company Preparation screens are unseeded-database states rather than Phase 1 (`SEC-01`–`SEC-06`) regressions:

- **Coding Arena (`0` challenges):** `questions` has `0` documents and `patterns`/`problems` collections do not exist in `interview_ai_uat`. `GET /api/coding/problems` and `GET /api/coding/patterns` correctly return `[]`.
- **Company Preparation (`0 of 0` companies, incl. Infosys):** `companyprofiles` and `exampatterns` collections do not exist in `interview_ai_uat`. `GET /api/company/all` and client-side filtering in `frontend/src/pages/company/CompanyList.jsx` correctly return/display `0 of 0`.
- **Secondary schema inconsistency (routed to Phase 5):** `backend/services_py/coding_service.py` reads coding challenges from `questions` (filtering company by `companyTags`), whereas `backend/services_py/company_service.py` counts coding problems from `problems` (`companies` field) and `questions` (`companies` field).
- **Catalogue seeding guardrail (routed to Phase 6):** Use reviewed static catalogue files (e.g., `backend/scripts/data/company.json` and curated static problem/pattern data). Enforce `--dry-run` default, mandatory `--db`, explicit `--apply`, hard-reject `interview_ai` and `interview_ai_test`, initial allowlist `interview_ai_uat` only (additional staging targets require explicit configuration and approval), verify the effective connection targets the exact requested database, never read from/copy from/seed/modify `interview_ai`, and never run `backend/scripts/build_synthetic_catalog.py` (it directly connects to `interview_ai`).

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Security, Auth & Environment Hardening | 0/5 | Planned | - |
| 2. Persistent Media Storage & Ownership Privacy | 0/TBD | Not started | - |
| 3. Runtime Execution, Telemetry & Reliability Fixes | 0/TBD | Not started | - |
| 4. Dynamic Insights, Hints & Career Roadmaps | 3/3 | Complete | 2026-12-29 |
| 5. Quality Gates, Journey Regression & Reproducible CI | 3/3 | Complete | 2026-12-29 |
| 6. Atlas Index Tooling & Deployment Verification | 3/3 | Complete (tooling & docs only; not deployed) | 2027-01-01 |
