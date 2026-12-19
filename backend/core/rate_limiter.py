import os
import time
from collections import defaultdict
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Lightweight, in-memory sliding-window rate limiter for sensitive and expensive endpoints.
    Protects login/registration from brute-force and AI/Execution endpoints from quota exhaustion.
    """
    _instance = None
    _instances = set()

    MAX_RATE_LIMIT_KEYS = 5000

    def __init__(self, app):
        super().__init__(app)
        # Stores key -> list of request timestamps
        self.requests = defaultdict(list)
        self.last_cleanup = time.time()
        RateLimiterMiddleware._instances.add(self)
        RateLimiterMiddleware._instance = self

    @classmethod
    def clear_requests(cls):
        """Clears request history across all middleware instances for test suite isolation and graceful shutdown."""
        for inst in list(cls._instances):
            inst.requests.clear()
        if cls._instance:
            cls._instance.requests.clear()

    def get_client_ip(self, request: Request) -> str:
        """
        Derives client IP address.
        If TRUST_PROXY_HEADERS is enabled in config or environment (standard for Nginx/Cloudflare deployments),
        uses the leftmost X-Forwarded-For IP. Otherwise uses direct peer host to prevent client IP spoofing.
        """
        from .config import settings
        trust_proxy = getattr(settings, "TRUST_PROXY_HEADERS", False) or os.environ.get("TRUST_PROXY_HEADERS", "").lower() in ("1", "true")
        forwarded = request.headers.get("X-Forwarded-For")
        if trust_proxy and forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "127.0.0.1"

    def get_client_identifier(self, request: Request) -> str:
        """
        Derives rate limit key:
        - Authenticated user: auth:{sha256(token)[:16]} (prevents NAT collision and client spoofing)
        - Guest / unauthenticated: ip:{client_ip}
        Never trusts client-supplied body payloads (like userId).
        """
        auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
        if auth_header and isinstance(auth_header, str):
            token = auth_header.strip()
            if token.startswith("Bearer "):
                token = token[7:].strip()
            if len(token) > 10:
                import hashlib
                token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
                return f"auth:{token_hash}"
        return f"ip:{self.get_client_ip(request)}"

    def is_authorized_test_bypass(self, request: Request) -> bool:
        """
        Only allows bypassing rate limits if the environment is EXPLICITLY configured
        as a dedicated test environment AND the explicit bypass flag is enabled.
        Production and Development environments strictly ignore the x-test-client header.
        """
        env = os.environ.get("ENVIRONMENT", "").strip().lower()
        allow_bypass = os.environ.get("ALLOW_TEST_HEADER_BYPASS", "").strip().lower() in ("1", "true")
        if env == "test" and allow_bypass:
            return request.headers.get("x-test-client") == "interviewpilot-test-runner"
        return False

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Normalize singular/plural route mount aliases so they share one rate bucket."""
        clean = (path or "").rstrip("/") or "/"
        if clean == "/api/interviews" or clean.startswith("/api/interviews/"):
            return "/api/interview" + clean[len("/api/interviews"):]
        if clean == "/api/assessments" or clean.startswith("/api/assessments/"):
            return "/api/assessment" + clean[len("/api/assessments"):]
        return clean

    async def dispatch(self, request: Request, call_next):
        # Exclude static files, health checks, options preflights, and authorized test runners
        path = request.url.path
        if (
            request.method == "OPTIONS"
            or path in ("/api/health", "/health")
            or path.startswith("/uploads")
            or self.is_authorized_test_bypass(request)
        ):
            return await call_next(request)

        now = time.time()
        # Periodic cleanup of timestamps older than 60s every 5 minutes or when table grows near cap
        if (now - self.last_cleanup > 300) or (len(self.requests) >= self.MAX_RATE_LIMIT_KEYS):
            for key in list(self.requests.keys()):
                self.requests[key] = [ts for ts in self.requests[key] if now - ts < 60]
                if not self.requests[key]:
                    del self.requests[key]
            # If still at or over limit, purge down to 90% capacity to provide headroom for incoming requests
            if len(self.requests) >= self.MAX_RATE_LIMIT_KEYS:
                target_size = int(self.MAX_RATE_LIMIT_KEYS * 0.9)
                excess = len(self.requests) - target_size
                for old_key in list(self.requests.keys())[:excess]:
                    del self.requests[old_key]
            self.last_cleanup = now

        client_key = self.get_client_identifier(request)
        normalized_path = self._normalize_path(path)

        # Define window limits (per 60 seconds) across normalized singular/plural aliases
        if normalized_path in (
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/forgot-password",
        ):
            max_requests = 30
        elif (
            normalized_path in (
                "/api/interview/generate",
                "/api/coding/execute",
                "/api/coding/hint",
                "/api/coding/submit",
                "/api/coding/submissions",
                "/api/company/mentor-chat",
                "/api/resume/upload",
                "/api/resume/analyze",
                "/api/resume/ats/analyze",
            )
            or normalized_path.startswith("/api/assessment/")
        ):
            max_requests = 45
        elif normalized_path.startswith("/api/learning/teacher") or normalized_path.startswith("/api/learning/ai-teacher"):
            max_requests = 60
        else:
            max_requests = 200

        # Filter timestamps within last 60s
        history = [ts for ts in self.requests[client_key] if now - ts < 60]
        if len(history) >= max_requests:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "success": False,
                    "message": "Too many requests. Please slow down and try again shortly."
                },
                headers={"Retry-After": "60"}
            )

        history.append(now)
        self.requests[client_key] = history

        response = await call_next(request)
        return response
