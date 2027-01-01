---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# Coding Conventions

**Analysis Date:** 2026-12-17

## Naming Patterns

**Files:**
- **Backend Python modules:** Use `snake_case.py` across `backend/core/`, `backend/routers/`, `backend/services_py/`, `backend/schemas_py/`, and `backend/scripts/` (e.g., `backend/services_py/coding_service.py`, `backend/core/rate_limiter.py`, `backend/schemas_py/llm_judge_schemas.py`).
- **Frontend React components & pages:** Use `PascalCase.jsx` for page components and UI components (`frontend/src/pages/Login.jsx`, `frontend/src/components/ui/Button.jsx`, `frontend/src/layouts/ProtectedRoute.jsx`).
- **Frontend hooks:** Use `camelCase` with a `use` prefix (`frontend/src/hooks/useAuth.js`, `frontend/src/hooks/useCodingData.js`, `frontend/src/hooks/useToast.js`).
- **Frontend services, utilities, constants:** Use `camelCase.js` (`frontend/src/services/codingService.js`, `frontend/src/utils/practiceAttemptManager.js`, `frontend/src/constants/dashboardConstants.js`).
- **Frontend design tokens:** Exception uses TypeScript (`frontend/src/theme/tokens.ts`), while the rest of `frontend/src/` uses `.js` and `.jsx`.

**Functions & Methods:**
- **Python:** Use `snake_case` for functions, async methods, and FastAPI route handlers (`create_access_token`, `get_current_user`, `get_pattern_details`, `check_prefilter`). Prefix internal/private helpers with a single underscore (`_find_problem`, `_evaluate_test_cases`, `_cache_key`).
- **JavaScript / React:** Use `camelCase` for functions, event handlers, and service methods (`handleLogin`, `handleRunCode`, `getPatterns`, `calculateStatistics`), and `PascalCase` for React function components (`function App()`, `export default function Login()`).

**Variables & Constants:**
- **Python:** Use `snake_case` for local variables and parameters (`user_id`, `problem_id`, `payload_copy`), and `UPPER_SNAKE_CASE` for module-level constants and Pydantic settings (`TEST_DB_NAME`, `RUBRIC_VERSION`, `VISUALIZATION_TEMPLATES`, `Settings.JWT_SECRET`).
- **JavaScript:** Use `camelCase` for state/local variables (`activeProblem`, `authLoading`), and `UPPER_SNAKE_CASE` for module constants (`API_BASE`, `ATTEMPT_PREFIX`).
- **Database / JSON Keys:** MongoDB documents and API JSON payloads use `camelCase` keys (`userId`, `problemId`, `idempotencyKey`, `createdAt`, `tokenVersion`), while LLM-as-a-Judge Pydantic v2 schemas (`backend/schemas_py/llm_judge_schemas.py`) use `snake_case` fields (`overall_score`, `dimension_scores`, `needs_human_review`).

**Types & Classes:**
- **Python:** Use `PascalCase` for classes, Pydantic models, middleware, and services (`CodingService`, `LLMJudgeService`, `LLMJudgeEvaluation`, `DimensionScore`, `SensitiveQueryFilter`, `EventBus`).
- **Python Typing:** Annotate service and router signatures using `typing` primitives (`Dict[str, Any]`, `List[Dict[str, Any]]`, `Optional[str]`, `Union[Dict, List, Any]`).
- **Frontend:** Prop types and TypeScript interfaces are not enforced in `.jsx` files; only `frontend/src/theme/tokens.ts` is TypeScript.

## Code Style

**Formatting:**
- **Status:** No automated formatter configuration (`.prettierrc*`, `biome.json`, `black`, or `pyproject.toml`) is present in the repository.
- **Python:** Follow 4-space indentation, double quotes for strings, and blank lines separating top-level functions/classes (e.g., `backend/core/security.py`, `backend/schemas_py/llm_judge_schemas.py`).
- **JavaScript / JSX:** Follow 2-space indentation, semicolons at statement ends, and mixed single/double quotes (prefer single quotes in UI primitives like `frontend/src/components/ui/Button.jsx` and double quotes in pages/contexts like `frontend/src/App.jsx` and `frontend/src/contexts/AuthContext.jsx`).

**Linting:**
- **Status:** No ESLint (`.eslintrc*`, `eslint.config.*`), Ruff, or Flake8 config files are configured.
- **Custom Style Audit:** `backend/scripts/audit_frontend_styles.py` scans `frontend/src/` for raw hex colors, ad-hoc `<button>` implementations, and ad-hoc `<div className="...bg-surface...">` card wrappers to encourage design token and UI primitive reuse (`frontend/src/theme/tokens.ts`, `frontend/src/components/ui/`).
- **Tailwind CSS v4 Styling:** Define semantic theme variables in `frontend/src/theme/tokens.ts` (`lightTokens`, `darkTokens`) and map them inside `@theme` in `frontend/src/index.css`. Merge conditional utility classes with `cn(...)` from `frontend/src/utils/cn.js`:
  ```javascript
  import { cn } from '../../utils/cn';
  // frontend/src/components/ui/Button.jsx
  className={cn(baseStyles, variants[variant], sizes[size], className)}
  ```

## Import Organization

**Python Order (e.g., `backend/main.py`, `backend/services_py/llm_judge_service.py`, `backend/routers/coding.py`):**
1. Standard library imports (`os`, `sys`, `json`, `logging`, `datetime`, `typing`, `pathlib`)
2. Third-party packages (`fastapi`, `pydantic`, `bson`, `motor`, `pymongo`, `httpx`, `jwt`, `bcrypt`)
3. Local absolute imports from `backend/` root (`core.*`, `schemas_py.*`, `services_py.*`, `routers.*`) or relative intra-package imports (`from .config import settings`, `from .judge0_service import judge0_service`)

**JavaScript / JSX Order (e.g., `frontend/src/App.jsx`, `frontend/src/pages/Login.jsx`):**
1. React core and router imports (`react`, `react-router-dom`)
2. Third-party UI/icon libraries (`lucide-react`, `framer-motion`, `axios`)
3. Local services, hooks, contexts, UI primitives (`../services/api`, `../hooks/useAuth`, `../components/ui`)
4. Local static assets and CSS (`../assets/...`, `./index.css`)

**Path Aliases:**
- **Backend:** No package alias; `backend/main.py` prepends `backend/` to `sys.path` (`sys.path.insert(0, str(Path(__file__).resolve().parent))`) so imports resolve directly as `from core.database import get_database` and `from services_py.coding_service import coding_service`.
- **Frontend:** Relative paths only (`../services/api`, `../../utils/cn`). No `@/` path alias is configured in `frontend/vite.config.js`.

## Error Handling

**Backend API & Service Patterns:**
- **API Response Envelope:** Return consistent JSON envelopes `{"success": True, "data": ...}` on success (`backend/routers/coding.py`).
- **HTTP Exceptions:** Raise `fastapi.HTTPException` in routers. Security/auth helpers (`backend/core/security.py`) pass a structured dict detail `detail={"success": False, "message": "..."}`, while domain routers (`backend/routers/coding.py`) catch `ValueError` for 400/404 and unexpected `Exception` for 500:
  ```python
  try:
      details = await coding_service.get_pattern_details(pattern_id, user_id)
      return {"success": True, "data": details}
  except ValueError as e:
      raise HTTPException(status_code=404, detail=str(e))
  ```
- **Safe Fail-Closed Guards:** Security and database guards (`validate_database_safety` in `backend/core/database.py`, production `JWT_SECRET` check in `backend/main.py`, `get_frontend_base_url` in `backend/routers/auth.py`) raise `RuntimeError` immediately on invalid configuration.
- **Graceful AI/External Fallbacks:** AI services (`backend/services_py/llm_judge_service.py`) catch provider failures and degrade cleanly to deterministic heuristics (`_fallback_heuristic_eval`) with explicit audit metadata (`evaluation_status="fallback"`, `needs_human_review=True`).

**Frontend API & UI Patterns:**
- **Global Axios Interceptors (`frontend/src/services/api.js`):** Centralize HTTP status handling in `API.interceptors.response`. Dispatch custom window events (`auth:unauthorized` on 401, `api:error` with `detail.type` on 403/429/500+/network error) so `AuthContext` and toast listeners react globally.
- **Page & Hook Try/Catch:** Wrap async API calls in `try { setLoading(true); ... } catch (err) { ... } finally { setLoading(false); }`. Extract FastAPI error strings cleanly across string, `{ message }`, and Pydantic validation array `detail[0].msg` formats (`frontend/src/pages/Login.jsx`).
- **React Error Boundary:** Wrap the root app in `<ErrorBoundary>` (`frontend/src/components/ui/ErrorBoundary.jsx`, used in `frontend/src/App.jsx`) to render `<ErrorState />` on uncaught render errors.

## Logging

**Backend Framework:** Standard library `logging` wired to Uvicorn's logger:
```python
import logging
logger = logging.getLogger("uvicorn.error")
```
- **Patterns:** Use bracketed module prefixes in log messages (`[EventBus]`, `[MongoDB]`, `[Security]`, `[InterviewPilot AI]`) across `backend/core/event_bus.py`, `backend/core/database.py`, `backend/routers/auth.py`, and `backend/main.py`.
- **Log Redaction:** `SensitiveQueryFilter` in `backend/main.py` attaches to `logging.getLogger("uvicorn.access")` and redacts `token`, `code`, `ticket`, `state`, and `secret` query parameters to `[REDACTED]`. Never log secrets, raw reset tokens, or PII.

**Frontend Framework:** Browser `console.warn` / `console.error` in interceptors, error boundaries, and storage fallbacks (`frontend/src/services/api.js`, `frontend/src/contexts/AuthContext.jsx`, `frontend/src/utils/practiceAttemptManager.js`).

## Comments

**When to Comment:**
- **Backend:** Use triple-quoted module docstrings summarizing stage goals, security invariants, and architecture layers (`backend/services_py/llm_judge_service.py`, `backend/schemas_py/llm_judge_schemas.py`). Use inline comments to explain non-obvious concurrency/security invariants (e.g., Motor event-loop checks in `backend/core/database.py`, `tokenVersion` checks in `backend/core/security.py`).
- **Frontend:** Use JSDoc-style block comments for complex lifecycle helpers (`frontend/src/utils/practiceAttemptManager.js`) and concise inline comments for route groups or theme variable mapping (`frontend/src/App.jsx`, `frontend/src/contexts/ThemeProvider.jsx`).

**JSDoc/Docstrings:**
- **Python:** Use triple-quoted docstrings (`"""..."""`) on service methods, Pydantic models, and security helpers (`is_user_active`, `serialize_doc`, `check_prefilter`).
- **JavaScript:** Occasional JSDoc headers on utility modules (`frontend/src/utils/practiceAttemptManager.js`), not required on React components.

## Function Design

**Backend:**
- Keep routers thin (`backend/routers/*.py`): validate inputs/params, extract `current_user["id"]` via `Depends(get_current_user)`, delegate business logic to `services_py/*`, and return `{"success": True, "data": ...}`.
- Convert MongoDB `ObjectId`s and `datetime` objects using `to_object_id(...)` and `serialize_doc(...)` from `backend/core/database.py`.
- Use Pydantic v2 `@field_validator` and `@model_validator(mode="after")` (`backend/schemas_py/llm_judge_schemas.py`) to clamp bounds and enforce invariants on structured outputs.

**Frontend:**
- Extract stateful page workflows into custom hooks (`frontend/src/hooks/useCodingData.js`, `useDashboardData.js`, `useInterviewData.js`) and isolate HTTP endpoints in `frontend/src/services/*.js`.
- Use `React.forwardRef` with `displayName` on reusable UI form/button primitives (`frontend/src/components/ui/Button.jsx`).
- Route-split pages with `React.lazy(...)` and `<Suspense>` inside `frontend/src/App.jsx`, wrapping authenticated pages in `<ProtectedRoute>`.

## Module Design

**Exports:**
- **Backend:** Services either expose `@classmethod` / `@staticmethod` methods on a class and/or export a module-level singleton instance (`coding_service = CodingService()`, `event_bus = EventBus()`, `llm_judge_service = LLMJudgeService()`, `settings = Settings()`).
- **Frontend:**
  - Pages, layouts, and API client (`frontend/src/services/api.js`) use `export default`.
  - Feature services (`frontend/src/services/codingService.js`), hooks (`frontend/src/hooks/useCodingData.js`), contexts (`AuthContext.jsx`, `ThemeProvider.jsx`), and UI primitives (`Button.jsx`, `Toast.jsx`) use named exports (`export const ...`, `export function ...`).

**Barrel Files:**
- **Backend:** No barrel re-exports in `backend/core/`, `backend/routers/`, or `backend/services_py/`; import directly from submodules.
- **Frontend:** `frontend/src/components/ui/index.js` re-exports all UI primitives (`export * from './Button'`, etc.) so pages can import grouped primitives:
  ```javascript
  import { Button, Input, Card, Toast } from "../components/ui";
  ```

---

*Convention analysis: 2026-12-17*
