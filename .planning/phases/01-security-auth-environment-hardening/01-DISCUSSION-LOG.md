# Phase 1: Security, Auth & Environment Hardening - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-17
**Phase:** 1-Security, Auth & Environment Hardening
**Areas discussed:** Coding Submit & Input Limits (`SEC-01`), Logout Scope & Client Cleanup (`SEC-02`), AI & Code Endpoint Security (`SEC-03`), Trusted Proxy & Regex Hardening (`SEC-04`), Gemini API Key Protection (`SEC-05`), Canonical Env Precedence (`SEC-06`)

---

## Coding Submit & Input Limits (`SEC-01`)

| Option | Description | Selected |
|--------|-------------|----------|
| Reject client status field with 400 if present | Explicitly fail closed on client-supplied `status`, evaluate valid submissions solely via `coding_service.submit_code` | ✓ |
| Ignore client-supplied status field | Strip `status` and run `coding_service.submit_code` | |

| Option | Description | Selected |
|--------|-------------|----------|
| 64 KB max source code, 16 KB max stdin | Strict language allowlist (`python`, `javascript`, `typescript`, `java`, `cpp`, `c`) | ✓ |
| 128 KB max source code, 32 KB max stdin | Strict language allowlist (`python`, `javascript`, `typescript`, `java`, `cpp`, `c`) | |

**User's choice:** Reject client `status` with `400`; 64 KB code / 16 KB stdin + strict language allowlist.
**Notes:** Client-supplied coding submission status must never be trusted.

---

## Logout Scope & Client Cleanup (`SEC-02`)

| Option | Description | Selected |
|--------|-------------|----------|
| Require `get_current_user` on `POST /api/auth/logout` | Return `401` if invalid/missing, increment `tokenVersion`, clear `localStorage` + hook caches in frontend `finally` | ✓ |
| Tolerate expired tokens on `POST /api/auth/logout` | Idempotent `200`, increment `tokenVersion` when valid token present | |

**User's choice:** Require `get_current_user` on `POST /api/auth/logout`; frontend calls it best-effort and clears `localStorage` + hook caches in `finally`.
**Notes:** Preserves existing `tokenVersion` revocation mechanism.

---

## AI & Code Endpoint Security (`SEC-03`)

| Option | Description | Selected |
|--------|-------------|----------|
| Require `get_current_user` on all 5 endpoints + `/teacher/status/{chat_id}`; rate-limit at 45 req/min | Covers `/coding/hint`, `/company/mentor-chat`, and all singular/plural route aliases | ✓ |
| Require `get_current_user` on the 5 endpoints; rate-limit at 60 req/min | Matches AI teacher tier across aliases | |

**User's choice:** Require `get_current_user` on all 5 endpoints + `/teacher/status/{chat_id}`; rate-limit `/coding/hint` & `/company/mentor-chat` at 45 req/min across all singular/plural aliases.
**Notes:** Student-facing AI Tutor chatbot UI must remain removed.

---

## Trusted Proxy & Regex Hardening (`SEC-04`)

| Option | Description | Selected |
|--------|-------------|----------|
| Right-to-left hop-walking | Only when `TRUST_PROXY_HEADERS=true` and `request.client.host` matches explicit `TRUSTED_PROXY_IPS` CIDRs | ✓ |
| Leftmost `X-Forwarded-For` IP | Only when `request.client.host` matches explicit `TRUSTED_PROXY_IPS` CIDRs | |

| Option | Description | Selected |
|--------|-------------|----------|
| Escape with `re.escape()`, reject `> 100` chars with HTTP `400` | Explicit rejection on oversized regex search inputs | ✓ |
| Escape with `re.escape()`, truncate silently to 100 chars | Silent truncation | |

**User's choice:** Right-to-left hop-walking with explicit CIDR allowlist (no wildcards); escape regex inputs with `re.escape()` and reject `> 100` chars with HTTP `400`.
**Notes:** Never use wildcard trusted proxy IP configurations.

---

## Gemini API Key Protection (`SEC-05`)

| Option | Description | Selected |
|--------|-------------|----------|
| `x-goog-api-key` header + shared secret redactor | Scrubs Gemini, Judge0, OAuth, and JWT secrets from logs | ✓ |
| `x-goog-api-key` header + Gemini key redaction only | Redacts `GEMINI_API_KEY` and `key=` query strings only | |

**User's choice:** `x-goog-api-key` header in `ai_provider.py` and `llm_judge_service.py`, plus shared secret redactor scrubbing Gemini, Judge0, OAuth, and JWT secrets from logs.
**Notes:** None.

---

## Canonical Env Precedence (`SEC-06`)

| Option | Description | Selected |
|--------|-------------|----------|
| Allowed `{development, test, staging, production}`; fail if both explicitly set and conflict; honor single explicit setting | Allows `ENVIRONMENT=production` on Render while failing closed on conflicts | ✓ |
| Require `ENV` and `ENVIRONMENT` to match whenever `ENVIRONMENT` is non-empty | Fails if only `ENVIRONMENT=production` is set while `ENV` defaults to `development` | |

**User's choice:** Allowed `{development, test, staging, production}`; fail startup if both `ENV` and `ENVIRONMENT` are explicitly set and conflict; honor whichever is explicitly set when only one is provided.
**Notes:** Preserves local development and isolated `interview_ai_test` test environment compatibility.

---

## the agent's Discretion

- Exact module/helper placement for the shared trusted-proxy IP parser, secret redactor, and canonical environment resolver (`backend/core/`).

## Deferred Ideas

- None.
