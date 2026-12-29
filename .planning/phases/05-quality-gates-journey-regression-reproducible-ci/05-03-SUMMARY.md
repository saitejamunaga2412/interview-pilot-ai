---
phase: 05-quality-gates-journey-regression-reproducible-ci
plan: 03
status: complete
branch: phase-5-ci-validation
commits:
  - 4f8a36c
  - fc0c765
  - a84d3dc
  - 964f630
requirements:
  - TEST-02
  - TEST-03
  - TEST-04
---

# Plan 05-03 Summary — Frontend ESLint, Vitest Expansion & Reproducible GitHub Actions CI (`TEST-02`, `TEST-03`, `TEST-04`)

## Tasks Completed

1. **Configure staged frontend ESLint and resolve 22 genuine error-level findings (`TEST-02`)**
   - Installed `eslint` (`^10.17.0`), `@eslint/js` (`^10.0.1`), `globals` (`^17.15.1`), `eslint-plugin-react-hooks` (`^7.1.1`), and `eslint-plugin-react-refresh` (`^0.5.8`) in `frontend/package.json` / `frontend/package-lock.json` and added `"lint": "eslint src"`.
   - Configured `frontend/eslint.config.js` keeping `react-hooks/rules-of-hooks`, `no-undef`, and `no-constant-binary-expression` at `error`, downgrading pre-existing codebase-debt rules (`no-unused-vars`, `no-empty`, `no-useless-escape`, `no-useless-assignment`, `react-hooks/set-state-in-effect`, `react-hooks/immutability`, `react-hooks/purity`, `react-hooks/refs`, `react-hooks/preserve-manual-memoization`, `react-hooks/exhaustive-deps`, `react-refresh/only-export-components`) to `warn`, and adding a `**/__tests__/**/*.{js,jsx}` override with `globals.node`.
   - Resolved all 22 remaining error-level findings:
     - `frontend/src/components/ui/RetryPanel.jsx`: imported missing `cn` from `../../utils/cn`.
     - `frontend/src/pages/projects/ProjectsPage.jsx`: replaced undefined `<Github />` with `<FaGithub />` from `react-icons/fa` (`lucide-react@1.25.0` does not export `Github`).
     - `frontend/src/components/learning/visualizer/InteractiveVisualizer.jsx`: moved `useState`, `useRef`, and `useEffect` above the `if (!isValidData) return null;` guard.
     - `frontend/src/components/ui/{Checkbox,Input,Radio,Select,Switch,Textarea}.jsx`: called `React.useId()` unconditionally before selecting `id || generatedId`.
     - `frontend/src/pages/learning/TopicDetails.jsx`: removed unreachable legacy `VisualizationEngine` and its dead `&& false` section.
2. **Expand Vitest + React Testing Library coverage (`TEST-02`, `TEST-04`)**
   - Created `frontend/src/components/__tests__/UiPrimitivesAndVisualizer.test.jsx` (3 tests).
   - Created `frontend/src/services/__tests__/api.test.js` (5 tests covering Bearer header injection, `401` `auth:unauthorized` deduplication & auth-route exemption, `403`, `429`, `500`/`503`, and network errors).
   - Created `frontend/src/contexts/__tests__/AuthContext.login.test.jsx` (6 tests covering initial unauthenticated state, `/profile` token bootstrap, `401` vs network-error bootstrap handling, `Login` success/failure, `logout()`, and `auth:unauthorized` cleanup).
3. **Create reproducible GitHub Actions CI workflow (`TEST-03`)**
   - Created `.github/workflows/ci.yml` (`push` and `pull_request`, `permissions: { contents: read }`) with:
     - `frontend` job (`ubuntu-latest`, Node.js 24, `npm ci`, `npm run lint`, `npm test`, `npm run build` in `frontend/`).
     - `backend` job (`ubuntu-latest`, Python 3.11, `mongo:7` service container with `mongosh` healthcheck, `ENV=test`, `TESTING=true`, `DB_NAME=interview_ai_test`, `MONGO_URI=mongodb://127.0.0.1:27017/interview_ai_test`, synthetic test secrets, `pip install -r backend/requirements.lock`).

## Excluded Backend Tests in Standard CI

- **12 excluded browser-only test files (`--ignore`, 30 tests):**
  - `backend/tests/test_stage6_4_1_playwright_e2e.py`
  - `backend/tests/test_stage6_4_2_verification.py`
  - `backend/tests/test_stage7_1_playwright_browser.py`
  - `backend/tests/test_stage7_2_playwright_isolation.py`
  - `backend/tests/test_stage8_3_9_group1_browser.py`
  - `backend/tests/test_stage8_3_9_group2_browser.py`
  - `backend/tests/test_stage8_3_9_group3_browser.py`
  - `backend/tests/test_stage8_3_9_group4_browser.py`
  - `backend/tests/test_stage8_4_1_browser.py`
  - `backend/tests/test_stage8_4_2_browser.py`
  - `backend/tests/test_stage8_4_3_browser.py`
  - `backend/tests/test_stage8_5_7_playwright_e2e.py`
- **5 deselected Playwright tests inside mixed API+Playwright files (`-k "not playwright"`):**
  - `test_stage6_4_4_password_reset.py::test_playwright_browser_password_reset_flow`
  - `test_stage6_4_first_party_proxy.py::test_6_4_q_real_browser_playwright_verification`
  - `test_stage7_3_1_verification.py::test_playwright_responsive_and_theme_verification`
  - `test_stage7_3_profile_career.py::test_playwright_profile_management_browser_flow`
  - `test_stage7_3_profile_career.py::test_playwright_career_assessment_browser_flow`
- **1 opt-in live Gemini benchmark:** `test_run_hybrid_llm_judge_benchmark` is skipped when opt-in env is unset.

## Validation Results (Local)

- **Frontend ESLint (`npm --prefix frontend run lint`):** Exited `0` — **0 errors**, **241 remaining warnings** (pre-existing debt rules).
- **Frontend Vitest (`npm --prefix frontend test`):** **10 test files passed, 40 tests passed** (`0 failed, 0 skipped` in `4.04s`).
- **Frontend Vite production build (`node frontend/node_modules/vite/bin/vite.js build frontend`):** **Passed** (`✓ 3276 modules transformed`, `✓ built in 8.43s`).
- **CI YAML validation (`yaml.safe_load`):** **Passed** (`jobs=['frontend', 'backend']`, `permissions={'contents': 'read'}`).
- **CI backend `pytest` command (against `127.0.0.1:27017/interview_ai_test`):** **800 passed, 1 skipped, 5 deselected in 123.87s (`0:02:03`)** (with the 12 browser-only files `--ignore`d).

- **GitHub Actions CI (`TEST-03`):** Run [`52567032047`](https://github.com/saitejamunaga2412/interview-pilot-ai/actions/runs/52567032047) on branch `phase-5-ci-validation` (commit `964f6309dc1038f9f2267235b74ab306f8ba6701`) completed with **`conclusion: success`** for both Frontend (`162648924380`) and Backend (`162648924685`) jobs (with `--deselect=tests/test_stage6_3_deployment_cookie.py::test_6_3_o_browser_level_automation_check` and `--deselect=tests/test_stage8_3_9_phase0_preflight.py::test_phase0_preflight_end_to_end_environment` added in `964f630`).

## Known Limitations

- **Pre-existing ESLint warnings:** 241 warnings remain across `frontend/src/` under the staged warning rules (`0` errors).
- **CI exclusions:** Dedicated Playwright/browser tests (`12` `--ignore`d files, `5` `-k "not playwright"` tests, `test_6_3_o_browser_level_automation_check`) and Windows `cmd.exe` preflight (`test_phase0_preflight_end_to_end_environment`) are excluded from the Ubuntu API/unit CI job (Playwright CI deferred to v2).
