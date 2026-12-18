---
phase: "1"
slug: "security-auth-environment-hardening"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-17"
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | `pytest 9.2.0` + `pytest-asyncio 1.4.1.post1` |
| **Config file** | `backend/pytest.ini` (`asyncio_mode = auto`, `testpaths = tests`) |
| **Pre-flight DB check** | `.venv/Scripts/python.exe -c "import socket; s=socket.create_connection(('127.0.0.1', 27017), timeout=2); s.close()"` *(before `interview_ai_test` integration tests)* |
| **Quick run command** | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py -q` *(from repo root)* |
| **Full suite command** | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_coding_run_submit_contracts.py backend/tests/test_ai_learning_tutor_contracts.py backend/tests/test_rate_limiter_security.py backend/tests/test_db_isolation_safety.py backend/tests/test_stage6_1_oauth_hardening.py backend/tests/test_stage6_2_oauth_security.py backend/tests/test_stage6_4_4_password_reset.py backend/tests/test_stage6_4_5_security_verification.py backend/tests/test_stage6_4_first_party_proxy.py backend/tests/test_stage4_dsa_repair.py backend/tests/test_company_preparation_redesign.py backend/tests/test_stage8_3_7_2_integrity_remediation.py backend/tests/test_stage8_3_9_1_2_provenance_and_exact_guard.py backend/tests/test_stage8_5_2_shadow_mode.py backend/tests/test_submission_concurrency_and_integrity.py -q` *(with `mongod` on `127.0.0.1:27017`)* |
| **Frontend build check** | `node frontend/node_modules/vite/bin/vite.js build frontend` *(from repo root)* |
| **Estimated runtime** | ~15–30 seconds (Phase 1 targeted suites) |

---

## Sampling Rate

- **After every task commit:** Run `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py -q` (plus `node frontend/node_modules/vite/bin/vite.js build frontend` on frontend edits)
- **After every plan wave:** Run `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_coding_run_submit_contracts.py backend/tests/test_ai_learning_tutor_contracts.py backend/tests/test_rate_limiter_security.py backend/tests/test_db_isolation_safety.py backend/tests/test_stage6_4_5_security_verification.py backend/tests/test_stage4_dsa_repair.py backend/tests/test_company_preparation_redesign.py -q`
- **Before `/gsd-verify-work`:** All Phase 1 + security/contract regression suites green under `127.0.0.1:27017/interview_ai_test` + clean frontend production build
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 1-01-01 | 01-01 | 1 | SEC-06 | T-01-01, T-01-02 | `canonical_env` normalizes `{dev, development, test, staging, prod, production}`, fails startup on conflicting explicit `ENV` vs `ENVIRONMENT`, rejects weak production `JWT_SECRET`, preserves dev & `interview_ai_test` | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py -k "sec06" -v` | ❌ W0 | ⬜ pending |
| 1-01-02 | 01-01 | 1 | SEC-04, SEC-05 | T-01-03 | `proxy_utils` CIDR allowlist rejects `*` and walks XFF right-to-left; `secret_redaction` scrubs API keys/OAuth/JWT/Bearer/runtime secrets | unit | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py -k "sec06 or proxy_utils or redaction" -v` | ❌ W0 | ⬜ pending |
| 1-01-03 | 01-01 | 1 | SEC-06 | T-01-01 | `oauth_security`, `auth.get_frontend_base_url`, `misc.get_health`, and `execution_sandbox.is_production_mode` honor `settings.canonical_env` | unit + regression | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_db_isolation_safety.py backend/tests/test_stage6_4_5_security_verification.py -q` | ✅ | ⬜ pending |
| 1-02-01 | 01-02 | 2 | SEC-01, SEC-03 | T-01-04, T-01-05 | Client `status` rejected (400); 64KB code / 16KB stdin / language allowlist `{71,63,74,62,54,50}` enforced; Judge0 limits attached; `MOCK_JUDGE0=true` blocked in production; `/execute` & `/hint` require `get_current_user` | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_coding_run_submit_contracts.py -q` | ✅ | ⬜ pending |
| 1-02-02 | 01-02 | 2 | SEC-03 | T-01-06, T-01-07 | AI chat/status & mentor routes require `get_current_user`; `pending_chat_owners` enforces `userId`; `RateLimiterMiddleware` normalizes singular/plural aliases and applies `45 req/min` tier | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_ai_learning_tutor_contracts.py backend/tests/test_rate_limiter_security.py -q` | ✅ | ⬜ pending |
| 1-02-03 | 01-02 | 2 | SEC-01, SEC-03 | T-01-04, T-01-06 | Legacy DSA/Company/Remediation tests aligned (auth + 401 on `mentor-chat`); idempotency, concurrency, `MOCK_JUDGE0` prod guard, 45 rpm boundary, empty `currentMessage`, and `GlobalAITutor` absence verified | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_stage4_dsa_repair.py backend/tests/test_company_preparation_redesign.py backend/tests/test_stage8_3_7_2_integrity_remediation.py backend/tests/test_coding_run_submit_contracts.py backend/tests/test_ai_learning_tutor_contracts.py backend/tests/test_rate_limiter_security.py -q` | ❌ W0 | ⬜ pending |
| 1-03-01 | 01-03 | 3 | SEC-04 | T-01-08 | `RateLimiterMiddleware`, `forgot-password`, and `oauth_security` use `proxy_utils` CIDR allowlist + right-to-left XFF hop-walking | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_rate_limiter_security.py backend/tests/test_stage6_4_5_security_verification.py -q` | ✅ | ⬜ pending |
| 1-03-02 | 01-03 | 3 | SEC-04 | T-01-08, T-01-09 | `misc` & `projects` `$regex` escaped + `> 100` chars returns HTTP 400; `sec04` XFF/CIDR/regex unit & integration tests pass | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_rate_limiter_security.py backend/tests/test_stage6_4_5_security_verification.py -q` | ❌ W0 | ⬜ pending |
| 1-04-01 | 01-04 | 4 | SEC-05 | T-01-10, T-01-11 | Gemini requests use `x-goog-api-key` header (no `?key=` URL); `redact_secrets` scrubs AI/assessment/main exception logs | unit | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_stage8_5_2_shadow_mode.py -q` | ✅ | ⬜ pending |
| 1-04-02 | 01-04 | 4 | SEC-05 | T-01-10, T-01-11 | `judge0_service`, `oauth_service`, and `execution_sandbox` scrub errors via `redact_secrets`; `sec05` unit/integration tests pass | unit + integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_stage8_5_2_shadow_mode.py -q` | ❌ W0 | ⬜ pending |
| 1-05-01 | 01-05 | 5 | SEC-02 | T-01-12 | `POST /api/auth/logout` requires JWT, increments `tokenVersion` in MongoDB, and invalidates prior JWTs (including concurrent logout/requests) with 401 | integration | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py -k "sec02" -v` | ❌ W0 | ⬜ pending |
| 1-05-02 | 01-05 | 5 | SEC-02 | T-01-13 | Frontend `AuthContext.logout()` invokes `POST /api/auth/logout` best-effort, clears token, all matching non-namespaced local drafts (`coding:draft:*`/`interview:draft:*`/`interview:completed:*`, intentional shared-browser privacy tradeoff), & `useDashboardData` cache in `finally` (preserving `theme`), exempts `/auth/logout` from 401 loop, and builds cleanly | build + manual browser | `node frontend/node_modules/vite/bin/vite.js build frontend` | ✅ | ⬜ pending |
| 1-05-03 | 01-05 | 5 | SEC-01..SEC-06 | T-01-01..T-01-13 | Pre-flight `127.0.0.1:27017` check + full Phase 1 per-phase security, contract, and isolation verification gate under `127.0.0.1:27017/interview_ai_test` | unit + integration + regression | `.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase1_security_hardening.py backend/tests/test_coding_run_submit_contracts.py backend/tests/test_ai_learning_tutor_contracts.py backend/tests/test_rate_limiter_security.py backend/tests/test_db_isolation_safety.py backend/tests/test_stage6_1_oauth_hardening.py backend/tests/test_stage6_2_oauth_security.py backend/tests/test_stage6_4_4_password_reset.py backend/tests/test_stage6_4_5_security_verification.py backend/tests/test_stage6_4_first_party_proxy.py backend/tests/test_stage4_dsa_repair.py backend/tests/test_company_preparation_redesign.py backend/tests/test_stage8_3_7_2_integrity_remediation.py backend/tests/test_stage8_3_9_1_2_provenance_and_exact_guard.py backend/tests/test_stage8_5_2_shadow_mode.py backend/tests/test_submission_concurrency_and_integrity.py -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/test_phase1_security_hardening.py` — unit & integration tests covering `SEC-01`..`SEC-06` against `interview_ai_test` with mocked Gemini/Judge0/SMTP
- [ ] Update `backend/tests/test_stage4_dsa_repair.py` (`test_code_execution_api_endpoint(client, user_tokens)` at lines 236 & 252, and `test_submission_and_user_isolation` at lines 268–305) to align with `SEC-01` and `SEC-03`
- [ ] Update `backend/tests/test_company_preparation_redesign.py` (lines 436–440) to assert `401` for unauthenticated `/api/company/mentor-chat` (`SEC-03`)
- [ ] Update `backend/tests/test_stage8_3_7_2_integrity_remediation.py` (`test_21_company_mentor_chat_contract` to send authenticated `user_tokens["token_a"]` and add `test_22_company_mentor_chat_requires_auth` asserting `401`, `SEC-03`)

---

## Manual-Only Verifications

- **Local MongoDB (`127.0.0.1:27017`):** Pre-flight check `.venv/Scripts/python.exe -c "import socket; s=socket.create_connection(('127.0.0.1', 27017), timeout=2); s.close()"` must succeed before running `interview_ai_test` integration suites.
- **Browser/DevTools Logout Check (`01-05` Task 2, `GEMINI.md`):** In browser DevTools (Network + Application tabs), verify clicking Logout sends `POST /api/auth/logout`, clears `localStorage.token` and cached dashboard state, redirects to `/login`, and still clears local state when `/api/auth/logout` fails offline or returns `401`.

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
