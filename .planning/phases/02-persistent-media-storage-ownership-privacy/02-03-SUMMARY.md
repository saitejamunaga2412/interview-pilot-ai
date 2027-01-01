---
phase: 02-persistent-media-storage-ownership-privacy
plan: 03
status: complete_with_preexisting_test_failure
branch: phase-1-security-hardening
completed: "2026-12-20"
requirements:
  - FILE-03
---

# Plan 02-03 Summary — Verified Idempotent Account & Resume Deletion Cleanup

## Tasks Completed

1. **Implement metadata-verified idempotent media deletion in `ProfileService.delete_account`**
   - Replaced `dir_path.glob(f"{user_id}-*")` in `backend/services_py/profile_service.py` (`ProfileService.delete_account`) with `collect_user_media_refs(user)`, `pendingAccountMediaDeletion` staging, `verify_user_owns_media_ref(user, category, filename)`, and `storage_provider.delete_file(category, filename)`.
   - Preserved the user record and `pendingAccountMediaDeletion` tracking on `(OSError, ValueError)` so partial filesystem failures remain retry-safe, and ensured repeated/missing-file deletions succeed idempotently.
   - Aligned `ResumeService.delete_resume` in `backend/services_py/resume_service.py` to resolve both `/api/profile/media/resumes/...` and legacy `/uploads/resumes/...` via `extract_media_ref` and delete via `storage_provider.delete_file("resumes", target_filename)` while preserving `pendingResumeDeletion` retry semantics.
2. **Add `FILE-03` cross-tenant deletion tests and run Phase 2 verification gate**
   - Added `test_file03_delete_account_removes_only_verified_owned_media_and_is_idempotent` in `backend/tests/test_phase2_media_privacy.py` covering User A deletion, User B preservation, unowned/similar-prefix decoy preservation, legacy `/uploads/...` deletion, `OSError` partial-failure retry recovery, repeated-call idempotency, and `ResumeService.delete_resume` on `/api/profile/media/resumes/...`.

## Files Created and Modified

- Modified: `backend/services_py/profile_service.py`
- Modified: `backend/services_py/resume_service.py`
- Modified: `backend/tests/test_phase2_media_privacy.py`

## Implementation Decisions

- Captured all owned media refs into `pendingAccountMediaDeletion` before cascading deletes so transient filesystem errors cannot orphan user-media cleanup or leave inconsistent tracking.
- Treated `extract_media_ref` uniformly across `/api/profile/media/...` and `/uploads/...` so `ResumeService.delete_resume` and `ProfileService.delete_account` share one containment and ownership verification path.

## Tests Executed and Exact Results

- **Focused `FILE-03` test** (`.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase2_media_privacy.py -k "file03" -v`, `interview_ai_test` + `tmp_path`, `BypassSandbox: true`):
  - **1 passed, 5 deselected in 1.36s** (`test_file03_delete_account_removes_only_verified_owned_media_and_is_idempotent PASSED`).
- **Combined Phase 2 regression suite** (`.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase2_media_privacy.py backend/tests/test_stage7_3_2_2_upload_security.py backend/tests/test_stage7_3_2_3_request_size.py backend/tests/test_stage8_3_7_2_integrity_remediation.py -v`):
  - **54 passed, 1 failed in 22.06s** (55 collected):
    - `backend/tests/test_phase2_media_privacy.py`: **6 passed**
    - `backend/tests/test_stage7_3_2_2_upload_security.py`: **16 passed**
    - `backend/tests/test_stage7_3_2_3_request_size.py`: **10 passed**
    - `backend/tests/test_stage8_3_7_2_integrity_remediation.py`: **22 passed, 1 failed**
- **Frontend production build** (`node frontend/node_modules/vite/bin/vite.js build frontend`):
  - **Passed** (`✓ built in 13.16s`, `3276` modules transformed).

## Known Failures and Limitations

- Pre-existing baseline failure: `backend/tests/test_stage8_3_7_2_integrity_remediation.py::test_02_upload_docx_rejected_cleanly` failed (`AssertionError: assert 'DOCX format is currently not supported' in 'Invalid or corrupted DOCX archive.'`). This mismatch was already documented during Phase 1 (`01-02-SUMMARY.md`, `01-05-SUMMARY.md`, `COVERAGE.md`) and was not caused by Phase 2.
- All Plan `02-03` changes remain unstaged/uncommitted in the working tree pending user review.

## Deviations from Approved Plan

- None.
