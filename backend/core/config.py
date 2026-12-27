import os
from pathlib import Path
from dotenv import dotenv_values
from pydantic_settings import BaseSettings
from typing import Dict, List, Mapping, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent

CANONICAL_ENV_ALIASES: Dict[str, str] = {
    "dev": "development",
    "development": "development",
    "test": "test",
    "staging": "staging",
    "prod": "production",
    "production": "production",
}

_INSECURE_JWT_SECRETS = frozenset({
    "default_jwt_secret_key",
    "your_super_secret_jwt_key_here",
    "",
    None,
})


def normalize_env(value: Optional[str]) -> Optional[str]:
    """Normalize an environment name via CANONICAL_ENV_ALIASES.

    Returns None for empty/None inputs. Raises ValueError for unknown non-empty values.
    """
    if value is None:
        return None
    raw = str(value).strip().lower()
    if not raw:
        return None
    if raw not in CANONICAL_ENV_ALIASES:
        raise ValueError(
            f"Unknown environment value {value!r}. Expected one of: {sorted(CANONICAL_ENV_ALIASES.keys())}"
        )
    return CANONICAL_ENV_ALIASES[raw]


def resolve_environment_state(
    os_env: Optional[Mapping[str, str]] = None,
    dotenv_vals: Optional[Mapping[str, str]] = None,
) -> Tuple[str, Optional[str]]:
    """Resolve the canonical runtime environment from explicit ENV and ENVIRONMENT sources.

    Per-key precedence: OS environment overrides .env. Pydantic's default ENV="development"
    does NOT count as explicit unless present in os_env or dotenv_vals.
    Raises RuntimeError if both ENV and ENVIRONMENT are explicitly configured to conflicting
    canonical values.
    """
    effective_os = os_env if os_env is not None else os.environ
    if dotenv_vals is not None:
        effective_dotenv = dotenv_vals
    else:
        env_path = BASE_DIR / ".env"
        effective_dotenv = dotenv_values(env_path) if env_path.exists() else {}

    def _explicit_value(key: str) -> Optional[str]:
        os_val = effective_os.get(key)
        if os_val is not None and str(os_val).strip() != "":
            return str(os_val)
        dot_val = effective_dotenv.get(key)
        if dot_val is not None and str(dot_val).strip() != "":
            return str(dot_val)
        return None

    raw_env = _explicit_value("ENV")
    raw_environment = _explicit_value("ENVIRONMENT")

    norm_env = normalize_env(raw_env) if raw_env is not None else None
    norm_environment = normalize_env(raw_environment) if raw_environment is not None else None

    if norm_env is not None and norm_environment is not None:
        if norm_env != norm_environment:
            raise RuntimeError(
                "[CRITICAL CONFIG ERROR] Conflicting environment variables detected: "
                f"ENV={raw_env!r} (-> {norm_env!r}) vs ENVIRONMENT={raw_environment!r} (-> {norm_environment!r}). "
                "Align both variables to the same canonical environment or configure only one."
            )
        return norm_env, "ENV+ENVIRONMENT"
    if norm_env is not None:
        return norm_env, "ENV"
    if norm_environment is not None:
        return norm_environment, "ENVIRONMENT"
    return "development", None

class Settings(BaseSettings):
    # App
    PROJECT_NAME: str = "InterviewPilot AI"
    ENV: str = "development"
    ENVIRONMENT: str = ""
    PORT: int = 5000
    HOST: str = "0.0.0.0"
    FRONTEND_URL: str = "http://localhost:5173"
    
    # MongoDB
    MONGO_URI: str = "mongodb://127.0.0.1:27017/interview_ai"
    DB_NAME: str = "interview_ai"
    
    # Auth & JWT
    JWT_SECRET: str = "default_jwt_secret_key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRES_DAYS: int = 7
    TRUST_PROXY_HEADERS: bool = False
    TRUSTED_PROXY_IPS: str = ""

    # Google OAuth 2.0 / OpenID Connect
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:5173/api/auth/google/callback"
    OAUTH_COOKIE_SAMESITE: str = ""  # "lax", "none", or auto-detected (none for cross-site prod, lax for local)
    OAUTH_REQUIRE_CUSTOM_HEADER: bool = True  # Enforce X-OAuth-Exchange on /api/auth/google/exchange
    
    # AI Engine (Google Gemini Only)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_MODEL_FALLBACKS: str = "gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3-flash-preview"
    GEMINI_MAX_RETRIES: int = 2
    GEMINI_JUDGE_MODEL: str = "gemini-3.1-flash-lite"
    ENABLE_LLM_JUDGE: bool = False
    LLM_JUDGE_MODE: str = "off"  # "off", "shadow", "active"
    LLM_JUDGE_BACKGROUND: bool = False
    LLM_JUDGE_TIMEOUT: float = 15.0
    LLM_JUDGE_MAX_RETRIES: int = 3
    LLM_JUDGE_STALE_TIMEOUT_SEC: float = 60.0
    LLM_JUDGE_WORKER_POLL_INTERVAL_SEC: float = 2.0
    LLM_JUDGE_RPM_LIMIT: int = 15
    LLM_JUDGE_BASE_BACKOFF_SEC: float = 1.0
    LLM_JUDGE_MAX_BACKOFF_SEC: float = 30.0
    GEMINI_TIMEOUT: float = 25.0
    
    # Code Execution Sandbox (Judge0)
    JUDGE0_URL: str = ""
    JUDGE0_API_KEY: str = ""
    
    # Email / SMTP (Optional)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_FROM: str = "InterviewPilot AI <interviewpilotai.notify@gmail.com>"
    EMAIL_TEST_MODE: bool = False
    
    # Uploads
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    PHOTO_MAX_SIZE_MB: int = 2
    RESUME_MAX_SIZE_MB: int = 5

    class Config:
        env_file = str(BASE_DIR / ".env")
        extra = "allow"

    @property
    def canonical_env(self) -> str:
        """Return the normalized canonical environment name for this Settings instance."""
        norm_env = normalize_env(self.ENV) if (self.ENV and str(self.ENV).strip()) else None
        norm_environment = normalize_env(self.ENVIRONMENT) if (self.ENVIRONMENT and str(self.ENVIRONMENT).strip()) else None

        if norm_env == "production" or norm_environment == "production":
            return "production"
        if norm_environment is not None and (norm_env is None or norm_env == "development"):
            return norm_environment
        if norm_env is not None:
            return norm_env
        if norm_environment is not None:
            return norm_environment
        return "development"

    def get_frontend_url(self, request=None) -> str:
        """
        Safely resolve the candidate frontend base URL without per-request .env disk reads.
        Enforces strict HTTPS non-localhost allowlist in production and rejects backend ports/domains.
        """
        from urllib.parse import urlparse

        is_prod = self.canonical_env == "production"
        configured_urls = [u.strip().rstrip("/") for u in (self.FRONTEND_URL or "").split(",") if u.strip()]

        backend_port = getattr(self, "PORT", 5000)
        backend_indicators = {
            f":{backend_port}",
            "interviewpilot-backend",
            "interview-pilot-backend",
        }

        if is_prod:
            valid_prod_urls = []
            for url in configured_urls:
                p = urlparse(url)
                if p.scheme == "https" and p.netloc and p.hostname not in ("localhost", "127.0.0.1", "0.0.0.0"):
                    if not any(ind in p.netloc for ind in backend_indicators) and p.port != backend_port:
                        valid_prod_urls.append(url)

            if not valid_prod_urls:
                raise RuntimeError(
                    "[Security Configuration Error] Production environment requires a valid HTTPS FRONTEND_URL. "
                    "Localhost or unconfigured frontend URLs are strictly forbidden in production."
                )

            if request is not None:
                origin = request.headers.get("origin")
                if origin and origin.startswith("https://"):
                    orig_netloc = urlparse(origin).netloc
                    for v_url in valid_prod_urls:
                        if orig_netloc == urlparse(v_url).netloc:
                            return origin.rstrip("/")

                referer = request.headers.get("referer")
                if referer and referer.startswith("https://"):
                    try:
                        ref_p = urlparse(referer)
                        ref_base = f"{ref_p.scheme}://{ref_p.netloc}"
                        for v_url in valid_prod_urls:
                            if ref_p.netloc == urlparse(v_url).netloc:
                                return ref_base
                    except Exception:
                        pass

            return valid_prod_urls[0]

        default_dev_urls = configured_urls or ["http://localhost:5173"]
        default_frontend = default_dev_urls[0] if default_dev_urls else "http://localhost:5173"

        p_def = urlparse(default_frontend)
        if p_def.port == backend_port or any(ind in p_def.netloc for ind in backend_indicators):
            default_frontend = "http://localhost:5173"

        if request is not None:
            origin = request.headers.get("origin")
            if origin:
                try:
                    op = urlparse(origin)
                    if op.scheme and op.netloc:
                        if op.port != backend_port and not any(ind in op.netloc for ind in backend_indicators):
                            if op.hostname in ("localhost", "127.0.0.1") or any(op.netloc == urlparse(u).netloc for u in configured_urls):
                                return origin.rstrip("/")
                except Exception:
                    pass

            referer = request.headers.get("referer")
            if referer:
                try:
                    rp = urlparse(referer)
                    if rp.scheme and rp.netloc:
                        if rp.port != backend_port and not any(ind in rp.netloc for ind in backend_indicators):
                            if rp.hostname in ("localhost", "127.0.0.1") or any(rp.netloc == urlparse(u).netloc for u in configured_urls):
                                return f"{rp.scheme}://{rp.netloc}"
                except Exception:
                    pass

        return default_frontend

settings = Settings()


def validate_startup_config(settings_obj: Optional[Settings] = None) -> str:
    """Fail-closed startup configuration guard invoked from ASGI lifespan.

    Validates:
      1. Explicit ENV and ENVIRONMENT values do not conflict.
      2. TRUSTED_PROXY_IPS does not contain wildcard '*'.
      3. In production, JWT_SECRET is not a default/placeholder value and is >= 16 chars.
    """
    cfg = settings_obj if settings_obj is not None else settings
    resolved_env, _source = resolve_environment_state()

    raw_proxy_ips = getattr(cfg, "TRUSTED_PROXY_IPS", "") or os.environ.get("TRUSTED_PROXY_IPS", "")
    proxy_tokens = [tok.strip() for tok in str(raw_proxy_ips).split(",") if tok.strip()]
    if "*" in proxy_tokens:
        raise RuntimeError(
            "[CRITICAL CONFIG ERROR] Wildcard '*' is strictly forbidden in TRUSTED_PROXY_IPS. "
            "Configure explicit IP addresses or CIDR blocks instead."
        )

    effective_env = "production" if (resolved_env == "production" or cfg.canonical_env == "production") else resolved_env
    if effective_env == "production":
        jwt_secret = getattr(cfg, "JWT_SECRET", None)
        if jwt_secret in _INSECURE_JWT_SECRETS or len(str(jwt_secret)) < 16:
            raise RuntimeError(
                "[CRITICAL CONFIG ERROR] Application cannot start in production with a default or insecure JWT_SECRET. "
                "Please configure JWT_SECRET with a strong secret (>= 16 characters) in production environment variables."
            )
    return effective_env


# Ensure uploads directory exists
uploads_path = Path(settings.UPLOAD_DIR)
(uploads_path / "photos").mkdir(parents=True, exist_ok=True)
(uploads_path / "resumes").mkdir(parents=True, exist_ok=True)
