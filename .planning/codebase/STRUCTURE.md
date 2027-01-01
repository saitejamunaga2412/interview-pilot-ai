---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# Codebase Structure

**Analysis Date:** 2026-12-17

## Directory Layout

```
Interview-Pilot-AI/
├── backend/                    # Python FastAPI backend API, services, workers & tests
│   ├── core/                   # Config, MongoDB client/index guards, JWT auth, security middleware
│   ├── routers/                # FastAPI APIRouter modules (15 files, 18 mounted routers)
│   ├── schemas_py/             # Pydantic v2 validation schemas (LLM judge outputs)
│   ├── services_py/            # Domain logic, AI Teacher RAG, sandboxes, scheduler, catalogs
│   ├── tests/                  # Pytest unit, contract, security & Playwright browser suites
│   │   └── fixtures/           # Clean synthetic test fixtures
│   ├── scripts/                # One-off migrations, audits, benchmarks & backup scripts
│   │   └── data/               # Script seed/reference data
│   ├── backups/                # JSON backups & SHA-256 checksums for question banks
│   ├── uploads/                # User-uploaded static files (served at /uploads)
│   │   ├── photos/             # Profile photos
│   │   └── resumes/            # Uploaded PDF/DOCX resumes
│   ├── main.py                 # FastAPI ASGI entry point & lifespan manager
│   ├── Procfile                # Process launch command (`uvicorn main:app`)
│   ├── pytest.ini              # Pytest configuration (`asyncio_mode = auto`)
│   ├── requirements.txt        # Production Python dependencies
│   └── requirements-dev.txt    # Dev/test Python dependencies
├── frontend/                   # React 19 + Vite + Tailwind v4 SPA
│   ├── public/                 # Static assets served directly by Vite/Vercel
│   │   └── assets/anime/       # Static visual assets
│   ├── src/
│   │   ├── assets/             # Bundled images (`auth/`, `dashboard/`, `landing/`)
│   │   ├── components/         # Feature-scoped UI components + `ui/` design system primitives
│   │   ├── constants/          # Dashboard static constants (`dashboardConstants.js`)
│   │   ├── contexts/           # React Context providers (`AuthContext`, `ThemeProvider`)
│   │   ├── hooks/              # Custom React hooks for auth, speech, toast & data fetching
│   │   ├── layouts/            # App shell (`GlobalLayout.jsx`) & route guard (`ProtectedRoute.jsx`)
│   │   ├── pages/              # Route page components (top-level + domain subdirectories)
│   │   ├── services/           # Axios client (`api.js`) & domain API wrapper modules
│   │   ├── theme/              # Light/dark CSS custom property tokens (`tokens.ts`)
│   │   ├── utils/              # Client utilities (`cn.js`, `analytics.js`, `practiceAttemptManager.js`)
│   │   ├── App.jsx             # Router configuration, lazy imports, global boundaries
│   │   ├── index.css           # Global Tailwind v4 & CSS theme definitions
│   │   └── main.jsx            # React DOM bootstrap
│   ├── index.html              # SPA HTML entry point
│   ├── package.json            # Frontend dependencies & Vite scripts
│   ├── vercel.json             # Frontend Vercel rewrites (`/api`, `/uploads`, SPA fallback)
│   └── vite.config.js          # Vite dev proxy (`/api`, `/uploads` -> port 5000) & Rollup chunks
├── docs/                       # Operational & historical audit documentation
│   ├── DEPLOYMENT_AND_RECOVERY.md
│   └── audit-history/          # Timestamped QA & release reports
├── .agents/                    # Agent definitions, skills, hooks & architecture rules (`AGENTS.md`)
├── .planning/                  # GSD planning & codebase analysis artifacts
├── README.md                   # Project overview & setup notes
└── vercel.json                 # Root Vercel deployment rewrites & security headers
```

## Directory Purposes

**`backend/core/`:**
- Purpose: Cross-cutting infrastructure, configuration, database lifecycle, authentication, rate limiting, and security guards.
- Contains: Python modules imported by both `backend/main.py`, `backend/routers/`, and `backend/services_py/`.
- Key files: `backend/core/config.py`, `backend/core/database.py`, `backend/core/security.py`, `backend/core/event_bus.py`, `backend/core/rate_limiter.py`, `backend/core/upload_guard.py`, `backend/core/file_security.py`, `backend/core/oauth_security.py`, `backend/core/rubric_config.py`

**`backend/routers/`:**
- Purpose: HTTP endpoint definitions grouped by product domain, mounted in `backend/main.py`.
- Contains: FastAPI `APIRouter` modules handling `/api/*` requests and authentication dependencies.
- Key files: `backend/routers/auth.py`, `backend/routers/learning.py`, `backend/routers/coding.py`, `backend/routers/assessments.py`, `backend/routers/aptitude.py`, `backend/routers/interview.py`, `backend/routers/resume.py`, `backend/routers/mistakes.py`, `backend/routers/company.py`, `backend/routers/career.py`, `backend/routers/dashboard.py`, `backend/routers/profile.py`, `backend/routers/projects.py`, `backend/routers/notifications.py`, `backend/routers/misc.py`

**`backend/services_py/`:**
- Purpose: Core business logic, curriculum/domain catalogs, AI prompting & judging, execution sandboxes, and background workers.
- Contains: Stateless `@classmethod` services, singleton service instances, and static curriculum datasets.
- Key files: `backend/services_py/ai_provider.py`, `backend/services_py/ai_teacher.py`, `backend/services_py/coding_service.py`, `backend/services_py/assessment_service.py`, `backend/services_py/remediation_service.py`, `backend/services_py/recommendation_engine.py`, `backend/services_py/mistake_service.py`, `backend/services_py/shadow_job_service.py`, `backend/services_py/llm_judge_service.py`, `backend/services_py/human_review_service.py`, `backend/services_py/quota_manager.py`, `backend/services_py/execution_sandbox.py`, `backend/services_py/judge0_service.py`, `backend/services_py/scheduler.py`, `backend/services_py/learning_paths_catalog.py`, `backend/services_py/full_domain_catalog.py`

**`backend/schemas_py/`:**
- Purpose: Strict Pydantic v2 data contracts for structured validation.
- Contains: Schema models used by AI judging and calibration services.
- Key files: `backend/schemas_py/llm_judge_schemas.py`

**`backend/tests/`:**
- Purpose: Automated test suites covering API contracts, DB isolation safety, OAuth hardening, concurrency, shadow jobs, and Playwright E2E flows.
- Contains: Pytest test modules (`test_*.py`), shared fixtures (`backend/tests/conftest.py`), and JSON fixtures (`backend/tests/fixtures/`).
- Key files: `backend/tests/conftest.py`, `backend/tests/test_db_isolation_safety.py`, `backend/tests/test_stage8_10_unified_platform.py`, `backend/tests/test_stage8_5_2_shadow_mode.py`, `backend/tests/test_stage8_5_3_async_shadow_queue.py`

**`backend/scripts/`:**
- Purpose: Standalone CLI scripts for database backups, migrations, index snapshots, visual/route audits, and load benchmarks.
- Contains: Executable Python scripts (not imported by the FastAPI runtime).
- Key files: `backend/scripts/audit_routes_and_components.py`, `backend/scripts/migrate_question_metadata.py`, `backend/scripts/snapshot_db_indexes.py`, `backend/scripts/run_stage8_5_4_load_and_latency_benchmark.py`

**`frontend/src/components/`:**
- Purpose: Reusable UI primitives and domain-specific feature components.
- Contains:
  - `frontend/src/components/ui/`: Generic design system primitives (`Button.jsx`, `Card.jsx`, `Modal.jsx`, `Drawer.jsx`, `Tabs.jsx`, `Toast.jsx`, `ErrorBoundary.jsx`, `States.jsx`, etc.) re-exported via `frontend/src/components/ui/index.js`.
  - `frontend/src/components/layout/`: Shell navigation (`TopProductBar.jsx`, `CommandRail.jsx`).
  - Feature folders: `aptitude/`, `assessment/`, `brand/`, `career/`, `coding/`, `company/`, `dashboard/`, `domain/`, `history/`, `illustrations/`, `interview/`, `landing/`, `learning/` (including `visualizer/`), `practice/`, `profile/`, `resume/`, `three/` (`ThreeViewport.jsx`).
  - Root global components: `GlobalAITutor.jsx`, `GlobalSearch.jsx`, `Navbar.jsx`, `InterviewCard.jsx`, `PerformanceChart.jsx`, `ResultCard.jsx`, `ScoreCard.jsx`.

**`frontend/src/pages/`:**
- Purpose: Route-level view components lazy-loaded in `frontend/src/App.jsx`.
- Contains: Top-level pages (`Landing.jsx`, `Home.jsx`, `Login.jsx`, `Register.jsx`, `Aptitude.jsx`, `ArenaDashboard.jsx`, `Arena.jsx`, `Interview.jsx`, `PracticeHub.jsx`, `CareerAdvisor.jsx`, `CareerAssessment.jsx`, `PatternPage.jsx`, `Result.jsx`, etc.) and domain-organized subdirectories (`admin/`, `aptitude/`, `assessment/`, `career/`, `coding/`, `company/`, `dashboard/`, `history/`, `journey/`, `learning/`, `mistakes/`, `notifications/`, `profile/`, `projects/`, `resume/`, `simulation/`).

**`frontend/src/services/` & `frontend/src/hooks/` & `frontend/src/contexts/`:**
- Purpose: Client-side API communication, state management, and reusable React hooks.
- Contains: Base Axios client (`frontend/src/services/api.js`), 9 domain API service modules, 11 custom hooks (`frontend/src/hooks/*.js`), and 2 active context providers (`frontend/src/contexts/AuthContext.jsx`, `frontend/src/contexts/ThemeProvider.jsx`).

## Key File Locations

**Entry Points:**
- `backend/main.py`: FastAPI application, lifespan, middleware stack, router registration
- `backend/Procfile`: Production Uvicorn command
- `frontend/index.html`: HTML document root
- `frontend/src/main.jsx`: React root mounting `ThemeProvider`, `AuthProvider`, `App`
- `frontend/src/App.jsx`: Client route table, lazy imports, `GlobalLayout` wrapper

**Configuration:**
- `backend/core/config.py`: Backend environment settings (`Settings`)
- `backend/pytest.ini`: Pytest async and discovery config
- `frontend/package.json`: Frontend scripts (`dev`, `build`, `preview`) and dependencies
- `frontend/vite.config.js`: Dev proxy (`/api`, `/uploads`) and Vite/Rollup chunk splitting
- `frontend/src/theme/tokens.ts`: Light/dark theme CSS variables
- `vercel.json` & `frontend/vercel.json`: Production proxy rewrites and no-store API headers

**Core Logic:**
- `backend/core/database.py`: Motor MongoDB connection, test DB safety guard, index verification
- `backend/core/security.py`: Password hashing, JWT handling, RBAC dependencies
- `backend/core/rubric_config.py`: Authoritative 5-round & qualitative scoring formulas
- `backend/services_py/ai_teacher.py`: AI Teacher RAG, prompts, and DSA visualization templates
- `backend/services_py/remediation_service.py`: Cross-module diagnosis, ranking, and verified completion
- `backend/services_py/shadow_job_service.py`: Durable async LLM-judge job queue and worker
- `backend/services_py/execution_sandbox.py`: Isolated Python runner and Judge0 integration
- `frontend/src/services/api.js`: Axios instance and global HTTP error/401 interceptors
- `frontend/src/layouts/GlobalLayout.jsx`: Responsive shell (top bar, command rail, mobile nav)

**Testing:**
- `backend/tests/conftest.py`: Shared pytest fixtures and test DB environment setup
- `backend/tests/test_*.py`: 60+ test modules for unit, API contract, security, and Playwright browser checks

## Naming Conventions

**Files:**
- Backend Python modules: `snake_case.py` (`coding_service.py`, `upload_guard.py`, `llm_judge_schemas.py`).
- Backend tests: `test_<domain_or_stage>.py` (`test_coding_run_submit_contracts.py`, `test_stage8_5_3_async_shadow_queue.py`).
- Frontend React components & pages: `PascalCase.jsx` (`CodingArena.jsx`, `MistakeBook.jsx`, `TopProductBar.jsx`, `Button.jsx`).
- Frontend hooks: `use<Domain>.js` (`useAuth.js`, `useDashboardData.js`, `useCodingData.js`).
- Frontend services & utilities: `camelCase.js` (`codingService.js`, `notificationApi.js`, `practiceAttemptManager.js`) and `tokens.ts`.

**Directories:**
- Backend directories: `snake_case` (`services_py/`, `schemas_py/`) or single lowercase words (`core/`, `routers/`, `tests/`, `scripts/`). Note `_py` suffix on `services_py/` and `schemas_py/` distinguishes Python packages from legacy/frontend naming.
- Frontend directories: lowercase domain names (`components/coding/`, `pages/assessment/`, `pages/simulation/`, `contexts/`, `layouts/`).

## Where to Add New Code

**New Backend Domain Feature / Endpoint:**
- Router: `backend/routers/<domain>.py` (mount the router in `backend/main.py` and add its prefix to `sensitive_route_cache_control_middleware` in `backend/main.py` if user-scoped/authenticated).
- Service: `backend/services_py/<domain>_service.py` (use `@classmethod` service class or module singleton; obtain DB via `get_database()` from `core.database`).
- Schemas: `backend/schemas_py/<domain>_schemas.py` for Pydantic v2 models.
- Indexes: Register new MongoDB indexes inside `ensure_indexes()` in `backend/core/database.py` (respecting the `interview_ai_test` safety guard).
- Tests: `backend/tests/test_<feature>_contracts.py`.

**New Frontend Page / Feature Module:**
- Page component: `frontend/src/pages/<domain>/<PageName>.jsx` (register a `lazy(() => import(...))` route in `frontend/src/App.jsx`, wrapped in `<ProtectedRoute>` if authenticated).
- Navigation & Breadcrumbs: Register the route in `navGroups` inside `frontend/src/components/layout/CommandRail.jsx` and `ROUTE_CONTEXT_MAP` inside `frontend/src/components/layout/TopProductBar.jsx` (plus `visibleNavGroups` in `frontend/src/layouts/GlobalLayout.jsx` if role-restricted).
- Domain components: `frontend/src/components/<domain>/<ComponentName>.jsx`.
- Reusable UI primitives: `frontend/src/components/ui/<Primitive>.jsx` and export from `frontend/src/components/ui/index.js`.
- API wrapper & hook: `frontend/src/services/<domain>Service.js` (importing `API` from `./api`) and `frontend/src/hooks/use<Domain>Data.js`.

**Shared Helpers / Utilities:**
- Backend core utilities (security, rate limiting, guards, DB helpers): `backend/core/<utility>.py`.
- Frontend shared utilities: `frontend/src/utils/<utility>.js` (e.g., `cn.js` for Tailwind class merging).

## Special Directories

**`backend/uploads/`:**
- Purpose: Stores uploaded user profile photos (`photos/`) and resumes (`resumes/`), mounted statically at `/uploads` in `backend/main.py:210-212`.
- Generated: Yes (subdirectories created automatically at import time in `backend/core/config.py:96-98` and at startup in `backend/main.py:211`).
- Committed: Sample/uploaded artifacts exist in workspace; runtime uploads should be treated as runtime state.

**`backend/backups/`:**
- Purpose: Timestamped JSON snapshots and `.sha256` verification hashes of curated DSA, HR, and general question collections.
- Generated: Yes (via `backend/scripts/backup_*.py`).
- Committed: Yes.

**`artifacts/` & `.planning/` & `.agents/`:**
- Purpose: `artifacts/` holds generated audit/benchmark outputs; `.planning/` holds GSD planning and codebase analysis documents (`.planning/codebase/`); `.agents/` holds agent definitions, skills, and project rules (`AGENTS.md`).
- Generated: Mixed (`artifacts/` and `.planning/codebase/` are tool-generated; `.agents/` holds workspace agent tooling).
- Committed: `.agents/` and `.planning/` are part of the project workflow.

---

*Structure analysis: 2026-12-17*
