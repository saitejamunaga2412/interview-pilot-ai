# Phase 1: Security, Auth & Environment Hardening - Pattern Map

**Mapped:** 2026-12-17
**Files analyzed:** 29 (3 new, 26 modified)
**Analogs found:** 29 / 29

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `backend/core/proxy_utils.py` *(new)* | utility | request-response | `backend/core/rate_limiter.py` & `backend/core/security.py` | role-match |
| `backend/core/secret_redaction.py` *(new)* | utility | transform | `backend/services_py/assessment_service.py` (lines 17-33) & `backend/main.py` (lines 94-115) | exact |
| `backend/tests/test_phase1_security_hardening.py` *(new)* | test | request-response | `backend/tests/test_rate_limiter_security.py`, `backend/tests/test_coding_run_submit_contracts.py`, `backend/tests/test_stage6_4_5_security_verification.py` | exact |
| `backend/core/config.py` | config | transform | Self (`backend/core/config.py`) | exact |
| `backend/core/rate_limiter.py` | middleware | request-response | Self (`backend/core/rate_limiter.py`) | exact |
| `backend/core/oauth_security.py` | utility | request-response | Self (`backend/core/oauth_security.py`) | exact |
| `backend/main.py` | config | request-response | Self (`backend/main.py`) | exact |
| `backend/routers/coding.py` | controller | request-response | Self (`backend/routers/coding.py`) & `backend/routers/projects.py` | exact |
| `backend/routers/auth.py` | controller | request-response | Self (`backend/routers/auth.py`) | exact |
| `backend/routers/learning.py` | controller | request-response | Self (`backend/routers/learning.py`) | exact |
| `backend/routers/company.py` | controller | request-response | Self (`backend/routers/company.py`) | exact |
| `backend/routers/misc.py` | controller | CRUD | Self (`backend/routers/misc.py`) & `backend/routers/auth.py` (line 382) | exact |
| `backend/routers/projects.py` | controller | CRUD | Self (`backend/routers/projects.py`) & `backend/routers/auth.py` (line 382) | exact |
| `backend/services_py/coding_service.py` | service | request-response | Self (`backend/services_py/coding_service.py`) | exact |
| `backend/services_py/judge0_service.py` | service | request-response | Self (`backend/services_py/judge0_service.py`) | exact |
| `backend/services_py/ai_provider.py` | service | request-response | Self (`backend/services_py/ai_provider.py`) | exact |
| `backend/services_py/llm_judge_service.py` | service | request-response | `backend/services_py/ai_provider.py` & Self (`backend/services_py/llm_judge_service.py`) | exact |
| `backend/services_py/ai_teacher.py` | service | request-response | Self (`backend/services_py/ai_teacher.py`) | exact |
| `backend/services_py/assessment_service.py` | service | transform | Self (`backend/services_py/assessment_service.py`) | exact |
| `backend/services_py/oauth_service.py` | service | request-response | Self (`backend/services_py/oauth_service.py`) | exact |
| `backend/services_py/execution_sandbox.py` | service | request-response | Self (`backend/services_py/execution_sandbox.py`) | exact |
| `frontend/src/contexts/AuthContext.jsx` | provider | event-driven | Self (`frontend/src/contexts/AuthContext.jsx`) | exact |
| `frontend/src/hooks/useDashboardData.js` | hook | request-response | Self (`frontend/src/hooks/useDashboardData.js`) | exact |
| `frontend/src/services/api.js` | utility | request-response | Self (`frontend/src/services/api.js`) | exact |
| `frontend/src/components/layout/TopProductBar.jsx` | component | event-driven | Self (`frontend/src/components/layout/TopProductBar.jsx`) | exact |
| `frontend/src/components/Navbar.jsx` | component | event-driven | `frontend/src/components/layout/TopProductBar.jsx` | exact |
| `backend/tests/conftest.py` | test | config | Self (`backend/tests/conftest.py`) | exact |
| `backend/tests/test_stage4_dsa_repair.py` | test | request-response | `backend/tests/test_coding_run_submit_contracts.py` | exact |
| `backend/tests/test_company_preparation_redesign.py` | test | request-response | Self (`backend/tests/test_company_preparation_redesign.py`) | exact |

## Pattern Assignments

### `backend/core/proxy_utils.py` *(new — utility, request-response)*

**Analogs:** `backend/core/rate_limiter.py` (lines 34-45), `backend/core/oauth_security.py` (lines 68-106), `backend/core/security.py` (lines 1-8)

**Imports & module structure pattern** (from `backend/core/oauth_security.py` lines 1-10 and `backend/core/rate_limiter.py` lines 1-7):
```python
import ipaddress
import os
from typing import List, Optional, Union
from fastapi import Request

from core.config import settings
```

**Existing IP extraction to replace** (`backend/core/rate_limiter.py` lines 34-45):
```python
    def get_client_ip(self, request: Request) -> str:
        from .config import settings
        trust_proxy = getattr(settings, "TRUST_PROXY_HEADERS", False) or os.environ.get("TRUST_PROXY_HEADERS", "").lower() in ("1", "true")
        forwarded = request.headers.get("X-Forwarded-For")
        if trust_proxy and forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "127.0.0.1"
```

**Existing proxy proto/host checks to unify** (`backend/core/oauth_security.py` lines 78-84, 96-101):
```python
    if request is not None:
        if getattr(request, "url", None) and request.url.scheme == "https":
            return True
        if settings.TRUST_PROXY_HEADERS and getattr(request, "headers", None):
            if request.headers.get("x-forwarded-proto") == "https":
                return True
```
- Copy `settings` + `os.environ` fallback reading pattern (`TRUST_PROXY_HEADERS`, `TRUSTED_PROXY_IPS`), reject `"*"` wildcard fail-closed, parse CIDR allowlists via stdlib `ipaddress.ip_network(token, strict=False)`, and verify `request.client.host` via `ipaddress.ip_address(...)` before walking `X-Forwarded-For` right-to-left or reading `X-Forwarded-Proto`/`X-Forwarded-Host`.

---

### `backend/core/secret_redaction.py` *(new — utility, transform)*

**Analogs:** `backend/services_py/assessment_service.py` (lines 17-33), `backend/main.py` (lines 94-115)

**Core redaction pattern to extract and generalize** (`backend/services_py/assessment_service.py` lines 17-33):
```python
def sanitize_error_message(msg: str) -> str:
    """
    Sanitizes error messages to ensure API keys, auth headers, and query parameters
    are never leaked into logs, reports, or database records.
    """
    if not msg:
        return ""
    sanitized = str(msg)
    # Redact query params in URLs (?key=... or &key=...)
    sanitized = re.sub(r'([?&])(key|apiKey|token|secret|password|auth)=([^&\s"\']+)', r'\1\2=[REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact headers like Bearer ...
    sanitized = re.sub(r'Bearer\s+[a-zA-Z0-9_\-\.]+', 'Bearer [REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact common assignment formats key="...", token='...'
    sanitized = re.sub(r'(?:api_?key|token|secret|auth)\s*[:=]\s*["\']?[a-zA-Z0-9_\-\.]+["\']?', 'apiKey=[REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact Google API key pattern (AIzaSy...)
    sanitized = re.sub(r'AIza[0-9A-Za-z\-_]{35}', '[REDACTED_API_KEY]', sanitized)
    return sanitized
```

**Complementary query-parameter redaction pattern** (`backend/main.py` lines 94-113):
```python
class SensitiveQueryFilter(logging.Filter):
    _PATTERN = re.compile(r"([?&](?:token|code|ticket|state|secret)=)[^&\s]+", re.IGNORECASE)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if hasattr(record, "args") and isinstance(record.args, tuple):
                new_args = list(record.args)
                for i, arg in enumerate(new_args):
                    if isinstance(arg, str):
                        new_args[i] = self._PATTERN.sub(r"\1[REDACTED]", arg)
                record.args = tuple(new_args)
            if hasattr(record, "msg") and isinstance(record.msg, str):
                record.msg = self._PATTERN.sub(r"\1[REDACTED]", record.msg)
        except Exception:
            pass
        return True
```
- Extend to export both `sanitize_error_message(msg: Any) -> str` and `redact_secrets(msg: Any) -> str`, covering `x-goog-api-key`, `x-rapidapi-key`, `x-auth-token`, `GOCSPX-...`, JWT `eyJ...`, `api_key`/`code`/`ticket`/`state`/`secret`, plus literal configured runtime secret values from `settings` and `os.environ` (`GEMINI_API_KEY`, `JUDGE0_API_KEY`, `GOOGLE_CLIENT_SECRET`, `JWT_SECRET`, `SMTP_PASS`). Re-export `sanitize_error_message` in `backend/services_py/assessment_service.py` for backward compatibility.

---

### `backend/tests/test_phase1_security_hardening.py` *(new — test, request-response)*

**Analogs:** `backend/tests/test_rate_limiter_security.py` (lines 15-73), `backend/tests/test_coding_run_submit_contracts.py` (lines 1-42, 87-115), `backend/tests/test_stage6_4_5_security_verification.py` (lines 165-232)

**Imports, test client & JWT auth fixture pattern** (`backend/tests/test_coding_run_submit_contracts.py` lines 1-28):
```python
import os
import pytest
from unittest.mock import patch, AsyncMock
from bson import ObjectId
from pymongo import MongoClient
from fastapi.testclient import TestClient

os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import app
from core.security import create_access_token

client = TestClient(app, raise_server_exceptions=False)

TEST_USER_ID = "6a240f93ad13b23e263211aa"
AUTH_TOKEN = create_access_token({"id": TEST_USER_ID})
AUTH_HEADERS = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "x-test-client": "interviewpilot-test-runner"
}
```

**Rate-limiter isolation & monkeypatch test pattern** (`backend/tests/test_rate_limiter_security.py` lines 45-73):
```python
@pytest.fixture(autouse=True)
def clean_rate_limits():
    """Resets rate limiter memory before every test."""
    RateLimiterMiddleware.clear_requests()
    yield
    RateLimiterMiddleware.clear_requests()

def test_production_rejects_test_header(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ALLOW_TEST_HEADER_BYPASS", "true")
    app = create_test_app()
    client = TestClient(app)
```

**Mocked 3-arg `judge0_service.execute` pattern** (`backend/tests/test_coding_run_submit_contracts.py` lines 92-108):
```python
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            out_map = {"1 2 3 1": "2", "1 2 1 3 5 6 4": "5"}
            return {
                "status": "Accepted",
                "stdout": f"{out_map.get(stdin, 'unknown')}\n",
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect
```
- **Testing guard:** Must target `127.0.0.1:27017/interview_ai_test` (enforced by `conftest.py` and `core/database.py`), mock Gemini (`httpx.AsyncClient.post`), Judge0 (`judge0_service.execute`), and SMTP, and always restore mutated `settings.*` attributes in `try ... finally` blocks (matching `test_stage6_4_5_security_verification.py` lines 170-181).

---

### `backend/core/config.py` (config, transform)

**Analog:** Self (`backend/core/config.py`)

**Settings & `.env` inspection pattern** (`backend/core/config.py` lines 8-26, 69-92):
```python
class Settings(BaseSettings):
    PROJECT_NAME: str = "InterviewPilot AI"
    ENV: str = "development"
    ENVIRONMENT: str = ""
    ...
    JWT_SECRET: str = "default_jwt_secret_key"
    ...
    TRUST_PROXY_HEADERS: bool = False
    # Add: TRUSTED_PROXY_IPS: str = ""
```
```python
    class Config:
        env_file = str(BASE_DIR / ".env")
        extra = "allow"
```
```python
        from dotenv import dotenv_values
        env_path = BASE_DIR / ".env"
        env_vals = dotenv_values(env_path) if env_path.exists() else {}
```
- Add `CANONICAL_ENV_ALIASES`, `normalize_env(value)`, `resolve_environment_state(os_env=None, dotenv_vals=None)` (inspecting OS env and `dotenv_values(BASE_DIR / ".env")` so Pydantic default `ENV="development"` does not falsely trigger conflict with explicit `ENVIRONMENT=production`), `TRUSTED_PROXY_IPS: str = ""`, and `@property def canonical_env(self) -> str`.

---

### `backend/core/rate_limiter.py` (middleware, request-response)

**Analog:** Self (`backend/core/rate_limiter.py`)

**Middleware dispatch & rate-tier pattern** (`backend/core/rate_limiter.py` lines 77-125):
```python
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            request.method == "OPTIONS"
            or path in ("/api/health", "/health")
            or path.startswith("/uploads")
            or self.is_authorized_test_bypass(request)
        ):
            return await call_next(request)
        ...
        client_key = self.get_client_identifier(request)

        # Define window limits (per 60 seconds)
        if path in ("/api/auth/login", "/api/auth/register"):
            max_requests = 30
        elif path in ("/api/interview/generate", "/api/coding/execute", "/api/coding/submit", "/api/coding/submissions", "/api/resume/upload", "/api/resume/analyze"):
            max_requests = 45
        elif path.startswith("/api/learning/teacher") or path.startswith("/api/learning/ai-teacher"):
            max_requests = 60
        else:
            max_requests = 200
```
- Delegate `get_client_ip(self, request)` to `core.proxy_utils.get_client_ip(request)`.
- Normalize singular/plural path prefixes (`/api/interviews` -> `/api/interview`, `/api/assessments` -> `/api/assessment`) before tier matching; add `/api/auth/forgot-password` (30), `/api/coding/hint`, `/api/company/mentor-chat`, `/api/resume/ats/analyze`, and `/api/assessment/` prefix (45).
- Keep `is_authorized_test_bypass` normalizing `os.environ.get("ENVIRONMENT", "")` (lines 71-75) so `test_rate_limiter_security.py` remains green.

---

### `backend/core/oauth_security.py` (utility, request-response)

**Analog:** Self (`backend/core/oauth_security.py`)

**Production check & proxy header usage** (`backend/core/oauth_security.py` lines 39, 59, 76-84, 96-101, 154, 212):
```python
    is_prod = settings.ENV.lower() in ("production", "prod")
```
```python
        if settings.TRUST_PROXY_HEADERS and getattr(request, "headers", None):
            if request.headers.get("x-forwarded-proto") == "https":
                return True
```
- Replace all five `settings.ENV.lower() in ("production", "prod")` checks (lines 39, 59, 76, 154, 212) with `settings.canonical_env == "production"`.
- Replace direct `settings.TRUST_PROXY_HEADERS` header reads (lines 81-83, 98-99) with `core.proxy_utils.get_forwarded_proto(request)` and `core.proxy_utils.get_forwarded_host(request)` (which gate on `is_trusted_proxy_peer(request)`).

---

### `backend/main.py` (config, request-response)

**Analog:** Self (`backend/main.py`)

**Startup validation & global exception handler pattern** (`backend/main.py` lines 44-51, 154, 195-207):
```python
    # Validate production configuration
    if settings.ENV.lower() in ("production", "prod"):
        if settings.JWT_SECRET in ("default_jwt_secret_key", "", None) or len(settings.JWT_SECRET) < 16:
            raise RuntimeError(
                "[CRITICAL CONFIG ERROR] Application cannot start in production with a default or insecure JWT_SECRET. "
                "Please configure JWT_SECRET with a strong secret in production environment variables."
            )
```
```python
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import logging
    logger = logging.getLogger("uvicorn.error")
    logger.error(f"[Unhandled Exception] {request.method} {request.url.path}: {exc}", exc_info=True)
    
    is_prod = settings.ENV.lower() in ("production", "prod")
    safe_message = "An internal server error occurred. Please try again later." if is_prod else (str(exc) or "Internal server error")
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "message": safe_message}
    )
```
- Call `validate_startup_config(settings)` at top of `lifespan` (checking `resolve_environment_state()` conflicts, rejecting `"*"` in `TRUSTED_PROXY_IPS`, and rejecting weak `JWT_SECRET` when `settings.canonical_env == "production"`).
- Replace `settings.ENV.lower() in ("production", "prod")` at lines 154 and 201 with `settings.canonical_env == "production"`.
- Apply `redact_secrets(...)` in `SensitiveQueryFilter` (lines 94-113) and `global_exception_handler` (lines 199, 202).

---

### `backend/routers/coding.py` (controller, request-response)

**Analog:** Self (`backend/routers/coding.py`)

**Auth & service delegation pattern** (`backend/routers/coding.py` lines 47-59, 77-85, 87-103, 144-153):
```python
@router.post("/execute")
async def execute_code(payload: Dict[str, Any], optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    try:
        res = await coding_service.execute_code(user_id, payload)
        return {
            "success": True,
            "data": res
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```
- Change `execute_code` (line 48) and `get_hint` (line 78) from `Depends(get_optional_user)` to `current_user: Dict[str, Any] = Depends(get_current_user)`.
- In `submit_code` (lines 87-153): delete lines 104-142 (`if payload_copy.get("status") and payload_copy.get("topic"):`), reject any payload with `"status" in payload_copy` with `HTTPException(status_code=400, detail=...)`, and preserve `detail=str(e)` on `ValueError`/`Exception` so `test_coding_run_submit_contracts.py:403` passes.

---

### `backend/routers/auth.py` (controller, request-response)

**Analog:** Self (`backend/routers/auth.py`)

**Env check, client IP & logout pattern** (`backend/routers/auth.py` lines 33-36, 347, 689-694):
```python
    is_prod = (
        (settings.ENV or "").strip().lower() in ("production", "prod") or
        (getattr(settings, "ENVIRONMENT", "") or "").strip().lower() in ("production", "prod")
    )
```
```python
    client_ip = request.client.host if (request.client and request.client.host) else "127.0.0.1"
```
```python
@router.post("/logout")
async def logout():
    return {
        "success": True,
        "message": "Logged out successfully"
    }
```
- `get_frontend_base_url`: use `settings.canonical_env == "production"`.
- `forgot_password`: use `get_client_ip(request)` from `core.proxy_utils`.
- `logout`: require `current_user: Dict[str, Any] = Depends(get_current_user)`, increment `tokenVersion` via `await db["users"].update_one({"_id": to_object_id(current_user["id"])}, {"$inc": {"tokenVersion": 1}})`, and return `{"success": True, "message": "Logged out successfully"}`.

---

### `backend/routers/learning.py` (controller, request-response)

**Analog:** Self (`backend/routers/learning.py`)

**Router auth & status polling pattern** (`backend/routers/learning.py` lines 122-124, 229-238, 282-296):
```python
@router.post("/ai-teacher/ask")
@router.post("/teacher/chat")
async def chat_with_teacher(payload: Dict[str, Any], optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
```
```python
@router.get("/ai-teacher/ask/{chat_id}")
@router.get("/teacher/chat/{chat_id}")
async def get_chat_status(chat_id: str):
    status_data = AITeacherService.get_chat_status(chat_id)
    if not status_data:
        return {
            "success": False,
            "message": "Chat not found",
            "data": {"status": "error"}
        }
    return {
        "success": True,
        "message": "Chat status retrieved",
        "data": status_data
    }
```
- Switch `chat_with_teacher` and `get_chat_status` to `current_user: Dict[str, Any] = Depends(get_current_user)` (`clean_meta["userId"] = current_user["id"]`).
- Add `@router.get("/teacher/status/{chat_id}")` decorator to `get_chat_status`, pass `user_id=current_user["id"]` into `AITeacherService.get_chat_status(chat_id, user_id=current_user["id"])`, and return `HTTPException(status_code=404, detail={"success": False, "message": "Chat not found"})` (or matching non-leaking 404/error envelope) on missing/cross-user chat.

---

### `backend/routers/company.py` (controller, request-response)

**Analog:** Self (`backend/routers/company.py`)

**Auth guard pattern** (`backend/routers/company.py` lines 92-94 vs 107-119):
```python
@router.post("/roadmap")
async def generate_roadmap(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
...
@router.post("/mentor-chat")
async def mentor_chat(payload: Dict[str, Any], current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
```
- Change `Depends(get_optional_user)` at line 108 to `Depends(get_current_user)`.

---

### `backend/routers/misc.py` & `backend/routers/projects.py` (controller, CRUD)

**Analogs:** `backend/routers/auth.py` (line 382 `re.escape`), `backend/routers/projects.py` (lines 94-98 HTTP 400 pattern)

**Existing `re.escape` analog** (`backend/routers/auth.py` lines 381-383):
```python
        user = await db["users"].find_one({
            "email": {"$regex": f"^{re.escape(email_clean)}$", "$options": "i"}
        })
```

**Target unescaped `$regex` queries** (`backend/routers/misc.py` lines 170-178, 317-321; `backend/routers/projects.py` lines 63-65):
```python
# misc.py:170-178
    clean_tid = topic_id.replace("-", " ")
    query: Dict[str, Any] = {
        "$or": [
            {"topic": {"$regex": f"^{topic_id}$", "$options": "i"}},
            {"topic": {"$regex": f"^{clean_tid}$", "$options": "i"}},
            {"topic": {"$regex": topic_id, "$options": "i"}},
            {"topicId": topic_id}
        ]
    }
# misc.py:320
    topics = await db["knowledgetopics"].find({"title": {"$regex": q, "$options": "i"}}).limit(10).to_list(10)
# projects.py:63-64
    if status_filter and status_filter.lower() != "all":
        query["status"] = {"$regex": f"^{status_filter}$", "$options": "i"}
```

**HTTP 400 validation pattern** (`backend/routers/projects.py` lines 94-98):
```python
    if not title:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Project title is required."}
        )
```
- Validate `len(val) > 100` explicitly inside each route handler (`get_similar_question`, `search_knowledge`, `list_projects`) and raise `HTTPException(status_code=400, detail=...)` (NOT `Query(max_length=100)`, which emits `422`), then escape with `re.escape(...)`. In `misc.py:31` (`get_health`), use `settings.canonical_env`.

---

### `backend/services_py/coding_service.py` (service, request-response)

**Analog:** Self (`backend/services_py/coding_service.py`)

**Validation & 3-arg execution pattern** (`backend/services_py/coding_service.py` lines 107, 129, 211-218, 371-380):
```python
        problem_id = payload.get("problemId")
        code = payload.get("code", "")
        language = payload.get("language", "python")
        hint_level = payload.get("hintLevel", 0)

        if not code or not code.strip():
            raise ValueError("Source code is required.")
```
- Extract `validate_coding_payload(payload)` enforcing: non-empty string `code` <= 64 KB (`65536` UTF-8 bytes), optional `stdin` string <= 16 KB (`16384` UTF-8 bytes), and explicit language allowlist (`python`, `javascript`, `typescript`, `java`, `cpp`, `c` / IDs `71`, `63`, `74`, `62`, `54`, `50`), raising `ValueError` on violation.
- Keep `await judge0_service.execute(code, language, stdin)` at 3 positional arguments inside `_evaluate_test_cases` (lines 107, 129) so existing `side_effect(code, lang, stdin)` test mocks stay intact.

---

### `backend/services_py/judge0_service.py` (service, request-response)

**Analog:** Self (`backend/services_py/judge0_service.py`)

**Language resolution & HTTP execution pattern** (`backend/services_py/judge0_service.py` lines 45-58, 153-164):
```python
    def resolve_language_id(self, lang: Any) -> int:
        if isinstance(lang, int) and lang > 0:
            return lang
        if isinstance(lang, str):
            try:
                parsed = int(lang)
                if parsed > 0:
                    return parsed
            except ValueError:
                pass
            normalized = lang.strip().lower()
            if normalized in LANGUAGE_MAP:
                return LANGUAGE_MAP[normalized]
        raise ValueError(f"Unsupported language: '{lang}'. Supported: python, javascript, java, cpp, c, typescript.")
```
```python
            payload = {
                "source_code": _b64_encode(source_code),
                "language_id": lang_id,
                "stdin": _b64_encode(stdin or "")
            }
```
- Restrict numeric IDs in `resolve_language_id` to `ALLOWED_LANGUAGE_IDS = {71, 63, 74, 62, 54, 50}` while preserving `LANGUAGE_MAP` aliases (`python3`, `py`, `js`, `nodejs`, `c++`, `ts`).
- Enforce 64 KB code / 16 KB `stdin` checks and attach `cpu_time_limit`, `wall_time_limit`, `memory_limit` in the Judge0 `payload` dict; wrap logged/raised HTTP errors with `redact_secrets(...)`.

---

### `backend/services_py/ai_provider.py` & `backend/services_py/llm_judge_service.py` (service, request-response)

**Analog:** `backend/services_py/ai_provider.py` (lines 89-131)

**Current Gemini REST call & error scrubbing** (`backend/services_py/ai_provider.py` lines 93-95, 122-131):
```python
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
resp = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
...
clean_err = resp.text[:120].replace(api_key, "[REDACTED]")
logger.warning(f"[GeminiProvider] Model {model_name} HTTP {resp.status_code}: {clean_err}")
...
except Exception as ex:
    clean_ex = str(ex).replace(api_key, "[REDACTED]") if api_key else str(ex)
    logger.warning(f"[GeminiProvider] Model {model_name} failed: {clean_ex}")
```
- Move `api_key` out of URL `?key=` into `"x-goog-api-key": api_key` request header in both `ai_provider.py:93-94` and `llm_judge_service.py:364,382`.
- Replace ad-hoc `.replace(api_key, ...)` and unredacted `llm_judge_service.py:432,438,444,450` logs/reasons with `redact_secrets(...)` from `core.secret_redaction`.

---

### `backend/services_py/ai_teacher.py` (service, request-response)

**Analog:** Self (`backend/services_py/ai_teacher.py`)

**Pending chat storage & retrieval pattern** (`backend/services_py/ai_teacher.py` lines 286-303, 929-935):
```python
class AITeacherService:
    pending_chats: Dict[str, Dict[str, Any]] = {}
    MAX_PENDING_CHATS = 300

    @classmethod
    def record_pending_chat(cls, chat_id: str, res: Dict[str, Any]):
        """Records chat response and prunes oldest entries to prevent unbounded memory growth."""
        cls.pending_chats[chat_id] = res
...
    @classmethod
    def get_chat_status(cls, chat_id: str) -> Optional[Dict[str, Any]]:
        return cls.pending_chats.get(chat_id)
```
- Track `owner_id` (`pending_chat_owners: Dict[str, Optional[str]]`) on every `record_pending_chat` call (including greeting/out-of-scope paths), and enforce `owner_id == user_id` inside `get_chat_status(cls, chat_id: str, user_id: Optional[str] = None)`.

---

### `backend/services_py/assessment_service.py`, `oauth_service.py`, `execution_sandbox.py` (service, transform / request-response)

**Analogs:** `backend/services_py/assessment_service.py` (lines 17-33), `backend/services_py/execution_sandbox.py` (lines 187-196)

- `assessment_service.py`: replace inline `sanitize_error_message` (lines 17-33) with `from core.secret_redaction import sanitize_error_message, redact_secrets` (preserving symbol export).
- `oauth_service.py`: wrap exception strings in `logger.error(...)` (e.g., lines 510, 639) with `redact_secrets(...)`.
- `execution_sandbox.py`: update `is_production_mode()` (lines 187-196) to return `settings.canonical_env == "production"` (respecting `os.environ` test mutations via `settings.canonical_env`) and sanitize exception strings via `redact_secrets(...)`.

---

### `frontend/src/contexts/AuthContext.jsx`, `api.js`, `useDashboardData.js`, `TopProductBar.jsx`, `Navbar.jsx`

**Analogs:** Self (`frontend/src/contexts/AuthContext.jsx`, `frontend/src/hooks/useDashboardData.js`, `frontend/src/services/api.js`, `frontend/src/components/layout/TopProductBar.jsx`)

**Axios 401 auth-route guard** (`frontend/src/services/api.js` lines 35-46):
```javascript
        const isAuthRoute = 
          error.config?.url?.includes("/auth/login") || 
          error.config?.url?.includes("/auth/register") ||
          error.config?.url?.includes("/auth/forgot-password") ||
          error.config?.url?.includes("/auth/reset-password");
```
- Add `error.config?.url?.includes("/auth/logout")` to `isAuthRoute`.

**Module-level cache reset pattern** (`frontend/src/hooks/useDashboardData.js` lines 5-12, 151-165):
```javascript
const cache = {
  history: null,
  memory: null,
  insights: null,
  globalDashboard: null,
  lastFetched: 0
};
```
- Export `clearDashboardCache()` resetting all five fields (`null` / `0`), and also invoke it in `handleAuthError` (`auth:unauthorized`).

**Async best-effort logout pattern** (`frontend/src/contexts/AuthContext.jsx` lines 76-81):
```javascript
  const logout = async () => {
    try {
      if (localStorage.getItem("token")) {
        await API.post("/auth/logout");
      }
    } catch (err) {
      // Best-effort server revocation; client cleanup always executes
    } finally {
      localStorage.removeItem("token");
      clearDashboardCache();
      setToken(null);
      setUser(null);
      setAuthLoading(false);
    }
  };
```
- Update callers `frontend/src/components/layout/TopProductBar.jsx:507` and `frontend/src/components/Navbar.jsx:28-31` to `await logout(); navigate("/login");`.

---

### `backend/tests/conftest.py`, `test_stage4_dsa_repair.py`, `test_company_preparation_redesign.py` (test)

- `backend/tests/conftest.py:377-380`: clear `settings.ENVIRONMENT = ""` alongside `settings.ENV = "test"` so `.env` defaults do not conflict with `test_stage6_4_5_security_verification.py` in-memory `settings.ENV = "production"` mutations.
- `backend/tests/test_stage4_dsa_repair.py:252,268-290`: pass `headers=user_tokens["headers_a"]` to `/api/coding/execute`, remove client `"status"`/`"topic"` bypass fields, and mock `judge0_service.execute` for authoritative `submit_code` verification (copying mock pattern from `test_coding_run_submit_contracts.py:92-108`).
- `backend/tests/test_company_preparation_redesign.py:436-440`: update unauthenticated `/api/company/mentor-chat` assertion from `200` to `401`.

## Shared Patterns

### Authentication & Stateful Revocation
**Source:** `backend/core/security.py` (lines 70-124)
**Apply to:** `backend/routers/auth.py` (`/logout`), `backend/routers/coding.py` (`/execute`, `/hint`), `backend/routers/learning.py` (`/ai-teacher/ask`, `/teacher/chat`, `/ai-teacher/ask/{chat_id}`, `/teacher/chat/{chat_id}`, `/teacher/status/{chat_id}`), `backend/routers/company.py` (`/mentor-chat`)
```python
async def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    ...
    user_token_version = user.get("tokenVersion", 0)
    if user_token_version > 0:
        jwt_token_version = payload.get("tokenVersion")
        if jwt_token_version is None or jwt_token_version != user_token_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Session has been invalidated due to a password reset or security update. Please sign in again."}
            )
```

### Trusted-Proxy Client IP & Scheme Resolution
**Source:** `backend/core/proxy_utils.py` *(new)*
**Apply to:** `backend/core/rate_limiter.py` (`get_client_ip`), `backend/routers/auth.py` (`forgot_password`), `backend/core/oauth_security.py` (`is_secure_cookie_required`, `is_cross_site_topology`)
- Honor `X-Forwarded-For` / `X-Forwarded-Proto` / `X-Forwarded-Host` ONLY when `TRUST_PROXY_HEADERS=true`, `TRUSTED_PROXY_IPS` has no `*` wildcard, and `request.client.host` matches a configured CIDR network; walk `X-Forwarded-For` right-to-left to return the rightmost untrusted IP.

### Secret Redaction
**Source:** `backend/core/secret_redaction.py` *(new — extracted from `backend/services_py/assessment_service.py` lines 17-33)*
**Apply to:** `backend/services_py/ai_provider.py`, `backend/services_py/llm_judge_service.py`, `backend/services_py/judge0_service.py`, `backend/services_py/oauth_service.py`, `backend/services_py/execution_sandbox.py`, `backend/services_py/assessment_service.py`, `backend/main.py` (`SensitiveQueryFilter` & `global_exception_handler`)

### Canonical Environment Resolution
**Source:** `backend/core/config.py` (`canonical_env`, `normalize_env`, `resolve_environment_state`)
**Apply to:** `backend/main.py`, `backend/core/oauth_security.py`, `backend/routers/auth.py`, `backend/routers/misc.py`, `backend/services_py/execution_sandbox.py`

### HTTP Error Envelope Conventions
**Source:** `backend/routers/projects.py` (lines 94-98) & `backend/routers/coding.py` (lines 56-59, 150-153)
**Apply to:**
- Standard FastAPI routers (`auth.py`, `learning.py`, `company.py`, `misc.py`, `projects.py`): `HTTPException(status_code=..., detail={"success": False, "message": "..."})`
- `backend/routers/coding.py`: preserve `HTTPException(status_code=400|500, detail=str(e))` to keep `test_coding_run_submit_contracts.py:403` backward-compatible.

## No Analog Found

All 29 files in Phase 1 have direct or role-level analogs in the repository. Note that `backend/core/proxy_utils.py` introduces right-to-left CIDR hop-walking (`ipaddress` stdlib) which has no prior CIDR parser in `backend/core/`, so its algorithmic skeleton should be copied from `.planning/phases/01-security-auth-environment-hardening/01-RESEARCH.md` (lines 478-545) while following the module/helper style of `backend/core/oauth_security.py` and `backend/core/rate_limiter.py`.

## Metadata

**Analog search scope:** `backend/core/`, `backend/routers/`, `backend/services_py/`, `backend/tests/`, `backend/main.py`, `frontend/src/contexts/`, `frontend/src/hooks/`, `frontend/src/services/`, `frontend/src/components/`
**Files scanned:** 26 target/analog source and test files read; git-tracked status verified via `git ls-files` and `git status` (note: `backend/core/oauth_security.py`, `backend/services_py/llm_judge_service.py`, `backend/services_py/oauth_service.py`, `backend/services_py/execution_sandbox.py`, and `backend/tests/*` are active working-tree source files not yet committed to git, not gitignored mirrors)
**Pattern extraction date:** 2026-12-17
