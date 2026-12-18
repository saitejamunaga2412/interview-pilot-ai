import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager

# InterviewPilot AI Production Placement OS

# Add backend directory to sys.path so modules import seamlessly
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, RedirectResponse

from core.config import settings
from core.database import get_database
from services_py.scheduler import start_scheduler, stop_scheduler

# Routers
from routers.auth import router as auth_router
from routers.profile import router as profile_router
from routers.dashboard import router as dashboard_router
from routers.learning import router as learning_router
from routers.coding import router as coding_router
from routers.aptitude import aptitude_router, reasoning_router
from routers.interview import interview_router, result_router
from routers.resume import router as resume_router
from routers.company import router as company_router
from routers.career import advisor_router, intel_router
from routers.notifications import router as notifications_router
from routers.mistakes import router as mistakes_router
from routers.assessments import assessment_router, simulation_router, remediation_router
from routers.projects import router as projects_router
from routers.misc import misc_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: connect DB, verify indexes, and start scheduler
    from core.database import get_database, ensure_indexes, close_database
    from core.rate_limiter import RateLimiterMiddleware
    from services_py.ai_teacher import AITeacherService

    # Validate production configuration
    if settings.ENV.lower() in ("production", "prod"):
        if settings.JWT_SECRET in ("default_jwt_secret_key", "", None) or len(settings.JWT_SECRET) < 16:
            raise RuntimeError(
                "[CRITICAL CONFIG ERROR] Application cannot start in production with a default or insecure JWT_SECRET. "
                "Please configure JWT_SECRET with a strong secret in production environment variables."
            )

    db = get_database()
    try:
        await db.command("ping")
        print("[InterviewPilot AI] MongoDB connected successfully.")
        await ensure_indexes()
    except Exception as e:
        print(f"[InterviewPilot AI] Warning: MongoDB connection error: {e}")

    start_scheduler()
    from services_py.shadow_job_service import shadow_job_service
    from services_py.human_review_service import human_review_service
    try:
        await shadow_job_service.ensure_indexes()
        await human_review_service.ensure_indexes()
        if getattr(settings, "LLM_JUDGE_MODE", "off").lower() in ("shadow", "active"):
            await shadow_job_service.start_worker()
    except Exception as e:
        print(f"[InterviewPilot AI] Shadow worker notice: {e}")

    yield
    # Graceful Shutdown: terminate background workers, close pools, release caches
    try:
        await shadow_job_service.stop_worker()
    except Exception:
        pass
    stop_scheduler()
    await close_database()
    RateLimiterMiddleware.clear_requests()
    AITeacherService.clear_pending_chats()
    print("[InterviewPilot AI] Shutdown complete.")

app = FastAPI(
    title="InterviewPilot AI API",
    description="Placement Operating System Backend in Python FastAPI",
    version="2.0.0",
    lifespan=lifespan
)

# Sensitive Query Logging Sanitizer (prevents reset tokens & OAuth codes from appearing in logs)
import logging
import re

class SensitiveQueryFilter(logging.Filter):
    """
    Filter that redacts sensitive query parameters (token, code, ticket, state, secret)
    from Uvicorn access logs so secrets are never written to disk or console.
    """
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

logging.getLogger("uvicorn.access").addFilter(SensitiveQueryFilter())

# Rate Limiter Middleware (applied first so CORS wraps on the outside)
from core.rate_limiter import RateLimiterMiddleware
app.add_middleware(RateLimiterMiddleware)

# Early Request-Size and Memory Protection Middleware
from core.upload_guard import RequestSizeLimitMiddleware
app.add_middleware(RequestSizeLimitMiddleware)

# Anti-Caching Middleware for Sensitive, Authenticated, and Personalized Endpoints
@app.middleware("http")
async def sensitive_route_cache_control_middleware(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    sensitive_prefixes = (
        "/reset-password",
        "/api/auth",
        "/api/profile",
        "/api/dashboard",
        "/api/interview",
        "/api/interviews",
        "/api/notifications",
        "/api/assessments",
        "/api/assessment",
        "/api/remediation",
        "/api/simulation",
        "/api/mistakes",
        "/api/company",
        "/api/resume"
    )
    if any(path.startswith(prefix) for prefix in sensitive_prefixes):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response

# CORS Configuration
is_prod = settings.ENV.lower() in ("production", "prod")
configured_origins = [o.strip().rstrip("/") for o in settings.FRONTEND_URL.split(",") if o.strip()]

if is_prod:
    origins = configured_origins
    origin_regex = None
else:
    origins = list(set(configured_origins + [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]))
    origin_regex = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "X-OAuth-Exchange",
        "X-Test-Mode",
        "X-Test-Client",
        "X-Requested-With",
        "Accept",
        "Origin"
    ],
    expose_headers=["Cache-Control", "Referrer-Policy"]
)

# Global Exception Handler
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

# Static file serving for uploads (photos & resumes)
uploads_dir = Path(settings.UPLOAD_DIR)
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

# Mount all routers
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(dashboard_router)
app.include_router(learning_router)
app.include_router(coding_router)
app.include_router(aptitude_router)
app.include_router(reasoning_router)
app.include_router(interview_router, prefix="/api/interview")
# Support plural and singular aliases used in frontend
app.include_router(interview_router, prefix="/api/interviews", include_in_schema=False)
app.include_router(result_router)
app.include_router(resume_router)
app.include_router(company_router)
app.include_router(advisor_router)
app.include_router(intel_router)
app.include_router(notifications_router)
app.include_router(mistakes_router)
app.include_router(assessment_router, prefix="/api/assessment")
app.include_router(assessment_router, prefix="/api/assessments", include_in_schema=False)
app.include_router(simulation_router)
app.include_router(remediation_router)
app.include_router(projects_router)
app.include_router(misc_router)

@app.get("/")
async def root():
    return {"message": "InterviewPilot AI FastAPI Backend Running"}

@app.get("/reset-password", include_in_schema=False)
async def backend_reset_password_redirect(request: Request):
    """
    Safety fallback redirect:
    If a user clicks an older or misrouted link pointing to the backend port (e.g. http://localhost:5000/reset-password?token=XYZ),
    redirect them to the frontend reset-password route with token preserved.
    """
    import urllib.parse
    from routers.auth import get_frontend_base_url
    frontend_base = get_frontend_base_url(request)
    token = request.query_params.get("token")
    redirect_url = f"{frontend_base}/reset-password"
    if token:
        redirect_url = f"{redirect_url}?token={urllib.parse.quote(token.strip())}"
    return RedirectResponse(
        url=redirect_url,
        status_code=status.HTTP_302_FOUND,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=True)
