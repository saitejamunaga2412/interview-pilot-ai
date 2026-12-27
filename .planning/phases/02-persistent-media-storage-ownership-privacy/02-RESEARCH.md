---
phase: 02-persistent-media-storage-ownership-privacy
researched: "2026-12-19"
requirements:
  - FILE-01
  - FILE-02
  - FILE-03
status: ready_for_planning_review
---

# Phase 2 Research — Persistent Media Storage & Ownership Privacy

## 1. Existing Implementation Inventory

### Backend Upload, Storage & Serving
- **Public static mount (`backend/main.py:207-209`):**
  - `app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")` serves all files in `UPLOAD_DIR/photos` and `UPLOAD_DIR/resumes` **unauthenticated** to any caller.
  - `backend/core/rate_limiter.py:87` exempts `path.startswith("/uploads")` from rate limiting.
- **File security helpers (`backend/core/file_security.py`):**
  - Strong binary validation already exists: `validate_profile_photo` (Pillow JPEG/PNG/WebP + decompression bomb + raster decode), `validate_resume_pdf` (`%PDF-` + `pypdf`), `validate_resume_docx` (OOXML zip-bomb + `python-docx`), `read_bounded_upload_file`, and `generate_safe_upload_filename`.
  - **Containment bug (`file_security.py:305`):** `safe_save_file` checks `if not str(target_path).startswith(str(resolved_dir)):` using string-prefix comparison instead of `target_path.is_relative_to(resolved_dir)`, which can be bypassed by sibling directory names sharing the same prefix and does not guard against symlink escapes cleanly.
- **Profile endpoints & service (`backend/routers/profile.py`, `backend/services_py/profile_service.py`):**
  - `POST /api/profile/photo` (`/upload-photo`) writes to `UPLOAD_DIR/photos/{filename}`, sets `photo_url = f"/uploads/photos/{filename}"`, and persists via `profile_service.update_profile(user_id, {"profilePhoto": photo_url})`.
  - `POST /api/profile/resume` (`/upload-resume`) writes to `UPLOAD_DIR/resumes/{filename}`, sets `resume_url = f"/uploads/resumes/{filename}"`, and persists via `profile_service.update_profile(user_id, {"career": {"resumeUrl": resume_url}, "resumeUrl": resume_url})`.
  - **Mutation vulnerability (`profile_service.py:82-91`):** Public `PUT /api/profile` accepts `"profilePhoto"` and `"resumeUrl"` in `top_level` AND iterates all keys in `"career"` (`career.*`), allowing any authenticated client to overwrite `profilePhoto`, `resumeUrl`, or `career.resumeUrl` with arbitrary paths or another user's `/uploads/...` URL.
  - **Account deletion bug (`profile_service.py:118-127`):** `ProfileService.delete_account` runs `dir_path.glob(f"{user_id}-*")` (hyphen `-`), whereas `generate_safe_upload_filename` produces `{user_id}_avatar_...` and `{user_id}_resume_...` (underscore `_`). Actual user files are missed, and prefix globbing does not verify stored ownership metadata.
- **Resume endpoints & service (`backend/routers/resume.py`, `backend/services_py/resume_service.py`):**
  - `POST /api/resume/upload` (`/analyze`) writes to `UPLOAD_DIR/resumes/{filename}` and sets `career.resumeUrl = f"/uploads/resumes/{filename}"`.
  - **Path traversal & ownership gap (`resume.py:169-176`):** `POST /api/resume/ats/analyze` (when no new file is uploaded) reads `user["career"]["resumeUrl"]`, splits on `"/uploads/resumes/"`, and opens `Path(settings.UPLOAD_DIR) / "resumes" / saved_name` with **no `is_relative_to` check and no ownership check**.
  - `ResumeService.delete_resume` (`resume_service.py:275-366`) uses crash-consistent `pendingResumeDeletion` intent tracking, but relies on `str(resolved_file).startswith(str(upload_base))` and `target_filename.startswith(clean_uid)` rather than `StorageProvider` + `Path.is_relative_to`.

### Frontend `/uploads` & Media Consumers
- `frontend/src/components/profile/ResumeUpload.jsx:12-20, 121-131`: Renders `<a href={resumeDownloadUrl} download=...>` pointing directly to `/uploads/resumes/...` without an `Authorization: Bearer` header.
- `frontend/src/components/profile/ProfileHeader.jsx:5-36`: Builds `profilePhotoUrl` with `BACKEND_URL` + `user.profilePhoto` and passes to `<img src={profilePhotoUrl} />` (also has `parentNode.innerHTML` fallback — **defer that DOM mutation fix to Phase 3 `FIX-04`**; only update authenticated media loading in Phase 2).
- `frontend/src/pages/profile/Profile.jsx:871-880, 1235`: Renders `<img src={user.profilePhoto} />` and passes `currentResumeUrl={career.resumeUrl || user.resumeUrl}` to `ResumeUpload`.
- `frontend/src/components/Navbar.jsx:124-136`: Renders `<img src={user.profilePhoto} />` for non-`http`/non-default avatars.
- `frontend/src/components/dashboard/ResumeOverview.jsx:5`, `Dashboard.jsx:255-259`, `PlacementJourney3DWidget.jsx:128-129`: Boolean checks (`Boolean(user?.career?.resumeUrl)`) — continue working as long as `resumeUrl` remains populated.
- `vercel.json`, `frontend/vercel.json`, `frontend/vite.config.js`: Proxy `/api/*` and `/uploads/*` to backend. Keeping authenticated media endpoints under `/api/...` works identically in Vite dev and Vercel/Render production without proxy changes.

### Legacy `/uploads/...` References in Existing Database Records & Scripts
- Existing user documents in MongoDB may store `profilePhoto: "/uploads/photos/<file>"` or `career.resumeUrl` / `resumeUrl: "/uploads/resumes/<file>"`.
- Verification/visual scripts (`backend/scripts/run_stage8_*.py`) also reference `/uploads/...` in fixtures/mocks.

---

## 2. Architecture Decisions for Phase 2

1. **Disk-Compatible `StorageProvider` (`backend/core/storage.py`):**
   - Preserve `settings.UPLOAD_DIR` disk storage (`photos/` and `resumes/`); **do NOT introduce GridFS**.
   - Define a clean `StorageProvider` interface (`save_bytes`, `read_bytes`, `delete_file`, `resolve_owned_path`, `extract_storage_ref`) with `LocalDiskStorageProvider` as the default implementation.
   - All path resolution uses `Path.resolve()` + `Path.is_relative_to(base_dir)` (never `str.startswith()`), rejecting `..`, separators, symlinks escaping `base_dir`, and non-regular files.
2. **Server-Controlled Media Ownership Metadata:**
   - Persist server-controlled ownership metadata on `users` (`mediaAssets` or explicit server-owned `profilePhoto`, `resumeUrl`, `career.resumeUrl`, `pendingResumeDeletion` — plus `media_assets` metadata records or `ownerUserId` verification) exclusively from upload handlers, never from client-supplied `PUT /api/profile` payloads.
   - `PUT /api/profile` strips/rejects `profilePhoto`, `resumeUrl`, and `career.resumeUrl` (returning `400` or ignoring — **explicitly reject with HTTP 400 if client attempts to mutate locked media fields** while keeping server-side `update_profile(..., allow_internal_media=True)` for upload handlers).
   - Legacy `/uploads/{photos|resumes}/{filename}` values already stored in a user's own DB record remain supported if they resolve safely inside `UPLOAD_DIR/{category}` and match that user's server-stored metadata (never trusting a client-supplied path/filename/owner ID).
3. **Authenticated Owner-Verified Serving (`FILE-02`) — Zero Tokens in URLs:**
   - Remove `app.mount("/uploads", StaticFiles(...))` from `backend/main.py` so unauthenticated `/uploads/...` access fails closed (`401`/`404`).
   - Expose authenticated owner-verified routes under `/api/profile/media/{category}/{filename}` (or `/api/media/{category}/{filename}` via `profile` / `resume` routers) requiring `Depends(get_current_user)`:
     - Validates `category in {"photos", "resumes"}` and filename containment via `StorageProvider`.
     - Verifies ownership exclusively against the authenticated user's server-side metadata (`current_user["id"]` — never client-supplied owner ID), returning `403`/`404` on mismatch.
     - Sets `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, and safe `Content-Disposition`.
   - Frontend fetches private media via Axios (`API.get(..., { responseType: "blob" })` — using `Authorization: Bearer` header, **never** putting JWTs in URLs) and creates/revokes `URL.createObjectURL(...)` for `<img src>` and resume preview/download!
4. **Idempotent Verified Account Deletion (`FILE-03`):**
   - `ProfileService.delete_account` first captures and positively validates all owned media references from the target user's stored DB metadata (`profilePhoto`, `resumeUrl`, `career.resumeUrl`, `pendingResumeDeletion`, and any tracked `mediaAssets` entries) **before** deleting the user document and user-scoped collections.
   - Deletes only verified owned files via `StorageProvider` (`is_relative_to` + ownership match), handles missing files idempotently, and guarantees another user's files are never touched.

---

## 3. Verification Strategy

- **Database isolation:** Strictly `127.0.0.1:27017/interview_ai_test` (never `interview_ai`, never `interview_ai_uat`).
- **Filesystem isolation:** Strictly `pytest` `tmp_path` overriding `settings.UPLOAD_DIR` (never touching real `backend/uploads/`).
- **Frontend verification:** `node frontend/node_modules/vite/bin/vite.js build frontend` after frontend changes.
