# InterviewPilot AI 🚀

InterviewPilot AI is a placement operating system designed to take students from foundational concepts to placement-ready competence. The platform integrates an AI Teacher with RAG grounding, a live coding arena powered by Judge0 remote sandbox execution, timed AI mock interviews, curriculum and spaced-repetition flashcards, real placement exam pattern simulations, and ATS-optimized resume analysis.

---

## 🏗 Architecture & Tech Stack

```text
React 19 Frontend
        ↓
Python 3.11 + FastAPI Backend (Uvicorn)
        ↓
MongoDB (Async Motor)
        ↓
Google Gemini 3.8 Flash (Direct REST)
        ↓
Judge0 Remote Execution Engine
```

**Frontend:**
- **React 19** (Vite)
- **TailwindCSS** (Curated dark & light design tokens)
- **Framer Motion** (Micro-animations and layout transitions)
- **Lucide React** (Iconography)
- **React Router Dom v6** (Route-level lazy loading with `<Suspense>`)
- **Axios** (Centralized API client with JWT interceptors)

**Backend:**
- **Python 3.11 + FastAPI**
- **Uvicorn** (Production ASGI server)
- **Motor + PyMongo** (Asynchronous MongoDB driver)
- **PyJWT & Bcrypt** (Secure hashing & token-based authentication)
- **Google Gemini 3.8 Flash** (Primary LLM with verified candidate fallbacks)
- **Judge0 Engine** (Isolated remote execution for Python, Java, C++, JavaScript)
- **pypdf** (Safe ATS resume text extraction)
- **APScheduler** (Background notification tasks)

---

## 🚀 Modules & Capabilities

- **Authentication & Multi-Tenant Isolation**: Secure JWT authentication, Bcrypt password hashing, and user data isolation across all models.
- **AI Teacher / Chatbot**: RAG-grounded tutoring with instant greeting cache (<10ms), structured explanations, dry runs, complexity analysis, and real user learning context.
- **Placement Dashboard**: Data-grounded readiness index (0 base for new users), priority actions, weakness recovery, and activity tracking.
- **Coding Arena**: Integrated Monaco editor supporting Python, Java, C++, and JavaScript running safely in isolated Judge0 sandbox.
- **Aptitude & Reasoning**: Topic-based problem banks with mathematical accuracy scoring and mistake logging.
- **AI Mock Interview Studio**: Timed sessions (15/30/45 mins), role-grounded question generation, and structured rubric scoring.
- **Resume ATS Analyzer**: Multi-page PDF text extraction and ATS keyword matching with notifications.
- **Cascade Account Deletion**: Permanent removal of user-owned records across all collections and upload directories.

---

## 🛠 Local Setup Guide

### 1. Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- **MongoDB** (Local instance on `mongodb://127.0.0.1:27017` or Atlas)

### 2. Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create `.env` based on `.env.example`:
   ```env
   PORT=5000
   MONGO_URI=mongodb://127.0.0.1:27017/interview_ai
   JWT_SECRET=your_jwt_secret_here
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.8-flash
   JUDGE0_URL=https://ce.judge0.com
   ```
4. Start the FastAPI backend:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 5000 --reload
   ```

### 3. Frontend Setup
1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```
   *Frontend runs on http://localhost:5173 (proxies /api to http://localhost:5000).*

---

## 🧪 Testing

### Automated Backend Tests
Run the complete automated pytest suite:
```bash
cd backend
pytest -v
```

### Production Build
Verify the frontend production bundle:
```bash
cd frontend
npm run build
```

---

## 🔒 Deployment & Same-Origin API Architecture (Stage 6.4)

### Topology & First-Party Proxy
InterviewPilot AI uses a first-party same-origin reverse proxy to decouple authentication from cross-site cookie restrictions:
- **Local Development**: The Vite dev server (`http://localhost:5173`) proxies `/api/*` to the FastAPI backend (`http://localhost:5000/api/*`). The browser communicates 100% same-origin.
- **Production (Vercel + Render)**: Vercel routes `/api/:match*` directly to Render (`https://interviewpilot-api.onrender.com/api/:match*`). The browser communicates only with `https://<frontend-origin>/api`, converting all API exchanges and cookies to first-party same-site (`SameSite=Lax; Secure=True`).

### Deployment Environment Variables
- **Frontend (Vercel)**:
  - `VITE_API_URL=/api` (Relative path routing all frontend API calls through Vercel's proxy rewrite)
- **Backend (Render)**:
  - `FRONTEND_URL=https://your-app.vercel.app` (Allowed origin for CORS and CSRF validation)
  - `GOOGLE_REDIRECT_URI=https://your-app.vercel.app/api/auth/google/callback` (Must match Google Cloud Console)
  - `TRUST_PROXY_HEADERS=true` (Required behind Vercel/Render reverse proxies)
  - `ENVIRONMENT=production`
  - `MONGO_URI=mongodb+srv://...`
  - `JWT_SECRET=your_production_jwt_secret`

### Google OAuth 2.0 / OpenID Connect Setup
1. **Google Cloud Console Credentials**:
   - Navigate to [Google Cloud Console](https://console.cloud.google.com/) -> **APIs & Services** -> **Credentials**.
   - Click **Create Credentials** -> **OAuth client ID**.
   - Application Type: **Web application**.
   - Name: `InterviewPilot AI Local Dev` (or preferred name).
   - **Authorized JavaScript origins**:
     - `http://localhost:5173` (for local development via Vite)
     - `https://your-app.vercel.app` (for production frontend)
   - **Authorized redirect URIs**:
     - `http://localhost:5173/api/auth/google/callback` (Local development via Vite proxy)
     - `https://your-app.vercel.app/api/auth/google/callback` (Production via Vercel rewrite)
2. **Backend Environment Variables (`backend/.env`)**:
   ```bash
   GOOGLE_CLIENT_ID=your_client_id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your_client_secret
   GOOGLE_REDIRECT_URI=http://localhost:5173/api/auth/google/callback
   ```
3. **Restarting Servers**:
   - After updating `backend/.env`, restart the backend server so new credentials take effect:
     ```powershell
     # In PowerShell:
     & "D:\Interview-Pilot-AI\.venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 5000 --reload
     ```
   - Restart the Vite frontend dev server to ensure clean proxy initialization:
     ```powershell
     npm run dev --prefix frontend
     ```

---

## 📖 Documentation

- **[Production Deployment & Disaster Recovery Guide](docs/DEPLOYMENT_AND_RECOVERY.md)**: Environment configurations, secrets setup, systemd services, and backup/failover routines.
- **[Audit & Verification Archive](docs/audit-history/)**:
  - [Release Readiness Report (Sept 26, 2026)](docs/audit-history/2026-09-26_release_readiness_report.md)
  - [Release QA & Milestone Sign-Off](docs/audit-history/2026-09-26_release_qa_report.md)
  - [Authentication & Login Verification Report](docs/audit-history/2026-09-26_login_verification_report.md)
  - [Notification System Contract Bug Fix Report](docs/audit-history/2026-09-26_notification_bug_fix_report.md)

