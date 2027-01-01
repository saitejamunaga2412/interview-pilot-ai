---
phase: 05-quality-gates-journey-regression-reproducible-ci
plan: 02
status: committed_schema_followup_open
branch: checkpoint/phase-1-4
commits:
  - a36bb00
requirements:
  - TEST-01
  - TEST-04
---

# Plan 05-02 Summary — Backend Regression Remediation, Load Tests & `Profile.jsx` Fix (`TEST-01`, `TEST-04`)

## Tasks Completed

1. **Fix legacy media URL assertions, real resume deletion test, and Judge0 mocking (`TEST-01`, `TEST-04`)**
   - Updated legacy `/uploads/` assertions in `backend/tests/test_resume_career_contracts.py`, `backend/tests/test_stage7_3_profile_career.py`, and `backend/tests/test_stage8_3_9_group4_contracts.py` (including real `POST /api/resume/upload` → `DELETE /api/resume` physical file unlink & idempotency verification under `tmp_path`).
   - Mocked `judge0_service.execute` in `backend/tests/test_stage8_3_9_group1_contracts.py` so external Judge0 outages cannot trigger HTTP 500s or live calls.
   - Marked `backend/tests/test_stage8_5_llm_judge_benchmark.py` opt-in for live Gemini benchmarking, and strengthened `backend/tests/conftest.py` external `httpx` blocking.
2. **Restore concurrent load tests & fix the 8 Playwright browser tests + `Profile.jsx` crash (`TEST-04`)**
   - Restored `backend/tests/test_concurrent_load.py` (`153` lines) covering 3, 10, and 25 concurrent users against `interview_ai_test`.
   - Fixed the 8 Playwright browser tests across `test_stage7_3_1_verification.py`, `test_stage7_3_profile_career.py`, `test_stage8_3_9_group1_browser.py`, `test_stage8_3_9_group2_browser.py`, `test_stage8_3_9_group3_browser.py`, `test_stage8_4_1_browser.py`, and `test_stage8_5_7_playwright_e2e.py`.
   - Fixed a React Hooks order crash in `frontend/src/pages/profile/Profile.jsx` (moving `useAuthenticatedMediaUrl` above early returns) with regression tests in `frontend/src/pages/profile/__tests__/Profile.test.jsx`.

## Files Created and Modified

- Modified: `backend/tests/conftest.py`, `backend/tests/test_resume_career_contracts.py`, `backend/tests/test_stage7_3_1_verification.py`, `backend/tests/test_stage7_3_profile_career.py`, `backend/tests/test_stage8_3_9_group1_browser.py`, `backend/tests/test_stage8_3_9_group1_contracts.py`, `backend/tests/test_stage8_3_9_group2_browser.py`, `backend/tests/test_stage8_3_9_group3_browser.py`, `backend/tests/test_stage8_3_9_group4_contracts.py`, `backend/tests/test_stage8_4_1_browser.py`, `backend/tests/test_stage8_5_7_playwright_e2e.py`, `backend/tests/test_stage8_5_llm_judge_benchmark.py`, `frontend/src/pages/profile/Profile.jsx`, `.planning/STATE.md`
- Created: `backend/tests/test_concurrent_load.py`, `frontend/src/pages/profile/__tests__/Profile.test.jsx`

## Verification Evidence

- Committed as `a36bb00` on `checkpoint/phase-1-4`.
- Full backend regression suite including Playwright browser tests (at `a36bb00`, `interview_ai_test`): **835 passed, 0 failed, 1 skipped** in `398.45s` (`test_run_hybrid_llm_judge_benchmark` skipped as opt-in).

## Open Follow-ups

- `companyTags` vs `companies` and `questions` vs `problems` schema/query mismatch between `backend/services_py/coding_service.py` and `backend/services_py/company_service.py` remains open (no application code or DB migration applied in `05-02`).
