---
last_mapped_commit: ca4a458c69b7d7a4c030edd6303d71bf7c2fbc06
last_mapped_at: 2026-12-17
---
# Technology Stack

**Analysis Date:** 2026-12-17

## Languages

**Primary:**
- Python 3.11 (observed `3.11.9` in `.venv`) - Backend API, AI orchestration, LLM-as-a-Judge pipeline, document parsing, sandbox execution, and test suite (`backend/`)
- JavaScript (ES Modules, JSX) - Frontend SPA (`frontend/src/`, `frontend/vite.config.js`)

**Secondary:**
- CSS3 (Tailwind CSS v4 `@theme` design tokens) - Frontend styling (`frontend/src/index.css`)
- HTML5 - SPA entry document (`frontend/index.html`)

## Runtime

**Environment:**
- Python 3.11 (`backend/Procfile`, `.venv`) running ASGI via Uvicorn
- Node.js `v24.24.0` (observed locally; Vite 7 build/dev runtime for `frontend/`)
- Browser runtime with ES module support, Web Speech API (`SpeechRecognition` / `speechSynthesis` in `frontend/src/hooks/useSpeech.js`), and `navigator.mediaDevices` (`frontend/src/pages/Interview.jsx`)

**Package Manager:**
- `pip` `26.3` with `backend/requirements.txt` and `backend/requirements-dev.txt`
- `npm` with `frontend/package.json`
- Lockfile: Present for frontend (`frontend/package-lock.json`); not present for Python (`backend/requirements.txt` uses `>=` lower bounds)

## Frameworks

**Core:**
- FastAPI `>=0.115.0` (installed `0.162.0`) - Async REST API backend (`backend/main.py`, `backend/routers/`)
- React `^19.2.7` (`19.2.7` locked) - Frontend UI library (`frontend/package.json`, `frontend/src/App.jsx`)
- React Router DOM `^7.16.0` (`7.16.0` locked) - Client-side routing with lazy-loaded pages (`frontend/src/App.jsx`)
- Tailwind CSS `^4.3.0` (`4.3.0` locked) via `@tailwindcss/vite` `^4.3.0` - Utility-first styling (`frontend/vite.config.js`, `frontend/src/index.css`)

**Testing:**
- `pytest` `>=8.3.0` (installed `9.2.0`) + `pytest-asyncio` `>=0.24.0` (installed `1.4.1.post1`) - Backend unit, integration, and security test suites (`backend/pytest.ini`, `backend/tests/`)
- Playwright `>=1.40.0` (installed `1.64.1`) - End-to-end browser verification tests (`backend/requirements-dev.txt`, `backend/tests/test_*_playwright*.py`, `backend/tests/test_*_browser.py`)

**Build/Dev:**
- Vite `^7.3.5` (`7.3.5` locked) + `@vitejs/plugin-react` `^5.2.0` - Frontend dev server (port `5173`), `/api` & `/uploads` proxy to `http://localhost:5000`, and Rollup manual chunk splitting (`frontend/vite.config.js`)
- Uvicorn `>=0.30.0` (`uvicorn[standard]`, installed `0.54.0`) - ASGI server (`backend/Procfile`, `backend/main.py`)

## Key Dependencies

**Critical:**
- `motor` `>=3.5.0` (`3.7.1`) & `pymongo` `>=4.8.0` (`4.19.0`) - Async MongoDB driver and connection/index management (`backend/core/database.py`)
- `pydantic` `>=2.8.0` (`2.14.3`) & `pydantic-settings` `>=2.4.0` (`2.16.2`) - Request/response schemas, LLM-judge output validation (`backend/schemas_py/llm_judge_schemas.py`), and environment config (`backend/core/config.py`)
- `httpx` `>=0.27.0` (`0.28.1`) - Async HTTP client for Google Gemini REST API (`backend/services_py/ai_provider.py`), Google OAuth token exchange (`backend/services_py/oauth_service.py`), and Judge0 API (`backend/services_py/judge0_service.py`)
- `pyjwt` `>=2.9.0` (`2.15.1`) & `cryptography` (`50.0.2`) - Application HS256 JWT issuance/verification (`backend/core/security.py`) and RS256 OIDC ID-token verification via JWKS (`backend/services_py/oauth_service.py`)
- `bcrypt` `>=4.2.0` (`5.0.0`) - Password hashing (`backend/core/security.py`)
- `axios` `^1.17.0` (`1.17.0` locked) - Frontend HTTP client with JWT bearer injection and global error/401 interceptors (`frontend/src/services/api.js`)

**Infrastructure & Feature Libraries:**
- `apscheduler` `>=3.10.4` (`3.11.3`) - Async in-process cron/interval notification scheduler (`backend/services_py/scheduler.py`)
- `pypdf` `>=4.3.0` (`7.0.0`), `pymupdf` `>=1.24.0,<1.26.0` (`1.25.5`), `python-docx` `>=1.1.0` (`1.2.0`) - Resume PDF/DOCX extraction and security validation (`backend/services_py/resume_extractor.py`, `backend/core/file_security.py`)
- `reportlab` `>=4.2.0` (`5.1.0`) - Server-side interview evaluation PDF report generation (`backend/services_py/report_generator.py`)
- `python-multipart` `>=0.0.9` (`0.0.33`) - File upload parsing for profile photos and resumes (`backend/routers/resume.py`, `backend/routers/profile.py`)
- `email-validator` `>=2.0.0` (`2.3.0`) - Email validation for auth schemas (`backend/routers/auth.py`)
- `@monaco-editor/react` `^4.7.0` (`4.7.0` locked) - In-browser code editor (`frontend/src/components/coding/CodeEditorPanel.jsx`, `frontend/src/pages/simulation/PlacementSimulation.jsx`)
- `three` `^0.187.0` (`0.187.0` locked) - 3D WebGL visualizations (`frontend/src/components/landing/LandingJourneyHero3D.jsx`, `frontend/src/components/dsa/DSA3DTopologyView.jsx`, `frontend/src/components/three/ThreeViewport.jsx`)
- `recharts` `^3.9.2` (`3.9.2` locked), `chart.js` `^4.5.1` (`4.5.1` locked), `react-chartjs-2` `^5.3.1` - Analytics charts and skill visualizations (`frontend/src/components/dashboard/PerformanceChart.jsx`, `frontend/src/components/common/ChartWrappers.jsx`)
- `framer-motion` `^12.42.2` (`12.42.2` locked) - UI animations and transitions (`frontend/src/components/ui/MotionPrimitives.jsx`)
- `marked` `^18.0.6` (`18.0.6` locked) & `dompurify` `^3.4.12` (`3.4.12` locked) - Markdown rendering with XSS sanitization for AI responses (`frontend/src/components/common/AIMessageRenderer.jsx`)
- `jspdf` `^4.2.1` (`4.2.1` locked) & `jspdf-autotable` `^5.0.8` - Client-side PDF report generation (`frontend/src/services/reportService.js`)
- `lucide-react` `^1.25.0` & `react-icons` `^5.6.0` - Iconography
- `clsx` `^2.1.1` & `tailwind-merge` `^3.6.0` - Class name merging utilities

## Configuration

**Environment:**
- Backend configured via Pydantic `BaseSettings` loading `backend/.env` (`backend/core/config.py`, `backend/.env.example`); `backend/.env` is present locally.
- Frontend configured via Vite `import.meta.env` (`frontend/.env.example`); `frontend/.env` is present locally.
- Critical settings in `backend/core/config.py`: `MONGO_URI`, `DB_NAME`, `JWT_SECRET`, `FRONTEND_URL`, `ENV`/`ENVIRONMENT`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `JUDGE0_URL`, `JUDGE0_API_KEY`, `SMTP_*`.
- Critical frontend variable in `frontend/src/services/api.js`: `VITE_API_URL` (or `VITE_API_BASE_URL`), defaulting to `/api` for same-origin proxy architecture.

**Build:**
- `frontend/vite.config.js` - Vite build config with Rollup manual chunks (`vendor-react`, `vendor-icons`, `vendor-charts`, `vendor-network`, `vendor-three`) and `chunkSizeWarningLimit: 700`.
- `vercel.json` & `frontend/vercel.json` - Vercel SPA routing + `/api/*` and `/uploads/*` reverse-proxy rewrites and `Cache-Control` headers.
- `backend/Procfile` - Production process entrypoint (`uvicorn main:app --host 0.0.0.0 --port ${PORT:-5000}`).
- `backend/pytest.ini` - Pytest auto async mode (`asyncio_mode = auto`) targeting `backend/tests`.

## Platform Requirements

**Development:**
- Python 3.11+ with `.venv` and `pip install -r backend/requirements-dev.txt`
- Node.js + npm for Vite frontend (`frontend/`)
- Local MongoDB instance (`mongodb://127.0.0.1:27017/interview_ai` for dev, strictly `interview_ai_test` on `127.0.0.1:27017` enforced by `validate_database_safety` in `backend/core/database.py` for automated tests)
- Local Python execution sandbox supports Windows Job Objects via `ctypes.windll.kernel32` (`backend/services_py/execution_sandbox.py`) and POSIX process groups on Linux

**Production:**
- Frontend hosted on Vercel (`vercel.json`, `frontend/vercel.json`)
- Backend API hosted on Render (`https://interviewpilot-api.onrender.com` referenced in `vercel.json`, `backend/Procfile`)
- MongoDB Atlas or managed MongoDB (`MONGO_URI`)
- Judge0 remote sandbox required in production (`execution_sandbox.py` fails closed and disables local subprocess execution when `ENV=production`)
- Durable volume recommended for `backend/uploads/` (`photos/`, `resumes/`) per `docs/DEPLOYMENT_AND_RECOVERY.md`

---

*Stack analysis: 2026-12-17*
