# Interview-Pilot-AI

## What This Is

Interview-Pilot-AI is an existing AI-powered Placement Operating System built with a React 19 + Vite 7 + Tailwind CSS v4 SPA (`frontend/`), a Python 3.11 FastAPI + Motor/MongoDB backend (`backend/`), Google Gemini REST AI services, Judge0 sandboxed code execution, and Google OAuth 2.0 + PKCE. Maintained as a portfolio and public demonstration application targeting Vercel (frontend), Render (backend), and MongoDB Atlas (database), this milestone hardens security, fixes production bugs, replaces critical placeholder endpoints, adds regression/unit/CI coverage across existing journeys, and verifies deployment readiness without rewriting working modules.

## Core Value

Every existing core user workflow (authentication, coding arena, placement simulation, AI tutor, mock interviews, resume ATS, and analytics) must operate securely, deterministically, and reliably end-to-end across Vercel, Render, and MongoDB Atlas.

## Requirements

### Validated

<!-- Shipped and confirmed in existing codebase (.planning/codebase/ & .planning/intel/). -->

- ✓ Email/password registration, login, bcrypt password hashing, JWT auth (`tokenVersion` validation on password change/reset), and account cascade deletion — existing
- ✓ Google OAuth 2.0 + OpenID Connect with PKCE, HttpOnly browser-binding cookie, JWKS ID-token verification, and one-time ticket exchange — existing
- ✓ Adaptive Dashboard, Placement Journey, Cross-Module Remediation loop, and Recommendation Engine aggregating signals across platform collections — existing
- ✓ Learning Platform with AI Teacher RAG (`CURATED_CS_KNOWLEDGE` + Gemini + deterministic fallback), DSA interactive visualizers, flashcards/spaced repetition, and topic roadmaps — existing
- ✓ Coding Arena with Judge0 execution, idempotent submission claims (`submission_claims`), and durable mistake ledger (`mistake_effects`) — existing
- ✓ Aptitude & Reasoning practice, Assessments, SJT, 5-Round Placement Simulation, Reviewer Portal, and async MongoDB-backed Shadow LLM Judge queue — existing
- ✓ AI Mock Interviews (speech/webcam + text fallback), Resume Builder + PDF/DOCX extraction + ATS analysis + jsPDF export, Mistake Book, Company Prep, Projects, Notifications, and `/api/health` — existing
- ✓ Vercel SPA & `/api/*` reverse-proxy configuration (`vercel.json`, `frontend/vercel.json`) and Render ASGI `Procfile` — existing

### Active

<!-- Approved v1 hardening milestone scope (see .planning/REQUIREMENTS.md for full acceptance criteria). -->

- [ ] Eliminate critical security vulnerabilities (`SEC-01..06`: authoritative server-side coding evaluation, `tokenVersion` logout revocation, authenticated AI/execution routes + alias-safe rate limiting, trusted-proxy-gated IP detection + escaped `$regex`, `x-goog-api-key` header + sanitized logs, canonical `ENV`/`ENVIRONMENT` validation)
- [ ] Harden persistent file storage & ownership privacy (`FILE-01..03`: storage abstraction preserving existing disk configuration without forced GridFS migration, authenticated owner-verified resume/photo serving, `PUT /api/profile` mutation lock, path containment, and positively verified idempotent account-deletion cleanup)
- [ ] Fix production & runtime bugs (`FIX-01..04`: Judge0 dispatch in `ExecutionSandbox.execute_simulation_code` preserving deterministic non-code simulations, LLM Judge token usage key alignment, non-blocking SMTP + `importlib.reload` removal + unified frontend URL helper, `ProfileHeader.jsx` React state fallback)
- [ ] Replace user-visible and core placeholder APIs (`API-01..04`: `/api/result/insights`, `/api/dashboard/adaptive-difficulty`, `/api/coding/hint`, `/api/career-advisor/roadmap` with deterministic fallbacks, plus verified cleanup/deprecation of unused no-ops `/seed` & `/sync`)
- [ ] Establish quality gates & feature preservation regression tests (`TEST-01..04`: `interview_ai_test`-isolated backend security/regression tests with mocked external services, frontend ESLint + Vitest + RTL, GitHub Actions CI, and end-to-end journey preservation coverage)
- [ ] Prepare deployment & operational readiness (`DEP-01..03`: safe artifact cleanup + pinned Python deps, `--dry-run`/`--verify` MongoDB index CLI tool without dropping indexes or defaulting to prod, and read-only staging/deployment verification or manual checklist)

### Out of Scope

- Major new product modules — milestone focus is hardening existing functionality
- Complete UI redesign or frontend framework migration — preserve existing React 19 + Tailwind v4 UI and working routes
- Technology stack migration (FastAPI, MongoDB, React, Vite) — keep proven current stack
- Reintroducing the student-facing AI Tutor chatbot UI — intentionally removed; securing legacy AI endpoints (`SEC-03`) must not restore chatbot UI components
- Unrequested database schema changes or GridFS data migration without a documented migration/rollback plan
- Premature microservices or multi-worker Redis/Kubernetes infrastructure — target scale is a small portfolio/demonstration deployment on Render + Vercel + MongoDB Atlas

## Context

- **Codebase & Intel Baseline:** Documented in `.planning/codebase/` (`ARCHITECTURE.md`, `STACK.md`, `STRUCTURE.md`, `CONVENTIONS.md`, `TESTING.md`, `INTEGRATIONS.md`, `CONCERNS.md`) and `.planning/intel/context.md`.
- **Deployment Topology:** Frontend on Vercel (`vercel.json` / `frontend/vercel.json`) proxying `/api/*` and `/uploads/*` to Render (`https://interviewpilot-api.onrender.com`), backed by MongoDB Atlas.
- **Test Baseline:** 81 `backend/tests/test_*.py` suites exist (with `interview_ai_test` loopback DB isolation guards), while `frontend/` currently has zero unit tests, no ESLint config, and no `.github/workflows/` CI pipeline.

## Constraints

- **Preservation:** Do not rewrite working architecture, alter API contracts unnecessarily, modify schemas without demonstrated need, or duplicate existing features.
- **Deployment Target:** Must run cleanly on Render + Vercel + MongoDB Atlas; no infrastructure, DNS, env-var, or production DB mutations without separate explicit authorization.
- **DB Safety Guard:** Automated backend tests must target `interview_ai_test` on `127.0.0.1:27017` and fail immediately if `interview_ai` is targeted; CI must mock Gemini, Judge0, and SMTP.
- **Verification Discipline:** Run `npm run build` after frontend edits and verify both API and browser behavior before considering fixes complete.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Persistent-storage abstraction defaulting to configured disk (`UPLOAD_DIR`) + authenticated owner-verified serving; defer GridFS migration | Preserves existing upload behavior and avoids unmigrated data risk while closing public `/uploads` PII exposure and path traversal | — Pending |
| Trusted-proxy CIDR allowlist for `TRUST_PROXY_HEADERS` + canonical `ENV`/`ENVIRONMENT` validation | Prevents `X-Forwarded-For` IP spoofing and detects Render/local env config mismatches early | — Pending |
| Single authoritative server-side code execution flow + Judge0 for simulation coding + auth on AI/execution routes + `tokenVersion++` logout | Closes submission bypass, quota abuse, production simulation failure, and stateless logout window | — Pending |
| Implement real logic for `/result/insights`, `/adaptive-difficulty`, `/coding/hint`, `/career-advisor/roadmap`; verify callers before retiring/deprecating `/seed` & `/sync` | Eliminates static placeholder metrics while preserving compatibility and deterministic fallbacks | — Pending |
| Keep student-facing AI Tutor chatbot UI removed while securing legacy AI endpoints | Preserves intentional product simplification; backend auth hardening must not reintroduce chatbot UI | — Pending |
| Distinguish backend API tests, frontend component/integration tests (CI), and local Playwright journey tests | Keeps CI fast/reliable while preserving local E2E browser journey verification; CI Playwright remains deferred to v2 | — Pending |
| Add Vitest + RTL, ESLint, backend security & journey regression suites (`TEST-04`), and GitHub Actions CI with mocked externals | Verifies hardening fixes and prevents regressions across all existing user journeys | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-12-17 after initialization*
