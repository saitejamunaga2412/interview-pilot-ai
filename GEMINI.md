<!-- GSD:project-start source:PROJECT.md -->

## Project

**Interview-Pilot-AI**

Interview-Pilot-AI is an existing AI-powered Placement Operating System built with a React 19 + Vite 7 + Tailwind CSS v4 SPA (`frontend/`), a Python 3.11 FastAPI + Motor/MongoDB backend (`backend/`), Google Gemini REST AI services, Judge0 sandboxed code execution, and Google OAuth 2.0 + PKCE. Maintained as a portfolio and public demonstration application targeting Vercel (frontend), Render (backend), and MongoDB Atlas (database), this milestone hardens security, fixes production bugs, replaces critical placeholder endpoints, adds regression/unit/CI coverage across existing journeys, and verifies deployment readiness without rewriting working modules.

**Core Value:** Every existing core user workflow (authentication, coding arena, placement simulation, AI tutor, mock interviews, resume ATS, and analytics) must operate securely, deterministically, and reliably end-to-end across Vercel, Render, and MongoDB Atlas.

### Constraints

- **Preservation:** Do not rewrite working architecture, alter API contracts unnecessarily, modify schemas without demonstrated need, or duplicate existing features.
- **Deployment Target:** Must run cleanly on Render + Vercel + MongoDB Atlas; no infrastructure, DNS, env-var, or production DB mutations without separate explicit authorization.
- **DB Safety Guard:** Automated backend tests must target `interview_ai_test` on `127.0.0.1:27017` and fail immediately if `interview_ai` is targeted; CI must mock Gemini, Judge0, and SMTP.
- **Verification Discipline:** Run `npm run build` after frontend edits and verify both API and browser behavior before considering fixes complete.

<!-- GSD:project-end -->

<!-- GSD:stack-start source:codebase/STACK.md -->

## Technology Stack

## Languages

- Python 3.11 (observed `3.11.9` in `.venv`) - Backend API, AI orchestration, LLM-as-a-Judge pipeline, document parsing, sandbox execution, and test suite (`backend/`)
- JavaScript (ES Modules, JSX) - Frontend SPA (`frontend/src/`, `frontend/vite.config.js`)
- CSS3 (Tailwind CSS v4 `@theme` design tokens) - Frontend styling (`frontend/src/index.css`)
- HTML5 - SPA entry document (`frontend/index.html`)

## Runtime

- Python 3.11 (`backend/Procfile`, `.venv`) running ASGI via Uvicorn
- Node.js `v24.24.0` (observed locally; Vite 7 build/dev runtime for `frontend/`)
- Browser runtime with ES module support, Web Speech API (`SpeechRecognition` / `speechSynthesis` in `frontend/src/hooks/useSpeech.js`), and `navigator.mediaDevices` (`frontend/src/pages/Interview.jsx`)
- `pip` `26.3` with `backend/requirements.txt` and `backend/requirements-dev.txt`
- `npm` with `frontend/package.json`
- Lockfile: Present for frontend (`frontend/package-lock.json`); not present for Python (`backend/requirements.txt` uses `>=` lower bounds)

## Frameworks

- FastAPI `>=0.115.0` (installed `0.162.0`) - Async REST API backend (`backend/main.py`, `backend/routers/`)
- React `^19.2.7` (`19.2.7` locked) - Frontend UI library (`frontend/package.json`, `frontend/src/App.jsx`)
- React Router DOM `^7.16.0` (`7.16.0` locked) - Client-side routing with lazy-loaded pages (`frontend/src/App.jsx`)
- Tailwind CSS `^4.3.0` (`4.3.0` locked) via `@tailwindcss/vite` `^4.3.0` - Utility-first styling (`frontend/vite.config.js`, `frontend/src/index.css`)
- `pytest` `>=8.3.0` (installed `9.2.0`) + `pytest-asyncio` `>=0.24.0` (installed `1.4.1.post1`) - Backend unit, integration, and security test suites (`backend/pytest.ini`, `backend/tests/`)
- Playwright `>=1.40.0` (installed `1.64.1`) - End-to-end browser verification tests (`backend/requirements-dev.txt`, `backend/tests/test_*_playwright*.py`, `backend/tests/test_*_browser.py`)
- Vite `^7.3.5` (`7.3.5` locked) + `@vitejs/plugin-react` `^5.2.0` - Frontend dev server (port `5173`), `/api` & `/uploads` proxy to `http://localhost:5000`, and Rollup manual chunk splitting (`frontend/vite.config.js`)
- Uvicorn `>=0.30.0` (`uvicorn[standard]`, installed `0.54.0`) - ASGI server (`backend/Procfile`, `backend/main.py`)

## Key Dependencies

- `motor` `>=3.5.0` (`3.7.1`) & `pymongo` `>=4.8.0` (`4.19.0`) - Async MongoDB driver and connection/index management (`backend/core/database.py`)
- `pydantic` `>=2.8.0` (`2.14.3`) & `pydantic-settings` `>=2.4.0` (`2.16.2`) - Request/response schemas, LLM-judge output validation (`backend/schemas_py/llm_judge_schemas.py`), and environment config (`backend/core/config.py`)
- `httpx` `>=0.27.0` (`0.28.1`) - Async HTTP client for Google Gemini REST API (`backend/services_py/ai_provider.py`), Google OAuth token exchange (`backend/services_py/oauth_service.py`), and Judge0 API (`backend/services_py/judge0_service.py`)
- `pyjwt` `>=2.9.0` (`2.15.1`) & `cryptography` (`50.0.2`) - Application HS256 JWT issuance/verification (`backend/core/security.py`) and RS256 OIDC ID-token verification via JWKS (`backend/services_py/oauth_service.py`)
- `bcrypt` `>=4.2.0` (`5.0.0`) - Password hashing (`backend/core/security.py`)
- `axios` `^1.17.0` (`1.17.0` locked) - Frontend HTTP client with JWT bearer injection and global error/401 interceptors (`frontend/src/services/api.js`)
- `apscheduler` `>=3.10.4` (`3.11.3`) - Async in-process cron/interval notification scheduler (`backend/services_py/scheduler.py`)
- `pypdf` `>=4.3.0` (`7.0.0`), `pymupdf` `>=1.24.0,<1.26.0` (`1.25.5`), `python-docx` `>=1.1.0` (`1.2.0`) - Resume PDF/DOCX extraction and security validation (`backend/services_py/resume_extractor.py`, `backend/core/file_security.py`)
- `reportlab` `>=4.2.0` (`5.1.0`) - Server-side interview evaluation PDF report generation (`backend/services_py/report_generator.py`)
- `python-multipart` `>=0.0.9` (`0.0.33`) - File upload parsing for profile photos and resumes (`backend/routers/resume.py`, `backend/routers/profile.py`)
- `email-validator` `>=2.0.0` (`2.3.0`) - Email validation for auth schemas (`backend/routers/auth.py`)
- `@monaco-editor/react` `^4.7.0` (`4.7.0` locked) - In-browser code editor (`frontend/src/components/coding/CodeEditorPanel.jsx`, `frontend/src/pages/simulation/PlacementSimulation.jsx`)
- `three` `^0.187.0` (`0.187.0` locked) - 3D WebGL visualizations (`frontend/src/components/landing/LandingJourneyHero3D.jsx`, `frontend/src/components/dsa/DSA3DTopologyView.jsx`, `frontend/src/components/three/ThreeViewport.jsx`)
- `recharts` `^3.9.2` (`3.9.2` locked), `chart.js` `^4.5.1` (`4.5.1` locked), `react-chartjs-2` `^5.3.1` - Analytics charts and skill visualizations (`frontend/src/components/dashboard/PerformanceChart.jsx`, `frontend/src/components/common/ChartWrappers.jsx`)
- `framer-motion` `^12.42.2` (`12.42.2` locked) - UI animations and transitions (`frontend/src/components/ui/MotionPrimitives.jsx`)
- `marked` `^18.0.6` (`18.0.6` locked) & `dompurify` `^3.4.12` (`3.4.12` locked) - Markdown rendering with XSS sanitization for AI responses (`frontend/src/components/common/AIMessageRenderer.jsx`)
- `jspdf` `^4.2.1` (`4.2.1` locked) & `jspdf-autotable` `^5.0.8` - Client-side PDF report generation (`frontend/src/services/reportService.js`)
- `lucide-react` `^1.25.0` & `react-icons` `^5.6.0` - Iconography
- `clsx` `^2.1.1` & `tailwind-merge` `^3.6.0` - Class name merging utilities

## Configuration

- Backend configured via Pydantic `BaseSettings` loading `backend/.env` (`backend/core/config.py`, `backend/.env.example`); `backend/.env` is present locally.
- Frontend configured via Vite `import.meta.env` (`frontend/.env.example`); `frontend/.env` is present locally.
- Critical settings in `backend/core/config.py`: `MONGO_URI`, `DB_NAME`, `JWT_SECRET`, `FRONTEND_URL`, `ENV`/`ENVIRONMENT`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `JUDGE0_URL`, `JUDGE0_API_KEY`, `SMTP_*`.
- Critical frontend variable in `frontend/src/services/api.js`: `VITE_API_URL` (or `VITE_API_BASE_URL`), defaulting to `/api` for same-origin proxy architecture.
- `frontend/vite.config.js` - Vite build config with Rollup manual chunks (`vendor-react`, `vendor-icons`, `vendor-charts`, `vendor-network`, `vendor-three`) and `chunkSizeWarningLimit: 700`.
- `vercel.json` & `frontend/vercel.json` - Vercel SPA routing + `/api/*` and `/uploads/*` reverse-proxy rewrites and `Cache-Control` headers.
- `backend/Procfile` - Production process entrypoint (`uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000}`).
- `backend/pytest.ini` - Pytest auto async mode (`asyncio_mode = auto`) targeting `backend/tests`.

## Platform Requirements

- Python 3.11+ with `.venv` and `pip install -r backend/requirements-dev.txt`
- Node.js + npm for Vite frontend (`frontend/`)
- Local MongoDB instance (`mongodb://127.0.0.1:27017/interview_ai` for dev, strictly `interview_ai_test` on `127.0.0.1:27017` enforced by `validate_database_safety` in `backend/core/database.py` for automated tests)
- Local Python execution sandbox supports Windows Job Objects via `ctypes.windll.kernel32` (`backend/services_py/execution_sandbox.py`) and POSIX process groups on Linux
- Frontend hosted on Vercel (`vercel.json`, `frontend/vercel.json`)
- Backend API hosted on Render (`https://interviewpilot-api.onrender.com` referenced in `vercel.json`, `backend/Procfile`)
- MongoDB Atlas or managed MongoDB (`MONGO_URI`)
- Judge0 remote sandbox required in production (`execution_sandbox.py` fails closed and disables local subprocess execution when `ENV=production`)
- Durable volume recommended for `backend/uploads/` (`photos/`, `resumes/`) per `docs/DEPLOYMENT_AND_RECOVERY.md`

<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

## Naming Patterns

- **Backend Python modules:** Use `snake_case.py` across `backend/core/`, `backend/routers/`, `backend/services_py/`, `backend/schemas_py/`, and `backend/scripts/` (e.g., `backend/services_py/coding_service.py`, `backend/core/rate_limiter.py`, `backend/schemas_py/llm_judge_schemas.py`).
- **Frontend React components & pages:** Use `PascalCase.jsx` for page components and UI components (`frontend/src/pages/Login.jsx`, `frontend/src/components/ui/Button.jsx`, `frontend/src/layouts/ProtectedRoute.jsx`).
- **Frontend hooks:** Use `camelCase` with a `use` prefix (`frontend/src/hooks/useAuth.js`, `frontend/src/hooks/useCodingData.js`, `frontend/src/hooks/useToast.js`).
- **Frontend services, utilities, constants:** Use `camelCase.js` (`frontend/src/services/codingService.js`, `frontend/src/utils/practiceAttemptManager.js`, `frontend/src/constants/dashboardConstants.js`).
- **Frontend design tokens:** Exception uses TypeScript (`frontend/src/theme/tokens.ts`), while the rest of `frontend/src/` uses `.js` and `.jsx`.
- **Python:** Use `snake_case` for functions, async methods, and FastAPI route handlers (`create_access_token`, `get_current_user`, `get_pattern_details`, `check_prefilter`). Prefix internal/private helpers with a single underscore (`_find_problem`, `_evaluate_test_cases`, `_cache_key`).
- **JavaScript / React:** Use `camelCase` for functions, event handlers, and service methods (`handleLogin`, `handleRunCode`, `getPatterns`, `calculateStatistics`), and `PascalCase` for React function components (`function App()`, `export default function Login()`).
- **Python:** Use `snake_case` for local variables and parameters (`user_id`, `problem_id`, `payload_copy`), and `UPPER_SNAKE_CASE` for module-level constants and Pydantic settings (`TEST_DB_NAME`, `RUBRIC_VERSION`, `VISUALIZATION_TEMPLATES`, `Settings.JWT_SECRET`).
- **JavaScript:** Use `camelCase` for state/local variables (`activeProblem`, `authLoading`), and `UPPER_SNAKE_CASE` for module constants (`API_BASE`, `ATTEMPT_PREFIX`).
- **Database / JSON Keys:** MongoDB documents and API JSON payloads use `camelCase` keys (`userId`, `problemId`, `idempotencyKey`, `createdAt`, `tokenVersion`), while LLM-as-a-Judge Pydantic v2 schemas (`backend/schemas_py/llm_judge_schemas.py`) use `snake_case` fields (`overall_score`, `dimension_scores`, `needs_human_review`).
- **Python:** Use `PascalCase` for classes, Pydantic models, middleware, and services (`CodingService`, `LLMJudgeService`, `LLMJudgeEvaluation`, `DimensionScore`, `SensitiveQueryFilter`, `EventBus`).
- **Python Typing:** Annotate service and router signatures using `typing` primitives (`Dict[str, Any]`, `List[Dict[str, Any]]`, `Optional[str]`, `Union[Dict, List, Any]`).
- **Frontend:** Prop types and TypeScript interfaces are not enforced in `.jsx` files; only `frontend/src/theme/tokens.ts` is TypeScript.

## Code Style

- **Status:** No automated formatter configuration (`.prettierrc*`, `biome.json`, `black`, or `pyproject.toml`) is present in the repository.
- **Python:** Follow 4-space indentation, double quotes for strings, and blank lines separating top-level functions/classes (e.g., `backend/core/security.py`, `backend/schemas_py/llm_judge_schemas.py`).
- **JavaScript / JSX:** Follow 2-space indentation, semicolons at statement ends, and mixed single/double quotes (prefer single quotes in UI primitives like `frontend/src/components/ui/Button.jsx` and double quotes in pages/contexts like `frontend/src/App.jsx` and `frontend/src/contexts/AuthContext.jsx`).
- **Status:** No ESLint (`.eslintrc*`, `eslint.config.*`), Ruff, or Flake8 config files are configured.
- **Custom Style Audit:** `backend/scripts/audit_frontend_styles.py` scans `frontend/src/` for raw hex colors, ad-hoc `<button>` implementations, and ad-hoc `<div className="...bg-surface...">` card wrappers to encourage design token and UI primitive reuse (`frontend/src/theme/tokens.ts`, `frontend/src/components/ui/`).
- **Tailwind CSS v4 Styling:** Define semantic theme variables in `frontend/src/theme/tokens.ts` (`lightTokens`, `darkTokens`) and map them inside `@theme` in `frontend/src/index.css`. Merge conditional utility classes with `cn(...)` from `frontend/src/utils/cn.js`:

## Import Organization

- **Backend:** No package alias; `backend/main.py` prepends `backend/` to `sys.path` (`sys.path.insert(0, str(Path(__file__).resolve().parent))`) so imports resolve directly as `from core.database import get_database` and `from services_py.coding_service import coding_service`.
- **Frontend:** Relative paths only (`../services/api`, `../../utils/cn`). No `@/` path alias is configured in `frontend/vite.config.js`.

## Error Handling

- **API Response Envelope:** Return consistent JSON envelopes `{"success": True, "data": ...}` on success (`backend/routers/coding.py`).
- **HTTP Exceptions:** Raise `fastapi.HTTPException` in routers. Security/auth helpers (`backend/core/security.py`) pass a structured dict detail `detail={"success": False, "message": "..."}`, while domain routers (`backend/routers/coding.py`) catch `ValueError` for 400/404 and unexpected `Exception` for 500:
- **Safe Fail-Closed Guards:** Security and database guards (`validate_database_safety` in `backend/core/database.py`, production `JWT_SECRET` check in `backend/main.py`, `get_frontend_base_url` in `backend/routers/auth.py`) raise `RuntimeError` immediately on invalid configuration.
- **Graceful AI/External Fallbacks:** AI services (`backend/services_py/llm_judge_service.py`) catch provider failures and degrade cleanly to deterministic heuristics (`_fallback_heuristic_eval`) with explicit audit metadata (`evaluation_status="fallback"`, `needs_human_review=True`).
- **Global Axios Interceptors (`frontend/src/services/api.js`):** Centralize HTTP status handling in `API.interceptors.response`. Dispatch custom window events (`auth:unauthorized` on 401, `api:error` with `detail.type` on 403/429/500+/network error) so `AuthContext` and toast listeners react globally.
- **Page & Hook Try/Catch:** Wrap async API calls in `try { setLoading(true); ... } catch (err) { ... } finally { setLoading(false); }`. Extract FastAPI error strings cleanly across string, `{ message }`, and Pydantic validation array `detail[0].msg` formats (`frontend/src/pages/Login.jsx`).
- **React Error Boundary:** Wrap the root app in `<ErrorBoundary>` (`frontend/src/components/ui/ErrorBoundary.jsx`, used in `frontend/src/App.jsx`) to render `<ErrorState />` on uncaught render errors.

## Logging

- **Patterns:** Use bracketed module prefixes in log messages (`[EventBus]`, `[MongoDB]`, `[Security]`, `[InterviewPilot AI]`) across `backend/core/event_bus.py`, `backend/core/database.py`, `backend/routers/auth.py`, and `backend/main.py`.
- **Log Redaction:** `SensitiveQueryFilter` in `backend/main.py` attaches to `logging.getLogger("uvicorn.access")` and redacts `token`, `code`, `ticket`, `state`, and `secret` query parameters to `[REDACTED]`. Never log secrets, raw reset tokens, or PII.

## Comments

- **Backend:** Use triple-quoted module docstrings summarizing stage goals, security invariants, and architecture layers (`backend/services_py/llm_judge_service.py`, `backend/schemas_py/llm_judge_schemas.py`). Use inline comments to explain non-obvious concurrency/security invariants (e.g., Motor event-loop checks in `backend/core/database.py`, `tokenVersion` checks in `backend/core/security.py`).
- **Frontend:** Use JSDoc-style block comments for complex lifecycle helpers (`frontend/src/utils/practiceAttemptManager.js`) and concise inline comments for route groups or theme variable mapping (`frontend/src/App.jsx`, `frontend/src/contexts/ThemeProvider.jsx`).
- **Python:** Use triple-quoted docstrings (`"""..."""`) on service methods, Pydantic models, and security helpers (`is_user_active`, `serialize_doc`, `check_prefilter`).
- **JavaScript:** Occasional JSDoc headers on utility modules (`frontend/src/utils/practiceAttemptManager.js`), not required on React components.

## Function Design

- Keep routers thin (`backend/routers/*.py`): validate inputs/params, extract `current_user["id"]` via `Depends(get_current_user)`, delegate business logic to `services_py/*`, and return `{"success": True, "data": ...}`.
- Convert MongoDB `ObjectId`s and `datetime` objects using `to_object_id(...)` and `serialize_doc(...)` from `backend/core/database.py`.
- Use Pydantic v2 `@field_validator` and `@model_validator(mode="after")` (`backend/schemas_py/llm_judge_schemas.py`) to clamp bounds and enforce invariants on structured outputs.
- Extract stateful page workflows into custom hooks (`frontend/src/hooks/useCodingData.js`, `useDashboardData.js`, `useInterviewData.js`) and isolate HTTP endpoints in `frontend/src/services/*.js`.
- Use `React.forwardRef` with `displayName` on reusable UI form/button primitives (`frontend/src/components/ui/Button.jsx`).
- Route-split pages with `React.lazy(...)` and `<Suspense>` inside `frontend/src/App.jsx`, wrapping authenticated pages in `<ProtectedRoute>`.

## Module Design

- **Backend:** Services either expose `@classmethod` / `@staticmethod` methods on a class and/or export a module-level singleton instance (`coding_service = CodingService()`, `event_bus = EventBus()`, `llm_judge_service = LLMJudgeService()`, `settings = Settings()`).
- **Frontend:**
- **Backend:** No barrel re-exports in `backend/core/`, `backend/routers/`, or `backend/services_py/`; import directly from submodules.
- **Frontend:** `frontend/src/components/ui/index.js` re-exports all UI primitives (`export * from './Button'`, etc.) so pages can import grouped primitives:

<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

## System Overview

```text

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

- **First-Party Proxy Topology:** Both local development (`frontend/vite.config.js`) and production (`vercel.json`, `frontend/vercel.json`) route `/api/*` and `/uploads/*` under the frontend origin to avoid third-party cookie/CORS friction.
- **Fail-Closed Safety Guards:** Test database access enforces strict loopback + `interview_ai_test` checks (`backend/core/database.py`), production startup rejects weak `JWT_SECRET` (`backend/main.py`), and production code execution rejects local runner fallback when Judge0 is unavailable (`backend/services_py/execution_sandbox.py`).
- **Cross-Module Placement Intelligence:** `backend/services_py/remediation_service.py` and `backend/services_py/recommendation_engine.py` aggregate signals across all 7 platform modules (`submissions`, `assessmentattempts`, `placementsimulations`, `interviewsessions`, `resumeanalyses`, `learningprogresses`, `mistakes`) to drive a closed `Diagnose -> Recommend -> Practise -> Measure -> Improve` loop.
- **Durable Idempotency Patterns:** Coding submissions (`submission_claims` + `submissions.idempotencyKey`), mistake ledger mutations (`mistake_effects`), notifications (`notification_deliveries.dedupeKey`), and shadow LLM evaluations (`shadow_evaluation_jobs.simulationId`) use MongoDB unique indexes and atomic `find_one_and_update` claims.

## Layers

- Purpose: Renders responsive UI views, interactive visualizers (3D Three.js, Recharts/Chart.js, Monaco Editor, SQLite playground UI), and manages client auth/theme state.
- Location: `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/layouts/`, `frontend/src/contexts/`
- Contains: React 19 functional components, Tailwind v4 styling with CSS token injection (`frontend/src/theme/tokens.ts`), and custom data hooks (`frontend/src/hooks/`).
- Depends on: `frontend/src/services/api.js` and domain service modules (`frontend/src/services/*.js`).
- Used by: End-user browser sessions.
- Purpose: Handles HTTP/ASGI cross-cutting protections before routing: CORS, request body byte streaming limits (`backend/core/upload_guard.py`), sliding-window rate limiting (`backend/core/rate_limiter.py`), cache-control headers on sensitive paths, and log sanitization (`SensitiveQueryFilter`).
- Location: `backend/main.py`, `backend/core/rate_limiter.py`, `backend/core/upload_guard.py`, `backend/core/security.py`, `backend/core/oauth_security.py`
- Contains: Starlette/ASGI middlewares, FastAPI dependency callables (`get_current_user`, `get_optional_user`, `require_admin_user`, `require_reviewer_or_admin`), and global exception handler.
- Depends on: `backend/core/config.py`, `backend/core/database.py`.
- Used by: All `backend/routers/*.py` endpoints.
- Purpose: Maps REST paths (including legacy and singular/plural route aliases) to domain services and returns standardized `{success, message, data}` JSON envelopes.
- Location: `backend/routers/`
- Contains: 15 router modules exporting 18 `APIRouter` instances mounted in `backend/main.py`.
- Depends on: `backend/core/security.py`, `backend/services_py/*.py`, and (in several routers) directly `backend/core/database.py`.
- Used by: FastAPI app (`backend/main.py`).
- Purpose: Encapsulates domain logic, RAG knowledge retrieval, LLM prompting/judging, sandboxed code execution, ATS parsing, and cross-module telemetry aggregation.
- Location: `backend/services_py/`
- Contains: Classmethod-based static service classes (e.g., `CodingService`, `AssessmentService`, `MistakeService`, `RemediationService`, `RecommendationEngine`, `AITeacherService`) and singleton instances (e.g., `ai_provider`, `quota_manager`, `shadow_job_service`, `human_review_service`, `learning_service`).
- Depends on: `backend/core/database.py`, `backend/core/config.py`, `backend/core/event_bus.py`, `backend/core/rubric_config.py`, `backend/schemas_py/llm_judge_schemas.py`.
- Used by: `backend/routers/*.py` and `backend/services_py/scheduler.py`.
- Purpose: Stores user profiles, learning progress, assessments, coding submissions, mistake ledgers, and job queues in MongoDB; delegates LLM inference to Google Gemini and non-Python code execution to Judge0.
- Location: `backend/core/database.py`, `backend/services_py/ai_provider.py`, `backend/services_py/judge0_service.py`, `backend/services_py/execution_sandbox.py`, `backend/services_py/email_service.py`
- Contains: Motor async MongoDB driver (`AsyncIOMotorClient`), `httpx` async REST clients, SMTP email dispatcher, and OS-isolated local Python runner.

## Data Flow

### Primary Request Path (Authenticated API Call)

### Secondary Flow: Placement Simulation & Async Shadow LLM Evaluation

### Secondary Flow: AI Teacher RAG & Visualization Enrichment

- **Frontend:** `AuthContext` (`frontend/src/contexts/AuthContext.jsx`) stores `token` (backed by `localStorage`) and hydrated `user` profile; `ThemeProvider` (`frontend/src/contexts/ThemeProvider.jsx`) manages `"light" | "dark"` theme and injects CSS custom properties from `frontend/src/theme/tokens.ts`; custom hooks (`frontend/src/hooks/useDashboardData.js`, `useCareerData.js`, etc.) hold module-level TTL caches; cross-cutting notifications (`auth:unauthorized`, `api:error`) travel via browser `CustomEvent`s on `window`.
- **Backend:** Stateless JWT authentication per request validated against MongoDB `users` (`tokenVersion` + active status); multi-process coordination (rate-limit quota for Gemini, shadow jobs, OAuth transactions/tickets, submission claims) is persisted in MongoDB rather than relying solely on process memory.

## Key Abstractions

- Purpose: Group stateless domain operations cleanly without per-request instantiation overhead.
- Examples: `backend/services_py/coding_service.py` (`CodingService`), `backend/services_py/assessment_service.py` (`AssessmentService`), `backend/services_py/mistake_service.py` (`MistakeService`, `MistakeLedgerService`), `backend/services_py/remediation_service.py` (`RemediationService`), `backend/services_py/recommendation_engine.py` (`RecommendationEngine`).
- Pattern: `@classmethod async def method(cls, ...)` fetching `db = get_database()` inside each call.
- Purpose: Guarantee at-most-once side effects and idempotency across retries and concurrent HTTP requests.
- Examples: `submission_claims` + `mistake_effects` in `backend/services_py/coding_service.py:358-660`, `notification_deliveries` in `backend/services_py/scheduler.py` & `notification_service.py`, `shadow_evaluation_jobs` in `backend/services_py/shadow_job_service.py:82-200`, `oauth_transactions`/`oauth_tickets` in `backend/routers/auth.py:718-914`.
- Pattern: MongoDB unique index + atomic `insert_one` / `find_one_and_update` + TTL `expiresAt` cleanup.
- Purpose: Prevent automated tests or local dev runs from mutating indexes or corrupting the development/production database `interview_ai`.
- Examples: `validate_database_safety()`, `verify_or_create_results_unique_index()`, `verify_or_create_oauth_indexes()`, and `ensure_indexes()` in `backend/core/database.py:44-828`.
- Pattern: Automatic index creation is permitted only on local loopback `127.0.0.1:27017` targeting `interview_ai_test`; non-test databases are verified read-only.
- Purpose: Provide consistent, theme-aware UI building blocks across all feature pages.
- Examples: `frontend/src/components/ui/index.js` (`Button`, `Card`, `Modal`, `Drawer`, `Tabs`, `Badge`, `States`, `Toast`, `ErrorBoundary`), `frontend/src/theme/tokens.ts`.
- Pattern: Barrel-exported Radix-inspired Tailwind v4 primitives paired with CSS custom properties applied by `ThemeProvider` (`frontend/src/contexts/ThemeProvider.jsx`).

## Entry Points

- Location: `backend/main.py` (invoked via `uvicorn main:app` per `backend/Procfile`)
- Triggers: HTTP requests on port `5000` (default), FastAPI `lifespan` startup/shutdown hooks.
- Responsibilities: Environment validation, MongoDB ping & index verification, scheduler & shadow worker lifecycle, middleware pipeline, router mounting, `/uploads` static serving.
- Location: `frontend/index.html` -> `frontend/src/main.jsx` -> `frontend/src/App.jsx`
- Triggers: Browser load of `/` or any client-side route rewritten to `/index.html`.
- Responsibilities: Mounts `ThemeProvider` and `AuthProvider`, wraps `BrowserRouter` in `ErrorBoundary` and `ToastProvider`, applies `GlobalLayout` shell, and lazily resolves all route pages.
- Location: `backend/services_py/scheduler.py` (`start_scheduler()`), `backend/services_py/shadow_job_service.py` (`start_worker()`)
- Triggers: FastAPI `lifespan` startup in `backend/main.py:60-67`.
- Responsibilities: Cron-scheduled email/in-app reminders via `AsyncIOScheduler` (offloading synchronous SMTP calls via `asyncio.to_thread`) and polling `shadow_evaluation_jobs` for async LLM judging.

## Architectural Constraints

- **Threading & Concurrency Model:** FastAPI runs on a single-process `asyncio` event loop; blocking synchronous SMTP email dispatch uses `asyncio.to_thread` (`backend/services_py/scheduler.py`), and local Python sandbox execution bounds concurrent subprocesses via `threading.Semaphore(5)` (`backend/services_py/execution_sandbox.py:201`) with Win32 Job Objects / POSIX process groups for isolation.
- **Global Mutable State:**
- **Router Mounting & Route Aliases:** `backend/main.py:222-233` mounts `interview_router` under both `/api/interview` and `/api/interviews`, and `assessment_router` under both `/api/assessment` and `/api/assessments` for frontend backward compatibility.
- **No Circular Imports Detected in Services:** Cross-service imports flow in a directed DAG (e.g., `assessment_service.py` -> `ai_provider.py`, `mistake_service.py`, `execution_sandbox.py`; `remediation_service.py` -> `mistake_service.py`; `recommendation_engine.py` -> `learning_service.py`, `learning_paths_catalog.py`), with `shadow_job_service` imported lazily inside `AssessmentService.complete_simulation` (`backend/services_py/assessment_service.py:1640`).

## Anti-Patterns

### Routers Directly Querying MongoDB Alongside Service Layer

### Duplicate Contexts and Legacy Page Wrappers on Frontend

### Unsubscribed In-Process Event Bus Emissions

### Direct `API` Calls in Pages Bypassing Service/Hook Modules

## Error Handling

- **Backend Global Catch-All:** `global_exception_handler` in `backend/main.py:195-207` logs full tracebacks server-side via `uvicorn.error` and strips exception details in production (`ENV=production`).
- **Backend Validation & Domain Errors:** Routers raise `HTTPException` with `detail={"success": False, "message": "..."}` (`backend/routers/learning.py:43-58`, `backend/core/security.py:38-46`).
- **LLM & External Resilience:** `GeminiProvider.generate()` (`backend/services_py/ai_provider.py:89-135`) retries transient `503` responses, short-circuits `401`/`429`, redacts API keys from logs, and falls back across `GEMINI_MODEL_FALLBACKS`; `AITeacherService` and `llm_judge_service` fall back to deterministic rule-based templates when Gemini is unavailable.
- **Frontend Network & Auth Handling:** `frontend/src/services/api.js:23-65` intercepts `401` (clears token, emits `auth:unauthorized` once via `isUnauthorizedDispatched`), `403`, `429`, `500+`, and network errors (emitting `api:error`), while `frontend/src/components/ui/ErrorBoundary.jsx` catches render crashes.

## Cross-Cutting Concerns

- Backend uses `logging.getLogger("uvicorn.error")` across core/services; `SensitiveQueryFilter` (`backend/main.py:94-115`) redacts `token`, `code`, `ticket`, `state`, and `secret` query parameters from `uvicorn.access` logs.
- Pydantic v2 schemas validate configuration (`backend/core/config.py`) and structured LLM judge outputs (`backend/schemas_py/llm_judge_schemas.py`).
- Binary upload validation (`backend/core/file_security.py`) inspects image magic/pixel integrity via Pillow and PDF structure via `pypdf`, complemented by streaming size guards in `backend/core/upload_guard.py`.
- Router handlers validate request payloads manually (checking `isinstance` / string emptiness on `Dict[str, Any]` payloads in many routes).
- JWT Bearer tokens (`HS256`, 7-day default expiry) validated on every protected request against MongoDB `users` (`backend/core/security.py:70-124`), including `tokenVersion` revocation after password changes/resets.
- Google OAuth 2.0 + OIDC + PKCE uses state/nonce/code_verifier persisted in MongoDB `oauth_transactions`, HttpOnly binding cookie (`ip_oauth_binding`), JWKS ID-token verification, and one-time ticket exchange (`POST /api/auth/google/exchange` requiring `X-OAuth-Exchange` header) in `backend/routers/auth.py:718-914`.
- RBAC roles (`admin`, `reviewer`) are enforced server-side via `require_admin_user` and `require_reviewer_or_admin` (`backend/core/security.py:134-152`) and reflected in UI navigation in `frontend/src/layouts/GlobalLayout.jsx:27-58`.

<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->

## Project Skills

No project skills found. Add skills to any of: `.agents/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->

## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-fast` for a trivial task inline, with no subagents and no PLAN.md
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->

## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
