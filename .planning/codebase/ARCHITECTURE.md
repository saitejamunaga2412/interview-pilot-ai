---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
<!-- refreshed: 2026-12-17 -->
# Architecture

**Analysis Date:** 2026-12-17

## System Overview

InterviewPilot AI is a decoupled client–server web application organized as a React Single-Page Application (SPA) paired with an asynchronous Python FastAPI backend backed by MongoDB and external AI/execution services.

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                       React SPA (`frontend/src/`)                        │
├──────────────────────┬───────────────────────┬──────────────────────────┤
│   Pages & Modules    │   Global Shell/Nav    │   Auth & Theme Contexts  │
│  `frontend/src/pages/`│ `GlobalLayout.jsx`    │  `AuthContext.jsx`       │
│  (React.lazy routes) │ `CommandRail.jsx`     │  `ThemeProvider.jsx`     │
└──────────┬───────────┴───────────┬───────────┴─────────────┬────────────┘
           │                       │                         │
           ▼                       ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│              Axios API Client & Custom Hooks                            │
│     `frontend/src/services/api.js` · `frontend/src/services/*.js`       │
│     `frontend/src/hooks/*.js` (Bearer JWT + `auth:unauthorized` events) │
└──────────────────────────────────┬──────────────────────────────────────┘
                                   │  /api/* & /uploads/*
                                   │  (Vite dev proxy / Vercel rewrite)
                                   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                  FastAPI ASGI App (`backend/main.py`)                   │
├─────────────────────────────────────────────────────────────────────────┤
│  Middleware Stack: CORSMiddleware -> sensitive_route_cache_control ->   │
│  RequestSizeLimitMiddleware (`upload_guard.py`) -> RateLimiterMiddleware│
├──────────────────────┬───────────────────────┬──────────────────────────┤
│   Domain Routers     │   Core Security & DB  │   Background Workers     │
│ `backend/routers/*.py`│ `backend/core/*.py`  │ `scheduler.py`           │
│ (18 mounted routers) │ (`security.py`,       │ `shadow_job_service.py`  │
│                      │  `database.py`,       │ (`AsyncIOScheduler` +    │
│                      │  `event_bus.py`)      │  Mongo job queue)        │
└──────────┬───────────┴───────────┬───────────┴─────────────┬────────────┘
           │                       │                         │
           ▼                       ▼                         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│              Domain Services (`backend/services_py/`)                   │
│ `ai_teacher.py` · `coding_service.py` · `assessment_service.py` ·       │
│ `remediation_service.py` · `recommendation_engine.py` · `ats_service.py`│
└──────────┬───────────────────────┬─────────────────────────┬────────────┘
           │                       │                         │
           ▼                       ▼                         ▼
┌─────────────────────┐ ┌─────────────────────┐ ┌─────────────────────────┐
│  MongoDB (Motor)    │ │  Google Gemini API  │ │ Execution Sandbox/Judge0│
│ `core/database.py`  │ │ `ai_provider.py`    │ │ `execution_sandbox.py`  │
│ `interview_ai` /    │ │ `quota_manager.py`  │ │ `judge0_service.py`     │
│ `interview_ai_test` │ │ (`system_rate_limits`)│ │ `sandbox_runner.py`    │
└─────────────────────┘ └─────────────────────┘ └─────────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| ASGI Application & Lifespan | Initializes MongoDB, index guards, `AsyncIOScheduler`, shadow LLM worker; registers middleware & 18 routers | `backend/main.py` |
| Configuration & Paths | Loads Pydantic `Settings` from `.env` / environment; ensures upload subdirectories exist | `backend/core/config.py` |
| Database & Index Guards | Manages `AsyncIOMotorClient`, loop-aware reconnection, test DB isolation (`validate_database_safety`), and safe index verification | `backend/core/database.py` |
| Auth & RBAC Dependencies | Password hashing (`bcrypt`), JWT encode/decode (`PyJWT`), active-user & `tokenVersion` checks, admin/reviewer guards | `backend/core/security.py` |
| OAuth Security | Origin/CSRF validation, cross-site cookie attribute calculation, OAuth binding cookie helpers | `backend/core/oauth_security.py` |
| In-Memory Event Bus | Async event emission with deterministic `eventId` LRU deduplication and `@idempotent_consumer` decorator | `backend/core/event_bus.py` |
| Request Guards & Rate Limiting | Early ASGI body-size enforcement (`RequestSizeLimitMiddleware`), sliding-window throttling (`RateLimiterMiddleware`), binary upload checks (`validate_profile_photo`) | `backend/core/upload_guard.py`, `backend/core/rate_limiter.py`, `backend/core/file_security.py` |
| Canonical Scoring Rubric | Single source of truth for 5-round simulation weights (30/25/20/15/10) and qualitative composite weights (50/30/20) | `backend/core/rubric_config.py` |
| Domain HTTP Routers | Expose `/api/*` REST endpoints, parse request payloads, enforce `Depends(get_current_user)` / role guards | `backend/routers/*.py` |
| Domain Services & Engines | Business logic for coding execution, interviews, aptitude, assessments, simulations, remediation, recommendations, ATS, and AI tutoring | `backend/services_py/*.py` |
| AI Provider & Quota Manager | Gemini REST client with model candidate fallbacks and MongoDB CAS token-bucket (`system_rate_limits`) rate limiter | `backend/services_py/ai_provider.py`, `backend/services_py/quota_manager.py` |
| Durable Shadow Evaluation Worker | MongoDB-backed job queue (`shadow_evaluation_jobs`) with lease tokens, stale lock recovery, and LLM-as-a-Judge scoring | `backend/services_py/shadow_job_service.py`, `backend/services_py/llm_judge_service.py` |
| Scheduled Jobs | `AsyncIOScheduler` routines for timezone-aware daily reminders, weekly/monthly summaries, and inactivity nudges | `backend/services_py/scheduler.py` |
| Frontend Entry & Routing | Root React providers, lazy-loaded route tree, `ProtectedRoute` guard, global `ErrorBoundary` and `ToastProvider` | `frontend/src/main.jsx`, `frontend/src/App.jsx`, `frontend/src/layouts/ProtectedRoute.jsx` |
| Adaptive Workspace Shell | Public pass-through vs authenticated workspace with `TopProductBar`, collapsible `CommandRail`, and mobile bottom bar/drawer | `frontend/src/layouts/GlobalLayout.jsx`, `frontend/src/components/layout/TopProductBar.jsx`, `frontend/src/components/layout/CommandRail.jsx` |
| Client API & Data Hooks | Axios instance with Bearer injection, global HTTP status event dispatch, domain service wrappers, and module-cached hooks | `frontend/src/services/api.js`, `frontend/src/services/*.js`, `frontend/src/hooks/*.js` |

## Pattern Overview

**Overall:** Layered Monolith Backend (Router -> Service -> MongoDB/External APIs) paired with a Context + Hooks + Lazy-Routed SPA Frontend, augmented by an embedded background scheduler and a durable MongoDB-backed job queue.

**Key Characteristics:**
- **First-Party Proxy Topology:** Both local development (`frontend/vite.config.js`) and production (`vercel.json`, `frontend/vercel.json`) route `/api/*` and `/uploads/*` under the frontend origin to avoid third-party cookie/CORS friction.
- **Fail-Closed Safety Guards:** Test database access enforces strict loopback + `interview_ai_test` checks (`backend/core/database.py`), production startup rejects weak `JWT_SECRET` (`backend/main.py`), and production code execution rejects local runner fallback when Judge0 is unavailable (`backend/services_py/execution_sandbox.py`).
- **Cross-Module Placement Intelligence:** `backend/services_py/remediation_service.py` and `backend/services_py/recommendation_engine.py` aggregate signals across all 7 platform modules (`submissions`, `assessmentattempts`, `placementsimulations`, `interviewsessions`, `resumeanalyses`, `learningprogresses`, `mistakes`) to drive a closed `Diagnose -> Recommend -> Practise -> Measure -> Improve` loop.
- **Durable Idempotency Patterns:** Coding submissions (`submission_claims` + `submissions.idempotencyKey`), mistake ledger mutations (`mistake_effects`), notifications (`notification_deliveries.dedupeKey`), and shadow LLM evaluations (`shadow_evaluation_jobs.simulationId`) use MongoDB unique indexes and atomic `find_one_and_update` claims.

## Layers

**Presentation & Client State Layer (`frontend/src/`):**
- Purpose: Renders responsive UI views, interactive visualizers (3D Three.js, Recharts/Chart.js, Monaco Editor, SQLite playground UI), and manages client auth/theme state.
- Location: `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/layouts/`, `frontend/src/contexts/`
- Contains: React 19 functional components, Tailwind v4 styling with CSS token injection (`frontend/src/theme/tokens.ts`), and custom data hooks (`frontend/src/hooks/`).
- Depends on: `frontend/src/services/api.js` and domain service modules (`frontend/src/services/*.js`).
- Used by: End-user browser sessions.

**API Transport & Middleware Layer (`backend/main.py`, `backend/core/`):**
- Purpose: Handles HTTP/ASGI cross-cutting protections before routing: CORS, request body byte streaming limits (`backend/core/upload_guard.py`), sliding-window rate limiting (`backend/core/rate_limiter.py`), cache-control headers on sensitive paths, and log sanitization (`SensitiveQueryFilter`).
- Location: `backend/main.py`, `backend/core/rate_limiter.py`, `backend/core/upload_guard.py`, `backend/core/security.py`, `backend/core/oauth_security.py`
- Contains: Starlette/ASGI middlewares, FastAPI dependency callables (`get_current_user`, `get_optional_user`, `require_admin_user`, `require_reviewer_or_admin`), and global exception handler.
- Depends on: `backend/core/config.py`, `backend/core/database.py`.
- Used by: All `backend/routers/*.py` endpoints.

**HTTP Routing Layer (`backend/routers/`):**
- Purpose: Maps REST paths (including legacy and singular/plural route aliases) to domain services and returns standardized `{success, message, data}` JSON envelopes.
- Location: `backend/routers/`
- Contains: 15 router modules exporting 18 `APIRouter` instances mounted in `backend/main.py`.
- Depends on: `backend/core/security.py`, `backend/services_py/*.py`, and (in several routers) directly `backend/core/database.py`.
- Used by: FastAPI app (`backend/main.py`).

**Domain Service & AI Engine Layer (`backend/services_py/`):**
- Purpose: Encapsulates domain logic, RAG knowledge retrieval, LLM prompting/judging, sandboxed code execution, ATS parsing, and cross-module telemetry aggregation.
- Location: `backend/services_py/`
- Contains: Classmethod-based static service classes (e.g., `CodingService`, `AssessmentService`, `MistakeService`, `RemediationService`, `RecommendationEngine`, `AITeacherService`) and singleton instances (e.g., `ai_provider`, `quota_manager`, `shadow_job_service`, `human_review_service`, `learning_service`).
- Depends on: `backend/core/database.py`, `backend/core/config.py`, `backend/core/event_bus.py`, `backend/core/rubric_config.py`, `backend/schemas_py/llm_judge_schemas.py`.
- Used by: `backend/routers/*.py` and `backend/services_py/scheduler.py`.

**Persistence & External Integration Layer:**
- Purpose: Stores user profiles, learning progress, assessments, coding submissions, mistake ledgers, and job queues in MongoDB; delegates LLM inference to Google Gemini and non-Python code execution to Judge0.
- Location: `backend/core/database.py`, `backend/services_py/ai_provider.py`, `backend/services_py/judge0_service.py`, `backend/services_py/execution_sandbox.py`, `backend/services_py/email_service.py`
- Contains: Motor async MongoDB driver (`AsyncIOMotorClient`), `httpx` async REST clients, SMTP email dispatcher, and OS-isolated local Python runner.

## Data Flow

### Primary Request Path (Authenticated API Call)

1. User triggers an action in a lazy-loaded page (e.g., `frontend/src/pages/coding/CodingArena.jsx`) via a service or hook (`frontend/src/services/codingService.js` or `frontend/src/hooks/useDashboardData.js`).
2. `API` Axios instance (`frontend/src/services/api.js:10-19`) attaches `Authorization: Bearer <token>` from `localStorage` and sends `/api/...` (`withCredentials: true`).
3. Vite (`frontend/vite.config.js:14-22`) or Vercel (`vercel.json:2-15`) proxies the request to the FastAPI backend (`backend/main.py`).
4. ASGI/HTTP middlewares execute in order: `CORSMiddleware` -> `sensitive_route_cache_control_middleware` -> `RequestSizeLimitMiddleware` (`backend/core/upload_guard.py`) -> `RateLimiterMiddleware` (`backend/core/rate_limiter.py`).
5. Route handler resolves `Depends(get_current_user)` (`backend/core/security.py:70-124`), decoding the JWT, querying `db["users"]`, verifying `is_user_active(user)` and `tokenVersion`, and returning a serialized user dict.
6. Router delegates to a service in `backend/services_py/` (e.g., `CodingService.submit_code`), which reads/writes MongoDB via `get_database()` (`backend/core/database.py:218-256`), enforces idempotency claims, and returns serialized JSON via `serialize_doc()`.
7. On HTTP `401`, `frontend/src/services/api.js:33-46` clears `localStorage.token` and dispatches `window` event `auth:unauthorized`, which `AuthProvider` (`frontend/src/contexts/AuthContext.jsx:19-29`) consumes to reset auth state and redirect via `ProtectedRoute` (`frontend/src/layouts/ProtectedRoute.jsx:16-24`).

### Secondary Flow: Placement Simulation & Async Shadow LLM Evaluation

1. Candidate completes the 5-round simulation (`POST /api/simulation/{sim_id}/complete` in `backend/routers/assessments.py:387`).
2. `AssessmentService.complete_simulation()` (`backend/services_py/assessment_service.py:1451-1723`) evaluates coding test cases (including hidden cases), computes deterministic rubric scores using `backend/core/rubric_config.py`, persists the authoritative `placementsimulations` document, and records mistakes via `MistakeLedgerService`.
3. When `LLM_JUDGE_MODE` is `"shadow"` or `"active"`, `shadow_job_service.enqueue_job()` (`backend/services_py/shadow_job_service.py:82-145`) atomically inserts a job into `db["shadow_evaluation_jobs"]` keyed uniquely by `simulationId`.
4. Background worker (`shadow_job_service.start_worker()` started in `backend/main.py:66-67`) polls and atomically claims jobs via `find_one_and_update` (`status: queued -> running` with `leaseToken`), acquires a cross-process token from `quota_manager` (`backend/services_py/quota_manager.py:64-86`), and calls `llm_judge_service` -> `ai_provider` (`GeminiProvider`) validated against `LLMJudgeEvaluation` (`backend/schemas_py/llm_judge_schemas.py:31-141`).
5. Shadow evaluation results never mutate authoritative candidate scores; they are surfaced separately on `/api/simulation/{sim_id}/shadow-status` and `/api/simulation/admin/shadow-observability` (`backend/routers/assessments.py:198,401`).

### Secondary Flow: AI Teacher RAG & Visualization Enrichment

1. Frontend (`frontend/src/components/GlobalAITutor.jsx` or `frontend/src/pages/learning/LearningTutor.jsx`) posts to `/api/learning/ai-teacher/ask` or `/api/learning/teacher/chat` (`backend/routers/learning.py:122-123`).
2. `AITeacherService` (`backend/services_py/ai_teacher.py`) analyzes query intent, retrieves curated lessons from `CURATED_CS_KNOWLEDGE` and MongoDB `knowledgetopics`, builds a structured teaching prompt, and invokes `ai_provider.generate()` (with deterministic fallback templates if Gemini is unavailable or rate-limited).
3. `detect_and_enrich_visualization()` attaches interactive visualizer payloads from `VISUALIZATION_TEMPLATES` (`backend/services_py/ai_teacher.py:9-147`) rendered by `frontend/src/components/learning/DSAVisualizerEngine.jsx` and `frontend/src/components/learning/visualizer/*.jsx`.

**State Management:**
- **Frontend:** `AuthContext` (`frontend/src/contexts/AuthContext.jsx`) stores `token` (backed by `localStorage`) and hydrated `user` profile; `ThemeProvider` (`frontend/src/contexts/ThemeProvider.jsx`) manages `"light" | "dark"` theme and injects CSS custom properties from `frontend/src/theme/tokens.ts`; custom hooks (`frontend/src/hooks/useDashboardData.js`, `useCareerData.js`, etc.) hold module-level TTL caches; cross-cutting notifications (`auth:unauthorized`, `api:error`) travel via browser `CustomEvent`s on `window`.
- **Backend:** Stateless JWT authentication per request validated against MongoDB `users` (`tokenVersion` + active status); multi-process coordination (rate-limit quota for Gemini, shadow jobs, OAuth transactions/tickets, submission claims) is persisted in MongoDB rather than relying solely on process memory.

## Key Abstractions

**Static Classmethod Services (`@classmethod`):**
- Purpose: Group stateless domain operations cleanly without per-request instantiation overhead.
- Examples: `backend/services_py/coding_service.py` (`CodingService`), `backend/services_py/assessment_service.py` (`AssessmentService`), `backend/services_py/mistake_service.py` (`MistakeService`, `MistakeLedgerService`), `backend/services_py/remediation_service.py` (`RemediationService`), `backend/services_py/recommendation_engine.py` (`RecommendationEngine`).
- Pattern: `@classmethod async def method(cls, ...)` fetching `db = get_database()` inside each call.

**Durable Claim / Ledger Pattern:**
- Purpose: Guarantee at-most-once side effects and idempotency across retries and concurrent HTTP requests.
- Examples: `submission_claims` + `mistake_effects` in `backend/services_py/coding_service.py:358-660`, `notification_deliveries` in `backend/services_py/scheduler.py` & `notification_service.py`, `shadow_evaluation_jobs` in `backend/services_py/shadow_job_service.py:82-200`, `oauth_transactions`/`oauth_tickets` in `backend/routers/auth.py:718-914`.
- Pattern: MongoDB unique index + atomic `insert_one` / `find_one_and_update` + TTL `expiresAt` cleanup.

**Environment-Guarded Index Management:**
- Purpose: Prevent automated tests or local dev runs from mutating indexes or corrupting the development/production database `interview_ai`.
- Examples: `validate_database_safety()`, `verify_or_create_results_unique_index()`, `verify_or_create_oauth_indexes()`, and `ensure_indexes()` in `backend/core/database.py:44-828`.
- Pattern: Automatic index creation is permitted only on local loopback `127.0.0.1:27017` targeting `interview_ai_test`; non-test databases are verified read-only.

**UI Component Primitives & Design Tokens:**
- Purpose: Provide consistent, theme-aware UI building blocks across all feature pages.
- Examples: `frontend/src/components/ui/index.js` (`Button`, `Card`, `Modal`, `Drawer`, `Tabs`, `Badge`, `States`, `Toast`, `ErrorBoundary`), `frontend/src/theme/tokens.ts`.
- Pattern: Barrel-exported Radix-inspired Tailwind v4 primitives paired with CSS custom properties applied by `ThemeProvider` (`frontend/src/contexts/ThemeProvider.jsx`).

## Entry Points

**Backend ASGI Server:**
- Location: `backend/main.py` (invoked via `uvicorn main:app` per `backend/Procfile`)
- Triggers: HTTP requests on port `5000` (default), FastAPI `lifespan` startup/shutdown hooks.
- Responsibilities: Environment validation, MongoDB ping & index verification, scheduler & shadow worker lifecycle, middleware pipeline, router mounting, `/uploads` static serving.

**Frontend SPA Entry:**
- Location: `frontend/index.html` -> `frontend/src/main.jsx` -> `frontend/src/App.jsx`
- Triggers: Browser load of `/` or any client-side route rewritten to `/index.html`.
- Responsibilities: Mounts `ThemeProvider` and `AuthProvider`, wraps `BrowserRouter` in `ErrorBoundary` and `ToastProvider`, applies `GlobalLayout` shell, and lazily resolves all route pages.

**Background Scheduler & Shadow Worker:**
- Location: `backend/services_py/scheduler.py` (`start_scheduler()`), `backend/services_py/shadow_job_service.py` (`start_worker()`)
- Triggers: FastAPI `lifespan` startup in `backend/main.py:60-67`.
- Responsibilities: Cron-scheduled email/in-app reminders via `AsyncIOScheduler` (offloading synchronous SMTP calls via `asyncio.to_thread`) and polling `shadow_evaluation_jobs` for async LLM judging.

## Architectural Constraints

- **Threading & Concurrency Model:** FastAPI runs on a single-process `asyncio` event loop; blocking synchronous SMTP email dispatch uses `asyncio.to_thread` (`backend/services_py/scheduler.py`), and local Python sandbox execution bounds concurrent subprocesses via `threading.Semaphore(5)` (`backend/services_py/execution_sandbox.py:201`) with Win32 Job Objects / POSIX process groups for isolation.
- **Global Mutable State:**
  - `backend/core/database.py`: Module-level `client`, `db`, `_TEST_EXECUTION_LOCKED`, `DB_INDEX_STATES`, `DB_OAUTH_INDEX_STATES` (loop-aware reconnect checks `client.io_loop != current_loop`).
  - `backend/core/rate_limiter.py`: `RateLimiterMiddleware` stores sliding-window timestamps in in-memory `self.requests` (bounded to `MAX_RATE_LIMIT_KEYS = 5000`); limits are per-process, not shared across workers.
  - `backend/core/event_bus.py`: Singleton `event_bus` keeps `_processed_events` (`max_dedup_size = 10000`) in process memory.
  - `backend/services_py/ai_teacher.py`: `AITeacherService.pending_chats` holds up to `MAX_PENDING_CHATS = 300` in-memory chat statuses.
  - `frontend/src/hooks/useDashboardData.js` (and sibling hooks): Module-level `cache` objects persist across route transitions for `CACHE_TTL` (5 minutes) and are not automatically cleared on user logout unless refreshed.
- **Router Mounting & Route Aliases:** `backend/main.py:222-233` mounts `interview_router` under both `/api/interview` and `/api/interviews`, and `assessment_router` under both `/api/assessment` and `/api/assessments` for frontend backward compatibility.
- **No Circular Imports Detected in Services:** Cross-service imports flow in a directed DAG (e.g., `assessment_service.py` -> `ai_provider.py`, `mistake_service.py`, `execution_sandbox.py`; `remediation_service.py` -> `mistake_service.py`; `recommendation_engine.py` -> `learning_service.py`, `learning_paths_catalog.py`), with `shadow_job_service` imported lazily inside `AssessmentService.complete_simulation` (`backend/services_py/assessment_service.py:1640`).

## Anti-Patterns

### Routers Directly Querying MongoDB Alongside Service Layer

**What happens:** Several routers (`backend/routers/auth.py`, `backend/routers/misc.py`, `backend/routers/projects.py`, `backend/routers/aptitude.py`, `backend/routers/career.py`, `backend/routers/coding.py`, `backend/routers/interview.py`, `backend/routers/notifications.py`, `backend/routers/resume.py`, `backend/routers/assessments.py`) call `db = get_database()` and execute raw Motor queries directly inside HTTP handlers instead of delegating to `backend/services_py/`.
**Why it's wrong:** Mixes HTTP transport concerns (status codes, payload parsing) with MongoDB query logic and serialization, duplicating user-scoping filters (`$in: [str(user_id), ObjectId]`) and complicating unit testing.
**Do this instead:** Keep routers thin as in `backend/routers/learning.py` and `backend/routers/mistakes.py`, delegating all MongoDB reads/writes to `@classmethod` or singleton service methods in `backend/services_py/`.

### Duplicate Contexts and Legacy Page Wrappers on Frontend

**What happens:** Multiple parallel implementations/files coexist in `frontend/src/`: both `frontend/src/contexts/ThemeProvider.jsx` (active, applies `tokens.ts` CSS variables) and `frontend/src/contexts/ThemeContext.jsx` (legacy class-only toggle) exist; both `frontend/src/contexts/AuthContext.jsx` and `frontend/src/hooks/useAuth.js` export `useAuth`; and legacy page files sit alongside newer nested module pages (e.g., `frontend/src/pages/CareerAdvisor.jsx` vs `frontend/src/pages/career/CareerAdvisor.jsx`, `frontend/src/pages/Home.jsx` wrapping `frontend/src/pages/dashboard/Dashboard.jsx`, and `frontend/src/pages/Arena.jsx` re-exporting `frontend/src/pages/coding/CodingArena.jsx`).
**Why it's wrong:** Future contributors can import the stale `ThemeContext.jsx` (missing CSS token updates) or edit an unused page component (`frontend/src/pages/career/CareerAdvisor.jsx` is not imported in `frontend/src/App.jsx`, which imports `frontend/src/pages/CareerAdvisor.jsx`).
**Do this instead:** Always import theme from `frontend/src/contexts/ThemeProvider.jsx`, auth from `frontend/src/hooks/useAuth.js`, and verify active route targets in `frontend/src/App.jsx` before modifying page files.

### Unsubscribed In-Process Event Bus Emissions

**What happens:** Services emit domain events via `event_bus.emit(...)` (`backend/services_py/coding_service.py:587,600`, `backend/services_py/interview_service.py:486,847`, `backend/services_py/learning_service.py:453,517`), but no production module registers listeners with `event_bus.on(...)` (only `backend/tests/test_submission_concurrency_and_integrity.py:699` attaches a test listener).
**Why it's wrong:** Gives the appearance of event-driven cross-module side effects while cross-module updates actually rely on pull-based aggregation (`RemediationService.diagnose_candidate_performance`, `RecommendationEngine.gather_student_signals`) or direct service calls.
**Do this instead:** Either register explicit idempotent listeners via `@event_bus.idempotent_consumer` during FastAPI lifespan startup in `backend/main.py` for real-time reactions, or use direct durable service/queue calls when guaranteed execution is required.

### Direct `API` Calls in Pages Bypassing Service/Hook Modules

**What happens:** Pages such as `frontend/src/pages/Aptitude.jsx` and `frontend/src/pages/PracticeHub.jsx` call `API.get(...)` directly with inline `.catch(() => ...)` fallbacks instead of going through `frontend/src/services/*.js` or `frontend/src/hooks/*.js`.
**Why it's wrong:** Scatters endpoint URLs, response unwrapping (`res.data?.data`), and error handling across UI components.
**Do this instead:** Encapsulate endpoint calls in `frontend/src/services/<domain>Service.js` (matching `frontend/src/services/codingService.js` and `frontend/src/services/mistakeService.js`) and manage loading/error state in `frontend/src/hooks/`.

## Error Handling

**Strategy:** Fail-closed on security/DB invariants, standardized `{success: false, message: ...}` HTTP error payloads on backend, and centralized Axios interceptor event dispatch + React ErrorBoundary/Toast feedback on frontend.

**Patterns:**
- **Backend Global Catch-All:** `global_exception_handler` in `backend/main.py:195-207` logs full tracebacks server-side via `uvicorn.error` and strips exception details in production (`ENV=production`).
- **Backend Validation & Domain Errors:** Routers raise `HTTPException` with `detail={"success": False, "message": "..."}` (`backend/routers/learning.py:43-58`, `backend/core/security.py:38-46`).
- **LLM & External Resilience:** `GeminiProvider.generate()` (`backend/services_py/ai_provider.py:89-135`) retries transient `503` responses, short-circuits `401`/`429`, redacts API keys from logs, and falls back across `GEMINI_MODEL_FALLBACKS`; `AITeacherService` and `llm_judge_service` fall back to deterministic rule-based templates when Gemini is unavailable.
- **Frontend Network & Auth Handling:** `frontend/src/services/api.js:23-65` intercepts `401` (clears token, emits `auth:unauthorized` once via `isUnauthorizedDispatched`), `403`, `429`, `500+`, and network errors (emitting `api:error`), while `frontend/src/components/ui/ErrorBoundary.jsx` catches render crashes.

## Cross-Cutting Concerns

**Logging:**
- Backend uses `logging.getLogger("uvicorn.error")` across core/services; `SensitiveQueryFilter` (`backend/main.py:94-115`) redacts `token`, `code`, `ticket`, `state`, and `secret` query parameters from `uvicorn.access` logs.

**Validation:**
- Pydantic v2 schemas validate configuration (`backend/core/config.py`) and structured LLM judge outputs (`backend/schemas_py/llm_judge_schemas.py`).
- Binary upload validation (`backend/core/file_security.py`) inspects image magic/pixel integrity via Pillow and PDF structure via `pypdf`, complemented by streaming size guards in `backend/core/upload_guard.py`.
- Router handlers validate request payloads manually (checking `isinstance` / string emptiness on `Dict[str, Any]` payloads in many routes).

**Authentication:**
- JWT Bearer tokens (`HS256`, 7-day default expiry) validated on every protected request against MongoDB `users` (`backend/core/security.py:70-124`), including `tokenVersion` revocation after password changes/resets.
- Google OAuth 2.0 + OIDC + PKCE uses state/nonce/code_verifier persisted in MongoDB `oauth_transactions`, HttpOnly binding cookie (`ip_oauth_binding`), JWKS ID-token verification, and one-time ticket exchange (`POST /api/auth/google/exchange` requiring `X-OAuth-Exchange` header) in `backend/routers/auth.py:718-914`.
- RBAC roles (`admin`, `reviewer`) are enforced server-side via `require_admin_user` and `require_reviewer_or_admin` (`backend/core/security.py:134-152`) and reflected in UI navigation in `frontend/src/layouts/GlobalLayout.jsx:27-58`.

---

*Architecture analysis: 2026-12-17*
