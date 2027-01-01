---
phase: 01-security-auth-environment-hardening
plan: 01
status: complete_with_preexisting_test_failures
branch: phase-1-security-hardening
baseline_commit: e3760f4926346e654afdc2693a56014c6caea8bb
plan_head_before: e3760f4926346e654afdc2693a56014c6caea8bb
commits:
  - dc79abe6fd65b5477948fef589b5600fdd8349b1
  - 59b1d65aace979eeb5ed790ceb503c33169533ca
  - cca3722454843fe1115359c346c73324a838c564
completed: "2026-12-19"
requirements:
  - SEC-06
  - SEC-04 (foundation)
  - SEC-05 (foundation)
---

# Plan 01-01 Summary — Canonical Environment Resolver, Startup Guard & Shared Security Helpers

## Commits

| Task | Commit | Message | Files |
|------|--------|---------|-------|
| 1 | `dc79abe` (`dc79abe6fd65b5477948fef589b5600fdd8349b1`) | `feat(01-01): add canonical env resolver and startup guard` | `backend/core/config.py`, `backend/main.py`, `backend/tests/conftest.py`, `backend/tests/test_phase1_security_hardening.py` |
| 2 | `59b1d65` (`59b1d65aace979eeb5ed790ceb503c33169533ca`) | `feat(01-01): add shared proxy_utils and secret_redaction helpers` | `backend/core/proxy_utils.py`, `backend/core/secret_redaction.py`, `backend/tests/test_phase1_security_hardening.py` |
| 3 | `cca3722` (`cca3722454843fe1115359c346c73324a838c564`) | `refactor(01-01): unify canonical_env consumers across core modules` | `backend/core/oauth_security.py`, `backend/routers/auth.py`, `backend/routers/misc.py`, `backend/services_py/execution_sandbox.py`, `backend/tests/test_phase1_security_hardening.py` |

## What Was Delivered

- **Task 1 (`SEC-06` tracer):**
  - Added `CANONICAL_ENV_ALIASES`, `TRUSTED_PROXY_IPS`, `normalize_env`, `resolve_environment_state`, `Settings.canonical_env`, and `validate_startup_config` in `backend/core/config.py`.
  - Wired `validate_startup_config(settings)` in `backend/main.py` `lifespan` and switched CORS + `global_exception_handler` checks to `settings.canonical_env == "production"`.
  - Updated `backend/tests/conftest.py` to set `os.environ["ENV"] = "test"`, `os.environ["ENVIRONMENT"] = "test"`, `settings.ENV = "test"`, and `settings.ENVIRONMENT = ""`.
  - Created `backend/tests/test_phase1_security_hardening.py` with 7 `sec06` tracer tests.
- **Task 2 (`SEC-04` & `SEC-05` foundations):**
  - Added `backend/core/proxy_utils.py` (`parse_trusted_proxy_networks`, `is_trusted_proxy_peer`, `get_client_ip`, `get_forwarded_proto`, `get_forwarded_host`) failing closed on wildcard `*`, untrusted peers, and empty/malformed `X-Forwarded-For` with right-to-left hop-walking.
  - Added `backend/core/secret_redaction.py` (`sanitize_error_message`, `redact_secrets`) scrubbing query params, `Bearer`, headers/assignments (including quoted JSON/dict keys), `AIza...`, `GOCSPX-...`, JWTs, and literal runtime secrets (`GEMINI_API_KEY`, `JUDGE0_API_KEY`, `GOOGLE_CLIENT_SECRET`, `JWT_SECRET`, `SMTP_PASS`).
  - Added 5 unit tests in `backend/tests/test_phase1_security_hardening.py` (`3` `sec04_proxy_utils` + `2` `sec05_redaction`).
- **Task 3 (`SEC-06` consumer unification):**
  - `backend/core/oauth_security.py`: replaced all 5 `settings.ENV.lower() in ("production", "prod")` checks with `settings.canonical_env == "production"` (left `TRUST_PROXY_HEADERS` checks untouched for Plan `01-03`).
  - `backend/routers/auth.py`: switched `get_frontend_base_url` to `is_prod = settings.canonical_env == "production"`.
  - `backend/routers/misc.py`: switched `get_health` to return `"environment": settings.canonical_env`.
  - `backend/services_py/execution_sandbox.py`: updated `is_production_mode()` to consult `settings.canonical_env == "production"` with fail-closed `os.environ` (`ENVIRONMENT`/`ENV`) override compatibility via `normalize_env`.
  - Expanded `backend/tests/test_phase1_security_hardening.py` with 5 additional `sec06` consumer tests.

## Verification Results

All MongoDB-backed tests ran strictly against `127.0.0.1:27017/interview_ai_test` (`MONGO_OK` confirmed pre-flight; `test_db_isolation_safety.py` passed 7/7 including dev DB snapshot integrity).

**Full Task 3 command:**
```text
.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_db_isolation_safety.py backend/tests/test_stage6_4_5_security_verification.py backend/tests/test_stage6_2_oauth_security.py backend/tests/test_stage6_4_first_party_proxy.py backend/tests/test_stage8_4_6_production_isolation.py -v
```
**Result:** **`87 passed, 2 failed, 0 skipped` in `12.32s`** *(not all regression tests passed — 2 pre-existing baseline failures documented below).*

| Test File | Passed | Failed | Skipped |
|-----------|--------|--------|---------|
| `backend/tests/test_phase1_security_hardening.py` | 17 | 0 | 0 |
| `backend/tests/test_db_isolation_safety.py` | 7 | 0 | 0 |
| `backend/tests/test_stage6_2_oauth_security.py` | 19 | 0 | 0 |
| `backend/tests/test_stage6_4_first_party_proxy.py` | 16 | 0 | 0 |
| `backend/tests/test_stage8_4_6_production_isolation.py` | 13 | 0 | 0 |
| `backend/tests/test_stage6_4_5_security_verification.py` | 15 | 2 | 0 |

## Pre-Existing Baseline Failures (Not Task 3 Regressions)

Both failures occur in `backend/tests/test_stage6_4_5_security_verification.py` and are **pre-existing baseline mismatches**, not caused by Plan `01-01`:

1. `test_j_and_k_jwt_session_invalidation_after_reset` — `KeyError: 'resetToken'` at line `426` (`forgot_res.json()["resetToken"]`).
2. `test_m_complete_password_reset_lifecycle` — `KeyError: 'resetToken'` at line `545` (`f_res.json()["resetToken"]`).

- **Evidence:** `git show e3760f4:backend/routers/auth.py | Select-String "resetToken"` returns **0 matches**. Baseline `POST /api/auth/forgot-password` intentionally returns a generic message without exposing raw `resetToken` even when `x-test-mode: true` is sent.
- **Handling:** Per Option 1 decision, neither test was modified and `resetToken` was **not** exposed through `/api/auth/forgot-password`. Update those two legacy tests in a dedicated follow-up (e.g., Phase 5 regression cleanup) to capture the reset token via mocked email dispatch instead of expecting it in the HTTP response.

## Deviations & Notes

- Task 2 made a 1-line enhancement to `_HEADER_OR_ASSIGNMENT_PATTERN` in `backend/core/secret_redaction.py` (`[\"']?` before `\s*[:=]`) so quoted JSON/dict keys are also redacted.
- Task 3 preserved fail-closed `os.environ` override compatibility in `execution_sandbox.is_production_mode()` because `test_stage8_4_6_production_isolation.py:83` sets `os.environ["ENVIRONMENT"] = "production"` directly.
