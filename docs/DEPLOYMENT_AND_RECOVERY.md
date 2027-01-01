# InterviewPilot AI — Deployment & Disaster Recovery Guide

## 1. Architecture Overview
InterviewPilot AI runs as a **first-party same-origin proxy** topology across three managed services:
- **Frontend (Vercel):** React 19 + Vite 7 + Tailwind CSS v4 SPA (`frontend/`). Rewrites `/api/*` and `/uploads/*` to the Render backend so browser API exchanges stay same-origin (`vercel.json` and `frontend/vercel.json`).
- **Backend (Render):** Python 3.11 + FastAPI + Motor/PyMongo ASGI service (`backend/Procfile`: `uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000}`).
- **Database (MongoDB Atlas):** Dedicated staging database **`interviewpilot_staging`** for staging deployment and smoke testing.
- **External Integrations:** Google Gemini REST API (`ai_provider.py`), remote Judge0 sandbox (`judge0_service.py` — no local `subprocess` fallback), Google OAuth 2.0 + PKCE, and SMTP email (`email_service.py`).

### Database Isolation Policy
- **Staging database:** **`interviewpilot_staging`** (isolated Atlas database with a least-privilege user scoped **only** to `interviewpilot_staging`).
- **Protected databases (NEVER target for staging, seeding, backup, or restore examples):**
  - `interview_ai` — protected local/development database.
  - `interview_ai_uat` — protected UAT database.
  - `interview_ai_test` — reserved exclusively for automated `pytest` suites on `127.0.0.1:27017`.

---

## 2. Uploaded Files on Render's Ephemeral Disk (Options & Estimated Costs)
Render's default container filesystem (`UPLOAD_DIR`, containing `photos/` and `resumes/`) is **ephemeral**: every redeploy, restart, or spin-down wipes uploaded files while MongoDB still holds their metadata references. `backend/core/storage.py` abstracts file operations behind the `StorageProvider` Protocol so moving to object storage does not require rewriting routers.

> **Pricing Notice:** All prices below are rough estimates and **must be confirmed** against each provider's current pricing page before provisioning resources.

| Option | Persistence | Estimated Cost *(confirm current pricing)* | Notes | Status |
|---|---|---|---|---|
| **E. Render Temporary Disk** | **Lost on every redeploy/restart** | **\$0/mo** on Render Free tier *(confirm)* | Zero setup; broken avatar/resume links after redeploys | **Approved for first staging smoke test with synthetic files ONLY** |
| **B. Cloudflare R2** (S3-compatible) | Durable, multi-instance | Free tier up to 10 GB storage / 1M Class A ops / 10M Class B ops, \$0 egress; then ~\$0.015/GB/mo *(confirm)* | Works with Render Free tier; requires implementing an `R2StorageProvider` adapter | **REQUIRED before real users** (as a separate approved task) |
| **A. Render Persistent Disk** | Survives deploys on a single instance | ~\$0.25/GB/mo + requires paid Render web service (Starter ~\$7/mo) *(confirm)* | Zero code changes (`UPLOAD_DIR=/var/data/uploads`); single-instance only | Optional alternative if staying on single-instance Render |
| **C. AWS S3 / Backblaze B2** | Durable, multi-instance | S3 ~\$0.023/GB/mo + egress; B2 free up to 10 GB then ~\$0.006/GB/mo *(confirm)* | Requires new `StorageProvider` adapter + IAM key rotation | Alternative to R2 |
| **D. MongoDB GridFS** | Inside Atlas DB | Consumes Atlas storage quota (e.g., 512 MB on M0) *(confirm)* | Fills free-tier Atlas quickly with 5 MB resumes | Deferred to v2 (not recommended on M0) |

---

## 3. Environment Variable Names (Names Only — Zero Values)
Configure all secret values directly inside **Render Dashboard** and **Vercel Dashboard**. Never commit `.env` files or secret values.

### Backend (Render) — Required
- `PYTHON_VERSION` *(Render runtime selector — pin an exact Python 3.11 patch version, e.g., `3.11.9` to match the verified local `.venv`)*
- `ENV` *(or `ENVIRONMENT` — do not set both to conflicting values; set **`ENV=production`** for public staging so fail-closed production security guards are active)*
- `PORT`
- `FRONTEND_URL` *(HTTPS non-localhost origin required when `ENV=production`; before the first Render deploy, set the planned Vercel HTTPS URL or temporary valid `https://` origin, then update to the exact assigned `https://<staging-app>.vercel.app` URL and redeploy Render)*
- `TRUST_PROXY_HEADERS` *(set to `true` when behind Vercel/Render proxy)*
- `TRUSTED_PROXY_IPS` *(explicit IP/CIDR allowlist; wildcard `*` fails startup in `backend/core/config.py` — **exact Render peer CIDR is currently unresolved**, see Section 7)*
- `MONGO_URI` *(URI path must explicitly include `interviewpilot_staging` for staging — **CRITICAL:** if unset, `backend/core/config.py` defaults to `interview_ai`; always verify before starting)*
- `DB_NAME` *(must match the database path in `MONGO_URI`; defaults to `interview_ai` if unset)*
- `JWT_SECRET` *(strong random secret, >= 16 chars; default/weak values fail startup in production)*
- `GEMINI_API_KEY`
- `GEMINI_MODEL` *(code default in `backend/core/config.py`: `gemini-3.1-flash-lite`; verify against active deployment config)*
- `JUDGE0_URL`
- `JUDGE0_API_KEY`

### Backend (Render) — Optional / Feature-Specific
- `JWT_ALGORITHM` *(code default: `HS256`)*
- `JWT_EXPIRES_DAYS` *(code default: `7`)*
- `GEMINI_MODEL_FALLBACKS` *(code default: `gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3-flash-preview`)*
- `GEMINI_MAX_RETRIES` *(code default: `2` total attempts per model)*
- `GEMINI_TIMEOUT` *(code default: `25.0`)*
- `JUDGE0_CONNECT_TIMEOUT` *(code default: `5.0`)*
- `JUDGE0_TIMEOUT` *(code default: `25.0`)*
- `JUDGE0_POLL_INTERVAL` *(code default: `1.0`)*
- `JUDGE0_MAX_POLL_ATTEMPTS` *(code default: `15`)*
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`
- `OAUTH_COOKIE_SAMESITE`
- `OAUTH_REQUIRE_CUSTOM_HEADER`
- `SMTP_HOST`
- `SMTP_PORT` *(code default: `587`)*
- `SMTP_USER`
- `SMTP_PASS`
- `SMTP_FROM`
- `EMAIL_TEST_MODE` *(code default: `false`)*
- `ENABLE_SCHEDULER`
- `DAILY_REMINDER_CRON`
- `WEEKLY_SUMMARY_CRON`
- `NOTIFICATION_TIMEZONE`
- `UPLOAD_DIR`
- `PHOTO_MAX_SIZE_MB` *(code default: `2`)*
- `RESUME_MAX_SIZE_MB` *(code default: `5`)*
- `ENABLE_LLM_JUDGE` *(code default: `false`)*
- `LLM_JUDGE_MODE` *(code default: `off`)*
- `LLM_JUDGE_BACKGROUND` *(code default: `false`)*
- `LLM_JUDGE_TIMEOUT` *(code default: `15.0`)*
- `LLM_JUDGE_MAX_RETRIES` *(code default: `3`)*
- `LLM_JUDGE_STALE_TIMEOUT_SEC` *(code default: `60.0`)*
- `LLM_JUDGE_WORKER_POLL_INTERVAL_SEC` *(code default: `2.0`)*
- `LLM_JUDGE_RPM_LIMIT` *(code default: `15`)*
- `LLM_JUDGE_BASE_BACKOFF_SEC` *(code default: `1.0`)*
- `LLM_JUDGE_MAX_BACKOFF_SEC` *(code default: `30.0`)*

### Frontend (Vercel)
- `VITE_API_URL` *(leave empty or `/api` for the recommended same-origin Vercel rewrite topology)*

---

## 4. Database Tooling & Guardrails (Exact CLI Behavior)

### A. Index Verification & Safe Creation — `backend/scripts/manage_db_indexes.py`
- **Flags:** `--db <name>` (required, no default), `--dry-run` (default, non-mutating), `--verify` (strictly read-only; exits `1` if any index is missing, incompatible, or blocked by duplicates), `--apply` (creates **missing compatible** indexes only), `--uri-env <VAR>` (default `MONGO_URI`).
- **Safety behavior:**
  - URL-decodes, trims, and case-insensitively hard-rejects `interview_ai` and `interview_ai_uat` **before** constructing `MongoClient` (exits `2`).
  - Rejects URIs missing a database path and enforces exact `--db == uri_db` match (exits `2`).
  - Runs duplicate preflight checks for `results` (`uniq_results_user_session_qidx`) and `oauth_identities` (`uniq_oauth_provider_user`).
  - Never drops or replaces existing indexes.
  - On connection/DB errors, prints only `[ERROR] Database operation failed (<ExceptionType>).` (no exception text or URI) and exits `1`.
- **Commands (set `MONGO_URI` in the shell environment; never paste URIs into committed files):**
  - *Bash:*
    ```bash
    python backend/scripts/manage_db_indexes.py --db interviewpilot_staging --verify
    python backend/scripts/manage_db_indexes.py --db interviewpilot_staging --dry-run
    python backend/scripts/manage_db_indexes.py --db interviewpilot_staging --apply
    python backend/scripts/manage_db_indexes.py --db interviewpilot_staging --verify
    ```
  - *PowerShell:*
    ```powershell
    .venv\Scripts\python.exe backend\scripts\manage_db_indexes.py --db interviewpilot_staging --verify
    .venv\Scripts\python.exe backend\scripts\manage_db_indexes.py --db interviewpilot_staging --dry-run
    .venv\Scripts\python.exe backend\scripts\manage_db_indexes.py --db interviewpilot_staging --apply
    .venv\Scripts\python.exe backend\scripts\manage_db_indexes.py --db interviewpilot_staging --verify
    ```

### B. Static Catalogue Seeding — `backend/scripts/seed_catalog.py`
- **Flags:** `--db <name>` (required, no default), `--dry-run` (default, does not construct `MongoClient`), `--apply` (insert-only via `$setOnInsert`; **no `--overwrite` option**), `--uri-env <VAR>` (default `MONGO_URI`).
- **Safety behavior:**
  - URL-decodes, trims, and case-insensitively hard-rejects `interview_ai`, `interview_ai_uat`, and `interview_ai_test` **before** constructing `MongoClient` (exits `2`).
  - Strict hardcoded allowlist: **`interviewpilot_staging` only** (cannot be widened by environment variables).
  - Enforces exact `--db == uri_db` match (exits `2`).
  - Reads **only** reviewed static JSON files under `backend/scripts/data/` (`company.json`, `coding.json`, `aptitude.json`, `hr.json`, `roadmaps.json`) into `companyprofiles`, `questions`, `problems`, and `knowledgetopics`.
  - Never overwrites existing matching documents; reports `inserted` and `already_existed` counts.
  - Never imports or invokes `backend/scripts/build_synthetic_catalog.py`.
  - On connection/DB errors, prints only `[ERROR] Database operation failed (<ExceptionType>).` and exits `1`.
- **Commands:**
  - *Bash:*
    ```bash
    python backend/scripts/seed_catalog.py --db interviewpilot_staging --dry-run
    python backend/scripts/seed_catalog.py --db interviewpilot_staging --apply
    ```
  - *PowerShell:*
    ```powershell
    .venv\Scripts\python.exe backend\scripts\seed_catalog.py --db interviewpilot_staging --dry-run
    .venv\Scripts\python.exe backend\scripts\seed_catalog.py --db interviewpilot_staging --apply
    ```

---

## 5. Deployment Order & Rollback Steps

### Step 1: MongoDB Atlas (`interviewpilot_staging`)
1. Create the isolated staging database `interviewpilot_staging` and a least-privilege DB user scoped **only** to `interviewpilot_staging`.
2. Configure Network Access allowlisting.
3. Capture a baseline snapshot or `mongodump` archive before applying changes.
- **Rollback:** Revoke/rotate the staging DB user if misconfigured; restore `interviewpilot_staging` from snapshot if data is corrupted.

### Step 2: Indexes & Static Catalogue Seed
1. Run `manage_db_indexes.py --db interviewpilot_staging --verify`, then `--dry-run`, then (after review) `--apply`, then `--verify` again (expect exit code `0`).
2. Run `seed_catalog.py --db interviewpilot_staging --dry-run`, then (after review) `--apply` (confirm `inserted` and `already_existed` counts).
- **Rollback:** Manually drop any newly created staging-only index if incompatible (never automated). Restore `interviewpilot_staging` from the Step 1 snapshot if needed.

### Step 3: Render Backend Service
1. Create a Web Service with Root Directory `backend`, set `PYTHON_VERSION` to an exact Python 3.11 version (e.g., `3.11.9`) in Render Environment Variables, Build Command `pip install -r requirements.lock`, and Start Command from `backend/Procfile`:
   `uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000}`
2. Enter required and optional env vars (Section 3) in Render Dashboard:
   - **WARNING:** An unset `MONGO_URI` or `DB_NAME` defaults to `interview_ai` (`backend/core/config.py`). Explicitly set `DB_NAME=interviewpilot_staging` and a matching `MONGO_URI` path **before** starting the service.
   - Set **`ENV=production`** for public staging so production security guards (HTTPS `FRONTEND_URL`, strong `JWT_SECRET`, Judge0-only code execution) are enforced.
   - Before the first Render deploy (when the Vercel URL may not exist yet), set `FRONTEND_URL` to your planned `https://<staging-app>.vercel.app` URL (or another valid non-localhost `https://` origin) so startup validation passes; update it immediately after Step 4 and redeploy.
3. For the **first staging smoke test only**, temporary disk is acceptable using **synthetic files only**. Provision **Cloudflare R2** before allowing real users (separate approved task).
4. Verify `GET https://<render-staging-url>/api/health` returns HTTP `200` with `"database": "interviewpilot_staging"`, `"services.database": "connected"`, and `"services.databaseName": "interviewpilot_staging"` (per `backend/routers/misc.py`).
- **Rollback:** In Render Dashboard → **Events / Deploys** → trigger **Rollback** to the previous healthy deploy (or suspend the service if configuration/secrets are invalid). Rotate any exposed secret immediately.

### Step 4: Vercel Frontend Service
1. Confirm **both** `vercel.json` and `frontend/vercel.json` rewrite `/api/:match*` and `/uploads/:match*` to the exact live Render URL from Step 3, preserving `Cache-Control: private, no-store, no-cache, must-revalidate, max-age=0` on `/api/(.*)`.
2. Connect the repository with Root Directory `frontend`, Build Command `npm run build`, Output Directory `dist`, and `VITE_API_URL=/api`.
3. Deploy and capture the live `https://<staging-app>.vercel.app` URL.
4. Update `FRONTEND_URL` and `GOOGLE_REDIRECT_URI` on Render (and Authorized Redirect URIs in Google Cloud Console) to match the Vercel URL, then redeploy Render.
- **Rollback:** In Vercel Dashboard → **Deployments** → promote the previous healthy deployment (**Instant Rollback**). Revert `FRONTEND_URL` / `GOOGLE_REDIRECT_URI` if rolled back.

---

## 6. Backup & Disaster Recovery (`interviewpilot_staging` Only)
Always pass the staging URI via environment variable — never hardcode credentials or target `interview_ai` / `interview_ai_uat`.

### Backup (`mongodump`)
> **WARNING:** Store backup archives outside the repository (e.g., `$HOME/interviewpilot-backups`) and **never commit backups** or database dumps to Git.

- *Bash:*
  ```bash
  BACKUP_DIR="$HOME/interviewpilot-backups"
  mkdir -p "$BACKUP_DIR"
  TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
  mongodump --uri="$STAGING_MONGO_URI" --db="interviewpilot_staging" --gzip --archive="$BACKUP_DIR/interviewpilot_staging_${TIMESTAMP}.archive"
  ```
- *PowerShell:*
  ```powershell
  $BackupDir = "$HOME\interviewpilot-backups"
  New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
  $Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
  mongodump --uri="$env:STAGING_MONGO_URI" --db="interviewpilot_staging" --gzip --archive="$BackupDir\interviewpilot_staging_$Timestamp.archive"
  ```

### Restore (`mongorestore`)
1. Confirm connectivity and target database name is `interviewpilot_staging`:
   - *Bash:*
     ```bash
     mongosh "$STAGING_MONGO_URI" --eval "db.getName(); db.runCommand({ ping: 1 })"
     ```
   - *PowerShell:*
     ```powershell
     mongosh "$env:STAGING_MONGO_URI" --eval "db.getName(); db.runCommand({ ping: 1 })"
     ```
2. Restore from archive (**requires explicit authorization before using `--drop`**, because `--drop` deletes existing collections in `interviewpilot_staging` before restoring):
   - *Bash:*
     ```bash
     mongorestore --uri="$STAGING_MONGO_URI" --nsInclude="interviewpilot_staging.*" --gzip --archive="$HOME/interviewpilot-backups/interviewpilot_staging_<TIMESTAMP>.archive" --drop
     ```
   - *PowerShell:*
     ```powershell
     mongorestore --uri="$env:STAGING_MONGO_URI" --nsInclude="interviewpilot_staging.*" --gzip --archive="$HOME\interviewpilot-backups\interviewpilot_staging_<TIMESTAMP>.archive" --drop
     ```
3. Re-verify indexes read-only:
   - *Bash:*
     ```bash
     python backend/scripts/manage_db_indexes.py --db interviewpilot_staging --verify
     ```
   - *PowerShell:*
     ```powershell
     .venv\Scripts\python.exe backend\scripts\manage_db_indexes.py --db interviewpilot_staging --verify
     ```
4. Verify API health (per `backend/routers/misc.py`, `"database"` is the database name and `"services.database"` is the connection status):
   - *Bash:*
     ```bash
     curl -i https://<staging-app>.vercel.app/api/health
     ```
   - *PowerShell:*
     ```powershell
     Invoke-RestMethod -Uri "https://<staging-app>.vercel.app/api/health" | ConvertTo-Json -Depth 4
     ```
   Confirm HTTP `200`, `"database": "interviewpilot_staging"`, `"services.database": "connected"`, and `"services.databaseName": "interviewpilot_staging"`.

---

## 7. Security & Operational Notes
- Never commit `.env` files, API keys, SMTP passwords, JWT secrets, or MongoDB URIs.
- **Gemini quota:** Active RPM, TPM, RPD, and billing tier are **not** returned in `200 OK` API headers. Check your project's live limits directly in [Google AI Studio](https://aistudio.google.com/) (Dashboard → Usage / Rate limits) or Google Cloud Console → Generative Language API → Quotas, and enable billing if needed before production traffic.
- **`TRUSTED_PROXY_IPS` on Render (UNRESOLVED):** `backend/core/config.py` rejects wildcard `*` and `backend/core/proxy_utils.py` fails closed to `[]` unless `request.client.host` matches an explicit IP/CIDR in `TRUSTED_PROXY_IPS`. The exact peer IP/CIDR Render presents to Uvicorn is **unresolved** until observed on the live staging service. To resolve: check Render's proxy/networking documentation and log `request.client.host` on the first staging deployment (without exposing client secrets), then configure that exact CIDR/IP. Do not guess or set `*`.
- **Render Free tier:** Sleeps when idle (causing cold-start latency) and wipes ephemeral uploads on restart/redeploy.
- **Cloudflare R2 gate:** Do **not** onboard real users with uploaded resumes/photos until Cloudflare R2 durable storage is implemented and verified in a separate approved task.
