# Phase 1: Security, Auth & Environment Hardening - Research

**Researched:** 2026-12-17
**Domain:** FastAPI / Starlette middleware, JWT session revocation, input/regex/proxy hardening, Gemini REST header auth & secret redaction, canonical environment validation, React `AuthContext` logout cleanup
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Coding Submit & Input Limits (`SEC-01`)
- **D-01:** Remove the client-trusted `status`/`topic` bypass in `backend/routers/coding.py:104-142` and reject any payload containing a client-supplied `status` field with HTTP `400`; all submissions on `POST /api/coding/submit` and `POST /api/coding/submissions` execute solely through `coding_service.submit_code`.
- **D-02:** Enforce strict server-side input bounds on `POST /api/coding/execute` and `POST /api/coding/submit`: 64 KB maximum source code size, 16 KB maximum `stdin` size, and an explicit programming language allowlist (`python`, `javascript`, `typescript`, `java`, `cpp`, `c` and their Judge0 IDs `71`, `63`, `74`, `62`, `54`, `50`).

#### Logout Scope & Client Cleanup (`SEC-02`)
- **D-03:** Preserve the existing `tokenVersion` mechanism (`backend/core/security.py`); `POST /api/auth/logout` requires `Depends(get_current_user)` (returning `401` if missing/invalid) and increments `tokenVersion` in MongoDB, immediately invalidating all active JWTs for that user.
- **D-04:** Frontend `logout()` in `frontend/src/contexts/AuthContext.jsx` invokes `POST /api/auth/logout` best-effort and clears `localStorage.token`, auth state, and module-level hook caches inside a `finally` block so client logout still completes cleanly if the network call fails.

#### AI & Code Endpoint Security (`SEC-03`)
- **D-05:** Enforce `Depends(get_current_user)` on `/api/learning/ai-teacher/ask`, `/api/learning/teacher/chat`, `/api/learning/teacher/status/{chat_id}` (user-scoped), `/api/company/mentor-chat`, `/api/coding/execute`, and `/api/coding/hint`.
- **D-06:** Apply the strict `45 req/min` rate-limit tier to `/api/coding/hint` and `/api/company/mentor-chat`, and refactor `RateLimiterMiddleware` (`backend/core/rate_limiter.py`) to match route prefixes/aliases across all singular and plural mounts (`/api/interview` & `/api/interviews`, `/api/assessment` & `/api/assessments`).
- **D-07:** Keep the student-facing AI Tutor chatbot UI removed; hardening legacy backend AI endpoints must not reintroduce chatbot UI components (`GlobalAITutor`) into the active app shell or routes.

#### Trusted Proxy & Regex Hardening (`SEC-04`)
- **D-08:** Never allow wildcard (`*`) trusted proxy configurations. Parse `X-Forwarded-For` (and `X-Forwarded-Proto`) only when `TRUST_PROXY_HEADERS=true` AND `request.client.host` matches an explicitly configured `TRUSTED_PROXY_IPS` IP/CIDR allowlist, using right-to-left hop-walking to select the rightmost untrusted client IP.
- **D-09:** Unify `POST /api/auth/forgot-password`, `RateLimiterMiddleware.get_client_ip`, and `backend/core/oauth_security.py` on the shared trusted-proxy IP/scheme helper so reverse-proxy IP spoofing is blocked consistently.
- **D-10:** Escape all user-supplied `$regex` inputs in `backend/routers/misc.py` and `backend/routers/projects.py` with `re.escape()` and reject inputs exceeding 100 characters with HTTP `400`.

#### Gemini API Key Protection (`SEC-05`)
- **D-11:** Transmit the Gemini API key via the `x-goog-api-key` HTTP request header instead of `?key=` URL query strings in `backend/services_py/ai_provider.py` and `backend/services_py/llm_judge_service.py`.
- **D-12:** Introduce a shared secret redaction helper (`sanitize_error_message` / `redact_secrets`) scrubbing Gemini, Judge0, OAuth, and JWT secrets (plus `key=` and `Bearer` patterns) across AI/execution/global exception logs.

#### Canonical Env Precedence (`SEC-06`)
- **D-13:** Define canonical environment values `{development, test, staging, production}` (normalizing `dev` → `development`, `prod` → `production`) in `backend/core/config.py`.
- **D-14:** Track whether `ENV` and `ENVIRONMENT` were explicitly configured (via OS env or `.env`): fail startup (`RuntimeError`) if both are explicitly set and resolve to conflicting canonical environments; if only one is explicitly set, honor it (so `ENVIRONMENT=production` on Render activates production mode cleanly).
- **D-15:** Enforce strong `JWT_SECRET` rejection when `canonical_env == "production"`, while preserving local `development` and isolated `test` (`interview_ai_test`) execution.

#### Per-Phase Testing Gate
- **D-16 [informational]:** Phase 1 plans must include and execute unit, integration, and regression tests covering `SEC-01`–`SEC-06` under `127.0.0.1:27017/interview_ai_test` (with mocked Gemini/Judge0/SMTP) plus `npm run build` for frontend logout changes before Phase 1 can be marked complete.

### the agent's Discretion
- Exact module/helper placement for the shared trusted-proxy IP parser, secret redactor, and canonical environment resolver (`backend/core/`).

### Deferred Ideas (OUT OF SCOPE)
- None — discussion stayed strictly within Phase 1 (`SEC-01`–`SEC-06`) scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SEC-01 | `POST /api/coding/submit` and `POST /api/coding/submissions` execute and validate code solely through one authoritative server-side pipeline (`coding_service.submit_code`), removing the client-trusted `status`/`topic` bypass (`backend/routers/coding.py:104-142`) and validating programming language, input size, execution time, and resource limits. | Remove bypass in `backend/routers/coding.py:104-142`; reject client `status` field with HTTP `400`; add shared coding payload validator (64 KB code, 16 KB `stdin`, explicit language/Judge0 ID allowlist) in `coding_service.py` / `judge0_service.py`; attach Judge0 execution bounds (`cpu_time_limit`, `wall_time_limit`, `memory_limit`) inside `judge0_service.execute` without altering mock 3-arg call signatures. |
| SEC-02 | `POST /api/auth/logout` revokes active JWTs by incrementing `tokenVersion` in MongoDB (`backend/routers/auth.py`), and frontend logout invokes `/api/auth/logout` before clearing client state (`frontend/src/contexts/AuthContext.jsx`). | Wire `Depends(get_current_user)` and `$inc: {"tokenVersion": 1}` on `POST /api/auth/logout` (`backend/routers/auth.py:689-694`); make `AuthContext.logout()` call `POST /api/auth/logout` best-effort before clearing `localStorage.token`, auth state, and `useDashboardData` module cache in `finally`; exempt `/auth/logout` from `api.js` 401 loop. |
| SEC-03 | AI chat, hint, and code execution endpoints (`/api/learning/ai-teacher/ask`, `/api/learning/teacher/chat`, `/api/company/mentor-chat`, `/api/coding/execute`, `/api/coding/hint`) require authenticated callers via `get_current_user`, and `RateLimiterMiddleware` enforces limits across all singular and plural route aliases (`backend/core/rate_limiter.py`, `backend/main.py`) — without reintroducing the removed student-facing AI Tutor chatbot UI. | Replace `get_optional_user` with `Depends(get_current_user)` on all target routes; add missing `/teacher/status/{chat_id}` alias and scope `AITeacherService.get_chat_status` by `userId`; refactor `RateLimiterMiddleware` (`backend/core/rate_limiter.py:106-113`) to normalize/prefix-match singular & plural aliases and enforce `45 req/min` on `/api/coding/hint` and `/api/company/mentor-chat`; verify `GlobalAITutor` stays unimported in `App.jsx` & `GlobalLayout.jsx`. |
| SEC-04 | Proxy IP extraction (`backend/core/rate_limiter.py`, `backend/core/oauth_security.py`, `backend/routers/auth.py` `forgot-password`) honors `X-Forwarded-For` / `X-Forwarded-Proto` only when `TRUST_PROXY_HEADERS=true` and `request.client.host` matches an explicitly configured trusted-proxy IP/CIDR allowlist, preventing client IP spoofing; all user-supplied `$regex` inputs (`backend/routers/misc.py`, `backend/routers/projects.py`) are escaped with `re.escape()` and length-bounded. | Create `backend/core/proxy_utils.py` using stdlib `ipaddress` with `TRUSTED_PROXY_IPS`, explicit wildcard `*` rejection, and right-to-left XFF hop-walking; unify `RateLimiterMiddleware`, `auth.forgot_password`, and `oauth_security`; add explicit `len > 100` -> HTTP `400` checks and `re.escape()` in `misc.py` and `projects.py`. |
| SEC-05 | Gemini API keys are sent via the `x-goog-api-key` HTTP header rather than `?key=` query strings in `backend/services_py/ai_provider.py` and `backend/services_py/llm_judge_service.py`, with secret redaction applied to all exception logs. | Move API key from `?key={api_key}` URL to `x-goog-api-key` request header in `ai_provider.py` and `llm_judge_service.py`; extract and expand `sanitize_error_message` / `redact_secrets` into `backend/core/secret_redaction.py` and apply across `ai_provider.py`, `llm_judge_service.py`, `judge0_service.py`, `oauth_service.py`, `execution_sandbox.py`, and `main.py` (`SensitiveQueryFilter` + `global_exception_handler`). |
| SEC-06 | `backend/core/config.py` and `backend/main.py` establish one canonical environment resolver (`canonical_env`), detect and fail startup on conflicting explicit `ENV` vs `ENVIRONMENT` settings, reject default/weak `JWT_SECRET` in production, and preserve local development and isolated `interview_ai_test` testing modes. | Implement `canonical_env`, `normalize_env`, and explicit OS-env + `.env` conflict tracking in `backend/core/config.py`; enforce startup validation in `backend/main.py` `lifespan` (and on `TRUSTED_PROXY_IPS` wildcard); update `main.py`, `oauth_security.py`, `auth.py`, `misc.py`, and `execution_sandbox.py` to consult `canonical_env` while keeping `conftest.py` and existing test mutations compatible. |
</phase_requirements>

## Project Constraints (from GEMINI.md)

- **Preservation:** Do not rewrite working architecture, alter API contracts unnecessarily, modify schemas without demonstrated need, or duplicate existing features. [VERIFIED: GEMINI.md]
- **Deployment Target:** Must run cleanly on Render + Vercel + MongoDB Atlas; no infrastructure, DNS, env-var, or production DB mutations without separate explicit authorization. [VERIFIED: GEMINI.md]
- **DB Safety Guard:** Automated backend tests must target `interview_ai_test` on `127.0.0.1:27017` and fail immediately if `interview_ai` is targeted; CI must mock Gemini, Judge0, and SMTP. [VERIFIED: GEMINI.md]
- **Verification Discipline:** Run `npm run build` after frontend edits and verify both API and browser behavior before considering fixes complete. [VERIFIED: GEMINI.md]
- **AI Teacher UI Boundary:** Keep the student-facing AI Tutor chatbot UI (`GlobalAITutor`) removed; hardening legacy backend AI endpoints must not reintroduce chatbot UI components. [VERIFIED: .planning/phases/01-security-auth-environment-hardening/01-CONTEXT.md:33]

## Summary

Phase 1 closes six concrete, verified security and configuration vulnerabilities across the FastAPI backend (`backend/`) and React SPA (`frontend/`) without adding any new external packages or breaking existing working workflows. All six target areas (`SEC-01`–`SEC-06`) were directly inspected in the codebase and cross-checked against existing `pytest` suites so that planner tasks can preserve backward-compatible error envelopes and test harnesses.

Key codebase-specific findings that materially affect Phase 1 planning:
1. **Intentional test-contract deltas exist:** Two legacy tests (`backend/tests/test_stage4_dsa_repair.py:252,260-305` and `backend/tests/test_company_preparation_redesign.py:436-440`) currently assert the old unauthenticated/bypass behavior on `/api/coding/execute`, `/api/coding/submissions` (`status: "Accepted"`), and `/api/company/mentor-chat`. These tests must be updated alongside the security fixes to assert `401`/`400` and authoritative evaluation.
2. **Error envelope compatibility (`coding.py`) and 3-arg mock signature (`judge0_service.execute`):** `backend/tests/test_coding_run_submit_contracts.py:403` asserts `"Source code is required" in res_run.json().get("detail", "")`, which requires `detail` to remain a string on `coding.py` 400/500 `HTTPException`s; meanwhile, existing tests mock `judge0_service.execute` with a 3-positional-arg `side_effect(code, lang, stdin)`, so `_evaluate_test_cases` must keep calling `judge0_service.execute(code, language, stdin)` with 3 arguments.
3. **Missing `/teacher/status/{chat_id}` alias & `userId` scoping:** `backend/routers/learning.py:282-284` currently exposes `GET /ai-teacher/ask/{chat_id}` and `GET /teacher/chat/{chat_id}` without auth and without `/teacher/status/{chat_id}`, and `AITeacherService.pending_chats` (`backend/services_py/ai_teacher.py:287-299, 933-934`) does not record `userId`.
4. **Config/test interaction trap (`ENV` vs `ENVIRONMENT`):** `backend/tests/conftest.py:22,378-380` imports `settings` (loading any `ENVIRONMENT=development` from `backend/.env`) before setting `settings.ENV = "test"`, and legacy security tests mutate `settings.ENV = "production"` in memory or `monkeypatch.setenv("ENVIRONMENT", ...)` in `test_rate_limiter_security.py`. Conflict detection must inspect explicit OS env / `.env` provenance cleanly without breaking `conftest.py` or in-memory test overrides.
5. **Frontend `logout()` & Axios 401 loop:** `AuthContext.jsx:76-81` is currently synchronous and called without `await` by `TopProductBar.jsx:507` and `Navbar.jsx:29`, while `frontend/src/services/api.js:35-40` omits `/auth/logout` from `isAuthRoute` (risking a redundant `auth:unauthorized` dispatch if an expired token logs out). `useDashboardData.js:5-11` holds a module-level `cache` object that survives route changes and must be cleared on logout.

**Primary recommendation:** Implement three focused `backend/core/` utilities (`proxy_utils.py`, `secret_redaction.py`, and canonical environment resolution in `config.py`), wire them into routers/middleware/AI services per `D-01`–`D-15`, update `AuthContext.jsx`/`api.js`/`useDashboardData.js` for stateful logout, and run the complete Phase 1 security + regression test suite under `interview_ai_test` plus frontend `vite build`.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Coding submission evaluation, language allowlist & byte limits (`SEC-01`) | API / Backend (`routers/coding.py`, `services_py/coding_service.py`) | Sandbox (`services_py/judge0_service.py`) | Client payloads are untrusted; authoritative test execution, hidden-test masking, and Judge0 resource bounds belong strictly on the backend. |
| Stateful JWT revocation on logout (`SEC-02`) | API / Backend (`routers/auth.py`, `core/security.py`) + Database (`users.tokenVersion`) | Browser / Client (`AuthContext.jsx`, `services/api.js`, `useDashboardData.js`) | Token invalidation authority lives in MongoDB `tokenVersion` checked by `get_current_user`; client performs best-effort API call and clears local token/caches. |
| AI/execution auth & alias-safe rate limiting (`SEC-03`) | API / Backend (`core/rate_limiter.py`, `routers/learning.py`, `routers/company.py`, `routers/coding.py`) | Service (`services_py/ai_teacher.py`) | Middleware enforces uniform per-route-group buckets across singular/plural mounts before dispatch; route dependencies enforce JWT auth and `userId` chat ownership. |
| Trusted-proxy CIDR IP extraction & `$regex` escaping (`SEC-04`) | API / Backend (`core/proxy_utils.py`, `core/rate_limiter.py`, `core/oauth_security.py`, `routers/auth.py`, `routers/misc.py`, `routers/projects.py`) | — | Network peer verification (`request.client.host`), XFF right-to-left hop-walking, and MongoDB query sanitization are backend boundary controls. |
| Gemini header auth & secret redaction (`SEC-05`) | API / Backend (`services_py/ai_provider.py`, `services_py/llm_judge_service.py`, `core/secret_redaction.py`, `main.py`) | — | Outbound third-party credentials and exception log scrubbing must never leave the backend boundary. |
| Canonical environment resolution & startup fail-closed guard (`SEC-06`) | API / Backend (`core/config.py`, `main.py`) | Test Harness (`tests/conftest.py`) | Environment precedence and weak-secret rejection must fail closed at ASGI lifespan startup before serving traffic. |

## Standard Stack

No new external PyPI or npm packages are required for Phase 1. All hardening controls use existing installed dependencies and Python 3.11 standard library modules.

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python `ipaddress` (stdlib) | 3.11.9 | IPv4/IPv6 address and CIDR network allowlist parsing (`ip_network`, `ip_address`) | Zero-dependency, RFC-compliant CIDR validation (`strict=False`) built into Python 3.11. [VERIFIED: .venv python 3.11.9] |
| Python `re` (stdlib) | 3.11.9 | `re.escape()` for MongoDB `$regex` inputs and secret-redaction regexes | Standard regex escaping preventing metacharacter injection/ReDoS. [VERIFIED: .venv python 3.11.9] |
| FastAPI / Starlette | `>=0.115.0` (0.162.0 installed) | `Depends(get_current_user)`, `BaseHTTPMiddleware`, `HTTPException` | Existing API & middleware framework. [VERIFIED: GEMINI.md, backend/requirements.txt:1] |
| Pydantic Settings | `>=2.4.0` (2.16.2 installed) | `Settings` loading OS env + `backend/.env` | Existing configuration layer (`backend/core/config.py:3`). [VERIFIED: backend/core/config.py:3] |
| `python-dotenv` (`dotenv_values`) | Installed (transitive) | Explicit `.env` key inspection for `ENV`/`ENVIRONMENT` conflict detection | Already imported in `backend/core/config.py:86` and `ai_provider.py:19`. [VERIFIED: backend/core/config.py:86] |
| `httpx` | `>=0.27.0` (0.28.1 installed) | Outbound Gemini (`x-goog-api-key` header) & Judge0 REST calls | Existing async HTTP client. [VERIFIED: backend/requirements.txt:10] |
| `PyJWT` | `>=2.9.0` (2.15.1 installed) | HS256 JWT decode/encode with `tokenVersion` | Existing token security layer (`backend/core/security.py:1`). [VERIFIED: backend/core/security.py:1] |
| `axios` + React 19 | `^1.17.0` / `^19.2.7` | Best-effort `POST /api/auth/logout` and client state/cache cleanup | Existing SPA HTTP/auth stack (`frontend/package.json:14,23`). [VERIFIED: frontend/package.json:14,23] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `pytest` + `pytest-asyncio` | 9.2.0 / 1.4.1.post1 | Unit, integration, and security regression tests under `interview_ai_test` | Required for `SEC-01`–`SEC-06` per-phase verification (`D-16`). [VERIFIED: backend/pytest.ini, .venv probe] |
| `unittest.mock` (`patch`, `AsyncMock`) | stdlib | Mock Gemini `httpx`, Judge0 `judge0_service.execute`, and SMTP | Required by DB/CI isolation rules (`GEMINI.md`). [VERIFIED: backend/tests/test_coding_run_submit_contracts.py:3] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `ipaddress` stdlib CIDR hop-walking | Third-party proxy header packages or `uvicorn --forwarded-allow-ips` alone | App-layer `ipaddress` hop-walking enforces `TRUSTED_PROXY_IPS` consistently across Render/Vercel/Starlette regardless of CLI flags and protects `RateLimiterMiddleware`, `forgot-password`, and `oauth_security` identically. |
| `tokenVersion` `$inc` in MongoDB | Redis/MongoDB JWT blocklist collection | `tokenVersion` is already enforced on every `get_current_user` call (`backend/core/security.py:112-119`), requires zero extra collections/TTL indexes, and satisfies `D-03`. |

**Installation:**
```bash
# No new external packages required for Phase 1.
```

## Package Legitimacy Audit

No new external PyPI or npm packages are installed in Phase 1 (`SEC-01`–`SEC-06` use existing installed dependencies and Python standard library modules only).

## Architecture Patterns

### System Architecture Diagram

```text
Client / Reverse Proxy (Vercel / Cloudflare / Nginx)
   │  headers: Authorization, X-Forwarded-For, X-Forwarded-Proto
   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ ASGI Startup (backend/main.py lifespan)                                 │
│  1. resolve_canonical_env(): detect explicit ENV vs ENVIRONMENT conflict  │
│  2. validate TRUSTED_PROXY_IPS (reject "*")                             │
│  3. if canonical_env == "production": reject weak/default JWT_SECRET    │
└─────────────────────────────────────────────────────────────────────────┘
   │
   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ RequestSizeLimitMiddleware -> RateLimiterMiddleware                     │
│  - get_client_ip(request): trust XFF right-to-left ONLY if              │
│    TRUST_PROXY_HEADERS=true AND peer IP in TRUSTED_PROXY_IPS CIDR list  │
│  - Alias-safe path tier matching (/interview[s], /assessment[s],        │
│    /coding/hint, /company/mentor-chat -> 45 rpm; /learning/teacher* 60) │
└─────────────────────────────────────────────────────────────────────────┘
   │
   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ FastAPI Routers & Auth Guard (Depends(get_current_user))                │
│  - coding.py: reject client `status` (400); validate 64KB code / 16KB   │
│    stdin / language allowlist -> coding_service.execute_code|submit_code│
│  - auth.py: /logout increments users.tokenVersion; /forgot-password     │
│    uses shared get_client_ip(request)                                   │
│  - learning.py & company.py: require JWT + user-scoped chat status      │
│  - misc.py & projects.py: len > 100 -> 400 + re.escape() for $regex     │
└─────────────────────────────────────────────────────────────────────────┘
   │
   ├──► External Gemini REST (ai_provider.py, llm_judge_service.py)
   │      - Header: x-goog-api-key (no ?key= query string)
   │      - Logs: sanitize_error_message() / redact_secrets()
   │
   └──► Global Exception Handler & Uvicorn Access Filter (main.py)
          - SensitiveQueryFilter + global_exception_handler scrub secrets
```

### Recommended Project Structure
```text
backend/
├── core/
│   ├── config.py              # canonical_env, normalize_env, TRUSTED_PROXY_IPS, explicit conflict check
│   ├── proxy_utils.py         # NEW: CIDR allowlist parser, right-to-left XFF hop-walker, proto/host helpers
│   ├── secret_redaction.py    # NEW: shared sanitize_error_message / redact_secrets
│   ├── rate_limiter.py        # Uses proxy_utils.get_client_ip + alias-safe route tier matching
│   └── oauth_security.py      # Uses settings.canonical_env + proxy_utils proto/host helpers
├── routers/
│   ├── auth.py                # logout ($inc tokenVersion), forgot_password (proxy_utils.get_client_ip)
│   ├── coding.py              # Remove status/topic bypass, reject `status` (400), require auth on execute/hint
│   ├── learning.py            # Require get_current_user on ask/chat/status + add /teacher/status/{chat_id}
│   ├── company.py             # Require get_current_user on /mentor-chat
│   ├── misc.py                # len <= 100 (400) + re.escape() on similar-question & knowledge/search
│   └── projects.py            # len <= 100 (400) + re.escape() on status filter
└── services_py/
    ├── coding_service.py      # Shared validate_coding_input (64KB code, 16KB stdin, allowlist)
    ├── judge0_service.py      # Strict allowlist IDs {71,63,74,62,54,50}, execution limits, secret redaction
    ├── ai_provider.py         # x-goog-api-key header, shared redact_secrets
    ├── llm_judge_service.py   # x-goog-api-key header, shared redact_secrets
    ├── ai_teacher.py          # Scope pending_chats by userId
    └── assessment_service.py  # Re-export sanitize_error_message from core.secret_redaction
frontend/src/
├── contexts/AuthContext.jsx   # Async best-effort POST /auth/logout + finally cleanup
└── hooks/useDashboardData.js  # Export clearDashboardCache() (and listen to auth:unauthorized/logout)
```

### Pattern 1: Authoritative Coding Submission & Input Bounds (`SEC-01`)
**What:** Remove the client-trusted bypass branch in `backend/routers/coding.py:104-142` (`if payload_copy.get("status") and payload_copy.get("topic"):`) and validate payload inputs before any Judge0 execution or MongoDB claim creation.
**Verified existing code facts:**
- `backend/routers/coding.py:95-98` currently reads:
  ```python
  lang_id_map = {63: "javascript", 71: "python", 62: "java", 54: "cpp"}
  payload_copy = dict(payload)
  if "languageId" in payload_copy and "language" not in payload_copy:
      payload_copy["language"] = lang_id_map.get(payload_copy["languageId"], "javascript")
  ```
  [VERIFIED: backend/routers/coding.py:95-98]
  Notice this omits `74` (`typescript`) and `50` (`c`) and silently defaults unknown `languageId` values to `"javascript"`, while `execute_code` (`backend/routers/coding.py:47-59`) does not translate `languageId` at all.
- `backend/services_py/judge0_service.py:21-34, 45-58` defines:
  ```python
  LANGUAGE_MAP = {
      "python": 71,
      "python3": 71,
      "py": 71,
      "javascript": 63,
      "js": 63,
      "nodejs": 63,
      "java": 62,
      "cpp": 54,
      "c++": 54,
      "c": 50,
      "typescript": 74,
      "ts": 74
  }
  ```
  and `resolve_language_id` accepts any `int > 0` (`if isinstance(lang, int) and lang > 0: return lang`). [VERIFIED: backend/services_py/judge0_service.py:21-34,45-58]
  Note: `backend/tests/test_stage4_dsa_repair.py:153-165` directly tests `judge0_service.resolve_language_id` with `"python"`, `"python3"`, `"py"`, `"javascript"`, `"js"`, `"java"`, `"cpp"`, `"c++"`, `71`, and `"unsupported_language_xyz"` (`ValueError`). [VERIFIED: backend/tests/test_stage4_dsa_repair.py:153-165]

**Prescriptive implementation:**
1. In `backend/routers/coding.py` (`submit_code` at lines 87-153):
   - Delete lines 104-142 (`if payload_copy.get("status") and payload_copy.get("topic"): ...`).
   - Add an explicit guard at the top of `submit_code`: if `"status" in payload_copy` (client supplied `status` field), immediately `raise HTTPException(status_code=400, detail="Client-supplied 'status' is forbidden; submissions are evaluated authoritatively on the server.")`.
   - Preserve `detail=str(e)` on `ValueError` -> `400` and `Exception` -> `500` because `backend/tests/test_coding_run_submit_contracts.py:403` asserts `"Source code is required" in res_run.json().get("detail", "")` [VERIFIED: backend/tests/test_coding_run_submit_contracts.py:403].
2. Create a shared `validate_coding_payload(payload: Dict[str, Any]) -> Dict[str, Any]` helper in `backend/services_py/coding_service.py` (called at the start of both `execute_code` and `submit_code`):
   - **Code size:** Must be `isinstance(code, str)` and `code.strip()` non-empty (`"Source code is required."`), and `len(code.encode("utf-8")) <= 64 * 1024` (65,536 bytes). Exceeding -> `raise ValueError("Source code exceeds maximum allowed size of 64 KB.")`.
   - **`stdin` size:** Extract `stdin = payload.get("stdin")`. If `stdin is not None`: must be `isinstance(stdin, str)` and `len(stdin.encode("utf-8")) <= 16 * 1024` (16,384 bytes). Exceeding -> `raise ValueError("Standard input (stdin) exceeds maximum allowed size of 16 KB.")`. Also forward validated `stdin` when `execute_code` has no problem test cases (`visible_test_cases == []`).
   - **Explicit language allowlist (`D-02`):**
     - `ALLOWED_LANGUAGES = {"python": 71, "javascript": 63, "typescript": 74, "java": 62, "cpp": 54, "c": 50}`
     - `ALLOWED_LANGUAGE_IDS = {71: "python", 63: "javascript", 74: "typescript", 62: "java", 54: "cpp", 50: "c"}`
     - Accept `language` (case-insensitive string in `{"python", "javascript", "typescript", "java", "cpp", "c"}`) OR `languageId` (int or numeric string in `{71, 63, 74, 62, 54, 50}`; if both are provided, ensure they resolve to the same ID). Reject any other value (including `999`, `"ruby"`, `"bash"`) with `ValueError`.
     - If neither `language` nor `languageId` is supplied, default to `"python"` (matching existing `coding_service.py:213,373` default when omitted, e.g., when callers only pass `code`). Wait: if a caller explicitly passes `language=""` or `language=None` or `languageId=999`, reject with `ValueError`!
3. In `backend/services_py/judge0_service.py`:
   - Restrict `resolve_language_id` so numeric IDs are ONLY accepted if in `{71, 63, 74, 62, 54, 50}` (while keeping `"python3"`, `"py"`, `"js"`, `"nodejs"`, `"c++"`, `"ts"` in `LANGUAGE_MAP` so `test_stage4_dsa_repair.py:153-165` passes).
   - Add explicit execution time & resource limits to Judge0 submission payload (`backend/services_py/judge0_service.py:155-159`): `cpu_time_limit: 5.0`, `wall_time_limit: 10.0`, `memory_limit: 256000` (256 MB in KB), plus validate optional execution bounds if ever supplied, without changing the 3-argument call `await judge0_service.execute(code, language, stdin)` in `CodingService._evaluate_test_cases` (`coding_service.py:107,129`) so existing 3-arg `AsyncMock` `side_effect` tests stay intact.

### Pattern 2: Stateful JWT Revocation on Logout (`SEC-02`)
**What:** Enforce auth and increment `tokenVersion` on `POST /api/auth/logout`, and make frontend `logout()` invoke `/api/auth/logout` before clearing state/caches in `finally`.
**Verified existing code facts:**
- `backend/core/security.py:112-119`:
  ```python
  user_token_version = user.get("tokenVersion", 0)
  if user_token_version > 0:
      jwt_token_version = payload.get("tokenVersion")
      if jwt_token_version is None or jwt_token_version != user_token_version:
          raise HTTPException(
              status_code=status.HTTP_401_UNAUTHORIZED,
              detail={"success": False, "message": "Session has been invalidated due to a password reset or security update. Please sign in again."}
          )
  ```
  [VERIFIED: backend/core/security.py:112-119]
- `backend/routers/auth.py:689-694`:
  ```python
  @router.post("/logout")
  async def logout():
      return {
          "success": True,
          "message": "Logged out successfully"
      }
  ```
  [VERIFIED: backend/routers/auth.py:689-694]
- `frontend/src/contexts/AuthContext.jsx:76-81`:
  ```javascript
  const logout = () => {
    localStorage.removeItem("token");
    setToken(null);
    setUser(null);
    setAuthLoading(false);
  };
  ```
  [VERIFIED: frontend/src/contexts/AuthContext.jsx:76-81]
- Callers of `logout()`: `frontend/src/components/layout/TopProductBar.jsx:507` (`logout(); navigate("/login");`) and `frontend/src/components/Navbar.jsx:29` (`logout(); navigate("/login");`). [VERIFIED: TopProductBar.jsx:507, Navbar.jsx:29]
- Module-level hook cache: `frontend/src/hooks/useDashboardData.js:5-11` (`const cache = { history: null, memory: null, insights: null, globalDashboard: null, lastFetched: 0 };`). [VERIFIED: frontend/src/hooks/useDashboardData.js:5-11]
- Axios 401 interceptor: `frontend/src/services/api.js:35-46` skips `auth:unauthorized` dispatch only for `isAuthRoute` (`/auth/login`, `/auth/register`, `/auth/forgot-password`, `/auth/reset-password`). [VERIFIED: frontend/src/services/api.js:35-46]

**Prescriptive implementation:**
1. Backend (`backend/routers/auth.py:689-694`):
   - Require `current_user: Dict[str, Any] = Depends(get_current_user)` on `POST /api/auth/logout`.
   - Update MongoDB: `await db["users"].update_one({"_id": to_object_id(current_user["id"])}, {"$inc": {"tokenVersion": 1}})`.
   - Return `{"success": True, "message": "Logged out successfully"}` (preserving exact response envelope).
2. Frontend (`frontend/src/contexts/AuthContext.jsx`, `frontend/src/services/api.js`, `frontend/src/hooks/useDashboardData.js`):
   - Export `clearDashboardCache()` in `frontend/src/hooks/useDashboardData.js` resetting `cache.history = null`, `cache.memory = null`, `cache.insights = null`, `cache.globalDashboard = null`, `cache.lastFetched = 0` (and also clear it on `auth:unauthorized`).
   - Add `error.config?.url?.includes("/auth/logout")` to `isAuthRoute` in `frontend/src/services/api.js:35-39` so a 401 during best-effort `/auth/logout` doesn't fire a duplicate `auth:unauthorized` storm.
   - Make `logout` in `AuthContext.jsx` `async`:
     ```javascript
     const logout = async () => {
       try {
         if (localStorage.getItem("token")) {
           await API.post("/auth/logout");
         }
       } catch (err) {
         // Best-effort revocation; local cleanup still runs in finally
       } finally {
         localStorage.removeItem("token");
         clearDashboardCache();
         setToken(null);
         setUser(null);
         setAuthLoading(false);
       }
     };
     ```
   - Update `TopProductBar.jsx:507` and `Navbar.jsx:28-31` to `await logout(); navigate("/login");` (so `localStorage.token` is cleared before navigating/rendering `/login`).

### Pattern 3: Auth & Alias-Safe Rate Limiting on AI & Execution Endpoints (`SEC-03`)
**What:** Require `Depends(get_current_user)` on AI teacher, mentor chat, coding execute, and coding hint endpoints; scope chat status polling by `userId`; enforce `45 req/min` and alias-safe route matching in `RateLimiterMiddleware`; keep `GlobalAITutor` removed.
**Verified existing code facts:**
- Unauthenticated (`get_optional_user`) or unguarded routes today:
  - `backend/routers/coding.py:47-48` (`POST /api/coding/execute`) -> `get_optional_user` [VERIFIED: backend/routers/coding.py:47-48]
  - `backend/routers/coding.py:77-78` (`POST /api/coding/hint`) -> `get_optional_user` [VERIFIED: backend/routers/coding.py:77-78]
  - `backend/routers/learning.py:122-124` (`POST /api/learning/ai-teacher/ask`, `POST /api/learning/teacher/chat`) -> `get_optional_user` [VERIFIED: backend/routers/learning.py:122-124]
  - `backend/routers/learning.py:282-284` (`GET /api/learning/ai-teacher/ask/{chat_id}`, `GET /api/learning/teacher/chat/{chat_id}`) -> no auth dependency at all, and `/teacher/status/{chat_id}` alias does not yet exist [VERIFIED: backend/routers/learning.py:282-284]
  - `backend/routers/company.py:107-108` (`POST /api/company/mentor-chat`) -> `get_optional_user` [VERIFIED: backend/routers/company.py:107-108]
- `backend/services_py/ai_teacher.py:287-299, 929, 932-934`: `pending_chats` stores `res` without `"userId"`, and `get_chat_status(cls, chat_id)` ignores user ownership [VERIFIED: backend/services_py/ai_teacher.py:287-299,929,932-934].
- `backend/core/rate_limiter.py:106-113`: exact string checks miss `/api/coding/hint`, `/api/company/mentor-chat`, `/api/interviews/*`, `/api/assessment/*`, `/api/assessments/*`, `/api/resume/ats/analyze` [VERIFIED: backend/core/rate_limiter.py:106-113].
- `frontend/src/App.jsx` and `frontend/src/layouts/GlobalLayout.jsx` do NOT import or render `GlobalAITutor` [VERIFIED: frontend/src/App.jsx:1-151, frontend/src/layouts/GlobalLayout.jsx:1-258].

**Prescriptive implementation:**
1. Replace `get_optional_user` with `current_user: Dict[str, Any] = Depends(get_current_user)` on all five routes, and on `get_chat_status` (`backend/routers/learning.py:282-284`).
2. Add `@router.get("/teacher/status/{chat_id}")` alongside `@router.get("/ai-teacher/ask/{chat_id}")` and `@router.get("/teacher/chat/{chat_id}")` in `backend/routers/learning.py:282-284`.
3. In `AITeacherService` (`backend/services_py/ai_teacher.py`), record `owner_id = context_meta.get("userId")` on all `record_pending_chat` paths (note: check greeting/out-of-scope paths around lines 728-780 as well as line 929), store ownership metadata (e.g. `pending_chat_owners[chat_id] = owner_id` or `_userId` stripped on return), and require matching `user_id` in `get_chat_status(chat_id, user_id=...)` — returning `None` (which router returns as 404 or `{"success": False, "message": "Chat not found", ...}` — wait: returning HTTP `404` or `403` on cross-user access; `HTTPException(status_code=404, detail={"success": False, "message": "Chat not found"})` or `403` prevents leaking existence of another user's `chat_id` while failing closed!).
4. In `RateLimiterMiddleware.dispatch` (`backend/core/rate_limiter.py:105-113`), normalize singular/plural aliases before tier matching:
   - Normalize `/api/interviews` -> `/api/interview`, `/api/assessments` -> `/api/assessment` (`normalized_path`).
   - `30 req/min`: `normalized_path in ("/api/auth/login", "/api/auth/register", "/api/auth/forgot-password")` (preserving `test_rate_limiter_security.py` 30-req behavior on `/api/auth/login`).
   - `45 req/min`: `normalized_path in ("/api/interview/generate", "/api/coding/execute", "/api/coding/hint", "/api/coding/submit", "/api/coding/submissions", "/api/company/mentor-chat", "/api/resume/upload", "/api/resume/analyze", "/api/resume/ats/analyze")` OR `normalized_path.startswith("/api/assessment/")` (covering `/start`, `/submit`, `/{attempt_id}/submit`, etc.).
   - `60 req/min`: `normalized_path.startswith("/api/learning/teacher") or normalized_path.startswith("/api/learning/ai-teacher")`.
   - `200 req/min`: default.

### Pattern 4: Trusted-Proxy CIDR Allowlist & `$regex` Escaping (`SEC-04`)
**What:** Replace blind `TRUST_PROXY_HEADERS` / leftmost XFF parsing with a shared CIDR-allowlisted right-to-left hop-walker, and escape/length-bound `$regex` inputs.
**Verified existing code facts:**
- `backend/core/rate_limiter.py:41-45`:
  ```python
  trust_proxy = getattr(settings, "TRUST_PROXY_HEADERS", False) or os.environ.get("TRUST_PROXY_HEADERS", "").lower() in ("1", "true")
  forwarded = request.headers.get("X-Forwarded-For")
  if trust_proxy and forwarded:
      return forwarded.split(",")[0].strip()
  return request.client.host if request.client else "127.0.0.1"
  ```
  [VERIFIED: backend/core/rate_limiter.py:41-45]
- `backend/routers/auth.py:347`: `client_ip = request.client.host if (request.client and request.client.host) else "127.0.0.1"` (completely ignores proxy headers). [VERIFIED: backend/routers/auth.py:347]
- `backend/core/oauth_security.py:81-83, 98-99`: checks `if settings.TRUST_PROXY_HEADERS` directly for `x-forwarded-proto` and `x-forwarded-host` without checking `request.client.host` against a trusted proxy list. [VERIFIED: backend/core/oauth_security.py:81-83,98-99]
- Unescaped `$regex` queries:
  - `backend/routers/misc.py:173-175`: `{"topic": {"$regex": f"^{topic_id}$", "$options": "i"}}`, `f"^{clean_tid}$"`, `topic_id`. [VERIFIED: backend/routers/misc.py:173-175]
  - `backend/routers/misc.py:320`: `{"title": {"$regex": q, "$options": "i"}}`. [VERIFIED: backend/routers/misc.py:320]
  - `backend/routers/projects.py:64`: `{"$regex": f"^{status_filter}$", "$options": "i"}`. [VERIFIED: backend/routers/projects.py:64]

**Prescriptive implementation:**
1. Add `TRUSTED_PROXY_IPS: str = ""` to `Settings` in `backend/core/config.py`.
2. Create `backend/core/proxy_utils.py`:
   - `parse_trusted_proxy_networks(raw_ips: Optional[str]) -> List[Union[IPv4Network, IPv6Network]]`:
     - If any comma-separated token is `"*"` (or `"0.0.0.0/0"`? Wait: `"*"` is explicitly forbidden by `D-08`: raise `RuntimeError`/`ValueError` on `"*"` in startup validation and fail closed in parser by rejecting `"*"`).
     - Parse each valid CIDR/IP with `ipaddress.ip_network(token, strict=False)`.
   - `is_trusted_proxy_peer(request: Request) -> bool`:
     - Must have `TRUST_PROXY_HEADERS` enabled (`bool(getattr(settings, "TRUST_PROXY_HEADERS", False))` or env `"1"`/`"true"`).
     - Parse `TRUSTED_PROXY_IPS`; if empty or contains `"*"`, return `False`.
     - Parse `request.client.host` via `ipaddress.ip_address(...)` (catching `ValueError` for `"testclient"` or `None` -> `False`).
     - Return `True` iff `peer_ip` belongs to at least one parsed network.
   - `get_client_ip(request: Request) -> str`:
     - `peer_host = request.client.host if (request.client and request.client.host) else "127.0.0.1"`
     - If not `is_trusted_proxy_peer(request)`: return `peer_host`.
     - Read `X-Forwarded-For`; if missing/empty, return `peer_host`.
     - Walk hops **right-to-left**: for each `raw_hop` in `reversed(xff.split(","))`:
       - Strip whitespace; parse `ip = ipaddress.ip_address(hop)`. If invalid IP syntax, stop and fall back to `peer_host` (prevent header injection).
       - If `any(ip in net for net in trusted_networks)`: continue (strip trusted proxy hop).
       - Return `str(ip)` (rightmost untrusted client IP).
     - If all hops are in `trusted_networks`, return leftmost valid hop (or `peer_host`).
   - `get_forwarded_proto(request: Request) -> str` and `get_forwarded_host(request: Request) -> str`:
     - Honor `X-Forwarded-Proto` / `X-Forwarded-Host` ONLY when `is_trusted_proxy_peer(request)` is `True`.
3. Wire `RateLimiterMiddleware.get_client_ip`, `auth.forgot_password`, and `oauth_security.is_secure_cookie_required` / `is_cross_site_topology` to `proxy_utils`.
4. In `backend/routers/misc.py` (`get_similar_question`, `search_knowledge`) and `backend/routers/projects.py` (`list_projects`):
   - Validate `len(val) <= 100` explicitly inside the route handler and raise `HTTPException(status_code=400, detail={"success": False, "message": "Query input exceeds maximum length of 100 characters."})` (do NOT rely on FastAPI `Query(max_length=100)`, which returns HTTP `422` instead of `400`).
   - Wrap values with `re.escape(...)` before building `$regex`.

### Pattern 5: Gemini Header Auth & Shared Secret Redaction (`SEC-05`)
**What:** Move Gemini API key from `?key=` URL query string to `x-goog-api-key` header and scrub all sensitive secrets/patterns across logs.
**Verified existing code facts:**
- `backend/services_py/ai_provider.py:93-94`: `url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"` [VERIFIED: backend/services_py/ai_provider.py:93-94]
- `backend/services_py/llm_judge_service.py:364,382`: `url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"` and line 438 logs `logger.warning(f"[LLMJudge] Attempt {attempt+1} exception: {ex}")` unredacted! [VERIFIED: backend/services_py/llm_judge_service.py:364,382,438]
- `backend/services_py/assessment_service.py:17-33`: already defines `sanitize_error_message(msg: str) -> str` redacting `?key=`, `Bearer`, `api_key=`, and `AIza[0-9A-Za-z\-_]{35}` [VERIFIED: backend/services_py/assessment_service.py:17-33].
- Official Gemini REST API documentation specifies passing `x-goog-api-key: $GEMINI_API_KEY` as an HTTP request header on `POST /v1beta/models/{model}:generateContent` [CITED: ai.google.dev].

**Prescriptive implementation:**
1. Create `backend/core/secret_redaction.py` exposing `sanitize_error_message(msg: Any) -> str` and `redact_secrets(msg: Any) -> str` (alias):
   - Scrub regex patterns: `[?&](key|apiKey|api_key|token|code|ticket|state|secret|password|auth)=...`, `Bearer ...`, `(x-goog-api-key|x-rapidapi-key|x-auth-token)\s*[:=]\s*...`, `(api_?key|gemini_?api_?key|judge0_?api_?key|client_?secret|jwt_?secret|token|secret|password|auth)\s*[:=]\s*...`, `AIza[0-9A-Za-z\-_]{20,}`, `GOCSPX-[0-9A-Za-z\-_]+`, and JWT `eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+`.
   - Also replace any literal non-empty runtime values (`len >= 6`) of `GEMINI_API_KEY`, `JUDGE0_API_KEY`, `GOOGLE_CLIENT_SECRET`, `JWT_SECRET`, `SMTP_PASS` from `settings` and `os.environ`.
   - Re-export `sanitize_error_message` from `backend/services_py/assessment_service.py` for full backward compatibility (preserving `test_stage8_5_2_shadow_mode.py:213-214`).
2. Update `backend/services_py/ai_provider.py:93-94` and `backend/services_py/llm_judge_service.py:364,382` to omit `?key={api_key}` from `url` and pass `"x-goog-api-key": api_key` in `headers`.
3. Apply `redact_secrets(...)` in `ai_provider.py`, `llm_judge_service.py`, `judge0_service.py`, `oauth_service.py`, `execution_sandbox.py`, `main.py` (`SensitiveQueryFilter` and `global_exception_handler` — note in `global_exception_handler`, log `redact_secrets(str(exc))` and in non-prod response return `redact_secrets(str(exc))` so secrets never leak in dev responses either!).

### Pattern 6: Canonical Environment Resolution & Startup Validation (`SEC-06`)
**What:** Unify `ENV` and `ENVIRONMENT` into a single canonical resolver (`canonical_env`), detect explicit conflicts at startup, and enforce strong `JWT_SECRET` in production without breaking `development` or `interview_ai_test`.
**Verified existing code facts:**
- `backend/core/config.py:11-12, 22`: `ENV: str = "development"`, `ENVIRONMENT: str = ""`, `JWT_SECRET: str = "default_jwt_secret_key"` [VERIFIED: backend/core/config.py:11-12,22]
- `backend/main.py:45-50, 154, 201`: checks only `settings.ENV.lower() in ("production", "prod")` [VERIFIED: backend/main.py:45-50,154,201]
- `backend/core/oauth_security.py:39, 59, 76, 154, 212`: checks only `settings.ENV.lower() in ("production", "prod")` [VERIFIED: backend/core/oauth_security.py:39,59,76,154,212]
- `backend/core/rate_limiter.py:71`: `is_authorized_test_bypass` reads `os.environ.get("ENVIRONMENT", "")` [VERIFIED: backend/core/rate_limiter.py:71]
- `backend/tests/conftest.py:22, 377-380`: imports `settings` first (loading `backend/.env`), then sets `settings.ENV = "test"` and `os.environ["ENV"] = "test"` [VERIFIED: backend/tests/conftest.py:22,377-380].

**Prescriptive implementation:**
1. In `backend/core/config.py`:
   - `CANONICAL_ENV_ALIASES = {"dev": "development", "development": "development", "test": "test", "staging": "staging", "prod": "production", "production": "production"}`.
   - `normalize_env(value: Optional[str]) -> Optional[str]`: strips/lowercases; returns `CANONICAL_ENV_ALIASES[norm]`; raises `ValueError` for unknown non-empty values.
   - `resolve_environment_state(os_env=None, dotenv_vals=None) -> Tuple[str, Optional[str]]`:
     - Determines explicit `ENV` and `ENVIRONMENT` values (OS env overrides `.env` per variable; default Pydantic value `"development"` on `ENV` is NOT treated as explicit unless `ENV` is actually in `os.environ` or `dotenv_vals`!).
     - If BOTH `ENV` and `ENVIRONMENT` are explicitly set (non-empty) and `normalize_env(explicit_env) != normalize_env(explicit_environment)`: raise `RuntimeError(f"[CRITICAL CONFIG ERROR] Conflicting environment settings: ENV='{explicit_env}' vs ENVIRONMENT='{explicit_environment}'.")`.
     - If only one is explicitly set, honor its normalized canonical value; if neither is set, default to `"development"`.
   - On `Settings`, expose `@property def canonical_env(self) -> str`:
     - Resolves cleanly from explicit `ENVIRONMENT` / `ENV` (if `self.ENVIRONMENT` is set and `self.ENV` was mutated or set, handle precedence cleanly: if both non-empty and different and not in-memory test mutation — wait: see Pitfall 1 below! Keeping `conftest.py` clearing `settings.ENVIRONMENT = ""` allows `settings.ENV = "test"` normally and `settings.ENV = "production"` in existing test overrides without false conflict!).
2. Add `validate_startup_config(settings_obj=settings)` called at the top of `lifespan` in `backend/main.py`:
   - Calls `resolve_environment_state()` (fails startup with `RuntimeError` if explicit `ENV` and `ENVIRONMENT` conflict).
   - Rejects `"*"` in `settings_obj.TRUSTED_PROXY_IPS` with `RuntimeError`.
   - When `settings_obj.canonical_env == "production"`: rejects `JWT_SECRET` in `("default_jwt_secret_key", "your_super_secret_jwt_key_here", "", None)` or `len(JWT_SECRET) < 16` with `RuntimeError`.
3. Update `backend/main.py` (`is_prod` in `lifespan`, CORS, `global_exception_handler`), `backend/core/oauth_security.py`, `backend/routers/auth.py` (`get_frontend_base_url`), `backend/routers/misc.py` (`get_health`), and `backend/services_py/execution_sandbox.py` (`is_production_mode`) to read `settings.canonical_env`!

### Anti-Patterns to Avoid
- **Trusting `X-Forwarded-For` leftmost IP or allowing `*`:** Spoofable by any direct client header (`X-Forwarded-For: 1.2.3.4`). Always verify `request.client.host` against `TRUSTED_PROXY_IPS` CIDR allowlist and walk right-to-left.
- **Using FastAPI `Query(max_length=100)` for `D-10`:** Returns `422 Unprocessable Entity` instead of the required `400 Bad Request`. Validate length explicitly inside the endpoint and raise `HTTPException(status_code=400, ...)`.
- **Re-introducing `GlobalAITutor`:** `backend/routers/learning.py` endpoints are hardened strictly for backend safety/API callers; `GlobalAITutor.jsx` must remain unimported in `App.jsx` and `GlobalLayout.jsx` (`D-07`).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CIDR subnet matching | String prefix checks (`ip.startswith("10.")`) | `ipaddress.ip_network(..., strict=False)` & `ipaddress.ip_address(...)` | Handles IPv4/IPv6, CIDR masks, mapped addresses, and malformed header values safely. |
| MongoDB regex sanitization | Manual character `.replace()` lists | `re.escape(user_input)` + `len <= 100` | Escapes every regex metacharacter (`^`, `$`, `(`, `)`, `*`, `+`, `?`, `[`, `]`, `\`, `|`) atomically. |
| Session revocation list | Custom MongoDB `revoked_tokens` table + cleanup cron | Existing `users.tokenVersion` (`$inc`) + `get_current_user` check | Already enforced in `backend/core/security.py:112-119` across all authenticated routes. |
| Password hashing / JWT parsing | Custom HMAC or crypto primitives | `bcrypt` + `PyJWT` in `backend/core/security.py` | Already hardened and battle-tested in codebase. |

**Key insight:** Custom IP string checks and partial regex blacklists almost always miss IPv6/CIDR edge cases or regex alternation/backtracking vectors; Python's `ipaddress` and `re.escape()` eliminate those bug classes completely.

## Common Pitfalls

### Pitfall 1: `conftest.py` and Legacy Tests vs `ENV`/`ENVIRONMENT` Conflict Detection
**What goes wrong:** `backend/tests/conftest.py:22` imports `settings` (which reads `ENVIRONMENT=development` from `backend/.env` if present on disk) and only mutates `settings.ENV = "test"` at line 378 without resetting `settings.ENVIRONMENT` [VERIFIED: backend/tests/conftest.py:22,378-380]. Meanwhile:
- `backend/tests/test_stage6_4_5_security_verification.py:173,195,222,295` and `test_stage6_4_first_party_proxy.py:143` mutate `settings.ENV = "production"` in memory [VERIFIED: test_stage6_4_5_security_verification.py:173, test_stage6_4_first_party_proxy.py:143].
- `backend/tests/test_stage8_3_9_1_2_provenance_and_exact_guard.py:481,485,555` mutates `settings.ENV = "development"` / `""` / `"production"` and checks exact `validate_database_safety` error messages [VERIFIED: test_stage8_3_9_1_2_provenance_and_exact_guard.py:481-489,555].
- `backend/tests/test_rate_limiter_security.py:55,77,94,111` calls `monkeypatch.setenv("ENVIRONMENT", ...)` / `delenv("ENVIRONMENT")` without touching `settings.ENV` [VERIFIED: test_rate_limiter_security.py:55-115].
**How to avoid:**
1. Update `conftest.py:378-380` to also clear `settings.ENVIRONMENT = ""` and set `os.environ["ENVIRONMENT"] = "test"` (or keep `os.environ["ENV"] = "test"` while ensuring `.env`'s `ENVIRONMENT=development` does not conflict when OS env explicitly overrides for test execution). Wait: check `D-14` carefully — if `backend/.env` has `ENVIRONMENT=development` and a test runner runs with `ENV=test` in OS env, conflict detection MUST fail only when both `ENV` and `ENVIRONMENT` are explicitly configured in the effective environment (or in the same config source / via `resolve_environment_state()`), and `conftest.py` should ensure `settings.ENVIRONMENT = ""` when locking `settings.ENV = "test"` so in-memory `settings.ENV = "production"` test mutations continue to resolve `canonical_env == "production"` cleanly!
2. Keep `RateLimiterMiddleware.is_authorized_test_bypass` checking `os.environ.get("ENVIRONMENT", "")` (or normalized `normalize_env(os.environ.get("ENVIRONMENT"))`) so `test_rate_limiter_security.py` keeps passing 100%.

### Pitfall 2: Breaking `coding.py` Error Envelope or 3-Arg Judge0 Mocks
**What goes wrong:** Changing `HTTPException(status_code=400, detail=str(e))` in `backend/routers/coding.py:57,151` to `detail={"success": False, ...}` breaks `backend/tests/test_coding_run_submit_contracts.py:403`, which asserts `"Source code is required" in res_run.json().get("detail", "")` [VERIFIED: test_coding_run_submit_contracts.py:403]. Similarly, passing a 4th positional or keyword argument to `judge0_service.execute(...)` inside `CodingService._evaluate_test_cases` breaks `def side_effect(code, lang, stdin):` in `test_coding_run_submit_contracts.py:93` and `test_stage4_dsa_repair.py:180` [VERIFIED: test_coding_run_submit_contracts.py:93, test_stage4_dsa_repair.py:180].
**How to avoid:** Keep `detail=str(e)` on `coding.py` `HTTPException`s and keep `await judge0_service.execute(code, language, stdin)` at 3 arguments inside `coding_service.py`.

### Pitfall 3: Two Legacy Tests Intentionally Exercise Old Insecure Behavior
**What goes wrong:** Running the full suite after implementing `SEC-01` and `SEC-03` will fail two pre-existing tests unless updated:
1. `backend/tests/test_stage4_dsa_repair.py:252` calls `POST /api/coding/execute` without auth headers (expects `200`, now `401`) and lines `268-290` send `{"status": "Accepted", "topic": "Sliding Window", ...}` to `POST /api/coding/submissions` (expects `200`, now `400`) [VERIFIED: backend/tests/test_stage4_dsa_repair.py:252,268-290].
2. `backend/tests/test_company_preparation_redesign.py:436-440` calls `POST /api/company/mentor-chat` without auth headers and asserts `res_unauth.status_code == 200` (now `401`) [VERIFIED: backend/tests/test_company_preparation_redesign.py:436-440].
**How to avoid:** Plan explicit updates to those two test files in the same wave as `SEC-01`/`SEC-03` so they verify the new `401`/`400` security invariants and test authenticated `submit_code` with mocked `judge0_service.execute`.

### Pitfall 4: Frontend `logout()` Async Ordering & 401 Loop
**What goes wrong:** `TopProductBar.jsx:507` and `Navbar.jsx:29` call `logout()` synchronously before `navigate("/login")`. If `logout()` clears `localStorage.token` *before* `API.post("/auth/logout")`, the Axios request interceptor (`api.js:11`) won't attach the `Authorization: Bearer` header and backend returns `401` without incrementing `tokenVersion`. Conversely, if `/auth/logout` returns `401` (expired token) and `/auth/logout` is missing from `isAuthRoute` (`api.js:35-39`), `api.js` fires a redundant `auth:unauthorized` event.
**How to avoid:** Await `API.post("/auth/logout")` inside `try`, clear `localStorage.token`, `clearDashboardCache()`, `token`, and `user` inside `finally`, add `/auth/logout` to `isAuthRoute` in `api.js`, and `await logout()` before `navigate("/login")` in `TopProductBar.jsx` and `Navbar.jsx`.

### Pitfall 5: `FastAPI` `Query(max_length=100)` Returns `422`, Not `400`
**What goes wrong:** `D-10` requires rejecting `$regex` inputs exceeding 100 characters with HTTP `400`. Using FastAPI's `Query(..., max_length=100)` raises `RequestValidationError` -> HTTP `422`.
**How to avoid:** Perform `if len(val) > 100: raise HTTPException(status_code=400, ...)` inside the route handlers in `misc.py` and `projects.py`.

## Code Examples

Verified implementation skeletons aligned with existing codebase patterns:

### Shared Trusted-Proxy CIDR Helper (`backend/core/proxy_utils.py`)
```python
import ipaddress
import os
from typing import List, Optional, Union
from fastapi import Request
from core.config import settings

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

def parse_trusted_proxy_networks(raw_value: Optional[str]) -> List[IPNetwork]:
    if not raw_value or not isinstance(raw_value, str):
        return []
    networks: List[IPNetwork] = []
    for item in raw_value.split(","):
        token = item.strip()
        if not token:
            continue
        if token == "*":
            # Fail closed: wildcard trusted proxies are strictly forbidden (D-08)
            return []
        try:
            networks.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            continue
    return networks

def is_trusted_proxy_peer(request: Request) -> bool:
    trust_flag = bool(getattr(settings, "TRUST_PROXY_HEADERS", False)) or (
        os.environ.get("TRUST_PROXY_HEADERS", "").strip().lower() in ("1", "true")
    )
    if not trust_flag:
        return False
    raw_allowlist = getattr(settings, "TRUSTED_PROXY_IPS", "") or os.environ.get("TRUSTED_PROXY_IPS", "")
    if "*" in [x.strip() for x in raw_allowlist.split(",") if x.strip()]:
        return False
    networks = parse_trusted_proxy_networks(raw_allowlist)
    if not networks or not request.client or not request.client.host:
        return False
    try:
        peer_ip = ipaddress.ip_address(request.client.host.strip())
    except ValueError:
        return False
    return any(peer_ip in net for net in networks)

def get_client_ip(request: Request) -> str:
    peer_host = request.client.host if (request.client and request.client.host) else "127.0.0.1"
    if not is_trusted_proxy_peer(request):
        return peer_host
    forwarded = request.headers.get("X-Forwarded-For")
    if not forwarded:
        return peer_host
    raw_allowlist = getattr(settings, "TRUSTED_PROXY_IPS", "") or os.environ.get("TRUSTED_PROXY_IPS", "")
    networks = parse_trusted_proxy_networks(raw_allowlist)
    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    if not hops:
        return peer_host
    valid_hops = []
    for hop in reversed(hops):
        try:
            ip_obj = ipaddress.ip_address(hop)
        except ValueError:
            return peer_host
        valid_hops.append(ip_obj)
        if not any(ip_obj in net for net in networks):
            return str(ip_obj)
    return str(valid_hops[-1])
```

### Gemini Header Auth (`backend/services_py/ai_provider.py` & `llm_judge_service.py`)
```python
# Source: https://ai.google.dev/api/generate-content (x-goog-api-key header)
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
resp = await client.post(
    url,
    json=payload,
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    },
)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `?key={api_key}` query param on Gemini URLs | `x-goog-api-key` HTTP request header | Current Gemini REST API standard [CITED: ai.google.dev] | Prevents API key leakage in HTTP client error strings, proxy access logs, and stack traces. |
| Leftmost `X-Forwarded-For.split(",")[0]` | Right-to-left hop-walking gated by `TRUSTED_PROXY_IPS` CIDR match on `request.client.host` | Industry standard proxy parsing (OWASP / RFC 7239 mitigation) | Client-spoofed `X-Forwarded-For` prefixes are ignored when peer is untrusted or stripped as leftmost untrusted hop. |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| — | *(No unverified assumptions — all codebase values read directly from files, Gemini header verified against `ai.google.dev`, and runtime tools probed locally.)* | — | — |

## Open Questions

1. **Legacy test updates vs strict compatibility**
   - What we know: `test_stage4_dsa_repair.py:252,260-305` and `test_company_preparation_redesign.py:436-440` explicitly test the old unauthenticated/bypass behavior.
   - What's unclear: None — `D-01` and `D-05` lock these security changes, so updating those two tests to assert `401`/`400` and use authenticated `submit_code` with mocked Judge0 is required.
2. **Local MongoDB service availability during execution**
   - What we know: Probing `127.0.0.1:27017` during research timed out (`ServerSelectionTimeoutError`), indicating `mongod` is not currently running in this sandbox/session.
   - What's unclear: Whether the execution environment starts `mongod` prior to running `pytest`.
   - Recommendation: Plan should include a pre-flight `127.0.0.1:27017` connectivity check before running `interview_ai_test` integration tests, plus fast unit tests using `_FakeDB` / `MagicMock` where appropriate alongside full `interview_ai_test` integration tests.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python `.venv` | Backend runtime & tests | ✓ | `3.11.9` | — |
| `pytest` | Backend test execution | ✓ | `9.2.0` (`pytest-asyncio 1.4.1.post1`) | — |
| Node.js | Frontend build (`vite`) | ✓ | `v24.24.0` | — |
| `npm` CLI | `npm run build` | ✓ (via `C:\Program Files\nodejs\npm.cmd`) | `11.21.3` | `node node_modules/vite/bin/vite.js build` (`npm` wrapper in `node_modules\npm\bin` fails under PowerShell PATH ordering, while `C:\Program Files\nodejs\npm.cmd` and direct `vite.js` work) |
| MongoDB (`127.0.0.1:27017`) | `interview_ai_test` integration suites | ✗ (not running during probe) | — | Start local `mongod` on `127.0.0.1:27017` before integration tests; pure unit tests can use `_FakeDB` |

**Missing dependencies with no fallback:**
- Local MongoDB at `127.0.0.1:27017` must be running to execute `interview_ai_test` database-backed pytest suites (`D-16`).

**Missing dependencies with fallback:**
- Windows PowerShell `npm` shim fails on `npm-prefix.js` module resolution when `C:\Program Files\nodejs\node_modules\npm\bin` precedes `C:\Program Files\nodejs\` in `PATH`; invoke `C:\Program Files\nodejs\npm.cmd run build` or `node node_modules/vite/bin/vite.js build` (verified passing in 12.38s).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | `pytest 9.2.0` + `pytest-asyncio 1.4.1.post1` [VERIFIED: .venv probe] |
| Config file | `backend/pytest.ini` (`asyncio_mode = auto`, `testpaths = tests`) [VERIFIED: backend/pytest.ini:1-8] |
| Quick run command | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -q` *(from `backend/`)* |
| Full suite command | `..\.venv\Scripts\python.exe -m pytest -q` *(from `backend/`, with `mongod` on `127.0.0.1:27017`)* |
| Frontend build check | `node node_modules/vite/bin/vite.js build` *(from `frontend/`, or `C:\Program Files\nodejs\npm.cmd run build`)* |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SEC-01 | Client `status` rejected (400); `submit`/`submissions` route only through `coding_service.submit_code`; 64KB code, 16KB stdin, language allowlist `{python, javascript, typescript, java, cpp, c}` / `{71, 63, 74, 62, 54, 50}` enforced | integration + unit | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec01" -v` | ❌ Wave 0 (plus update `test_stage4_dsa_repair.py`) |
| SEC-02 | `POST /api/auth/logout` requires JWT (401 if unauth), increments `tokenVersion` in `interview_ai_test.users`, immediately invalidates old JWT with 401 | integration | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec02" -v` | ❌ Wave 0 |
| SEC-03 | Unauthenticated `/ai-teacher/ask`, `/teacher/chat`, `/teacher/status/{chat_id}`, `/mentor-chat`, `/coding/execute`, `/coding/hint` return 401; `/teacher/status/{chat_id}` blocks cross-user reads; `RateLimiterMiddleware` enforces `45 req/min` on hint/mentor-chat and singular/plural aliases; `GlobalAITutor` remains unmounted in `App.jsx`/`GlobalLayout.jsx` | integration + unit | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec03" -v` | ❌ Wave 0 (plus `test_rate_limiter_security.py` & update `test_company_preparation_redesign.py`) |
| SEC-04 | Untrusted peers & `*` allowlists ignore `X-Forwarded-For`/`X-Forwarded-Proto`; trusted CIDR peers walk XFF right-to-left across `RateLimiterMiddleware`, `forgot-password`, and `oauth_security`; `misc` & `projects` `$regex` inputs escaped and >100 chars rejected with 400 | unit + integration | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec04" -v` | ❌ Wave 0 |
| SEC-05 | Gemini requests send `x-goog-api-key` header (no `?key=` URL query); `redact_secrets` scrubs Gemini/Judge0/OAuth/JWT/Bearer patterns in AI/Judge0/OAuth/global exception logs | unit | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -k "sec05" -v` | ❌ Wave 0 |
| SEC-06 | `canonical_env` normalizes `{dev, development, test, staging, prod, production}`; conflicting explicit `ENV` vs `ENVIRONMENT` raises `RuntimeError` at startup; `ENVIRONMENT=production` activates production `JWT_SECRET` check; `development` & `interview_ai_test` preserved | unit + regression | `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py tests/test_db_isolation_safety.py tests/test_rate_limiter_security.py -v` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py -q` (plus `node node_modules/vite/bin/vite.js build` on frontend edits)
- **Per wave merge:** `..\.venv\Scripts\python.exe -m pytest tests/test_phase1_security_hardening.py tests/test_coding_run_submit_contracts.py tests/test_ai_learning_tutor_contracts.py tests/test_rate_limiter_security.py tests/test_db_isolation_safety.py tests/test_stage6_4_5_security_verification.py tests/test_stage4_dsa_repair.py tests/test_company_preparation_redesign.py -q`
- **Phase gate:** Full backend pytest suite green under `127.0.0.1:27017/interview_ai_test` + clean frontend `vite build` before closing Phase 1.

### Wave 0 Gaps
- [ ] `backend/tests/test_phase1_security_hardening.py` — unit & integration tests covering `SEC-01`..`SEC-06` (`interview_ai_test`, mocked Gemini/Judge0/SMTP)
- [ ] Update `backend/tests/test_stage4_dsa_repair.py` lines 252, 268-290 to align with `SEC-01` and `SEC-03`
- [ ] Update `backend/tests/test_company_preparation_redesign.py` lines 436-440 to assert `401` for unauthenticated `/api/company/mentor-chat` (`SEC-03`)

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | `bcrypt` password verification, `Depends(get_current_user)` with `tokenVersion` check (`backend/core/security.py`), stateful revocation on `POST /api/auth/logout`. |
| V3 Session Management | yes | `tokenVersion` `$inc` invalidates all prior JWTs immediately; frontend clears `localStorage.token` + `useDashboardData` cache in `finally`. |
| V4 Access Control | yes | Fail-closed `Depends(get_current_user)` on AI chat/hint/execute routes; `userId` ownership check on `/learning/teacher/status/{chat_id}` (`D-05`). |
| V5 Input Validation | yes | Reject client `status` field (400); 64 KB code / 16 KB `stdin` / explicit language allowlist (`D-02`); `len <= 100` (400) + `re.escape()` on `$regex` (`D-10`); CIDR-validated XFF hop-walking (`D-08`). |
| V6 Cryptography / Secrets | yes | `x-goog-api-key` header instead of URL query params (`D-11`); shared `redact_secrets` scrubber on logs (`D-12`); strong `JWT_SECRET` enforced when `canonical_env == "production"` (`D-15`). |

### Known Threat Patterns for FastAPI + MongoDB + React SPA

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Client-forged submission status (`{"status": "Accepted"}`) | Tampering / Elevation | Reject `status` field with 400 and evaluate exclusively via `coding_service.submit_code` (`SEC-01`). |
| Stolen JWT reuse after logout | Spoofing / Repudiation | Increment `users.tokenVersion` on `/api/auth/logout` and verify in `get_current_user` (`SEC-02`). |
| Unauthenticated AI/Judge0 quota exhaustion | Denial of Service | Require `get_current_user` + `45–60 req/min` alias-safe `RateLimiterMiddleware` (`SEC-03`). |
| `X-Forwarded-For` IP spoofing to bypass rate limits | Spoofing | Gate XFF/XFP on `TRUST_PROXY_HEADERS=true` + peer IP in `TRUSTED_PROXY_IPS` CIDR allowlist + right-to-left hop-walking (`SEC-04`). |
| MongoDB `$regex` ReDoS / injection | Denial of Service / Tampering | `re.escape()` + explicit 100-char limit returning HTTP 400 (`SEC-04`). |
| API key / token leakage in URL query & exception logs | Information Disclosure | `x-goog-api-key` header + centralized `redact_secrets` across AI, Judge0, OAuth, and global error logs (`SEC-05`). |
| Silent dev fallback on misconfigured `ENVIRONMENT=production` | Elevation / Config Bypass | `canonical_env` + startup conflict failure (`RuntimeError`) + weak `JWT_SECRET` rejection (`SEC-06`). |

## Sources

### Primary (HIGH confidence)
- Direct codebase inspection of `backend/routers/coding.py`, `backend/services_py/coding_service.py`, `backend/services_py/judge0_service.py`, `backend/routers/auth.py`, `backend/core/security.py`, `backend/core/rate_limiter.py`, `backend/core/oauth_security.py`, `backend/routers/learning.py`, `backend/services_py/ai_teacher.py`, `backend/routers/company.py`, `backend/routers/misc.py`, `backend/routers/projects.py`, `backend/services_py/ai_provider.py`, `backend/services_py/llm_judge_service.py`, `backend/services_py/assessment_service.py`, `backend/services_py/execution_sandbox.py`, `backend/core/config.py`, `backend/core/database.py`, `backend/main.py`, `frontend/src/contexts/AuthContext.jsx`, `frontend/src/services/api.js`, `frontend/src/hooks/useDashboardData.js`, `frontend/src/components/layout/TopProductBar.jsx`, `frontend/src/components/Navbar.jsx`, `frontend/src/App.jsx`, `frontend/src/layouts/GlobalLayout.jsx`, and existing `backend/tests/` suites.
- [ai.google.dev] — Official Gemini REST API `generateContent` authentication via `x-goog-api-key` HTTP header.

### Secondary (MEDIUM confidence)
- `.planning/codebase/CONCERNS.md`, `.planning/codebase/TESTING.md`, `.planning/codebase/ARCHITECTURE.md`.

### Tertiary (LOW confidence)
- None.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — zero new packages; all modules verified in `.venv` and `frontend/package.json`.
- Architecture: HIGH — every affected router, middleware, service, frontend context/hook, and legacy test expectation inspected directly.
- Pitfalls: HIGH — concrete test conflicts (`test_stage4_dsa_repair.py`, `test_company_preparation_redesign.py`, `test_coding_run_submit_contracts.py`, `test_rate_limiter_security.py`, `conftest.py`) directly observed.

**Research date:** 2026-12-17
**Valid until:** 2027-01-16
