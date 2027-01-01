---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# Codebase Concerns

**Analysis Date:** 2026-12-17

## Tech Debt

**Monolithic Page Components & Service Modules:**
- Issue: Several core backend services and frontend pages exceed 1,000–1,700 lines, bundling multiple domains, embedded static catalogs, prompt templates, and UI sub-views into single files.
- Files: `backend/services_py/assessment_service.py` (1,748 lines), `backend/services_py/ai_teacher.py` (1,468 lines), `backend/services_py/full_domain_catalog.py` (1,326 lines), `backend/services_py/learning_paths_catalog.py` (1,324 lines), `backend/services_py/remediation_service.py` (1,189 lines), `frontend/src/pages/dashboard/Dashboard.jsx` (1,590 lines), `frontend/src/pages/profile/Profile.jsx` (1,568 lines), `frontend/src/pages/learning/TopicDetails.jsx` (1,493 lines), `frontend/src/pages/Interview.jsx` (1,147 lines), `frontend/src/pages/mistakes/MistakeBook.jsx` (1,117 lines), `frontend/src/pages/simulation/ReviewerPortal.jsx` (1,099 lines), `frontend/src/pages/simulation/PlacementSimulation.jsx` (1,041 lines).
- Impact: Increases merge conflicts, slows navigation and code review, couples independent UI tabs/widgets to shared component state, and mixes SQLite sandbox execution (`execute_sandbox_sql` in `backend/services_py/full_domain_catalog.py`) with static curriculum data.
- Fix approach: Split `assessment_service.py` into `assessment_service.py` and `simulation_service.py`; extract `execute_sandbox_sql` into a dedicated `sql_sandbox_service.py`; decompose `Dashboard.jsx`, `Profile.jsx`, and `TopicDetails.jsx` into feature-scoped sub-components and hooks.

**Hardcoded Stub & Placeholder API Responses:**
- Issue: Multiple production API endpoints return static placeholder payloads instead of computing real user-specific data or executing requested actions.
- Files: `backend/routers/career.py` (lines 19–36 `seed_career_advisor` & `generate_career_roadmap`, lines 64–69 `sync_career_memory`), `backend/routers/coding.py` (lines 77–85 `get_hint`), `backend/routers/dashboard.py` (lines 61–65 `get_adaptive_difficulty` hardcoded `tiers`), `backend/routers/interview.py` (lines 146–156 `get_insights`).
- Impact: Frontend features calling these routes display static/fabricated metrics (`"Easy": {"attempts": 2, "accuracy": 100}`, `"completionRate": "100%"`, fixed 2-week roadmap) regardless of actual candidate history.
- Fix approach: Wire `/api/coding/hint` to `ai_provider` / problem-specific hints, compute `/api/dashboard/adaptive-difficulty` tiers and `/api/result/insights` dynamically from `submissions` and `results`, and connect `/api/career-advisor/roadmap` to `intelligence_service` and `company_service`.

**Dual `userId` / `user` Polymorphism Across MongoDB Collections:**
- Issue: Documents across collections store user references inconsistently as `userId` (string or `ObjectId`) or `user` (`ObjectId` or string), forcing defensive `$or` / `$in` queries throughout the codebase.
- Files: `backend/routers/misc.py` (lines 111–112), `backend/services_py/profile_service.py` (line 132), `backend/services_py/scheduler.py` (lines 226–248), `backend/services_py/dashboard_service.py` (lines 21–27, 490).
- Impact: Queries cannot consistently leverage single-field indexes, cascade operations risk missing records, and new queries silently undercount data if a single field name or type is assumed (e.g., `backend/routers/coding.py` line 66 queries only `{"userId": user_id}` while `backend/services_py/coding_service.py` line 38 queries `{"user": user_oid}`).
- Fix approach: Standardize all collections on canonical string `userId` (or `ObjectId` `userId`), run a one-time idempotent migration script, and enforce a shared DB query helper.

**Duplicate Charting Dependencies & Unwired Frontend Tooling:**
- Issue: `frontend/package.json` bundles both `recharts` (`^3.9.2`) and `chart.js` / `react-chartjs-2` (`^4.5.1` / `^5.3.1`), plus `three` (`^0.187.0`). Additionally, `frontend/` has no linter (`eslint`), formatter (`prettier`), type checker, or JS/React test runner configured.
- Files: `frontend/package.json`, `frontend/vite.config.js` (lines 28–34), `frontend/src/components/dashboard/PerformanceChart.jsx` (uses `chart.js` / `react-chartjs-2`), `frontend/src/pages/dashboard/Dashboard.jsx` & `frontend/src/components/ui/ChartWrappers.jsx` (use `recharts`).
- Impact: Increases client bundle weight and maintenance surface across two incompatible charting APIs; lack of ESLint/Prettier permits inconsistent code style and silent React hook/prop defects.
- Fix approach: Consolidate `PerformanceChart.jsx` onto `recharts`, remove `chart.js` and `react-chartjs-2`, and add ESLint + Prettier scripts to `frontend/package.json`.

**Repository Bloat & Accumulated Test/Stage Artifacts:**
- Issue: The workspace contains 87 ad-hoc stage scripts in `backend/scripts/`, extensive historical stage reports/logs/PNGs in `artifacts/`, committed `debug.log` (31 KB) at repo root, committed DB JSON backups in `backend/backups/`, and 662 orphaned upload files (`362` in `backend/uploads/photos/`, `300` in `backend/uploads/resumes/`) left behind by test runs.
- Files: `backend/scripts/`, `backend/backups/`, `backend/uploads/photos/`, `backend/uploads/resumes/`, `artifacts/`, `debug.log`.
- Impact: Clutters search results, inflates local disk and test-run noise, and risks accidentally committing test artifacts (`debug.log` is matched by `*.log` in `.gitignore` only if untracked, while `artifacts/` and `backend/backups/` are unignored).
- Fix approach: Move stage verification reports out of the runtime repo or archive them, delete `debug.log`, configure pytest upload tests to override `settings.UPLOAD_DIR` with `tmp_path`, and purge orphaned test uploads.

**Duplicate Config Helper (`Settings.get_frontend_url` vs `get_frontend_base_url`):**
- Issue: `backend/core/config.py` (`Settings.get_frontend_url`, lines 73–91) contains an older, unhardened implementation that reads `backend/.env` from disk on every call via `dotenv_values` and trusts arbitrary `https://` `Origin`/`Referer` headers, whereas `backend/routers/auth.py` (`get_frontend_base_url`, lines 18–117) implements a strict allowlist-validated version. `scheduler.py` (lines 48, 176, 327, 483, 558) and `misc.py` (line 58) still call `settings.get_frontend_url()`.
- Files: `backend/core/config.py` (lines 73–91), `backend/routers/auth.py` (lines 18–117), `backend/services_py/scheduler.py`, `backend/routers/misc.py`.
- Impact: Repeated disk I/O on `.env` and inconsistent frontend URL resolution rules across email generators.
- Fix approach: Consolidate `get_frontend_base_url` into `core/config.py` or a shared URL utility and remove disk `.env` re-parsing from request/job paths.

**Runtime Module Reloading & Test-Mode Classification Leakage:**
- Issue: `POST /api/misc/send-test-email` calls `importlib.reload(services_py.email_service)` during an HTTP request (`backend/routers/misc.py` lines 51–53), and `ShadowJobService.enqueue_job` infers test/benchmark provenance from user ID string prefixes (`"test_"`, `"load_user_"`, `"mock_"`, `"temp_"`) and payload flags (`backend/services_py/shadow_job_service.py` lines 107–112).
- Files: `backend/routers/misc.py` (lines 51–53), `backend/services_py/shadow_job_service.py` (lines 105–112).
- Impact: `importlib.reload` mutates module globals mid-flight under concurrent requests and breaks singleton identity; prefix-based classification lets a real user with a matching prefix or crafted flag skew audit telemetry.
- Fix approach: Remove `importlib.reload` and read settings cleanly; classify evaluation type solely from server-side environment/context.

## Known Bugs

**LLM Judge Token Usage Metrics Always Recorded as Zero:**
- Symptoms: `shadow_evaluation_jobs` observability and `placementsimulations.shadowLLMJudge` report `0` for `promptTokens`, `completionTokens`, and `totalTokens` on live LLM judge runs.
- Files: `backend/services_py/llm_judge_service.py` (lines 397–401), `backend/services_py/assessment_service.py` (lines 1334–1336).
- Trigger: `LLMJudgeService.evaluate_round` populates `token_usage` with snake_case keys (`"prompt_tokens"`, `"completion_tokens"`, `"total_tokens"`), but `SimulationService._execute_shadow_evaluation` reads camelCase keys (`"promptTokens"`, `"completionTokens"`, `"totalTokens"`).
- Workaround: None; token counts silently default to `0`. Normalize to a single Pydantic model or accept both key casings.

**Account Deletion Fails to Purge Uploaded Photos & Resumes:**
- Symptoms: Deleting a user account leaves all uploaded avatar photos and PDF/DOCX resumes orphaned on disk in `backend/uploads/photos/` and `backend/uploads/resumes/`.
- Files: `backend/services_py/profile_service.py` (line 123), `backend/core/file_security.py` (lines 290–291).
- Trigger: `ProfileService.delete_account` globs `dir_path.glob(f"{user_id}-*")` (hyphen), while `generate_safe_upload_filename` creates filenames formatted as `f"{clean_user}_{clean_prefix}_{token}{clean_ext}"` (underscore).
- Workaround: Manual disk cleanup. Fix by matching `f"{user_id}_*"` (and legacy `f"{user_id}-*"`).

**Production & Multi-Language Execution Broken in `ExecutionSandbox`:**
- Symptoms: Placement Simulation coding rounds always return `"Execution Unavailable"` in production mode even when Judge0 is properly configured and healthy, and non-Python languages (`language_id != 71`) always return `"Execution Unavailable"` in all modes.
- Files: `backend/services_py/execution_sandbox.py` (lines 245–312).
- Trigger: Calling `ExecutionSandbox.execute_simulation_code` with `ENV=production` or `language_id != 71` probes `judge0_service.base_url/about` and unconditionally returns `"Execution Unavailable"` without ever submitting the code to `judge0_service`.
- Workaround: Only Coding Arena (`backend/services_py/coding_service.py` via `judge0_service.execute`) supports live Judge0 execution.

**Error Boundary DOM Mutation in `ProfileHeader.jsx`:**
- Symptoms: Broken profile image `onError` handler directly overwrites `e.target.parentNode.innerHTML` inside a React-managed DOM node (`frontend/src/components/profile/ProfileHeader.jsx` lines 28–32).
- Files: `frontend/src/components/profile/ProfileHeader.jsx` (lines 28–32).
- Trigger: Any 404 or broken `profilePhoto` URL causes React's virtual DOM to fall out of sync with the mutated DOM node on subsequent re-renders.
- Workaround: Replace `innerHTML` mutation with React component state (`const [imgError, setImgError] = useState(false)`).

## Security Considerations

**Client-Trusted Submission Status Bypass in Coding Arena:**
- Risk: Any authenticated user can submit `{"status": "Accepted", "topic": "<topic>", "problemId": "<id>"}` to `POST /api/coding/submit` (or `/api/coding/submissions`) to record a fake `"Accepted"` submission without executing code or passing test cases, and simultaneously mark all unresolved mistakes for that topic as `"resolved": True`.
- Files: `backend/routers/coding.py` (lines 104–142).
- Current mitigation: None on that branch; it short-circuits before `coding_service.submit_code`.
- Recommendations: Remove the `if payload_copy.get("status") and payload_copy.get("topic"):` shortcut so all official submissions are server-evaluated via `coding_service.submit_code`.

**Path Traversal & Cross-Tenant File Read in Resume ATS Endpoint:**
- Risk: `ProfileService.update_profile` permits writing arbitrary values into `career.resumeUrl` via `PUT /api/profile` (`backend/services_py/profile_service.py` lines 87–91). Subsequently, `POST /api/resume/ats/analyze` (when no new file is uploaded) reads `user["career"]["resumeUrl"].split("/uploads/resumes/")[-1]` directly from disk (`backend/routers/resume.py` lines 169–175) without path-containment or ownership checks, allowing reads of other users' resumes or arbitrary files via `../` sequences.
- Files: `backend/services_py/profile_service.py` (lines 82–91), `backend/routers/resume.py` (lines 169–176).
- Current mitigation: None on `career.resumeUrl` updates or path resolution in `ats_analyze`.
- Recommendations: Disallow client mutation of `career.resumeUrl` / `resumeUrl` in `PUT /api/profile`, validate resolved paths with `existing_path.resolve().is_relative_to(resumes_dir.resolve())`, and verify filename prefix ownership.

**Unauthenticated Public Exposure of Uploaded Resumes via `/uploads`:**
- Risk: `backend/main.py` (line 212) mounts `StaticFiles(directory=str(uploads_dir))` at `/uploads` with zero authentication or authorization. Candidate resumes contain PII (emails, phone numbers, addresses, academic history) and are publicly downloadable by anyone possessing the URL.
- Files: `backend/main.py` (line 212), `vercel.json` (lines 8–10), `frontend/vercel.json` (lines 8–10).
- Current mitigation: Filenames include a UUID4 hex token (`generate_safe_upload_filename` in `backend/core/file_security.py` line 288).
- Recommendations: Serve resumes through an authenticated, owner-verified download endpoint (`GET /api/resume/file/{filename}`) instead of static public mounting, keeping only non-sensitive avatars public if needed.

**Stateless JWT Logout & Long Token Lifetime in `localStorage`:**
- Risk: `POST /api/auth/logout` (`backend/routers/auth.py` lines 689–694) does not increment `tokenVersion` or revoke the token; JWTs remain valid for 7 days (`JWT_EXPIRES_DAYS = 7` in `backend/core/config.py` line 24) even after logout. On the frontend, JWTs are stored in `localStorage` (`frontend/src/services/api.js` line 11, `frontend/src/contexts/AuthContext.jsx` lines 15, 70), exposing them to any XSS script.
- Files: `backend/routers/auth.py` (lines 689–694), `backend/core/config.py` (line 24), `frontend/src/services/api.js` (line 11), `frontend/src/contexts/AuthContext.jsx` (lines 15, 70, 76–81).
- Current mitigation: `tokenVersion` check in `get_current_user` (`backend/core/security.py` lines 112–119) invalidates tokens on password reset/change; `DOMPurify` is used in `AIMessageRenderer.jsx` before `dangerouslySetInnerHTML`.
- Recommendations: Increment `tokenVersion` (or maintain a short-lived revocation list) in `POST /api/auth/logout`, have frontend `logout()` call `/api/auth/logout`, and consider moving access tokens to `HttpOnly` cookies with shorter TTLs.

**Gemini API Key Exposure in Exception Logs & Unauthenticated AI Endpoints:**
- Risk: `LLMJudgeService` appends `?key={api_key}` to the Gemini URL (`backend/services_py/llm_judge_service.py` line 364) and logs raw `httpx` exceptions (`logger.warning(f"[LLMJudge] Attempt {attempt+1} exception: {ex}")`, line 438) before sanitization, risking API key leakage in logs if network/HTTP errors include the request URL. Additionally, `POST /api/company/mentor-chat` (`backend/routers/company.py` line 108) and `POST /api/learning/ai-teacher/ask` / `/teacher/chat` (`backend/routers/learning.py` line 124) use `get_optional_user`, allowing unauthenticated callers to consume Gemini API quota.
- Files: `backend/services_py/llm_judge_service.py` (lines 364, 438, 450), `backend/services_py/ai_provider.py` (line 93), `backend/routers/company.py` (line 108), `backend/routers/learning.py` (line 124).
- Current mitigation: `GeminiProvider` passes `x-goog-api-key`? No, it also uses `?key={api_key}` on line 93, though lines 123 and 128 call `.replace(api_key, "[REDACTED]")`.
- Recommendations: Pass Gemini API key via the `x-goog-api-key` HTTP header instead of URL query string; apply `sanitize_error_message` before logging in `llm_judge_service.py`; require `get_current_user` (or strict per-IP quota) on AI chat endpoints.

**Unescaped User Input in MongoDB `$regex` Queries & Proxy-Blind IP Rate Limit in `forgot-password`:**
- Risk: User-supplied strings (`q`, `topic_id`, `status_filter`) are interpolated unescaped into MongoDB `$regex` queries, enabling regex injection / ReDoS. In `POST /api/auth/forgot-password`, IP rate limiting reads `request.client.host` directly (`backend/routers/auth.py` line 347) instead of honoring `TRUST_PROXY_HEADERS`, causing all users behind a reverse proxy to share a single 20-request/15-min IP bucket.
- Files: `backend/routers/misc.py` (lines 173–175, 320), `backend/routers/projects.py` (line 64), `backend/routers/auth.py` (lines 347, 362–371).
- Current mitigation: `login` and `forgot-password` use `re.escape(email_clean)`.
- Recommendations: Wrap all user-derived regex strings with `re.escape()` and enforce length caps; reuse `RateLimiterMiddleware.get_client_ip` logic in `forgot_password`.

**Environment Configuration Hygiene:**
- Risk: `backend/.env` and `frontend/.env` files present - contain environment configuration; ensure strict `.gitignore` enforcement and verify `JWT_SECRET` in deployment is never left at the default `"default_jwt_secret_key"` (`backend/core/config.py` line 22; `backend/main.py` lines 45–50 blocks startup only when `ENV` is `"production"`/`"prod"`, not when `ENVIRONMENT="production"` is set without `ENV`).
- Files: `backend/core/config.py` (lines 11–12, 22), `backend/main.py` (lines 45–50).
- Current mitigation: `.gitignore` excludes `.env`, `backend/.env`, `frontend/.env`; `main.py` checks `settings.ENV`.
- Recommendations: Check both `settings.ENV` and `settings.ENVIRONMENT` in `main.py` startup validation.

## Performance Bottlenecks

**Synchronous Blocking SMTP & Disk Operations Inside Async FastAPI Handlers:**
- Problem: `EmailService.send_email` executes synchronous `smtplib.SMTP(..., timeout=15.0)` and parses `.env` from disk on every call (`backend/services_py/email_service.py` lines 44–50, 112–113, 159–165), and is invoked directly (without `asyncio.to_thread` or `BackgroundTasks`) inside async routes (`register`, `forgot_password`, `reset_password`, `change_password` in `backend/routers/auth.py`, `send_test_email` in `backend/routers/misc.py`).
- Files: `backend/services_py/email_service.py`, `backend/routers/auth.py` (lines 247, 435, 566, 658), `backend/routers/misc.py` (line 77).
- Cause: Blocking socket I/O stalls the single-threaded Uvicorn asyncio event loop for up to 15 seconds per email, freezing all concurrent API requests.
- Improvement path: Dispatch emails via `asyncio.to_thread` or FastAPI `BackgroundTasks`, and cache SMTP settings at startup rather than re-reading `backend/.env`.

**Sequential Per-Testcase External HTTP Calls in `CodingService._evaluate_test_cases`:**
- Problem: Submitting a coding problem loops sequentially over all test cases (`for i, tc in enumerate(test_cases): await judge0_service.execute(...)`), opening a new `httpx.AsyncClient` and waiting for Judge0 compilation/execution on every single test case.
- Files: `backend/services_py/coding_service.py` (lines 127–130), `backend/services_py/judge0_service.py` (lines 153–170).
- Cause: Serial HTTP round-trips + Judge0 polling multiply latency linearly by test-case count (e.g., 10 test cases = 10–30+ seconds).
- Improvement path: Use Judge0 batch submissions (`/submissions/batch`) or bounded `asyncio.gather` concurrency with a shared `httpx.AsyncClient` connection pool.

**In-Memory Aggregation of Up to 10,000 Documents in Shadow Observability:**
- Problem: `ShadowJobService.get_observability_metrics` fetches up to 10,000 full `shadow_evaluation_jobs` documents (including large `payload` and `result` sub-documents) into Python memory to compute counts, averages, and p95 latencies.
- Files: `backend/services_py/shadow_job_service.py` (lines 516–602).
- Cause: Lack of MongoDB projection or `$group` / `$percentile` aggregation pipeline.
- Improvement path: Push status, evaluationType, token, cost, and latency aggregations into a MongoDB aggregation pipeline with field projection.

**N+1 Queries & Unpaginated User Scans in `scheduler.py`:**
- Problem: `daily_reminder_job` and `weekly_summary_job` stream every user in `users` and execute 4–6 sequential `count_documents` / `find_one` / `distinct` queries per user (`submissions`, `assessmentattempts`, `interviewsessions`, `results`).
- Files: `backend/services_py/scheduler.py` (lines 53–101, 180–250).
- Cause: Per-user query loop instead of bulk aggregation over the 7-day window.
- Improvement path: Pre-aggregate 7-day user activity counts via `$group` queries across `submissions`, `assessmentattempts`, and `interviewsessions`, and batch user processing.

## Fragile Areas

**Database Index Guard Blocking Production Auto-Indexing & Failing OAuth Closed:**
- Files: `backend/core/database.py` (lines 351–513, 523–685, 714–721), `backend/routers/auth.py` (lines 742–748).
- Why fragile: `ensure_indexes()` exits early if `db_name == "interview_ai"`, and `verify_or_create_results_unique_index` / `verify_or_create_oauth_indexes` refuse automatic index creation on any database not named `interview_ai_test` on loopback (`127.0.0.1`). Meanwhile, `GET /api/auth/google` (and callback) fails closed with HTTP `503 Service Unavailable` if `is_oauth_indexes_valid(db)` returns `False`, and SJT evaluation fails with `503` if `is_results_unique_index_valid(db)` returns `False`.
- Safe modification: Any fresh staging/production database (e.g., MongoDB Atlas) requires manually running index migration scripts before OAuth login or SJT evaluation can work; altering collection schemas or index names breaks startup/runtime checks unless `database.py` definitions and migration scripts stay synchronized.
- Test coverage: Tested for index-guard refusal in `backend/tests/test_stage5_5_1_index_guard.py` and `backend/tests/test_stage6_1_oauth_hardening.py`, but no automated CI check verifies production Atlas cluster readiness.

**Rate Limiter Path Matching Gaps & Bypass Surface:**
- Files: `backend/core/rate_limiter.py` (lines 105–114), `backend/main.py` (lines 222–233).
- Why fragile: `main.py` mounts routers under plural aliases (`/api/interviews`, `/api/assessments`), and newer AI/upload routes exist (`/api/resume/ats/analyze`, `/api/company/mentor-chat`, `/api/simulation/submit`, `/api/auth/forgot-password`), but `RateLimiterMiddleware` only applies tight limits to exact paths (`/api/interview/generate`, `/api/resume/upload`, `/api/resume/analyze`, `/api/coding/*`, `/api/learning/teacher*`). Requests to `/api/interviews/generate`, `/api/resume/ats/analyze`, or `/api/company/mentor-chat` fall into the 200 req/min general bucket.
- Safe modification: Switch from hardcoded exact-string `path in (...)` checks to prefix/route-group matching covering all aliases.
- Test coverage: `backend/tests/test_rate_limiter_security.py` tests configured paths, leaving alias and mentor/ATS routes uncovered.

**Cross-Collection Learning/Progress & Mistake Synchronization:**
- Files: `backend/services_py/coding_service.py`, `backend/services_py/aptitude_service.py`, `backend/services_py/remediation_service.py`, `backend/services_py/mistake_service.py`, `backend/services_py/dashboard_service.py`.
- Why fragile: Progress, mistakes, and remediation effects span `submissions`, `mistakes`, `mistake_effects`, `codingprogresses`, `learningprogresses`, `assessmentattempts`, and `placementsimulations` without multi-document MongoDB transactions (standalone local MongoDB does not support transactions without a replica set). Partial failures between writes require compensating idempotency keys (`submission_claims`, `mistake_effects`).
- Safe modification: Never write directly to `mistakes` or `submissions` from routers (as `backend/routers/coding.py` lines 104–142 currently does); route all attempts through service-layer idempotent ledger methods.
- Test coverage: Covered for coding/aptitude concurrency in `backend/tests/test_submission_concurrency_and_integrity.py` and `backend/tests/test_durable_mistake_accounting.py`.

**`async` / `Motor` Event-Loop Rebinding Singleton (`core/database.py`):**
- Files: `backend/core/database.py` (lines 14–15, 218–256).
- Why fragile: Module-level globals `client` and `db` are shared across requests and rebound dynamically whenever `client_loop != current_loop` (a workaround for pytest function-scoped event loops). Calling `get_database()` across concurrent tasks during loop transitions can recreate `AsyncIOMotorClient` without closing the prior client, leaking sockets.
- Safe modification: Keep a single long-lived client per worker in production; close previous client instances when rebinding in test suites.

## Scaling Limits

**In-Process Global State Breaks Horizontal & Multi-Worker Scaling:**
- Current capacity: Single Uvicorn worker process (`backend/Procfile` runs single-process `uvicorn main:app`).
- Limit: Adding `--workers > 1` or scaling to multiple container instances splits:
  1. `RateLimiterMiddleware.requests` (`backend/core/rate_limiter.py` lines 21, 16 `MAX_RATE_LIMIT_KEYS = 5000`), multiplying rate-limit allowances by worker count and evicting keys via FIFO slice when >5,000 keys accumulate.
  2. `EventBus` (`backend/core/event_bus.py` lines 16–18), where events emitted in worker A are never seen by listeners or deduplication caches in worker B.
  3. `AITeacherService.pending_chats` (`backend/services_py/ai_teacher.py` lines 287–288, `MAX_PENDING_CHATS = 300`), causing polling (`get_chat_status`) in a multi-worker deployment to 404 when routed to a different worker.
  4. `APScheduler` (`backend/services_py/scheduler.py` line 22), spawning N concurrent scheduler loops that execute redundant `users` scans and duplicate `inApp` notifications (no unique index on `notifications.dedupeKey` in `backend/core/database.py` line 740).
  5. `QuotaManager.get_metrics()` (`backend/services_py/quota_manager.py` lines 51–55, 274–289), reporting per-process telemetry rather than cluster-wide metrics.
- Scaling path: Move rate limiting, event bus, and `pending_chats` to Redis; run `APScheduler` and `ShadowJobService` workers as dedicated singleton background processes rather than inside web worker lifespans.

**Unbounded In-Memory Caches & Outbox Buffers:**
- Current capacity: Uncapped RAM growth over process uptime.
- Limit:
  1. `EmailService.outbox` (`backend/services_py/email_service.py` lines 11–18, 96–195) appends every email sent (full HTML/text bodies, including password reset links) to `sys._interviewpilot_email_outbox` forever with zero eviction or size cap.
  2. `LLMJudgeService._cache` (`backend/services_py/llm_judge_service.py` lines 38–39, 423) stores `LLMJudgeEvaluation` objects in a plain `dict` and only checks TTL on cache hit, never pruning expired entries or capping entry count.
- Scaling path: Disable in-memory `EmailService.outbox` in production (only populate in `EMAIL_TEST_MODE` or test runs with a `collections.deque(maxlen=100)`), and replace `LLMJudgeService._cache` with a bounded LRU cache (`maxsize` + periodic TTL sweep) or Redis.

**Local Filesystem Ephemeral Uploads (`backend/uploads/`):**
- Current capacity: Bound to single-host local disk (`settings.UPLOAD_DIR`).
- Limit: Ephemeral PaaS filesystems (e.g., Render, referenced in `vercel.json` destination `https://interviewpilot-api.onrender.com`) wipe local `uploads/` on every redeploy/restart and cannot share uploaded photos/resumes across horizontally scaled instances.
- Scaling path: Migrate photo and resume binary storage to S3/R2/GCS or MongoDB GridFS with signed/authenticated retrieval.

**Fixed Local Subprocess Concurrency Cap (`ExecutionSandbox._SEMAPHORE`):**
- Current capacity: `threading.Semaphore(5)` (`backend/services_py/execution_sandbox.py` line 201), synchronous `subprocess.Popen` called from `async` route handlers (`backend/services_py/assessment_service.py` line 1202, 1503).
- Limit: More than 5 concurrent simulation coding submissions block FastAPI worker threads waiting on the semaphore and `proc.communicate()`.
- Scaling path: Offload execution to remote Judge0 / containerized worker queues via async HTTP/queue dispatch.

## Dependencies at Risk

**No Lockfile or Pinned Exact Versions for Python Dependencies:**
- Risk: `backend/requirements.txt` uses open-ended `>=` constraints (e.g., `fastapi>=0.115.0`, `pydantic>=2.8.0`, `motor>=3.5.0`, `pyjwt>=2.9.0`, `pymupdf>=1.24.0,<1.26.0`) with no `requirements.lock` / `poetry.lock` / `uv.lock`, and `python-dotenv` is imported directly in `backend/core/config.py`, `backend/services_py/ai_provider.py`, and `backend/services_py/email_service.py` without being explicitly listed in `backend/requirements.txt` (relying on transitive installation via `pydantic-settings` / `uvicorn`).
- Impact: Non-reproducible builds across environments and risk of breaking upgrades on fresh deploys.
- Migration plan: Add `python-dotenv` explicitly to `backend/requirements.txt` and generate a pinned lockfile (`pip-compile` or `uv lock`).

**Direct `sys.modules` Monkeypatching in `sandbox_runner.py` & Windows-Specific `ctypes` Job Objects:**
- Risk: `backend/services_py/sandbox_runner.py` (lines 12–34) relies on Python-level monkeypatching (`sys.modules[mod] = None`, `builtins.open` string-matching wrapper) rather than OS-level seccomp/containers, and `backend/services_py/execution_sandbox.py` (lines 69–185) only implements memory/process-tree limits on `win32` via `ctypes.windll.kernel32` (POSIX/Linux deployments have no `RLIMIT_AS` / `RLIMIT_NPROC` `preexec_fn` fallback in `subprocess.Popen` lines 353–361).
- Impact: Local sandbox has zero memory/process-count isolation on Linux hosts and can be bypassed via `importlib` or alternative stdlib file APIs (`os.open`, `io.FileIO`, `pathlib`) if ever enabled outside trusted test inputs.
- Migration plan: Enforce `preexec_fn` `resource.setrlimit` + process-group `os.setsid`/`os.killpg` on POSIX, and ensure production strictly uses isolated Judge0 containers.

**External AI Model Name Churn (`gemini-3.1-flash-lite`, `gemini-3.8-flash`):**
- Risk: Default and fallback model identifiers in `backend/core/config.py` (lines 36–39) and `backend/services_py/ai_provider.py` (lines 26–31) hardcode preview/versioned Gemini model slugs.
- Impact: Model deprecation or 404 responses degrade AI Teacher, Interview Generation, and LLM Judge back to deterministic heuristic templates.
- Migration plan: Keep `GEMINI_MODEL` / `GEMINI_MODEL_FALLBACKS` externally configured and add startup health logging for model availability.

**Frontend Security & Bundle Footprint (`dompurify`, `marked`, `three`, `jspdf`):**
- Risk: `AIMessageRenderer.jsx` (lines 222–245) renders AI-generated markdown and inline SVGs via `marked.parse` + `DOMPurify.sanitize` + `dangerouslySetInnerHTML`, including SVG profile (`USE_PROFILES: { html: true, svg: true, svgFilters: true }`). Keeping `dompurify` patched and strictly audited is critical to prevent mXSS/SVG script execution.
- Impact: Any `dompurify` vulnerability or unsafe tag configuration exposes `localStorage` JWT tokens to XSS.
- Migration plan: Pin/update `dompurify` regularly, disable inline `<svg>` in general markdown blocks (`USE_PROFILES: { html: true }` only, rendering SVGs exclusively inside sanitized fenced `svg` blocks), and audit `jspdf` / `three` bundle sizes.

## Missing Critical Features

**Frontend Automated Test Suite, Linter & CI/CD Pipeline:**
- Problem: `frontend/` contains zero unit, component, or integration tests (`package.json` only defines `dev`, `build`, `preview`), no ESLint/Prettier config, and no `.github/workflows/` CI configuration exists in the repository.
- Blocks: Automated regression detection on PRs, frontend component unit testing, and guaranteed `npm run build` + `pytest` gating before deployment.

**Authenticated File Serving & Cloud Object Storage:**
- Problem: Candidate resumes and photos are stored on local disk (`backend/uploads/`) and served publicly without authorization checks.
- Blocks: Multi-instance backend scaling, persistent storage on ephemeral cloud hosts (Render), and privacy-compliant resume access control.

**Real Token Revocation / Refresh Token Rotation:**
- Problem: `POST /api/auth/logout` is a no-op and access tokens are valid for 7 days without refresh-token rotation.
- Blocks: Immediate session termination on logout or suspected token compromise without forcing a password reset.

**Production-Ready Remote Code Execution in Placement Simulation:**
- Problem: `ExecutionSandbox.execute_simulation_code` cannot dispatch to Judge0 in production or for non-Python languages (`backend/services_py/execution_sandbox.py` lines 245–312).
- Blocks: Live multi-language coding evaluation in the Placement Simulation module under `ENV=production`.

## Test Coverage Gaps

**Zero Frontend Unit/Component Tests (`frontend/src/`):**
- What's not tested: All React hooks (`useAuth.js`, `useDashboardData.js`, `useInterviewData.js`, `useCodingData.js`, `useResumeData.js`, `useSpeech.js`), `API` axios interceptors (`frontend/src/services/api.js`), `AIMessageRenderer.jsx` sanitization/rendering, `ErrorBoundary.jsx`, and state reducers/forms across 40+ pages.
- Files: `frontend/src/**`, `frontend/package.json`.
- Risk: UI regressions, broken API payload mappings, and XSS/DOM rendering bugs (like `ProfileHeader.jsx` `innerHTML`) go undetected unless manually exercised by backend Playwright E2E scripts.
- Priority: High

**Missing Automated Tests for `projects.py`, `scheduler.py` Live Cron Execution, and `misc.py` Utilities:**
- What's not tested: `backend/routers/projects.py` CRUD/progress edge cases (`compute_project_progress`, regex status filtering), `backend/routers/misc.py` (`/api/exam-patterns/*`, `/api/user-actions/*`, `/api/knowledge/search`, `/api/misc/send-test-email`), and `backend/services_py/email_service.py` live SMTP path and outbox memory growth.
- Files: `backend/routers/projects.py`, `backend/routers/misc.py`, `backend/services_py/scheduler.py`, `backend/services_py/email_service.py`.
- Risk: Unchecked regex injection, `importlib.reload` concurrency bugs, and blocking SMTP calls in async handlers remain unverified under automated tests.
- Priority: Medium

**Missing Security Regression Tests for `coding.py` Bypass & `resume.py` Path Traversal:**
- What's not tested: Sending `status`/`topic` directly to `POST /api/coding/submit` to bypass code evaluation, or setting `career.resumeUrl` via `PUT /api/profile` before calling `POST /api/resume/ats/analyze`.
- Files: `backend/routers/coding.py` (lines 104–142), `backend/routers/resume.py` (lines 169–176), `backend/services_py/profile_service.py` (lines 87–91).
- Risk: Critical integrity and cross-tenant file read vulnerabilities have no failing security tests guarding against them.
- Priority: High

**No Automated CI Execution of Existing 81 Backend Test Files:**
- What's not tested: Tests in `backend/tests/` (including 18 Playwright browser tests and 63 API/service tests) require manual local invocation against a running `127.0.0.1:27017` MongoDB `interview_ai_test` instance (`backend/core/database.py` lines 44–216); no GitHub Actions or CI runner enforces them automatically.
- Files: `backend/tests/*.py`, `backend/pytest.ini`, `backend/tests/conftest.py`.
- Risk: Regressions can be committed without running the full suite, and test runs leave artifacts on disk (`backend/uploads/`).
- Priority: Medium

---

*Concerns audit: 2026-12-17*
