"""
Upload Request-Size Protection and Memory Guard Middleware
Enforces early request-size limits before or during HTTP body reception.
Protects against unbounded memory allocation, disk-spooling DOS attacks, and chunked payload abuse.
"""

import json
from typing import Dict, Set
from fastapi import HTTPException, status
from fastapi.responses import JSONResponse

# -----------------------------------------------------------------------------
# Route & Size Limit Configuration
# -----------------------------------------------------------------------------
PHOTO_ROUTES: Set[str] = {
    "/api/profile/photo",
    "/api/profile/upload-photo"
}

RESUME_ROUTES: Set[str] = {
    "/api/profile/resume",
    "/api/profile/upload-resume",
    "/api/resume/upload",
    "/api/resume/analyze",
    "/api/resume/ats/analyze"
}

# Max file payload limits
PHOTO_MAX_CONTENT_BYTES: int = 2 * 1024 * 1024        # 2 MB
RESUME_MAX_CONTENT_BYTES: int = 5 * 1024 * 1024       # 5 MB

# Multipart framing overhead allowances (boundaries, headers, field metadata)
PHOTO_OVERHEAD_BYTES: int = 256 * 1024                # 256 KB
RESUME_OVERHEAD_BYTES: int = 512 * 1024               # 512 KB

# Max total HTTP request limits (file + form overhead)
PHOTO_MAX_REQUEST_BYTES: int = PHOTO_MAX_CONTENT_BYTES + PHOTO_OVERHEAD_BYTES     # ~2.25 MB
RESUME_MAX_REQUEST_BYTES: int = RESUME_MAX_CONTENT_BYTES + RESUME_OVERHEAD_BYTES   # ~5.5 MB
DEFAULT_MAX_REQUEST_BYTES: int = 10 * 1024 * 1024                                 # 10 MB for other POST/PUT


class RequestSizeLimitExceeded(HTTPException):
    """Raised when an incoming HTTP request payload exceeds the allowed size limit."""
    def __init__(self, message: str, limit_bytes: int):
        super().__init__(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"success": False, "message": message}
        )
        self.message = message
        self.limit_bytes = limit_bytes


class RequestSizeLimitMiddleware:
    """
    ASGI Middleware that enforces early request-size protection:
    1. Early rejection: Checks Content-Length header upfront before reading body bytes.
    2. Streaming protection: For chunked transfer-encoding or requests without Content-Length,
       tracks cumulative bytes received via receive() and halts reading as soon as the limit is breached.
    3. Guarantees HTTP 413 Content Too Large response even if downstream multipart parsers attempt to
       catch and transform streaming aborts into generic 400 errors.
    4. Halts Starlette's MultiPartParser early, preventing unbounded disk-spooling.
    """
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "GET").upper()
        if method not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        # Route-specific request limits
        if path in PHOTO_ROUTES:
            max_limit = PHOTO_MAX_REQUEST_BYTES
            limit_mb = PHOTO_MAX_CONTENT_BYTES // (1024 * 1024)
            limit_desc = f"{limit_mb} MB (plus multipart overhead)"
        elif path in RESUME_ROUTES:
            max_limit = RESUME_MAX_REQUEST_BYTES
            limit_mb = RESUME_MAX_CONTENT_BYTES // (1024 * 1024)
            limit_desc = f"{limit_mb} MB (plus multipart overhead)"
        else:
            max_limit = DEFAULT_MAX_REQUEST_BYTES
            limit_desc = "10 MB"

        # 1. Early Content-Length header inspection
        headers: Dict[bytes, bytes] = dict(scope.get("headers", []))
        content_length_raw = headers.get(b"content-length")
        if content_length_raw:
            try:
                content_length = int(content_length_raw.decode("latin1"))
                if content_length > max_limit:
                    response = JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={
                            "success": False,
                            "message": f"Request body too large. Maximum allowed size is {limit_desc}."
                        }
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                pass

        # 2. Cumulative streaming monitor for chunked or missing Content-Length
        bytes_received = 0
        limit_exceeded = False
        limit_message = ""

        async def limited_receive():
            nonlocal bytes_received, limit_exceeded, limit_message
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                bytes_received += len(chunk)
                if bytes_received > max_limit:
                    limit_exceeded = True
                    limit_message = f"Request payload exceeded maximum size limit of {limit_desc}."
                    raise RequestSizeLimitExceeded(limit_message, limit_bytes=max_limit)
            return message

        async def custom_send(message):
            if limit_exceeded:
                if message["type"] == "http.response.start":
                    message = {
                        "type": "http.response.start",
                        "status": status.HTTP_413_CONTENT_TOO_LARGE,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"cache-control", b"no-store")
                        ]
                    }
                elif message["type"] == "http.response.body":
                    content = json.dumps({
                        "success": False,
                        "message": limit_message
                    }).encode("utf-8")
                    message = {
                        "type": "http.response.body",
                        "body": content,
                        "more_body": False
                    }
            await send(message)

        try:
            await self.app(scope, limited_receive, custom_send)
        except RequestSizeLimitExceeded:
            response = JSONResponse(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                content={"success": False, "message": limit_message}
            )
            await response(scope, receive, send)
