---
phase: 05-quality-gates-journey-regression-reproducible-ci
plan: 01
status: complete
branch: checkpoint/phase-1-4
commits:
  - 560f350
requirements:
  - TEST-01
  - DEP-01
---

# Plan 05-01 Summary — Test Database Guard, Upload Isolation & Pinned Lockfile (`TEST-01`, `DEP-01`)

## Tasks Completed

1. **Consolidate shared pre-import `interview_ai_test` guard & block live externals (`TEST-01`)**
   - Updated `backend/tests/conftest.py` (`+137/-16` lines in commit `560f350`) so a shared guard runs before `main.app` is imported or test server subprocesses start, validating that both `DB_NAME` and the database name resolved from `MONGO_URI` are `interview_ai_test` on a local host (`127.0.0.1`, `localhost`, `::1`) without printing connection strings or credentials.
   - Blocked real outbound Gemini, Judge0, and SMTP calls during tests unless explicitly mocked, and preserved existing per-file safety checks.
2. **Enforce `tmp_path` upload isolation & finalize cross-platform Python 3.11 lockfile (`DEP-01`)**
   - Added `python-dotenv` to `backend/requirements.txt` and generated `backend/requirements.lock` (`54` pinned packages, zero Windows-only packages or platform markers).
   - Isolated test uploads to temporary directories so automated runs do not add files to `backend/uploads/`.

## Files Created and Modified

- Modified: `backend/tests/conftest.py`, `backend/requirements.txt`
- Created: `backend/requirements.lock`
- Created (planning): `05-01-PLAN.md`, `05-02-PLAN.md`, `05-03-PLAN.md`

## Cleanup & Verification Evidence (`DEP-01`)

- Committed `05-01` changes as `560f350` on `checkpoint/phase-1-4`; pytest upload isolation through `tmp_path` / session temp directory in `backend/tests/conftest.py` remains active.
- Executed approved Group A artifact cleanup:
  - `debug.log` deleted (`1` file, `31,105` bytes).
  - `494` confirmed synthetic test uploads (`6a240f93ad13b23e263211aa_*` and `6a7323000000000000000001_*`) deleted from `backend/uploads/photos/` and `backend/uploads/resumes/`.
  - `264` unidentified uploads preserved untouched.
  - `3` tracked `.gitkeep` files preserved untouched.
  - `backend/uploads/` now contains `267` files (`264` preserved uploads + `3` `.gitkeep` files).
- Subsequent backend test runs (`835 passed, 0 failed, 1 skipped` at `a36bb00`, `48 passed` focused company/coding suite, and `802 passed, 1 skipped, 5 deselected` CI subset) executed cleanly against `interview_ai_test` with zero live external calls.
- Inspected `backend/requirements.lock` (`54` lines): no Windows-only dependencies; all required test dependencies (`pytest==9.2.0`, `pytest-asyncio==1.4.1.post1`, `httpx==0.28.1`, `anyio==4.16.0`, `PyYAML==6.0.3`, `python-dotenv==1.2.4`) are pinned.

## Pending Items

- None for Plan `05-01` (`TEST-01` and `DEP-01` satisfied). Remaining Phase 5 blocker is GitHub-hosted CI execution (`TEST-03` in `05-03`).
