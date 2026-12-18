import re
import logging
from typing import Optional, Dict, Any, Set
from urllib.parse import urlparse
from fastapi import Request, HTTPException, status

from core.config import settings

logger = logging.getLogger("uvicorn.error")

COOKIE_NAME_BINDING = "ip_oauth_binding"

STANDARD_DEV_ORIGINS = {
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
}

def normalize_origin(origin: str) -> str:
    """Normalizes an origin string by trimming whitespace and trailing slashes."""
    if not origin:
        return ""
    return origin.strip().rstrip("/").lower()

def get_allowed_frontend_origins() -> Set[str]:
    """
    Returns the set of explicitly allowed frontend origins.
    In production: strictly configured FRONTEND_URL origins.
    In development: configured FRONTEND_URL origins plus approved local dev origins.
    """
    configured = [normalize_origin(o) for o in settings.FRONTEND_URL.split(",") if o.strip()]
    is_prod = settings.ENV.lower() in ("production", "prod")

    if is_prod:
        return set(configured)
    else:
        return set(configured).union({normalize_origin(o) for o in STANDARD_DEV_ORIGINS})

def is_origin_allowed(origin: Optional[str]) -> bool:
    """
    Checks if a given origin is allowed under the application CORS & CSRF policy.
    In non-production, regex permits any localhost / loopback port.
    """
    if not origin:
        return False

    norm = normalize_origin(origin)
    allowed_set = get_allowed_frontend_origins()
    if norm in allowed_set:
        return True

    is_prod = settings.ENV.lower() in ("production", "prod")
    if not is_prod:
        # Allow any localhost or 127.0.0.1 port during local development
        loopback_pattern = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if re.match(loopback_pattern, norm):
            return True

    return False

def is_secure_cookie_required(request: Optional[Request] = None) -> bool:
    """
    Determines whether Secure=True must be set on OAuth cookies.
    - Strictly True in production.
    - True whenever request scheme is HTTPS.
    - True when behind trusted reverse proxy forwarding HTTPS.
    - False ONLY in explicitly configured local HTTP development.
    """
    if settings.ENV.lower() in ("production", "prod"):
        return True
    if request is not None:
        if getattr(request, "url", None) and request.url.scheme == "https":
            return True
        if settings.TRUST_PROXY_HEADERS and getattr(request, "headers", None):
            if request.headers.get("x-forwarded-proto") == "https":
                return True
    return False

def is_cross_site_topology(frontend_url: str, request: Optional[Request] = None) -> bool:
    """
    Determines whether the frontend and backend deployment is cross-site.
    Example cross-site: *.vercel.app vs *.onrender.com (different public registrable domains).
    Example same-site: app.interviewpilot.ai vs api.interviewpilot.ai (shared eTLD+1).
    """
    try:
        fe_parsed = urlparse(frontend_url)
        fe_host = (fe_parsed.hostname or "").lower()

        be_host = ""
        if request is not None and getattr(request, "headers", None):
            if settings.TRUST_PROXY_HEADERS and request.headers.get("x-forwarded-host"):
                be_host = request.headers.get("x-forwarded-host").split(":")[0].lower()
            elif request.headers.get("host"):
                be_host = request.headers.get("host").split(":")[0].lower()
        if not be_host and request is not None and getattr(request, "url", None):
            be_host = (request.url.hostname or "").lower()
        if not be_host and settings.GOOGLE_REDIRECT_URI:
            be_host = (urlparse(settings.GOOGLE_REDIRECT_URI).hostname or "").lower()

        # If the browser-facing Google redirect URI matches frontend host, it is a same-origin proxy
        if settings.GOOGLE_REDIRECT_URI:
            redirect_host = (urlparse(settings.GOOGLE_REDIRECT_URI).hostname or "").lower()
            if redirect_host and redirect_host == fe_host:
                return False

        if not fe_host or not be_host:
            return True

        if fe_host == be_host:
            return False

        # Specific public suffix providers commonly used in deployment
        cross_site_suffixes = (".vercel.app", ".onrender.com", ".netlify.app", ".railway.app", ".fly.dev")
        fe_is_suffix = any(fe_host.endswith(s) for s in cross_site_suffixes)
        be_is_suffix = any(be_host.endswith(s) for s in cross_site_suffixes)
        if fe_is_suffix or be_is_suffix:
            # Different subdomains on public suffixes (e.g. foo.vercel.app vs bar.onrender.com) are cross-site
            return True

        # Custom domains eTLD+1 comparison
        fe_parts = fe_host.split(".")
        be_parts = be_host.split(".")
        if len(fe_parts) >= 2 and len(be_parts) >= 2:
            fe_site = ".".join(fe_parts[-2:])
            be_site = ".".join(be_parts[-2:])
            if fe_site == be_site:
                return False

        return True
    except Exception:
        return True

def get_oauth_cookie_samesite(request: Optional[Request] = None) -> str:
    """
    Selects deployment-aware SameSite attribute for OAuth browser-binding cookie.
    - Explicit override in settings (settings.OAUTH_COOKIE_SAMESITE) if configured.
    - In production:
      * 'none' (with Secure=True) for cross-site deployment (e.g. Vercel + Render).
      * 'lax' for same-site custom domain deployments.
    - In local development on HTTP:
      * 'lax' (browsers reject SameSite=None without Secure; localhost:5173 to localhost:5000 is same-site).
    """
    override = getattr(settings, "OAUTH_COOKIE_SAMESITE", "").strip().lower()
    if override in ("lax", "none", "strict"):
        return override

    is_prod = settings.ENV.lower() in ("production", "prod")
    if not is_prod:
        # Local development on HTTP: browsers reject SameSite=None without Secure.
        return "lax"

    # Production environment:
    raw_frontend = getattr(settings, "FRONTEND_URL", "http://localhost:5173")
    frontend_url = raw_frontend.split(",")[0].strip() if raw_frontend else "http://localhost:5173"
    if is_cross_site_topology(frontend_url, request):
        return "none"

    return "lax"

def build_oauth_cookie_attributes(request: Request) -> Dict[str, Any]:
    """Builds standard dictionary of cookie attributes for setting the OAuth binding cookie."""
    samesite = get_oauth_cookie_samesite(request)
    secure = is_secure_cookie_required(request)
    if samesite == "none":
        # Browser invariant: SameSite=None strictly requires Secure=True
        secure = True

    return {
        "key": COOKIE_NAME_BINDING,
        "httponly": True,
        "samesite": samesite,
        "secure": secure,
        "max_age": 600,
        "path": "/api/auth"
    }

def build_oauth_cookie_deletion_attributes(request: Request) -> Dict[str, Any]:
    """
    Builds matching dictionary of cookie attributes for deleting the OAuth binding cookie.
    Ensures identical path, samesite, and secure attributes so browser reliably purges the cookie.
    """
    samesite = get_oauth_cookie_samesite(request)
    secure = is_secure_cookie_required(request)
    if samesite == "none":
        secure = True

    return {
        "key": COOKIE_NAME_BINDING,
        "path": "/api/auth",
        "samesite": samesite,
        "secure": secure
    }

def validate_exchange_csrf(request: Request) -> None:
    """
    Enforces robust defense-in-depth CSRF validation on POST /api/auth/google/exchange:
    1. Origin validation against explicit frontend allowlist.
    2. Rejection of unapproved or spoofed cross-origin requests.
    3. Custom application header requirement ('X-OAuth-Exchange: 1').
    4. Safe handling of non-browser test clients vs production browser requests.
    """
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    custom_header = request.headers.get("x-oauth-exchange")
    is_prod = settings.ENV.lower() in ("production", "prod")

    # 1. Custom Header Requirement
    # Browsers cannot send custom headers across origins without CORS preflight approval.
    if origin or is_prod or custom_header is not None:
        if settings.OAUTH_REQUIRE_CUSTOM_HEADER and custom_header != "1":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Missing or invalid required security header (X-OAuth-Exchange: 1)."}
            )

    # 2. Origin Header Validation
    if origin:
        if not is_origin_allowed(origin):
            logger.warning(f"[OAuth Security] Rejected exchange request from unapproved origin: '{origin}'")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "message": f"Cross-origin exchange request from unauthorized origin '{origin}' blocked."}
            )
    elif referer:
        # Fallback to referer origin if origin header was omitted by older client
        try:
            ref_parsed = urlparse(referer)
            ref_origin = f"{ref_parsed.scheme}://{ref_parsed.netloc}"
            if not is_origin_allowed(ref_origin):
                logger.warning(f"[OAuth Security] Rejected exchange request from unapproved referer origin: '{ref_origin}'")
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"success": False, "message": f"Exchange request from unauthorized referer '{ref_origin}' blocked."}
                )
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "message": "Malformed referer header."}
            )
    else:
        # In production, browser cross-origin POST requests ALWAYS send Origin or Referer.
        # An absence of both in production indicates an unauthorized non-browser client.
        if is_prod:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"success": False, "message": "Origin or Referer header required for exchange request in production."}
            )
