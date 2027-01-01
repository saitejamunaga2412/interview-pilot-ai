---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# Testing Patterns

**Analysis Date:** 2026-12-17

## Test Framework

**Runner:**
- **Backend:** `pytest >= 8.3.0` with `pytest-asyncio >= 0.24.0` (`backend/requirements-dev.txt`).
- **Config:** `backend/pytest.ini`:
  ```ini
  [pytest]
  asyncio_mode = auto
  asyncio_default_fixture_loop_scope = function
  testpaths = tests
  python_files = test_*.py
  filterwarnings =
      ignore::DeprecationWarning
      ignore::UserWarning
  ```
- **Frontend:** No unit/component test runner (`vitest`, `jest`, or `@testing-library/react`) is installed in `frontend/package.json`. Browser UI flows are tested end-to-end from Python via `playwright >= 1.40.0` (`backend/requirements-dev.txt`).

**Assertion Library:**
- Built-in Python `assert` statements and `pytest.raises(...)` (`backend/tests/test_db_isolation_safety.py`, `backend/tests/test_stage8_5_llm_judge.py`).

**Run Commands:**
```bash
# From backend/ using the project virtualenv
../.venv/Scripts/python.exe -m pytest                    # Run all 81 test files (775 collected tests)
../.venv/Scripts/python.exe -m pytest -q                 # Quiet summary run
../.venv/Scripts/python.exe -m pytest tests/test_coding_run_submit_contracts.py  # Run single test file
../.venv/Scripts/python.exe -m pytest -k "prefilter"     # Filter tests by keyword
```
*Note: Browser E2E tests (`test_*_browser.py`, `test_*_playwright*.py`) spawn backend/frontend processes on dedicated ports (e.g., `5005`/`5174` or `5006`/`5175`) and require Playwright + a local MongoDB instance at `127.0.0.1:27017`.*

## Test File Organization

**Location:**
- All automated tests live in a dedicated directory under `backend/tests/` (separate from application code). No test files exist inside `frontend/src/`.

**Naming:**
- Match `test_*.py` per `backend/pytest.ini`:
  - Domain contract suites: `backend/tests/test_<feature>_contracts.py` (e.g., `test_coding_run_submit_contracts.py`, `test_ai_learning_tutor_contracts.py`, `test_mock_interview_contracts.py`, `test_resume_career_contracts.py`)
  - Security & isolation suites: `backend/tests/test_<area>_security.py` / `test_db_isolation_safety.py`
  - Milestone/stage verification suites: `backend/tests/test_stage<N>_<topic>.py`
  - Browser E2E suites: `backend/tests/test_stage<N>_playwright_<topic>.py` or `test_stage<N>_<group>_browser.py`

**Structure:**
```
backend/
├── pytest.ini
└── tests/
    ├── conftest.py                      # Session DB isolation, Motor/PyMongo hooks, rate-limiter reset
    ├── fixtures/
    │   ├── __init__.py
    │   └── synthetic_catalog.py         # Deterministic synthetic catalog & question fixtures
    ├── test_*_contracts.py              # FastAPI TestClient API & service contract suites
    ├── test_*_security.py               # Auth, rate-limit, sandbox, upload security tests
    └── test_stage*_browser.py           # Playwright multi-viewport / multi-theme E2E suites
```

## Test Structure

**Suite Organization:**
Tests use flat module-level `test_*` functions grouped by `# ===...` or `# ---...` section banners, with a module docstring listing verified contracts (`backend/tests/test_stage8_5_llm_judge.py`, `backend/tests/test_ai_learning_tutor_contracts.py`):
```python
@pytest.fixture
def sync_test_db():
    """Provides a synchronous MongoClient connection strictly to interview_ai_test."""
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = sync_client["interview_ai_test"]
    db["submissions"].delete_many({})
    yield db
    db["submissions"].delete_many({})
    sync_client.close()

def test_run_code_evaluates_only_visible_test_cases(synthetic_problem_with_hidden):
    """Run Code must evaluate only visible test cases (isHidden=false) and ignore hidden ones."""
    ...
```

**Global Safety & Setup Patterns (`backend/tests/conftest.py`):**
- **Fail-Closed DB Isolation:** `conftest.py` calls `db_module.mark_test_execution_locked()`, forces `settings.DB_NAME = "interview_ai_test"` and `settings.ENV = "test"`, and monkeypatches `pymongo.MongoClient.__init__`, `AsyncIOMotorClient.__init__`, `insert_one`/`insert_many`, and `update_one`/`replace_one` to enforce `127.0.0.1:27017/interview_ai_test` and track IDs created during the run.
- **Session Seeding & Targeted Teardown:** `setup_test_database_session` (`scope="session", autouse=True`) seeds deterministic catalog documents (`backend/tests/fixtures/synthetic_catalog.py`) and `SYNTHETIC_TEST_USERS`, cleans mutable collections only for synthetic user IDs / `test_marker` records, ensures unique indexes, and deletes only tracked run IDs on teardown.
- **Per-Test Guard:** `enforce_test_isolation_and_rate_limits` (`autouse=True`) asserts `interview_ai_test` is active and clears `RateLimiterMiddleware.clear_requests()` before and after every test.

**API Testing Pattern:**
- Use `fastapi.testclient.TestClient(app, raise_server_exceptions=False)` or `starlette.testclient.TestClient(app)` with real JWTs minted via `create_access_token({"id": TEST_USER_ID})` (`backend/tests/test_coding_run_submit_contracts.py`, `backend/tests/test_stage8_4_5_execution_security.py`).
- Pass `Authorization: Bearer <token>` and `x-test-client: interviewpilot-test-runner` headers when bypassing rate limits in test mode (`ALLOW_TEST_HEADER_BYPASS=true`).

## Mocking

**Framework:** Python `unittest.mock` (`patch`, `MagicMock`, `AsyncMock`) and pytest `monkeypatch`.

**Patterns:**
1. **External Services & LLM Calls (`unittest.mock.patch` + `AsyncMock`):**
   ```python
   # backend/tests/test_coding_run_submit_contracts.py
   with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
       mock_exec.side_effect = side_effect
       res = client.post("/api/coding/execute", json={...}, headers=AUTH_HEADERS)
   assert mock_exec.call_count == 2
   ```
   ```python
   # backend/tests/test_stage8_5_llm_judge.py
   with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
       with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round") as mock_eval:
           mock_eval.return_value = LLMJudgeEvaluation(...)
   ```
2. **In-Memory MongoDB Replacement (`_FakeDB` + `monkeypatch`):**
   For fast, DB-free contract suites (`backend/tests/test_stage8_11_complete_suite.py`, `backend/tests/test_stage8_13_complete_suite.py`), tests instantiate `_FakeDB` and patch `get_database` across routers and services:
   ```python
   # backend/tests/test_stage8_13_complete_suite.py
   fake_db = _FakeDB()
   for mod in (security_mod, learning_router_mod, misc_router_mod, learning_service_mod, rec_engine_mod):
       if hasattr(mod, "get_database"):
           monkeypatch.setattr(mod, "get_database", lambda: fake_db)
   ```
3. **Environment Flag Overrides (`monkeypatch.setenv`):**
   Used in security tests (`backend/tests/test_rate_limiter_security.py`) to test production vs. development vs. test behavior cleanly.

**What to Mock:**
- External paid/network APIs: Gemini LLM calls (`ai_provider`, `llm_judge_service.evaluate_round`) and Judge0 code execution (`judge0_service.execute`, `MOCK_JUDGE0="true"`).
- Feature flags and runtime environment variables (`LLM_JUDGE_MODE`, `ENVIRONMENT`, `ALLOW_TEST_HEADER_BYPASS`).
- Database collections via `_FakeDB` or mocked Motor collections (`MagicMock` + `AsyncMock` for `find_one`/`update_one`) in pure unit/contract tests.

**What NOT to Mock:**
- Database safety guards (`validate_database_safety`, `is_test_execution`) — never bypass or mock out `interview_ai_test` checks.
- Pydantic v2 schema validators (`LLMJudgeEvaluation`, `DimensionScore`) — always validate real models.
- Security/sandbox boundaries in execution/upload security tests (`test_stage8_4_5_execution_security.py` runs real subprocess isolation).

## Fixtures and Factories

**Test Data:**
- **Central Catalog:** `backend/tests/fixtures/synthetic_catalog.py` provides deterministic synthetic records (`SYNTHETIC_COMPANY_PROFILES`, `SYNTHETIC_EXAM_PATTERNS`, `SYNTHETIC_PROBLEMS`, `SYNTHETIC_QUESTIONS`, `SYNTHETIC_JOB_ROLES`, `SYNTHETIC_PATTERNS`, `SYNTHETIC_LEARNING_TOPICS`, `SYNTHETIC_LESSONS`) seeded automatically by `conftest.py`.
- **Standard Synthetic Users:** Defined in `backend/tests/conftest.py` (`SYNTHETIC_TEST_USERS`: `6a240f93ad13b23e263211aa` and `6a59367a0dec87aefb27a4b5`).
- **Inline Builders & Factory Helpers:** Suites define local fixture builders such as `make_sim_fixture(sim_id, user_id)` (`backend/tests/test_stage8_5_3_async_shadow_queue.py`), `make_mock_eval(score, worker_name)` (`backend/tests/test_stage8_5_4_worker_lease_protection.py`), and `clean_fixtures(sync_db)` (`backend/tests/test_ai_learning_tutor_contracts.py`).

**Location:**
- Shared static catalog: `backend/tests/fixtures/synthetic_catalog.py`
- Shared session/DB fixtures: `backend/tests/conftest.py`
- Suite-specific fixtures: co-located inside each `backend/tests/test_*.py` file.

## Coverage

**Requirements:** None enforced (no `.coveragerc`, `pytest-cov` config, or CI coverage gate detected).

**View Coverage:**
- Coverage tooling is not configured in `backend/requirements-dev.txt` or `frontend/package.json`.

## Test Types

**Unit Tests:**
- Test pure logic, deterministic pre-filters, Pydantic v2 validators, rate-limiter middleware, and execution sandboxing (`test_stage8_5_llm_judge.py`, `test_rate_limiter_security.py`, `test_db_isolation_safety.py`, `test_stage8_4_5_execution_security.py`).

**Integration & Contract Tests:**
- Exercise FastAPI routes end-to-end via `TestClient` against either isolated `interview_ai_test` MongoDB (`test_coding_run_submit_contracts.py`, `test_ai_learning_tutor_contracts.py`, `test_stage8_5_3_async_shadow_queue.py`) or `_FakeDB` (`test_stage8_11_complete_suite.py`, `test_stage8_13_complete_suite.py`).

**E2E / Browser Tests:**
- **Framework:** `playwright.sync_api.sync_playwright` (`backend/tests/test_stage6_4_1_playwright_e2e.py`, `test_stage7_1_playwright_browser.py`, `test_stage8_3_9_group1_browser.py`, `test_stage8_5_7_playwright_e2e.py`).
- **Pattern:** Conditionally skipped if Playwright is absent (`pytestmark = pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, ...)`), launch dedicated Uvicorn backend + Vite frontend subprocesses on isolated test ports (`5005`/`5174`, `5006`/`5175`), inject JWT tokens into browser `localStorage`, verify multi-viewport (`1280x800`, `768x1024`, `375x812`) and light/dark theme flows, and save screenshots to `artifacts/`.
- **Frontend Unit Tests:** Not used.

## Common Patterns

**Async Testing:**
`backend/pytest.ini` configures `asyncio_mode = auto`, and async tests are explicitly decorated with `@pytest.mark.asyncio`:
```python
# backend/tests/test_stage8_5_3_async_shadow_queue.py
@pytest.mark.asyncio
async def test_non_blocking_candidate_completion():
    db = get_database()
    sim_id = str(ObjectId())
    await db["placementsimulations"].insert_one(make_sim_fixture(sim_id, "user_test_perf"))
    ...
```

**Error & Validation Testing:**
Use `pytest.raises(...)` with regex `match` when validating fail-closed errors, or assert HTTP 4xx/429 payloads on `TestClient` responses:
```python
# backend/tests/test_db_isolation_safety.py
with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
    db_module.validate_database_safety("interview_ai_test", "mongodb://localhost:27017/interview_ai_test")
```
```python
# backend/tests/test_rate_limiter_security.py
res = client.get("/api/auth/login", headers=headers)
assert res.status_code == 429
assert res.json()["success"] is False
assert "Too many requests" in res.json()["message"]
```

---

*Testing analysis: 2026-12-17*
