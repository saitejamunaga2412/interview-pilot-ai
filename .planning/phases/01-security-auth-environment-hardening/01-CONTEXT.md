# Phase 1: Security, Auth & Environment Hardening - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Deliver fail-closed security enforcement across Phase 1 (`SEC-01`–`SEC-06`):
- Authoritative server-side coding submission evaluation and input bounds (`SEC-01`)
- Stateful `tokenVersion` JWT revocation on logout (`SEC-02`)
- Authentication and alias-safe rate limiting across AI chat, hint, and code execution endpoints while keeping the student-facing AI Tutor chatbot UI removed (`SEC-03`)
- Trusted-proxy CIDR allowlist IP resolution and `$regex` escaping/bounds (`SEC-04`)
- `x-goog-api-key` header transmission and shared log secret redaction (`SEC-05`)
- Canonical `ENV`/`ENVIRONMENT` startup validation preserving local dev and `interview_ai_test` (`SEC-06`)

</domain>

<decisions>
## Implementation Decisions

### Coding Submit & Input Limits (`SEC-01`)
- **D-01:** Remove the client-trusted `status`/`topic` bypass in `backend/routers/coding.py:104-142` and reject any payload containing a client-supplied `status` field with HTTP `400`; all submissions on `POST /api/coding/submit` and `POST /api/coding/submissions` execute solely through `coding_service.submit_code`.
- **D-02:** Enforce strict server-side input bounds on `POST /api/coding/execute` and `POST /api/coding/submit`: 64 KB maximum source code size, 16 KB maximum `stdin` size, and an explicit programming language allowlist (`python`, `javascript`, `typescript`, `java`, `cpp`, `c` and their Judge0 IDs `71`, `63`, `74`, `62`, `54`, `50`).

### Logout Scope & Client Cleanup (`SEC-02`)
- **D-03:** Preserve the existing `tokenVersion` mechanism (`backend/core/security.py`); `POST /api/auth/logout` requires `Depends(get_current_user)` (returning `401` if missing/invalid) and increments `tokenVersion` in MongoDB, immediately invalidating all active JWTs for that user.
- **D-04:** Frontend `logout()` in `frontend/src/contexts/AuthContext.jsx` invokes `POST /api/auth/logout` best-effort and clears `localStorage.token`, auth state, and module-level hook caches inside a `finally` block so client logout still completes cleanly if the network call fails.

### AI & Code Endpoint Security (`SEC-03`)
- **D-05:** Enforce `Depends(get_current_user)` on `/api/learning/ai-teacher/ask`, `/api/learning/teacher/chat`, `/api/learning/teacher/status/{chat_id}` (user-scoped), `/api/company/mentor-chat`, `/api/coding/execute`, and `/api/coding/hint`.
- **D-06:** Apply the strict `45 req/min` rate-limit tier to `/api/coding/hint` and `/api/company/mentor-chat`, and refactor `RateLimiterMiddleware` (`backend/core/rate_limiter.py`) to match route prefixes/aliases across all singular and plural mounts (`/api/interview` & `/api/interviews`, `/api/assessment` & `/api/assessments`).
- **D-07:** Keep the student-facing AI Tutor chatbot UI removed; hardening legacy backend AI endpoints must not reintroduce chatbot UI components (`GlobalAITutor`) into the active app shell or routes.

### Trusted Proxy & Regex Hardening (`SEC-04`)
- **D-08:** Never allow wildcard (`*`) trusted proxy configurations. Parse `X-Forwarded-For` (and `X-Forwarded-Proto`) only when `TRUST_PROXY_HEADERS=true` AND `request.client.host` matches an explicitly configured `TRUSTED_PROXY_IPS` IP/CIDR allowlist, using right-to-left hop-walking to select the rightmost untrusted client IP.
- **D-09:** Unify `POST /api/auth/forgot-password`, `RateLimiterMiddleware.get_client_ip`, and `backend/core/oauth_security.py` on the shared trusted-proxy IP/scheme helper so reverse-proxy IP spoofing is blocked consistently.
- **D-10:** Escape all user-supplied `$regex` inputs in `backend/routers/misc.py` and `backend/routers/projects.py` with `re.escape()` and reject inputs exceeding 100 characters with HTTP `400`.

### Gemini API Key Protection (`SEC-05`)
- **D-11:** Transmit the Gemini API key via the `x-goog-api-key` HTTP request header instead of `?key=` URL query strings in `backend/services_py/ai_provider.py` and `backend/services_py/llm_judge_service.py`.
- **D-12:** Introduce a shared secret redaction helper (`sanitize_error_message` / `redact_secrets`) scrubbing Gemini, Judge0, OAuth, and JWT secrets (plus `key=` and `Bearer` patterns) across AI/execution/global exception logs.

### Canonical Env Precedence (`SEC-06`)
- **D-13:** Define canonical environment values `{development, test, staging, production}` (normalizing `dev` → `development`, `prod` → `production`) in `backend/core/config.py`.
- **D-14:** Track whether `ENV` and `ENVIRONMENT` were explicitly configured (via OS env or `.env`): fail startup (`RuntimeError`) if both are explicitly set and resolve to conflicting canonical environments; if only one is explicitly set, honor it (so `ENVIRONMENT=production` on Render activates production mode cleanly).
- **D-15:** Enforce strong `JWT_SECRET` rejection when `canonical_env == "production"`, while preserving local `development` and isolated `test` (`interview_ai_test`) execution.

### Per-Phase Testing Gate
- **D-16 [informational]:** Phase 1 plans must include and execute unit, integration, and regression tests covering `SEC-01`–`SEC-06` under `127.0.0.1:27017/interview_ai_test` (with mocked Gemini/Judge0/SMTP) plus `npm run build` for frontend logout changes before Phase 1 can be marked complete.

### the agent's Discretion
- Exact module/helper placement for the shared trusted-proxy IP parser, secret redactor, and canonical environment resolver (`backend/core/`).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project & Requirements
- `.planning/PROJECT.md` — Core value, constraints, and decision baseline
- `.planning/REQUIREMENTS.md` — `SEC-01` through `SEC-06` and `TEST-01` acceptance criteria
- `.planning/ROADMAP.md` — Phase 1 goal, mandatory per-phase testing gate, and success criteria

### Target Codebase Files
- `backend/routers/coding.py` — Coding Arena routes (`/execute`, `/hint`, `/submit`, `/submissions`)
- `backend/services_py/coding_service.py` — Authoritative `submit_code` and `execute_code` service logic
- `backend/routers/auth.py` — `forgot_password` IP limit and `logout` endpoint
- `backend/core/security.py` — `get_current_user` and `tokenVersion` verification
- `backend/core/rate_limiter.py` — `RateLimiterMiddleware`, `get_client_ip`, and route-tier limits
- `backend/core/oauth_security.py` — `TRUST_PROXY_HEADERS` checks in OAuth cookie/topology helpers
- `backend/routers/learning.py` — `/ai-teacher/ask`, `/teacher/chat`, `/teacher/status/{chat_id}`
- `backend/routers/company.py` — `/mentor-chat`
- `backend/routers/misc.py` — Similar-question and knowledge-search `$regex` queries
- `backend/routers/projects.py` — Project status filter `$regex` query
- `backend/services_py/ai_provider.py` — Gemini REST client (`?key=` URL -> header, log sanitization)
- `backend/services_py/llm_judge_service.py` — LLM Judge Gemini REST client (`?key=` URL -> header, exception logging)
- `backend/core/config.py` — `Settings` (`ENV`, `ENVIRONMENT`, `JWT_SECRET`, `TRUST_PROXY_HEADERS`)
- `backend/main.py` — Startup production security guard, global exception handler, router mounts
- `frontend/src/contexts/AuthContext.jsx` — Client `logout()` flow and token/state cleanup

### Codebase Analysis
- `.planning/codebase/CONCERNS.md` — Security & reliability findings
- `.planning/codebase/ARCHITECTURE.md` — Middleware and auth request pipeline

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/core/security.py`: Existing `get_current_user` already checks `is_user_active(user)` and `tokenVersion` on every authenticated request.
- `backend/services_py/coding_service.py`: `CodingService.submit_code` already implements atomic idempotency (`submission_claims`), hidden test evaluation, and `MistakeLedgerService` accounting.
- `backend/main.py`: `SensitiveQueryFilter` already redacts query params in `uvicorn.access` logs and `global_exception_handler` strips exception details in production.

### Established Patterns
- HTTP error responses use `HTTPException` with `detail={"success": False, "message": "..."}` (note `coding.py` currently passes `detail=str(e)` on 400/500 — keep compatible envelope or check existing tests).
- Frontend hooks (`useDashboardData.js`, `useCareerData.js`, etc.) hold module-level TTL caches (`cache`) that survive route transitions until cleared or expired.

### Integration Points
- `frontend/src/contexts/AuthContext.jsx` `logout()` integrates with `POST /api/auth/logout` via `frontend/src/services/api.js`.
- `backend/core/rate_limiter.py` wraps all FastAPI routes before router dispatch in `backend/main.py`.
- `backend/core/config.py` is imported across `main.py`, `auth.py`, `oauth_security.py`, `rate_limiter.py`, `ai_provider.py`, and `llm_judge_service.py`.

</code_context>

<specifics>
## Specific Ideas

- Never use wildcard (`*`) trusted proxy IP configurations.
- Reject client-supplied `status` field on `POST /api/coding/submit` with HTTP `400`.
- Right-to-left hop-walking on `X-Forwarded-For` when `request.client.host` is in `TRUSTED_PROXY_IPS`.
- Fail closed on conflicting explicitly configured `ENV` and `ENVIRONMENT` variables while preserving local dev and `interview_ai_test`.

</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed strictly within Phase 1 (`SEC-01`–`SEC-06`) scope.

</deferred>

---

*Phase: 01-security-auth-environment-hardening*
*Context gathered: 2026-12-17*
