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
| **Quick run command** | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -q` *(from `backend/`)* |
| **Full suite command** | `..\.venv\Scripts\python.exe -m pytest -q` *(from `backend/`, with `mongod` on `127.0.0.1:27017`)* |
| **Frontend build check** | `node node_modules/vite/bin/vite.js build` *(from `frontend/`, or `npm run build`)* |
| **Estimated runtime** | ~15–30 seconds (Phase 1 targeted suites) |

---

## Sampling Rate

- **After every task commit:** Run `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -q` (plus `npm run build` / `vite build` on frontend edits)
- **After every plan wave:** Run `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py tests/test_coding_run_submit_contracts.py tests/test_ai_learning_tutor_contracts.py tests/test_rate_limiter_security.py tests/test_db_isolation_safety.py tests/test_stage6_4_5_security_verification.py tests/test_stage4_dsa_repair.py tests/test_company_preparation_redesign.py -q`
- **Before `/gsd-verify-work`:** Full backend pytest suite green under `127.0.0.1:27017/interview_ai_test` + clean frontend production build
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 1-01-01 | TBD | 1 | SEC-01 | T-01-01 | Client `status` rejected (400); 64KB code / 16KB stdin / language allowlist enforced; only `coding_service.submit_code` executes | unit + integration | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec01" -v` | ❌ W0 | ⬜ pending |
| 1-01-02 | TBD | 1 | SEC-02 | T-01-02 | `POST /api/auth/logout` requires JWT, increments `tokenVersion`, invalidates old JWT with 401; frontend clears token & hook cache in `finally` | integration + build | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec02" -v` | ❌ W0 | ⬜ pending |
| 1-01-03 | TBD | 1 | SEC-03 | T-01-03 | AI chat/hint/execute & status routes require `get_current_user`; `45 req/min` & singular/plural aliases enforced; chatbot UI stays unmounted | unit + integration | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py tests/test_rate_limiter_security.py -k "sec03 or rate" -v` | ❌ W0 | ⬜ pending |
| 1-01-04 | TBD | 1 | SEC-04 | T-01-04 | Right-to-left XFF only when `TRUST_PROXY_HEADERS=true` and peer in explicit `TRUSTED_PROXY_IPS` CIDRs (no `*`); `$regex` escaped + `> 100` chars returns 400 | unit + integration | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec04" -v` | ❌ W0 | ⬜ pending |
| 1-01-05 | TBD | 1 | SEC-05 | T-01-05 | Gemini requests use `x-goog-api-key` header (no `?key=` URL); `redact_secrets` scrubs API keys/secrets from exception logs | unit | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec05" -v` | ❌ W0 | ⬜ pending |
| 1-01-06 | TBD | 1 | SEC-06 | T-01-06 | `canonical_env` fails startup on conflicting explicit `ENV` vs `ENVIRONMENT`, enforces production `JWT_SECRET`, preserves dev & `interview_ai_test` | unit + regression | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py tests/test_db_isolation_safety.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/test_phase1_security_hardening.py` — unit & integration tests covering `SEC-01`..`SEC-06` against `interview_ai_test` with mocked Gemini/Judge0/SMTP
- [ ] Update `backend/tests/test_stage4_dsa_repair.py` (lines 252, 268–290) to align with `SEC-01` and `SEC-03`
- [ ] Update `backend/tests/test_company_preparation_redesign.py` (lines 436–440) to assert `401` for unauthenticated `/api/company/mentor-chat` (`SEC-03`)

---

## Manual-Only Verifications

*All Phase 1 behaviors have automated verification; live `mongod` on `127.0.0.1:27017` is required locally when running MongoDB-backed integration tests.*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
