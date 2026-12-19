# Phase 1 External API Coverage Matrix

**Phase:** `01-security-auth-environment-hardening`
**Branch / Range Reviewed:** `phase-1-security-hardening` (`e3760f4..790dc20`)
**Scope:** Security, authentication, and environment hardening only (`SEC-01`–`SEC-06`). No new external API products or live integrations were introduced, and no live external API calls were made during automated verification.
**API Coverage Gate:** Remains enabled (`workflow.api_coverage_gate: true`).

---

## Coverage Matrix

| Capability | Decision | Reason |
|---|---|---|
| Gemini REST API — `generateContent` (`GeminiProvider`) | INTEGRATE | Existing integration hardened in Phase 1 (`01-04`): moved key from URL `?key=` to `x-goog-api-key` header and applied `redact_secrets` to error/warning logs. |
| Gemini REST API — LLM-as-a-Judge (`LLMJudgeService.evaluate_round`) | INTEGRATE | Existing integration hardened in Phase 1 (`01-04`): moved key to `x-goog-api-key` header, tightened key check (`len < 10` fails closed), and scrubbed error logs. |
| Gemini REST API — Assessment error sanitization (`assessment_service`) | INTEGRATE | Security-only credential redaction refactor in Phase 1 (`01-04`): delegates `sanitize_error_message` to shared `core.secret_redaction` without altering upstream call shape. |
| Gemini REST API — AI Teacher & Company Mentor routes | INTEGRATE | Security-only hardening in Phase 1 (`01-02`): enforced `Depends(get_current_user)`, per-user chat ownership, and 45/60 rpm rate-limit tiers. |
| Gemini REST API — Global AI Tutor chatbot UI (`GlobalAITutor`) | OPT-OUT | Intentionally removed student-facing chatbot UI; must remain unmounted (verified by `test_sec03_global_ai_tutor_chatbot_remains_unmounted`). |
| Gemini REST API — Streaming, embeddings, fine-tuning, function calling | OPT-OUT | Not used by existing Phase 1 endpoints and out of scope for this security hardening milestone. |
| Judge0 API — Code execution submit & polling (`Judge0Service`) | INTEGRATE | Existing integration hardened in Phase 1 (`01-02`, `01-04`): added 64 KB/16 KB limits, language allowlist, CPU/wall/memory limits, prod `MOCK_JUDGE0` guard, and `redact_secrets`. |
| Judge0 API — Production fallback guard (`ExecutionSandbox`) | INTEGRATE | Security-only hardening in Phase 1 (`01-01`, `01-04`): unified `canonical_env` production check and scrubbed `stderr` exception strings; fails closed in production. |
| Judge0 API — Languages outside `{71, 63, 74, 62, 54, 50}` | OPT-OUT | Explicitly rejected for security by `ALLOWED_LANGUAGE_IDS` and `validate_coding_payload` to prevent arbitrary unapproved runtime dispatch. |
| Judge0 API — Batch submissions, webhooks, custom compiler flags | OPT-OUT | Not used by the existing coding execution workflow and out of scope for this hardening milestone. |
| Google OAuth 2.0 / OIDC — Cookie security, CSRF & proxy headers | INTEGRATE | Security-only hardening in Phase 1 (`01-01`, `01-03`): unified `canonical_env` checks and CIDR-gated `x-forwarded-proto` / `x-forwarded-host` via `core.proxy_utils`. |
| Google OAuth 2.0 / OIDC — Compensation & JWT error logging (`OAuthService`) | INTEGRATE | Credential redaction only in Phase 1 (`01-04`): wrapped exception logs with `redact_secrets` without changing the OAuth protocol flow. |
| Google OAuth 2.0 / OIDC — Upstream token exchange, JWKS & scopes | OPT-OUT | Upstream Google OAuth HTTP protocol flow was untouched in Phase 1; live sign-in smoke testing is scheduled under Phase 6 (`DEP-03`). |
| SMTP — Forgot-password IP limiting & reset URL env guard | INTEGRATE | Security-only hardening in Phase 1 (`01-01`, `01-03`): switched IP resolution to CIDR-gated `get_client_ip` and `get_frontend_base_url` to `canonical_env`. |
| SMTP — Credential redaction (`SMTP_PASS` in `secret_redaction`) | INTEGRATE | Credential redaction only in Phase 1 (`01-01`, `01-04`): added `SMTP_PASS` to `_RUNTIME_SECRET_KEYS` and wired `redact_secrets` in global exception handler. |
| SMTP — Outbound transport, templates & scheduler | OPT-OUT | `email_service.py` and `notification_service.py` had zero changes in Phase 1 (`e3760f4..790dc20`); live SMTP delivery belongs to Phase 6 (`DEP-03`). |

---

## Traceability & Verification Details

| External Service | Capability | Change Type | Source File(s) | Plan / Commit Reference | Automated Test Coverage (`interview_ai_test`) | Live / Manual Verification |
|---|---|---|---|---|---|---|
| **Gemini REST API** | `generateContent` (`GeminiProvider`) | Auth transport change + credential redaction | `backend/services_py/ai_provider.py`, `backend/core/secret_redaction.py` | `01-01` (`59b1d65`), `01-04` (`e2e85e3`, `3ad88ea`) | Mocked `httpx.AsyncClient` in `test_phase1_security_hardening.py` (`test_sec05_gemini_provider_and_llm_judge_use_header_auth_not_url_key`) | Verify `x-goog-api-key` header acceptance against non-production Gemini quota. |
| **Gemini REST API** | `LLMJudgeService.evaluate_round` | Auth transport change + fail-closed key guard + redaction | `backend/services_py/llm_judge_service.py`, `backend/core/secret_redaction.py` | `01-01` (`59b1d65`), `01-04` (`e2e85e3`, `3ad88ea`) | Mocked `httpx.AsyncClient` + `quota_manager.acquire` in `test_phase1_security_hardening.py` (`test_sec05_gemini_provider_and_llm_judge_use_header_auth_not_url_key`, `test_sec05_llm_judge_short_key_fails_closed_without_http`); mocked `evaluate_round` in `test_stage8_5_2_shadow_mode.py` | Verify real judge evaluation in staging/non-production when Gemini credentials are configured. |
| **Gemini REST API** | Assessment error sanitization | Security-only / credential redaction refactor | `backend/services_py/assessment_service.py`, `backend/core/secret_redaction.py` | `01-01` (`59b1d65`), `01-04` (`e2e85e3`) | Covered by `test_sec05_redaction_*` in `test_phase1_security_hardening.py` and mocked `evaluate_round` in `test_stage8_5_2_shadow_mode.py` | None required beyond automated tests (no upstream contract change). |
| **Gemini REST API** | AI Teacher & Company Mentor endpoints | Security-only (auth, ownership, rate limits) | `backend/routers/learning.py`, `backend/services_py/ai_teacher.py`, `backend/routers/company.py`, `backend/core/rate_limiter.py` | `01-02` (`2145386`, `d557c9c`) | Auth/ownership/rate-limit tests in `test_phase1_security_hardening.py` (`test_sec03_*`), `test_ai_learning_tutor_contracts.py`, `test_company_preparation_redesign.py`, `test_stage8_3_7_2_integrity_remediation.py` | Verify live AI responses behind auth and 45/60 rpm tiers during manual QA. |
| **Gemini REST API** | `GlobalAITutor` chatbot UI | Intentionally removed / excluded | Verified absent via frontend scan test | `01-02` (`d557c9c`) | `test_sec03_global_ai_tutor_chatbot_remains_unmounted` | Not applicable (must remain removed). |
| **Judge0 API** | `Judge0Service.execute` & `poll_submission` | Validation, resource limits, prod mock guard, redaction | `backend/services_py/judge0_service.py`, `backend/services_py/coding_service.py`, `backend/routers/coding.py`, `backend/core/secret_redaction.py` | `01-01` (`59b1d65`), `01-02` (`6f7c841`, `d557c9c`), `01-04` (`3ad88ea`) | `AsyncMock` on `judge0_service.execute` in `test_coding_run_submit_contracts.py` and `test_stage4_dsa_repair.py`; mocked `httpx.AsyncClient` & `MOCK_JUDGE0` guard in `test_phase1_security_hardening.py` (`test_sec01_*`, `test_sec05_judge0_and_global_exception_handler_scrub_secrets`) | Verify live Judge0 enforces `cpu_time_limit`, `wall_time_limit`, `memory_limit`, and polling status codes. |
| **Judge0 API** | `ExecutionSandbox` production guard | Canonical env unification + redaction | `backend/services_py/execution_sandbox.py`, `backend/core/config.py`, `backend/core/secret_redaction.py` | `01-01` (`cca3722`), `01-04` (`3ad88ea`) | `test_sec06_execution_sandbox_is_production_mode_honors_canonical_and_env_override` and `test_stage8_4_6_production_isolation.py` | Verify production outage fails closed with redacted `stderr` and zero local subprocess fallback. |
| **Google OAuth 2.0 / OIDC** | Cookie security, CSRF & proxy headers | Security-only (`canonical_env` + CIDR proxy gating) | `backend/core/oauth_security.py`, `backend/core/proxy_utils.py` | `01-01` (`59b1d65`, `cca3722`), `01-03` (`10f3370`) | Synthetic requests in `test_phase1_security_hardening.py` (`test_sec06_oauth_security_honors_canonical_env`, `test_sec04_*`), `test_stage6_2_oauth_security.py`, `test_stage6_4_first_party_proxy.py` | Verify HTTPS `Secure`/`SameSite` cookies and CSRF origin checks behind Render/Vercel proxy. |
| **Google OAuth 2.0 / OIDC** | `OAuthService` compensation & JWT error logs | Credential redaction only | `backend/services_py/oauth_service.py`, `backend/core/secret_redaction.py` | `01-04` (`3ad88ea`) | Mocked JWKS test key and patched `create_access_token` in `test_stage6_2_oauth_security.py` | Verify end-to-end Google sign-in + PKCE callback in staging/production (`DEP-03`). |
| **SMTP** | `forgot_password` IP limit & reset URL guard | Security-only (`get_client_ip` + `canonical_env`) | `backend/routers/auth.py`, `backend/core/proxy_utils.py` | `01-01` (`cca3722`), `01-03` (`10f3370`, `bf3f1d2`) | `test_sec04_forgot_password_uses_trusted_proxy_ip`, `test_sec06_auth_get_frontend_base_url_honors_canonical_env`; `email_service.send_email` mocked in `test_stage6_4_4_password_reset.py` | Verify reset email delivery and HTTPS frontend origin in staging/production (`DEP-03`). |
| **SMTP** | Runtime `SMTP_PASS` log redaction | Credential redaction only | `backend/core/secret_redaction.py`, `backend/main.py` | `01-01` (`59b1d65`), `01-04` (`e2e85e3`, `3ad88ea`) | `test_sec05_redaction_scrubs_literal_runtime_secrets`, `test_sec05_judge0_and_global_exception_handler_scrub_secrets` | None required beyond automated tests. |
| **SMTP** | Outbound transport, templates & scheduler | Unchanged (zero diff in Phase 1) | `backend/services_py/email_service.py`, `backend/services_py/notification_service.py` | None | `email_service.send_email` mocked in `test_stage6_4_4_password_reset.py` | Scheduled under Phase 6 staging verification (`DEP-03`). |

---

## Distinction: Integration Changes vs. Security-Only Changes

### Actual Upstream Request / Transport Changes
1. **Gemini REST API (`01-04`, `e2e85e3`):**
   - `backend/services_py/ai_provider.py`: Removed `?key=...` query parameter from the `generateContent` URL and sent the credential via the `x-goog-api-key` HTTP header.
   - `backend/services_py/llm_judge_service.py`: Removed `?key=...` query parameter from the `generateContent` URL, sent `x-goog-api-key` header, and tightened key validation to fail closed when stripped length is `< 10`.
2. **Judge0 API (`01-02`, `6f7c841`):**
   - `backend/services_py/judge0_service.py`: Added `cpu_time_limit: 5.0`, `wall_time_limit: 10.0`, and `memory_limit: 256000` to the submission payload; enforced `64 KB` source / `16 KB` stdin UTF-8 byte caps; restricted numeric `language_id` to `{71, 63, 74, 62, 54, 50}`; blocked `MOCK_JUDGE0` when `settings.canonical_env == "production"`.

### Security-Only / Credential Redaction Changes (No Upstream Contract Change)
- **Shared redaction (`01-01` `59b1d65`, `01-04` `e2e85e3` & `3ad88ea`):** `backend/core/secret_redaction.py` scrubs literal runtime secrets (`GEMINI_API_KEY`, `JUDGE0_API_KEY`, `GOOGLE_CLIENT_SECRET`, `JWT_SECRET`, `SMTP_PASS`), sensitive query params, `Bearer` headers, header/assignment pairs (including quoted JSON keys), Google API key / OAuth secret patterns, and JWTs across `ai_provider.py`, `llm_judge_service.py`, `assessment_service.py`, `judge0_service.py`, `oauth_service.py`, `execution_sandbox.py`, and `main.py` (`global_exception_handler`).
- **Route auth, ownership & rate limiting (`01-02` `6f7c841` & `2145386`, `01-05` `0cdf0ee`):** Enforces authenticated access, per-user chat ownership, normalized rate-limit tiers (`30` auth / `45` high-cost AI & coding / `60` learning teacher / `200` default), and stateful logout revocation via `tokenVersion`.
- **Canonical environment & trusted-proxy hardening (`01-01` `dc79abe` & `cca3722`, `01-03` `10f3370` & `bf3f1d2`):** Unifies environment checks on `settings.canonical_env` and CIDR-gates forwarded headers via `core.proxy_utils`.

---

## Automated Mocking vs. Manual / Live Verification

- **Gemini REST API:** Mocked via `httpx.AsyncClient` and `quota_manager.acquire` in `test_phase1_security_hardening.py`, and via `llm_judge_service.evaluate_round` in `test_stage8_5_2_shadow_mode.py`. Zero live Gemini HTTP calls. Live check required for real `x-goog-api-key` acceptance and quota behavior in non-production.
- **Judge0 API:** Mocked via `AsyncMock` on `judge0_service.execute` in `test_coding_run_submit_contracts.py` and `test_stage4_dsa_repair.py`, and via `httpx.AsyncClient` in `test_phase1_security_hardening.py`. Zero live Judge0 calls. Live check required for real sandbox limits, polling, and production outage fail-closed behavior.
- **Google OAuth 2.0 / OIDC:** Mocked via `oauth_service.set_test_public_key`, `set_test_exchange_handler`, and patched `create_access_token` in `test_stage6_2_oauth_security.py`, plus synthetic requests in `test_phase1_security_hardening.py` and `test_stage6_4_first_party_proxy.py`. Zero live Google OAuth calls. Live check required for browser consent, PKCE exchange, and proxy cookie flags (`DEP-03`).
- **SMTP:** Mocked via `email_service.send_email` in `test_stage6_4_4_password_reset.py`; `forgot_password` smoke test verifies trusted-proxy IP behavior in `test_phase1_security_hardening.py`. Zero live SMTP connections. Live check required for reset email delivery and HTTPS reset origin in staging/production (`DEP-03`).

---

## Known Pre-Existing Test Baselines (Not Coverage Gaps Introduced by Phase 1)

Recorded from the Phase 1 16-suite sweep (`279 passed, 5 failed, 0 skipped` in `74.55s`, see `01-05-SUMMARY.md`):
- Four password-reset tests (`test_stage6_4_4_password_reset.py`: 2; `test_stage6_4_5_security_verification.py`: 2) expect raw `resetToken` in the `/api/auth/forgot-password` HTTP response, which baseline `e3760f4` intentionally omits.
- One resume upload test (`test_stage8_3_7_2_integrity_remediation.py::test_02_upload_docx_rejected_cleanly`) asserts an older DOCX rejection message on `/api/resume/upload` (untouched by Phase 1).
