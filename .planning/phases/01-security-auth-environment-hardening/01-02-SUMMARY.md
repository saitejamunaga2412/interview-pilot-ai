---
phase: 01-security-auth-environment-hardening
plan: 02
status: complete_with_preexisting_test_failures
branch: phase-1-security-hardening
plan_head_before: bbdbe478d5127c80f9becf892819a66de348c45b
commits:
  - 6f7c841
  - 2145386
  - d557c9c
completed: "2026-12-19"
requirements:
  - SEC-01
  - SEC-03
---

# Plan 01-02 Summary — Coding Pipeline Hardening, AI Route Auth & Alias-Safe Rate Limits

## Commits

| Task | Commit | Message | Files |
|------|--------|---------|-------|
| 1 | `6f7c841` | `feat(01-02): harden coding submit pipeline, bounds, and Judge0 guard` | `backend/routers/coding.py`, `backend/services_py/coding_service.py`, `backend/services_py/judge0_service.py` |
| 2 | `2145386` | `feat(01-02): require auth on AI routes and normalize rate-limit tiers` | `backend/routers/learning.py`, `backend/services_py/ai_teacher.py`, `backend/routers/company.py`, `backend/core/rate_limiter.py` |
| 3 | `d557c9c` | `test(01-02): align legacy tests and add SEC-01/SEC-03 coverage` | `backend/tests/test_stage4_dsa_repair.py`, `backend/tests/test_company_preparation_redesign.py`, `backend/tests/test_stage8_3_7_2_integrity_remediation.py`, `backend/tests/test_phase1_security_hardening.py` |

## What Was Delivered

- **Task 1 (`SEC-01` & coding auth):**
  - `backend/services_py/coding_service.py`: added `MAX_CODE_BYTES` (`64 KB`), `MAX_STDIN_BYTES` (`16 KB`), `ALLOWED_LANGUAGES`, `ALLOWED_LANGUAGE_IDS`, and `validate_coding_payload()` enforced across `execute_code` and `submit_code`; forwarded validated `stdin` when visible test cases are empty while keeping 3-arg `judge0_service.execute(code, language, stdin)`.
  - `backend/services_py/judge0_service.py`: restricted numeric IDs in `resolve_language_id` to `{71, 63, 74, 62, 54, 50}`, enforced 64 KB / 16 KB limits, attached `cpu_time_limit: 5.0`, `wall_time_limit: 10.0`, `memory_limit: 256000`, and gated `MOCK_JUDGE0=true` on `settings.canonical_env != "production"`.
  - `backend/routers/coding.py`: switched `/execute` and `/hint` to `Depends(get_current_user)`, removed `lang_id_map` pre-coercion and client-trusted `status`/`topic` bypass, and rejected any payload with `"status"` using HTTP `400`.
- **Task 2 (`SEC-03` auth, chat ownership & rate limiting):**
  - `backend/services_py/ai_teacher.py`: added `pending_chat_owners` tracking and pruning alongside `pending_chats`, passed `owner_id=context_meta.get("userId")` at all 3 `record_pending_chat` call sites, and enforced owner check in `get_chat_status(chat_id, user_id)`.
  - `backend/routers/learning.py`: enforced `Depends(get_current_user)` on `POST /ai-teacher/ask`, `POST /teacher/chat`, `GET /ai-teacher/ask/{chat_id}`, `GET /teacher/chat/{chat_id}`, and new `GET /teacher/status/{chat_id}` returning HTTP `404` when absent or owned by another user.
  - `backend/routers/company.py`: enforced `Depends(get_current_user)` on `POST /mentor-chat`.
  - `backend/core/rate_limiter.py`: added `_normalize_path()` (`/api/interviews` → `/api/interview`, `/api/assessments` → `/api/assessment`) and updated tiers (`30` auth incl. `forgot-password`, `45` high-cost AI/coding incl. `/api/coding/hint`, `/api/company/mentor-chat`, `/api/resume/ats/analyze`, `/api/assessment/*`, `60` learning teacher, `200` default). Preserved `is_authorized_test_bypass` verbatim.
- **Task 3 (legacy test alignment & `SEC-01`/`SEC-03` tests):**
  - Aligned `test_stage4_dsa_repair.py` (`test_code_execution_api_endpoint(client, user_tokens)` + mocked authoritative Judge0 submission isolation).
  - Updated `test_company_preparation_redesign.py` (unauthenticated `/api/company/mentor-chat` → `401`).
  - Updated `test_stage8_3_7_2_integrity_remediation.py` (`test_21_company_mentor_chat_contract` authenticated + added `test_22_company_mentor_chat_requires_auth` asserting `401`).
  - Added 7 `sec01_*` / `sec03_*` tests in `backend/tests/test_phase1_security_hardening.py` (including `MOCK_JUDGE0` production guard, parallel `asyncio.gather` claim contention, 45 rpm boundary on all 5 routes, and `GlobalAITutor` absence check).

## Verification Results

- Task 1 (`test_coding_run_submit_contracts.py`): **`11 passed` in `8.44s`**
- Task 2 (`test_ai_learning_tutor_contracts.py`, `test_rate_limiter_security.py`): **`25 passed` in `37.59s`**
- Task 3 (7-suite sweep against `127.0.0.1:27017/interview_ai_test`): **`123 passed, 1 failed, 0 skipped` in `70.06s`**
  - Pre-existing unrelated failure: `backend/tests/test_stage8_3_7_2_integrity_remediation.py::test_02_upload_docx_rejected_cleanly` — `/api/resume/upload` (untouched by Plan `01-02`) returned HTTP `400` with `'Invalid or corrupted DOCX archive.'` instead of `'DOCX format is currently not supported'`.
  - All Phase 1 `sec01`/`sec03`/`sec04_proxy_utils`/`sec05_redaction`/`sec06` tests and all coding/AI/mentor/rate-limiter tests passed.
