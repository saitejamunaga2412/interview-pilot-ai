---
phase: 02-persistent-media-storage-ownership-privacy
plan: 01
status: complete
branch: phase-1-security-hardening
completed: "2026-12-20"
requirements:
  - FILE-01
---

# Plan 02-01 Summary — StorageProvider Abstraction, Path Containment & PUT /api/profile Lock

## Tasks Completed

1. **Create `StorageProvider` abstraction and enforce `Path.is_relative_to()` containment**
   - Created `backend/core/storage.py` defining `StorageProvider` (`Protocol`), `LocalDiskStorageProvider`, and singleton `storage_provider` over `settings.UPLOAD_DIR` (`photos/` and `resumes/`), without migrating to GridFS.
   - Implemented `resolve_category_dir`, `resolve_safe_path`, `save_bytes`, `read_bytes`, `delete_file`, `extract_media_ref`, `build_media_asset_record`, `collect_user_media_refs`, and `verify_user_owns_media_ref` using `Path.resolve(strict=False)` and `Path.is_relative_to(...)`, rejecting empty names, `..`, path separators, null bytes, and symlink escapes.
   - Updated `safe_save_file` in `backend/core/file_security.py` to enforce `Path.is_relative_to()` containment and symlink rejection.
2. **Lock media fields on `PUT /api/profile` and route uploads + `ats/analyze` through `StorageProvider`**
   - Added keyword-only `*, allow_media_fields: bool = False` to `ProfileService.update_profile` in `backend/services_py/profile_service.py`, rejecting client mutations to `profilePhoto`, `resumeUrl`, `career.resumeUrl`, and `mediaAssets` when `allow_media_fields=False`.
   - Routed photo and resume uploads in `backend/routers/profile.py` and `backend/routers/resume.py` through `storage_provider.save_bytes(...)` and recorded `mediaAssets` ownership metadata (with `backend/services_py/resume_service.py` storing `mediaAssets` alongside `career.resumeUrl`).
   - Updated `POST /api/resume/ats/analyze` in `backend/routers/resume.py` to resolve stored `career.resumeUrl` / `resumeUrl` references (including legacy `/uploads/resumes/...`) via `extract_media_ref`, verify ownership via `verify_user_owns_media_ref`, and read bytes via `storage_provider.read_bytes`.
   - Created `backend/tests/test_phase2_media_privacy.py` with `FILE-01` unit and integration tests.

## Files Created and Modified

- Created: `backend/core/storage.py`
- Created: `backend/tests/test_phase2_media_privacy.py`
- Modified: `backend/core/file_security.py` (untracked in Git working tree)
- Modified: `backend/services_py/profile_service.py`
- Modified: `backend/routers/profile.py`
- Modified: `backend/routers/resume.py`
- Modified: `backend/services_py/resume_service.py`

## Implementation Decisions

- Preserved `settings.UPLOAD_DIR` local disk compatibility via `LocalDiskStorageProvider` rather than introducing GridFS.
- Kept `allow_media_fields=True` strictly internal as a Python keyword-only parameter on `ProfileService.update_profile` so client payloads or query parameters cannot bypass the lock.
- Verified ownership exclusively against server-stored metadata (`profilePhoto`, `resumeUrl`, `career.resumeUrl`, `pendingResumeDeletion`, `mediaAssets`) rather than filename prefixes or client-supplied IDs.

## Tests Executed and Exact Results

Verified within the Phase 2 regression suite under `interview_ai_test` + `tmp_path` (`BypassSandbox: true` required for local MongoDB loopback `127.0.0.1:27017`):

- `test_file01_storage_provider_containment_and_symlink_rejection`: **PASSED**
- `test_file01_extract_media_ref_and_ownership_verification`: **PASSED**
- `test_file01_put_profile_blocks_client_media_mutation_and_allows_uploads`: **PASSED**
- `test_file01_ats_analyze_enforces_ownership_and_containment`: **PASSED**
- Supporting upload/size suites (`test_stage7_3_2_2_upload_security.py`: **16 passed**; `test_stage7_3_2_3_request_size.py`: **10 passed**).

## Known Failures and Limitations

- No `FILE-01` failures. All Plan `02-01` changes remain unstaged/uncommitted in the working tree pending user review.

## Deviations from Approved Plan

- None.
