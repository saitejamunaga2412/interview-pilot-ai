---
phase: 03-runtime-execution-telemetry-reliability
plan: 02
status: complete
branch: phase-1-security-hardening
completed: "2026-12-20"
requirements:
  - FIX-02
  - FIX-03
---

# Plan 03-02 Summary — LLM Judge Token Aggregation & Async Email / Frontend URL Reliability (`FIX-02`, `FIX-03`)

## Tasks Completed

1. **Align LLM Judge `token_usage` aggregation (`FIX-02`)**
   - Updated `SimulationService._execute_shadow_evaluation` in `backend/services_py/assessment_service.py` to read snake_case keys (`prompt_tokens`, `completion_tokens`, `total_tokens`) with camelCase fallback (`promptTokens`, `completionTokens`, `totalTokens`) and sum `estimated_cost_usd` without fabricating zero/empty usage.
   - Added 2 `FIX-02` tests in `backend/tests/test_phase3_reliability_fixes.py` using mocked `LLMJudgeService` responses.
2. **Offload SMTP dispatch via `asyncio.to_thread`, remove `importlib.reload`, and consolidate frontend URL resolution (`FIX-03`)**
   - Added `async def send_email_async(...)` in `backend/services_py/email_service.py` offloading `self.send_email(...)` via `await asyncio.to_thread(...)`, preserving synchronous `EmailService.send_email` for `scheduler.py` callers.
   - Updated all 5 async route callers (`backend/routers/auth.py` lines 244, 433, 564, 656; `backend/routers/misc.py` `POST /api/misc/send-test-email`) to `await email_service.send_email_async(...)` and removed `importlib.reload(services_py.email_service)` from `backend/routers/misc.py`.
   - Consolidated allowlist-validated frontend URL resolution into `Settings.get_frontend_url` in `backend/core/config.py` using in-memory `self.FRONTEND_URL` (zero per-request `.env` disk reads) and preserved `get_frontend_base_url` in `backend/routers/auth.py` as a backward-compatible wrapper.
   - Added 3 `FIX-03` tests in `backend/tests/test_phase3_reliability_fixes.py`.

## Files Created and Modified

- Modified: `backend/services_py/assessment_service.py`
- Modified: `backend/services_py/email_service.py`
- Modified: `backend/routers/auth.py`
- Modified: `backend/routers/misc.py`
- Modified: `backend/core/config.py`
- Modified: `backend/tests/test_phase3_reliability_fixes.py`

## Important Implementation Decisions

- Delegated `send_email_async` to `asyncio.to_thread(self.send_email, ...)` so existing tests that patch `email_service.send_email` continue to intercept async route calls and `scheduler.py` requires no signature changes.
- Preserved `get_frontend_base_url` in `backend/routers/auth.py` for `backend/main.py` and Phase 1 / Stage 6 test compatibility.

## Automated Test Results (`interview_ai_test`, `BypassSandbox: true`, mocked LLM/SMTP/Judge0)

- `backend/tests/test_phase3_reliability_fixes.py` (`FIX-01`, `FIX-02`, `FIX-03`): **8 passed in 0.97s**.
- Existing shadow-mode & password-reset suites (`test_stage8_5_2_shadow_mode.py`, `test_stage8_5_3_async_shadow_queue.py`, `test_stage6_4_5_security_verification.py`, `test_stage6_4_4_password_reset.py -k "not playwright and not diagnostic"`): **48 passed, 2 deselected in 10.75s**.

## Known Limitations and Deviations

- Live Gemini and live SMTP were mocked in automated tests. All changes remain unstaged/uncommitted in the working tree.
- Deviations from approved plan: None.
