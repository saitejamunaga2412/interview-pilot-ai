# Phase 6 — Staging Deployment & Smoke Test Checklist (`DEP-03`)

**Status:** Documents & read-only checks complete. **No staging environment is deployed yet** — every live check below is marked **`NOT YET RUN`**.

**Git Baseline:**
- Phase 6 Plan `06-01` committed: `672caa2`
- Phase 6 Plan `06-02` committed: `e22df43`
- PR #1 (`phase-5-ci-validation` → `main`): **Open / Unmerged** (do not merge without explicit approval)

---

## 1. Read-Only `vercel.json` Alignment Check

| File | SHA-256 | `/api/:match*` Destination | `/uploads/:match*` Destination | `Cache-Control` on `/api/(.*)` |
|---|---|---|---|---|
| `vercel.json` | `5571A044C08AFB160B79D572AB00346C6032944D0B1FE367FA9C165EFA78DD33` | `https://interviewpilot-api.onrender.com/api/:match*` | `https://interviewpilot-api.onrender.com/uploads/:match*` | `private, no-store, no-cache, must-revalidate, max-age=0` |
| `frontend/vercel.json` | `B3E06C8B24415AD192FA99B30D8686B0C8C09CE4119A0F46E35F74DEE7D6644F` | `https://interviewpilot-api.onrender.com/api/:match*` | `https://interviewpilot-api.onrender.com/uploads/:match*` | `private, no-store, no-cache, must-revalidate, max-age=0` |

- **Config match:** **CONFIRMED** — `Compare-Object` found zero JSON/content differences; the only difference is one trailing blank line in root `vercel.json`.
- **Render backend URL status:** **`UNCONFIRMED`** — `https://interviewpilot-api.onrender.com/api/health` timed out after 75s during pre-deployment checks because the app is not yet deployed. Re-check and update **both** `vercel.json` and `frontend/vercel.json` together once Render assigns the real staging URL.

---

## 2. Mandatory Safety & Operational Gates (Pre-Deploy)
- [ ] Target database is strictly **`interviewpilot_staging`** (never `interview_ai`, `interview_ai_uat`, or `interview_ai_test`).
- [ ] Least-privilege Atlas user scoped **only** to `interviewpilot_staging`.
- [ ] Baseline `mongodump` backup stored **outside the repository** (`$HOME/interviewpilot-backups` / `$HOME\interviewpilot-backups`); never commit backups.
- [ ] `ENV=production` set on Render for public staging; `MONGO_URI` and `DB_NAME=interviewpilot_staging` explicitly verified (unset defaults to `interview_ai`).
- [ ] `PYTHON_VERSION` pinned to an exact Python 3.11 patch version (e.g., `3.11.9`) on Render.
- [ ] `TRUSTED_PROXY_IPS` marked **UNRESOLVED** — never set `*`; observe `request.client.host` on first Render deploy before configuring the exact CIDR/IP.
- [ ] **Uploads policy:** Render temporary disk is approved **only** for the first staging smoke test with **synthetic files only**. **Cloudflare R2** (`R2StorageProvider`) is **required before real users**, as a separate approved task.
- [ ] **Gemini quota:** Check active project RPM/TPM/RPD in Google AI Studio (`https://aistudio.google.com/`) before production traffic.

---

## 3. Ordered Deployment Sequence & Rollback

| Stage | Action | Rollback | Status |
|---|---|---|---|
| **1. Merge / Branch Gate** | Confirm CI passes on target commit; review uncommitted local changes; decide staging branch vs. PR #1 merge | Do not merge; revert commit if already merged | `NOT YET RUN` |
| **2. MongoDB Atlas** | Create `interviewpilot_staging`, least-privilege user, Network Access, baseline snapshot | Revoke staging user; restore snapshot | `NOT YET RUN` |
| **3. Indexes & Seed CLIs** | Run `manage_db_indexes.py --db interviewpilot_staging` (`--verify` → `--dry-run` → `--apply` → `--verify`), then `seed_catalog.py --db interviewpilot_staging` (`--dry-run` → `--apply`, insert-only `$setOnInsert`) | Manually drop incompatible staging-only indexes (never automated); restore snapshot | `NOT YET RUN` |
| **4. Render Backend** | Deploy `backend/` with `PYTHON_VERSION`, `ENV=production`, `pip install -r requirements.lock`, `backend/Procfile` start command, and all required env vars | Render Dashboard → **Events / Deploys** → **Rollback** (or suspend service); rotate exposed secrets | `NOT YET RUN` |
| **5. Vercel Frontend** | Sync both `vercel.json` files to live Render URL; deploy `frontend/` with `VITE_API_URL=/api`; update `FRONTEND_URL` & `GOOGLE_REDIRECT_URI` on Render/Google Console and redeploy Render | Vercel Dashboard → **Deployments** → **Instant Rollback**; revert `FRONTEND_URL`/`GOOGLE_REDIRECT_URI` | `NOT YET RUN` |

---

## 4. Post-Deployment Staging Smoke Test Checklist (Synthetic Data Only)

Every live check below is **`NOT YET RUN`** until staging is deployed and explicitly approved for smoke testing:

| # | Check | Expected Evidence | Status |
|---|---|---|---|
| 1 | **Health & Same-Origin Proxy** | `GET https://<vercel-url>/api/health` → HTTP `200`, `"database": "interviewpilot_staging"`, `"services.database": "connected"`, `"services.databaseName": "interviewpilot_staging"`, `Cache-Control: private, no-store...` | `NOT YET RUN` |
| 2 | **Public Pages & Errors** | Landing, Login, Register, Forgot Password load with `0` console errors, `0` `pageerror`s, `0` unexpected 4xx/5xx requests | `NOT YET RUN` |
| 3 | **Auth Lifecycle & Revocation (`SEC-02`)** | Register synthetic user → Login → `GET /api/profile` `200` → Logout → Confirm previous JWT returns `401` immediately | `NOT YET RUN` |
| 4 | **Google OAuth** *(if configured)* | Redirect URI matches Vercel URL; single ticket exchange succeeds; replay returns `400` | `NOT YET RUN` |
| 5 | **Seeded Catalogue & Lessons** | Coding Arena & Company Preparation show seeded items (not `0 of 0`); `/learning/python-oop` and `/learning/operating-systems` render authored lessons; `/api/dashboard/daily-plan` returns `200` (not `404`) | `NOT YET RUN` |
| 6 | **Live Judge0 Execution** | Run `print(42)` (Python) and `console.log(42)` (JS) → `Accepted`, `stdout: "42\n"`, `stderr: null` | `NOT YET RUN` |
| 7 | **Live Gemini Provenance** | Trigger 1 Career Advisor roadmap and 1 Learning/Company/Interview request → HTTP `200` and honest AI vs. fallback provenance label | `NOT YET RUN` |
| 8 | **Media Upload & Privacy (`FILE-01..03`)** | Upload **synthetic** photo & PDF resume → owner preview works → unauthenticated request to resume returns `401`/`403` *(persistence across redeploy requires Cloudflare R2 task before real users)* | `NOT YET RUN` |
| 9 | **SMTP Delivery** | Send 1 test email to an authorized inbox → SMTP accepted + confirm Inbox vs. Spam placement | `NOT YET RUN` |
| 10 | **Mobile Viewport (`390×844`)** | No horizontal overflow; navigation usable | `NOT YET RUN` |
| 11 | **Cleanup** | Delete synthetic smoke-test user(s) via `DELETE /api/profile` and verify owned synthetic media files are removed | `NOT YET RUN` |
| 12 | **Proxy Peer Check** | Observe `request.client.host` on Render to resolve `TRUSTED_PROXY_IPS` (no wildcard `*`) | `NOT YET RUN` |
