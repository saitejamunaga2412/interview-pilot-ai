# Interview-Pilot-AI

## What This Is

Interview-Pilot-AI is an existing AI-powered Placement Operating System built with a React 19 + Vite 7 + Tailwind CSS v4 SPA (`frontend/`), a Python 3.11 FastAPI + Motor/MongoDB backend (`backend/`), Google Gemini REST AI services, Judge0 sandboxed code execution, and Google OAuth 2.0 + PKCE. Maintained as a portfolio and public demonstration application targeting Vercel (frontend), Render (backend), and MongoDB Atlas (database), this milestone hardens security, fixes production bugs, replaces critical placeholder endpoints, introduces automated frontend/backend testing and CI, and verifies deployment stability without rewriting working modules.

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

<!-- Current milestone scope: production hardening, security, bug fixes, stub replacement, testing/CI, and deployment reliability. -->

- [ ] Eliminate critical security vulnerabilities (client-trusted `/api/coding/submit` bypass, `career.resumeUrl` path traversal, unauthenticated `/uploads` resume exposure, no-op `/api/auth/logout`, unescaped `$regex` queries, Gemini API key URL/log exposure, unauthenticated AI/execution endpoints, `ENVIRONMENT` vs `ENV` startup check)
- [ ] Migrate uploaded resumes and profile photos to MongoDB/GridFS with authenticated, owner-verified retrieval and working account-deletion cleanup
- [ ] Fix production & runtime bugs (`ExecutionSandbox.execute_simulation_code` production/multi-language Judge0 dispatch, LLM Judge token usage casing mismatch, `ProfileHeader.jsx` `innerHTML` DOM mutation, blocking synchronous SMTP in async handlers, `importlib.reload` in `send-test-email`, duplicate `get_frontend_url` config helper)
- [ ] Replace user-visible and core placeholder endpoints (`/api/result/insights`, `/api/dashboard/adaptive-difficulty`, `/api/coding/hint`, `/api/career-advisor/roadmap`) with real implementations and cleanly retire unused no-op stubs (`/api/career-advisor/seed`, `/api/career-intelligence/sync`)
- [ ] Harden MongoDB Atlas deployment readiness (reproducible Python dependency lockfile + `python-dotenv` manifest entry, non-destructive index verification/migration workflow, Render/Vercel/Atlas health & E2E verification, repo/upload test artifact hygiene)
- [ ] Establish automated quality gates (Vitest + React Testing Library for key frontend flows, ESLint, backend security/regression tests for all fixed flaws, and GitHub Actions CI running `npm run build`, `vitest`, and `pytest`)

### Out of Scope

- Major new product modules (e.g., building wholly new interview/learning verticals) — milestone focus is hardening existing functionality
- Complete UI redesign or frontend framework migration — preserve existing React 19 + Tailwind v4 UI and working routes
- Technology stack migration (FastAPI, MongoDB, React, Vite) — keep proven current stack
- Premature microservices or large-scale multi-worker Redis/Kubernetes infrastructure — target scale is a small portfolio/demonstration deployment on Render + Vercel + MongoDB Atlas

## Context

- **Codebase & Intel Baseline:** Documented in `.planning/codebase/` (`ARCHITECTURE.md`, `STACK.md`, `STRUCTURE.md`, `CONVENTIONS.md`, `TESTING.md`, `INTEGRATIONS.md`, `CONCERNS.md`) and `.planning/intel/context.md`.
- **Deployment Topology:** Frontend on Vercel (`vercel.json` / `frontend/vercel.json`) proxying `/api/*` and `/uploads/*` to Render (`https://interviewpilot-api.onrender.com`), backed by MongoDB Atlas. Render's ephemeral disk makes local `backend/uploads/` fragile across deploys; MongoDB/GridFS storage removes that persistence gap without adding S3/R2 infrastructure.
- **Test Baseline:** 81 `backend/tests/test_*.py` suites exist (including Playwright E2E and `interview_ai_test` loopback DB isolation guards), while `frontend/` currently has zero unit tests, no ESLint config, and no `.github/workflows/` CI pipeline.

## Constraints

- **Preservation:** Do not rewrite working architecture or duplicate existing features; keep modifications surgical and backward-compatible with existing frontend/backend contracts unless fixing a security/correctness defect.
- **Deployment Target:** Must run cleanly on single-worker Render (`Procfile`), Vercel static hosting + proxy rewrites, and MongoDB Atlas free/shared tier (no replica-set-only transaction assumptions, no external Redis/S3 requirement).
- **DB Safety Guard:** `backend/core/database.py` enforces `interview_ai_test` on `127.0.0.1:27017` for automated tests; production/Atlas index setup must remain explicit and safe.
- **Verification Discipline:** Run `npm run build` after frontend edits and verify both API and browser behavior before considering fixes complete.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Store resumes and avatars in MongoDB/GridFS with authenticated serving | Survives ephemeral Render redeploys and closes public `/uploads` PII exposure without external S3/R2 | — Pending |
| Implement real logic for `/result/insights`, `/adaptive-difficulty`, `/coding/hint`, `/career-advisor/roadmap`; retire `/seed` and `/sync` | Eliminates static placeholder metrics visible in UI/API while avoiding dead no-op code | — Pending |
| Wire `ExecutionSandbox.execute_simulation_code` to Judge0 for prod/multi-lang + require auth on AI/execution routes + `tokenVersion++` logout | Closes production simulation failure, quota abuse, and stateless logout window | — Pending |
| Add Vitest + RTL, ESLint, backend security tests, and GitHub Actions CI | Provides automated regression gating for both frontend and backend without heavy Playwright CI infra | — Pending |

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
