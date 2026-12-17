---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# External Integrations

**Analysis Date:** 2026-12-17

## APIs & External Services

**Generative AI & LLM Evaluation:**
- Google Gemini REST API (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) - Powers AI Teacher, mock interview question generation/evaluation, resume improvement, career advice, and Stage 8.5 LLM-as-a-Judge evaluation (`backend/services_py/ai_provider.py`, `backend/services_py/llm_judge_service.py`)
  - SDK/Client: Direct REST calls via `httpx.AsyncClient` (no official Google GenAI SDK installed)
  - Models: Configurable primary model `GEMINI_MODEL` (default `gemini-3.1-flash-lite`) with ordered fallback list `GEMINI_MODEL_FALLBACKS` (`gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3-flash-preview`)
  - Rate/Quota Control: Multi-process token-bucket limiter (`QuotaManager` in `backend/services_py/quota_manager.py`) backed by MongoDB `system_rate_limits` collection (`LLM_JUDGE_RPM_LIMIT`, default `15` RPM) plus exponential backoff with jitter
  - Auth: `GEMINI_API_KEY`

**Remote Code Execution Sandbox:**
- Judge0 (RapidAPI or self-hosted Judge0 CE) - Executes untrusted candidate code for Python (`71`), JavaScript (`63`), Java (`62`), C++ (`54`), C (`50`), and TypeScript (`74`) (`backend/services_py/judge0_service.py`, `backend/services_py/execution_sandbox.py`)
  - SDK/Client: `httpx.AsyncClient` calling `{JUDGE0_URL}/submissions?base64_encoded=true&wait=true` and polling `{JUDGE0_URL}/submissions/{token}`
  - Production Fail-Closed Policy: In `production` (`execution_sandbox.py`), missing `JUDGE0_URL` or `JUDGE0_API_KEY` disables execution with `Execution Unavailable` rather than falling back to local subprocesses; `MOCK_JUDGE0=true` enables deterministic test mocking
  - Auth: `JUDGE0_URL`, `JUDGE0_API_KEY` (sent via `X-RapidAPI-Key` / `X-RapidAPI-Host` / `X-Auth-Token`)

**Email Delivery:**
- SMTP Mailer (e.g., Gmail SMTP / Mailgun) - Sends welcome, password-reset, password-changed security alerts, daily reminders, weekly/monthly summaries, and test verification emails (`backend/services_py/email_service.py`, `backend/services_py/scheduler.py`)
  - SDK/Client: Python stdlib `smtplib.SMTP` with `STARTTLS` and `email.mime`
  - Safe Mode: Automatically suppresses live SMTP dispatch during `pytest` runs, when `EMAIL_TEST_MODE=true`, when SMTP credentials are unset, or for placeholder domains (`@example.com`, `@test.com`, etc.), recording entries to an in-memory outbox instead
  - Auth: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`

**Client-Side Fonts & Browser APIs:**
- Google Fonts CDN (`https://fonts.googleapis.com`, `https://fonts.gstatic.com`) - Loads Space Grotesk, Inter, JetBrains Mono, and Plus Jakarta Sans (`frontend/index.html`)
- Browser Web Speech API (`window.SpeechRecognition` / `window.webkitSpeechRecognition`, `window.speechSynthesis`) & `navigator.mediaDevices` - Client-side voice interview STT/TTS and media capture (`frontend/src/hooks/useSpeech.js`, `frontend/src/pages/Interview.jsx`)

## Data Storage

**Databases:**
- MongoDB (`interview_ai` in dev, `interview_ai_test` strictly enforced for tests via `validate_database_safety` in `backend/core/database.py`)
  - Connection: `MONGO_URI`, `DB_NAME` (`backend/core/config.py`)
  - Client: `motor.motor_asyncio.AsyncIOMotorClient` + `pymongo` (`backend/core/database.py`)
  - Key Collections: `users`, `interviewsessions`, `results`, `mistakes`, `mistake_effects`, `notifications`, `notification_deliveries`, `progress`, `assessmentattempts`, `questions`, `resumeanalyses`, `projects`, `submissions`, `submission_claims` (TTL), `knowledgetopics`, `companyprogresses`, `exampatterns`, `usertargets`, `oauth_identities`, `oauth_transactions` (TTL), `oauth_tickets` (TTL), `shadow_evaluation_jobs`, `system_rate_limits`

**File Storage:**
- Local filesystem only (`backend/uploads/photos/`, `backend/uploads/resumes/`), served by FastAPI `StaticFiles` at `/uploads` (`backend/main.py`, `backend/core/config.py`) and proxied via Vite/Vercel rewrites. Magic-byte and structure validation enforced by `backend/core/file_security.py` and `backend/core/upload_guard.py`.

**Caching & Queuing:**
- MongoDB-backed durable queue (`shadow_evaluation_jobs` collection) for async LLM-as-a-Judge shadow evaluation (`backend/services_py/shadow_job_service.py`)
- In-memory TTL cache (`self._cache`, 1-hour TTL) in `LLMJudgeService` (`backend/services_py/llm_judge_service.py`)
- In-memory sliding-window request store in `RateLimiterMiddleware` (`backend/core/rate_limiter.py`)
- No Redis or Memcached detected

## Authentication & Identity

**Auth Providers:**
- Custom Email/Password Authentication - `bcrypt` password hashing and HS256 JWT tokens with `tokenVersion` revocation (`backend/core/security.py`, `backend/routers/auth.py`)
- Google OAuth 2.0 / OpenID Connect (`backend/services_py/oauth_service.py`, `backend/routers/auth.py`, `backend/core/oauth_security.py`)
  - Flow: Authorization Code Flow with PKCE (`S256`), `state`, `nonce`, and `HttpOnly` browser-binding cookie (`ip_oauth_binding`)
  - Endpoints: `https://accounts.google.com/o/oauth2/v2/auth`, `https://oauth2.googleapis.com/token`, and JWKS verification against `https://www.googleapis.com/oauth2/v3/certs` (`PyJWKClient` enforcing `RS256`, `iss`, `aud`, `azp`, `nonce`, `email_verified`)
  - Handoff: Issues a 60-second single-use exchange ticket (`oauth_tickets`) exchanged via `POST /api/auth/google/exchange` with `X-OAuth-Exchange` CSRF header (`frontend/src/pages/AuthCallback.jsx`)
  - Auth: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`

## Monitoring & Observability

**Error Tracking:**
- None (no Sentry, Datadog, or external APM SDK configured; handled by FastAPI global exception handler in `backend/main.py`)

**Logs:**
- Python `logging.getLogger("uvicorn.error")` and `uvicorn.access` with `SensitiveQueryFilter` redacting `token`, `code`, `ticket`, `state`, and `secret` query parameters (`backend/main.py`)
- Health endpoint `GET /api/health` and `GET /health` reporting MongoDB, Gemini, Judge0, SMTP, and APScheduler status (`backend/routers/misc.py`)

## CI/CD & Deployment

**Hosting:**
- Frontend: Vercel static hosting + edge reverse proxy (`vercel.json`, `frontend/vercel.json`) rewriting `/api/*` and `/uploads/*` to `https://interviewpilot-api.onrender.com`
- Backend: Render web service (`backend/Procfile` running `uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000}`)

**CI Pipeline:**
- None detected (no `.github/workflows/` or CI config files in repo)

## Environment Configuration

**Required env vars:**
- Backend (`backend/.env.example`, `backend/core/config.py`): `PORT`, `ENV`/`ENVIRONMENT`, `FRONTEND_URL`, `TRUST_PROXY_HEADERS`, `MONGO_URI`, `DB_NAME`, `JWT_SECRET`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `JUDGE0_URL`, `JUDGE0_API_KEY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`, `ENABLE_SCHEDULER`
- Frontend (`frontend/.env.example`): `VITE_API_URL` (defaults to `/api`), optional `VITE_API_PROXY_TARGET` (dev server only in `frontend/vite.config.js`)

**Secrets location:**
- Local `.env` files (`backend/.env`, `frontend/.env` — present locally, excluded from reads/output) and hosting provider environment variable stores (Render / Vercel)

## Webhooks & Callbacks

**Incoming:**
- `GET /api/auth/google/callback` (`backend/routers/auth.py`) - Google OAuth 2.0 authorization code redirect callback

**Outgoing:**
- None (Judge0 uses synchronous wait/polling; Gemini uses synchronous request/response; no outbound webhook dispatchers configured)

---

*Integration audit: 2026-12-17*
