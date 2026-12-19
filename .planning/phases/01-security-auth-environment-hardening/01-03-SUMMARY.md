---
phase: 01-security-auth-environment-hardening
plan: 03
status: complete_with_preexisting_test_failures
branch: phase-1-security-hardening
plan_head_before: 50887b4
commits:
  - 10f3370
  - bf3f1d2
completed: "2026-12-19"
requirements:
  - SEC-04
---

# Plan 01-03 Summary — Trusted-Proxy CIDR Wiring & `$regex` Hardening

## Commits

| Task | Commit | Message | Files |
|------|--------|---------|-------|
| 1 | `10f3370` | `feat(01-03): wire CIDR-gated proxy_utils across rate limiter, auth, and oauth` | `backend/core/rate_limiter.py`, `backend/routers/auth.py`, `backend/core/oauth_security.py` |
| 2 | `bf3f1d2` | `feat(01-03): escape and bound regex queries and add SEC-04 coverage` | `backend/routers/misc.py`, `backend/routers/projects.py`, `backend/tests/test_phase1_security_hardening.py` |

## What Was Delivered

- **Task 1 (`SEC-04` proxy wiring):**
  - `backend/core/rate_limiter.py`: updated `RateLimiterMiddleware.get_client_ip` to delegate to `core.proxy_utils.get_client_ip(request)`. Preserved `is_authorized_test_bypass` strictly untouched.
  - `backend/routers/auth.py`: updated `forgot_password` to resolve `client_ip = get_client_ip(request)` via `core.proxy_utils`.
  - `backend/core/oauth_security.py`: routed `is_secure_cookie_required` through `get_forwarded_proto(request) == "https"` and `is_cross_site_topology` through `get_forwarded_host(request)`.
- **Task 2 (`SEC-04` `$regex` escaping & bounds):**
  - `backend/routers/misc.py`: added explicit `len > 100` HTTP `400` checks and `re.escape()` on `get_similar_question` (`topic_id`, `clean_tid`) and `search_knowledge` (`q`).
  - `backend/routers/projects.py`: added explicit `len > 100` HTTP `400` check and `re.escape()` on `list_projects` (`status_filter`).
  - `backend/tests/test_phase1_security_hardening.py`: added 3 `sec04_*` integration tests (untrusted spoofed headers ignored by `RateLimiterMiddleware`/`oauth_security`, CIDR adjacent `10.0.1.1` rejection, `forgot-password` smoke check, 100/101 char bounds + regex metacharacters/UTF-8 across `misc` and `projects`).

## Verification Results

- Task 1 (`test_rate_limiter_security.py`, `test_stage6_2_oauth_security.py`, `test_stage6_4_first_party_proxy.py`): **`43 passed` in `7.96s`**
- Task 2 initial 3-suite run (`test_phase1_security_hardening.py`, `test_rate_limiter_security.py`, `test_stage6_4_5_security_verification.py`): `49 passed, 3 failed` (1 typo using reserved `.test` TLD in the new `forgot-password` smoke test, fixed to `.io`; plus the 2 pre-existing `resetToken` baseline failures in `test_stage6_4_5_security_verification.py`).
- Task 2 re-run after fix (`test_phase1_security_hardening.py`, `test_rate_limiter_security.py`): **`35 passed` in `3.35s`**
