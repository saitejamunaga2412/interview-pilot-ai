# Context

Running topic-keyed notes extracted from classified `DOC` sources.

## Topic: Authentication, Login & Rate Limiter Verification

- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_login_verification_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_readiness_report.md

DATA_a3f9c21b_START
Status: Verified with Limitations (2026-09-26_login_verification_report.md, 21:45 IST, commit 1fa92ea) / READY FOR DEPLOYMENT REVIEW (VERIFIED) (2026-09-26_release_readiness_report.md, 22:42 IST, commit 6a039dd).

Login Bug Investigation & Fixes:
1. Rate Limiting Cross-Pollution & Rejection: Backend rate limiter (RateLimiterMiddleware) enforces 30 requests per minute on /api/auth/login and /api/auth/register. Created backend/tests_py/conftest.py with an autouse=True fixture clearing rate limiter tracking between test runs while maintaining production limits.
2. Case & Whitespace Inconsistency in Form Submissions: Updated Login.jsx and Register.jsx to execute `const cleanEmail = form.email.trim().toLowerCase();` and unified server-side normalization.
3. Response Envelope Inconsistency in Password Recovery: Updated backend/routers/auth.py so `reset_password` exposes both direct token attributes and unified `data: { token, user }` payload.
4. Dedicated Verification Suite: Created backend/tests_py/test_login_auth_verification.py verifying registration (200), valid login (200), invalid password (401 "Invalid email or password"), non-existent email (401 "Invalid email or password"), protected route access (200 valid / 401 missing or tampered), and cascade deletion (200, subsequent token rejected with 401).

Live Server Auth Audit (test_live_server_auth.py against http://localhost:5000):
- User registration: HTTP 200, JWT token returned and valid.
- Login with registered credentials: HTTP 200, JWT token issued.
- Login with wrong password: HTTP 401 Unauthorized, "Invalid email or password".
- Protected profile access with Bearer token: HTTP 200, email matching.
- Anonymous profile access without token: HTTP 401 Unauthorized.
DATA_a3f9c21b_END

## Topic: Notification System Bug Fix & Verification

- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_notification_bug_fix_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_login_verification_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_qa_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_readiness_report.md

DATA_7e4d80f2_START
Root Cause (2026-09-26_notification_bug_fix_report.md, commit 56bef20):
- `GET /api/notifications` returned `{ "success": True, "data": notes }` where `notes` was a list, while `TopProductBar.jsx` and `NotificationCenter.jsx` read `data?.notifications || []`. Calling `.notifications` on an Array evaluated to `undefined`, rendering empty states despite `GET /api/notifications/unread-count` returning `{"data": {"count": 1}}`.
- `backend/routers/notifications.py` and `notification_service.py` previously did not accept `page`, `limit`, `type`, or `unreadOnly`.

Fixes Applied:
- `backend/services_py/notification_service.py`: Upgraded `NotificationService.get_notifications` to accept `user_id`, `limit`, `page`, `type_filter`, `unread_only`; added case-insensitive category mapping (`recommendation`, `learning`, `coding`, `interview`, `progress`, `system`); implemented pagination (`total`, `unreadCount`, `totalPages`); updated `mark_read` and `delete_notification` for both ObjectId and string IDs; deduplication locking via MongoDB unique index on `dedupeKey` and preference checking prior to sending.
- `backend/routers/notifications.py`: Updated `GET /api/notifications` to return backward-compatible `data` list alongside `notifications`, `total`, `unreadCount`, `page`, `limit`, `totalPages`; added `POST /api/notifications/trigger-test` (and `/trigger`).
- `frontend/src/services/notificationApi.js`: Standardized `fetchNotifications` to extract lists from `data.notifications`, `data.data`, or `data.data.notifications`; exported `triggerTestNotification`.
- `frontend/src/components/layout/TopProductBar.jsx` and `frontend/src/pages/notifications/NotificationCenter.jsx`: Standardized `_id || id` keys, reactive unread tab updates, and "Trigger Practice Alert" empty-state action. (Note: `2026-09-26_release_qa_report.md` refers to `Header.jsx` & `NotificationCenter.jsx` for commit `56bef20`.)
- `backend/tests_py/test_notification_flow_regression.py`: Automated pytest suite passed (1 passed in 0.94s). Browser verification conducted on `http://localhost:5173`.

Remaining Limitations:
- Real inbox delivery requires live Gmail SMTP app password in `backend/.env` (`SMTP_PASS` and `SMTP_USER`).
- Notification badge currently polls every 45 seconds or updates on user interaction (no WebSockets/SSE or Web Push yet).
DATA_7e4d80f2_END

## Topic: Platform Features, Bug Fixes & Release Verification

- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_qa_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_readiness_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_login_verification_report.md

DATA_19b6e5a4_START
Additional Bugs Fixed & Verified:
- Mock Interview Score Evaluation (commit 42b3c9a): Updated `interview_service.py` with integer fallback parsing and a floor credit (45%) for substantive text responses (>= 4 words) regardless of Gemini quota states.
- Mock Interview Device Fallback: Updated `frontend/src/pages/Interview.jsx` and `backend/routers/interview.py` with camera toggle states, clear permission-denied messaging, and manual text response fallback. Real-time speech recognition requires Web Speech API support (e.g., Chrome, Edge); webcam/mic sensors require browser permission grant.
- Learning Curriculum Cold Start (commit 42b3c9a): Implemented `CURRICULUM_TOPICS` in `learning_service.py` with 22 curated topics across DSA, non-linear structures, algorithms, runtimes, and system design as deterministic fallback when DB collections are unseeded.
- Learning Topics Endpoint Alias (commit 6a039dd): Added `@router.get("/topics")` in `backend/routers/learning.py`.
- Projects API Response Contract (commit 6a039dd): Unified `GET /api/projects` in `backend/routers/projects.py` to include `"data": serialized` (`{ "success": true, "data": [...] }`).
- Resume ATS PDF Export (commit 6a039dd): Implemented `exportAtsReportPdf` using `jsPDF` and `jspdf-autotable` in `frontend/src/services/reportService.js` and added download button in `frontend/src/pages/resume/ATSAnalysis.jsx` (also summarized under `Resume.jsx` in `2026-09-26_release_qa_report.md`).
- AI Teacher Markdown & Visual Block Rendering: Added `frontend/src/components/learning/AIMessageRenderer.jsx` and updated `AITeacher.jsx` for syntax highlighting, copy actions, and interactive algorithm visualizations.

Verified Modules (20 features / 16 domains / 13 live server modules):
- Landing (`/` & `/landing`), Registration/Login/Reset/JWT Auth, Dashboard & Placement Journey (`/dashboard`, `/journey`), Learning Roadmaps (`/learning`), AI Teacher & RAG Assistant (22-prompt quality suite; requires valid `GEMINI_API_KEY` for live generation with intelligent fallback when quotas exceeded), Aptitude Practice (`/aptitude`), Coding Arena & Judge0 Execution (`/arena`; requires active `JUDGE0_URL`/`JUDGE0_API_KEY` for external cloud instance), AI Mock Interviews (`/interview`), Resume Builder & ATS (`/resume`), Career Advisor (`/advisor` / `/career-advisor`), Analytics & Reports (`/history`, `/api/result/download-report/{sessionId}`), Project Management (`/projects`), DSA Visualizers, Mistake Book (`/mistakes`), Notifications (`/notifications`), Profile & Settings (`/profile`, `/settings`; 2MB photo / 5MB resume limits), Privacy Controls & Account Cascade Deletion, Admin Health (`/api/health`), Responsive Design, Multi-Tenant User Isolation.
DATA_19b6e5a4_END

## Topic: Automated Test Suites, Frontend Build & Git Checkpoints

- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_login_verification_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_notification_bug_fix_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_qa_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_readiness_report.md

DATA_c82a4f09_START
Backend Automated Test Suite:
- `python -m pytest backend/tests_py -q` (Python 3.11.9, pytest 9.1.1, Windows, Local MongoDB): 79 passed, 0 failed, 0 skipped in 251.93s (100% pass rate across 26 test suites), including `test_login_auth_verification.py` (1 passed), `test_complete_email_and_password_system.py` (5 passed), `test_personalized_journey.py` (10 passed), `test_multi_user_and_platform_e2e.py` (4 passed), `test_rate_limiter_security.py` (3 passed), `test_complete_suite.py` (1 passed), `test_visual_learning.py` (1 passed), `test_resume_ats.py` (10 passed), `test_projects.py` (5 passed).
- `pytest tests_py/test_notification_flow_regression.py tests_py/test_complete_suite.py`: 2 passed in 30.51s.
- `python scratch/verify_all_modules_live.py`: All 13 modules passed against `http://localhost:5000`.

Frontend Production Build:
- `npm run build` in `frontend/` using Vite v7.3.5 (React 19): 3,219 modules transformed, 0 errors, 0 warnings (`dist/index.html` 1.64 kB, `dist/assets/index-*.css` 201.13 kB, clean chunking in ~8.09s–10.85s across runs).

Repository & Commits (Remote: `https://github.com/saitejamunaga2412/interview-pilot-ai.git`, Branch: `main`):
- `56bef20`: notification list and unread badge mismatch fix
- `db087fb`: notification bug fix and verification report
- `42b3c9a`: curriculum topics fallback and robust mock interview score evaluation
- `ed3eb0f`: final release report
- `1fa92ea`: login verification report checkpoint
- `6a039dd`: release readiness report checkpoint (learning `/topics` alias, projects `data` field, ATS PDF export)
- Working tree confirmed clean; no unauthorized production deployment performed.
DATA_c82a4f09_END

## Topic: Security & Multi-Tenant Isolation

- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_login_verification_report.md
- source: d:/Interview-Pilot-AI/docs/audit-history/2026-09-26_release_readiness_report.md
- source: d:/Interview-Pilot-AI/docs/DEPLOYMENT_AND_RECOVERY.md

DATA_5d71b3e8_START
- Password Hashing & JWT: Passwords hashed with bcrypt (salt rounds = 10); timing-attack-resistant comparison; signed JWTs with HS256 and configurable expiration.
- Multi-Tenant Isolation: All user resource queries (dashboard, interviews, results, mistakes, notifications, projects, resume analyses) filter strictly by `userId = current_user["id"]`. Verified via `test_multi_user_strict_isolation_three_users` and `test_case_7_strict_user_isolation`.
- Rate Limiting: Sliding-window limits on `/api/auth/login` (30/min), `/api/auth/register` (30/min), password recovery (15-min window), and expensive AI/code endpoints. Spoofed `x-test-client` headers rejected in production and standard development environments.
- Secret Protection: `.env` files (`backend/.env`, `frontend/.env`) excluded via `.gitignore`; zero secrets committed; `/api/health` redacts secret keys.
- Upload & CORS Controls: Explicit allowed CORS origins and local developer regex; MIME validation and size limits (2MB photos, 5MB resumes). Persistent uploads (`uploads/photos`, `uploads/resumes`) must be mounted to durable volumes; least-privilege IAM roles for storage and database users.
DATA_5d71b3e8_END

## Topic: Production Deployment, Environment Configuration & Disaster Recovery

- source: d:/Interview-Pilot-AI/docs/DEPLOYMENT_AND_RECOVERY.md

DATA_f04c92a7_START
Stack: Python 3.11/FastAPI, React (Vite), MongoDB, Google Gemini 3.8 Flash (`GEMINI_MODEL=gemini-3.8-flash`), Judge0 remote code execution.

Required `.env` Configuration:
- Core: `ENVIRONMENT=production`, `PORT=5000`, `FRONTEND_URL`
- Database: `MONGO_URI`
- Auth: `JWT_SECRET` (strong random 64-character secret)
- AI & Execution: `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.8-flash`, `JUDGE0_URL=https://judge0-ce.p.rapidapi.com`, `JUDGE0_API_KEY`
- Email Notifications (Optional / Production Mailer): `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`, `EMAIL_TEST_MODE=false`
- Notification Scheduler: `ENABLE_SCHEDULER=true`, `DAILY_REMINDER_CRON="0 8 * * *"`, `WEEKLY_SUMMARY_CRON="0 9 * * 0"`, `NOTIFICATION_TIMEZONE="UTC"`

Backup Strategy & Retention:
- Automated Daily Full Snapshot every 24 hours at `02:00 UTC` via `mongodump --uri="$MONGODB_URI" --gzip --archive="./backups/interviewpilot_backup_${TIMESTAMP}.archive"`.
- Pre-Deployment Backup prior to major database migration or release.
- Retention: 14 days daily, 60 days weekly, 1 year monthly archived to cold storage (e.g., AWS S3 Glacier).

Disaster Recovery & Health Verification:
1. Verify host readiness: `mongosh "$TARGET_MONGODB_URI" --eval "db.runCommand({ ping: 1 })"`.
2. Restore archive: `mongorestore --uri="$TARGET_MONGODB_URI" --gzip --archive="./backups/interviewpilot_backup_<TIMESTAMP>.archive" --drop`.
3. Verify integrity & indexes on `interviewpilot` DB (`users`, `interviewsessions`, `questions` document counts and `db.users.getIndexes()`).
4. Query `GET /api/health` expecting HTTP 200 with `status: "healthy"` and `services` (`database: "connected"`, `aiProvider: "gemini_configured"`, `sandboxExecution: "judge0_configured"`, `emailNotifications: "configured"`, `scheduler: "active"`).
DATA_f04c92a7_END
