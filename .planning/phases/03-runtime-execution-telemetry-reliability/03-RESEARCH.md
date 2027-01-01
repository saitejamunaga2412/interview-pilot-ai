---
phase: 03-runtime-execution-telemetry-reliability
type: research
completed: "2026-12-20"
requirements:
  - FIX-01
  - FIX-02
  - FIX-03
  - FIX-04
---

# Phase 3 Research — Runtime Execution, Telemetry & Reliability Fixes

## 1. Upstream Phase & Dependency Context

- **Roadmap Dependencies:** Phase 3 depends on Phase 1 (`SEC-01..06`) and Phase 2 (`FILE-01..03`).
- **Current Upstream Status (Not Bypassed):**
  - Phase 1 `01-UAT.md` Test 7 (`SEC-02`) remains pending.
  - Phase 2 `02-VERIFICATION.md` has `status: human_needed` (`init.verify-work 2` reports `ready_to_transition: false`).
  - Phase 3 planning is prepared without modifying `ROADMAP.md`, `.env`, previous summaries, or UAT documents, and without executing Phase 3 tasks.

## 2. Requirement-by-Requirement Codebase Findings

### `FIX-01` — Simulation Code Execution (`execution_sandbox.py`, `assessment_service.py`, `judge0_service.py`)

- **Current State:**
  - `ExecutionSandbox.execute_simulation_code` (`backend/services_py/execution_sandbox.py:210-404`) probes Judge0 `/about` in production and still returns `isUnavailable: True`, returns `isUnavailable: True` for non-Python (`language_id != 71`), and falls back to `subprocess.Popen(...)` on the application host for Python (`language_id == 71`) in dev/test mode.
  - `evaluate_simulation_code` (`backend/services_py/assessment_service.py:615-624`) wraps `ExecutionSandbox.execute_simulation_code` synchronously and is called from two `async def` methods (`submit_round` at line `1186` and `complete_simulation` at line `1487`).
  - `judge0_service` (`backend/services_py/judge0_service.py:106`) already provides `async def execute(self, source_code: str, language: str, stdin: str = "")`.
- **Target Fix:**
  - Remove unsafe host `subprocess.Popen` execution of arbitrary untrusted student code.
  - Convert `ExecutionSandbox.execute_simulation_code` and `evaluate_simulation_code` to `async def` so callers `await` `judge0_service.execute(...)` cleanly without `asyncio.run` or event-loop workarounds.
  - When Judge0 is unconfigured, disabled, or fails, return structured `status: "Execution Unavailable"`, `isUnavailable: True`, `passedCount: 0`, `score: 0` (never fake passing results).
  - Preserve deterministic educational simulations (such as SQL/DSA visualizations or non-arbitrary rubric evaluations) that do not execute arbitrary user code.

### `FIX-02` — LLM Judge Token Aggregation (`assessment_service.py`, `llm_judge_service.py`)

- **Current State:**
  - `LLMJudgeService` (`backend/services_py/llm_judge_service.py:402-422`) emits `token_usage` with snake_case keys (`prompt_tokens`, `completion_tokens`, `total_tokens`).
  - `assessment_service.py` (`lines 1318-1320`) reads camelCase keys (`promptTokens`, `completionTokens`, `totalTokens`), causing persisted shadow evaluation token counts and estimated costs to record `0`.
- **Target Fix:**
  - Read snake_case keys (`prompt_tokens`, `completion_tokens`, `total_tokens`) with camelCase fallback (`promptTokens`, `completionTokens`, `totalTokens`) so both current `LLMJudgeService` outputs and any legacy camelCase payloads aggregate accurately.

### `FIX-03` — Async SMTP Dispatch, `importlib.reload`, & Frontend URL Resolution (`email_service.py`, `misc.py`, `config.py`, `auth.py`, `scheduler.py`)

- **Current State:**
  - `EmailService.send_email` (`backend/services_py/email_service.py:52`) performs blocking `smtplib.SMTP(..., timeout=15.0)` I/O directly in async FastAPI handlers (`backend/routers/auth.py` lines `244`, `433`, `564`, `656` and `backend/routers/misc.py:78`).
  - `POST /api/misc/send-test-email` (`backend/routers/misc.py:46-59`) invokes `importlib.reload(services_py.email_service)` on every call.
  - `Settings.get_frontend_url` (`backend/core/config.py:172-189`) reads `BASE_DIR / ".env"` from disk via `dotenv_values` on every invocation (called in `misc.py:59` and 5 places in `scheduler.py`) and bypasses the strict allowlist validation present in `get_frontend_base_url` (`backend/routers/auth.py`).
- **Target Fix:**
  - Add `async def send_email_async(...)` wrapping `self.send_email(...)` with `await asyncio.to_thread(...)` so async route handlers preserve exact delivery/error return semantics without blocking the event loop.
  - Remove `importlib.reload(services_py.email_service)` from `POST /api/misc/send-test-email`.
  - Consolidate frontend URL resolution in `Settings.get_frontend_url` (and `get_frontend_base_url`) using cached `Settings` / `FRONTEND_URL` values with explicit allowlist validation and zero per-request `.env` disk reads.

### `FIX-04` — React State Avatar Fallback (`ProfileHeader.jsx`)

- **Current State:**
  - `frontend/src/components/profile/ProfileHeader.jsx:19-31` handles image load errors via `e.target.parentNode.innerHTML = "<span className='text-3xl text-indigo-300'>👤</span>";`, mutating React-managed DOM and using invalid `className` in raw HTML.
- **Target Fix:**
  - Replace `innerHTML` mutation with React state (`imgError` reset via `useEffect` whenever `profilePhotoUrl` changes), rendering `<FiUser className="w-12 h-12 text-indigo-300" />` cleanly while preserving `useAuthenticatedMediaUrl(user?.profilePhoto)` from Phase 2.
