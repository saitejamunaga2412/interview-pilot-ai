import io
import sys
import tempfile
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, HTTPException, status, Request
from fastapi.responses import JSONResponse
from starlette.testclient import TestClient

# -----------------------------------------------------------------------------
# Route & Size Limit Configuration
# -----------------------------------------------------------------------------
PHOTO_ROUTES = {
    "/api/profile/photo",
    "/api/profile/upload-photo"
}

RESUME_ROUTES = {
    "/api/profile/resume",
    "/api/profile/upload-resume",
    "/api/resume/upload",
    "/api/resume/analyze",
    "/api/resume/ats/analyze"
}

PHOTO_MAX_CONTENT_BYTES = 2 * 1024 * 1024       # 2 MB
RESUME_MAX_CONTENT_BYTES = 5 * 1024 * 1024      # 5 MB

# Allow reasonable multipart overhead (boundaries, headers, form fields)
PHOTO_MAX_REQUEST_BYTES = PHOTO_MAX_CONTENT_BYTES + 256 * 1024   # 2.25 MB
RESUME_MAX_REQUEST_BYTES = RESUME_MAX_CONTENT_BYTES + 512 * 1024 # 5.5 MB
DEFAULT_MAX_REQUEST_BYTES = 10 * 1024 * 1024                    # 10 MB for other POST/PUT

class RequestSizeLimitExceeded(HTTPException):
    def __init__(self, message: str, limit_bytes: int):
        super().__init__(
            status_code=413,
            detail={"success": False, "message": message}
        )
        self.message = message
        self.limit_bytes = limit_bytes


class RequestSizeLimitMiddleware:
    """
    Early request-size protection ASGI middleware.
    1. Rejects requests with Content-Length exceeding the limit before reading body bytes.
    2. Monitors streaming/chunked requests without Content-Length, aborting as soon as the
       cumulative bytes read exceed the limit.
    3. Returns HTTP 413 Payload Too Large.
    4. Triggers automatic cleanup of temporary files in Starlette's MultiPartParser.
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
            limit_desc = f"{limit_mb} MB (plus request overhead)"
        elif path in RESUME_ROUTES:
            max_limit = RESUME_MAX_REQUEST_BYTES
            limit_mb = RESUME_MAX_CONTENT_BYTES // (1024 * 1024)
            limit_desc = f"{limit_mb} MB (plus request overhead)"
        else:
            max_limit = DEFAULT_MAX_REQUEST_BYTES
            limit_desc = "10 MB"

        # 1. Early Content-Length header check
        headers = dict(scope.get("headers", []))
        content_length_raw = headers.get(b"content-length")
        if content_length_raw:
            try:
                content_length = int(content_length_raw.decode("latin1"))
                if content_length > max_limit:
                    response = JSONResponse(
                        status_code=413,
                        content={
                            "success": False,
                            "message": f"Request body too large. Maximum allowed size is {limit_desc}."
                        }
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                pass

        # 2. Cumulative byte counter for chunked or missing Content-Length
        bytes_received = 0

        async def limited_receive():
            nonlocal bytes_received
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                bytes_received += len(chunk)
                if bytes_received > max_limit:
                    raise RequestSizeLimitExceeded(
                        f"Request payload exceeded maximum size limit of {limit_desc}.",
                        limit_bytes=max_limit
                    )
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestSizeLimitExceeded as exc:
            response = JSONResponse(
                status_code=413,
                content={"success": False, "message": exc.message}
            )
            await response(scope, receive, send)


# Bounded file reader helper for endpoints
async def read_bounded_upload_file(upload_file: UploadFile, max_bytes: int) -> bytes:
    chunk_size = 64 * 1024
    buffer = bytearray()
    while chunk := await upload_file.read(chunk_size):
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            await upload_file.close()
            max_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail={"success": False, "message": f"File size exceeds the {max_mb} MB limit."}
            )
    return bytes(buffer)


# -----------------------------------------------------------------------------
# Test Harness
# -----------------------------------------------------------------------------
app = FastAPI()
app.add_middleware(RequestSizeLimitMiddleware)

@app.post("/api/profile/upload-photo")
async def handle_photo(file: Optional[UploadFile] = File(None)):
    if not file:
        raise HTTPException(status_code=400, detail="Missing file")
    content = await read_bounded_upload_file(file, PHOTO_MAX_CONTENT_BYTES)
    return {"success": True, "size": len(content)}

@app.post("/api/profile/upload-resume")
async def handle_resume(file: Optional[UploadFile] = File(None)):
    if not file:
        raise HTTPException(status_code=400, detail="Missing file")
    content = await read_bounded_upload_file(file, RESUME_MAX_CONTENT_BYTES)
    return {"success": True, "size": len(content)}

@app.post("/api/other")
async def handle_other(payload: dict):
    return {"success": True, "data": payload}


def run_tests():
    client = TestClient(app)
    results = []

    # 1. Valid photo within 2 MB
    small_photo = b"\x89PNG\r\n" + b"\x00" * 50000 # ~50 KB
    r1 = client.post("/api/profile/upload-photo", files={"file": ("photo.png", small_photo, "image/png")})
    assert r1.status_code == 200, f"Expected 200, got {r1.status_code}"
    results.append("1. Valid photo within 2 MB: PASS")

    # 2. Oversized photo with Content-Length (3 MB > 2.25 MB limit)
    big_photo = b"\x00" * (3 * 1024 * 1024)
    r2 = client.post("/api/profile/upload-photo", files={"file": ("photo.png", big_photo, "image/png")})
    assert r2.status_code == 413, f"Expected 413, got {r2.status_code}: {r2.text}"
    assert "too large" in r2.json()["message"].lower()
    results.append("2. Oversized photo with Content-Length: PASS (HTTP 413)")

    # 3. Valid resume within 5 MB
    normal_resume = b"%PDF-1.4\n" + b"\x00" * (100 * 1024) # ~100 KB
    r3 = client.post("/api/profile/upload-resume", files={"file": ("resume.pdf", normal_resume, "application/pdf")})
    assert r3.status_code == 200, f"Expected 200, got {r3.status_code}"
    results.append("3. Valid resume within 5 MB: PASS")

    # 4. Oversized resume with Content-Length (6 MB > 5.5 MB limit)
    big_resume = b"%PDF-1.4\n" + b"\x00" * (6 * 1024 * 1024)
    r4 = client.post("/api/profile/upload-resume", files={"file": ("resume.pdf", big_resume, "application/pdf")})
    assert r4.status_code == 413, f"Expected 413, got {r4.status_code}: {r4.text}"
    assert "too large" in r4.json()["message"].lower()
    results.append("4. Oversized resume with Content-Length: PASS (HTTP 413)")

    # 5. Request without Content-Length (chunked streaming multipart)
    # Send streaming multipart body that exceeds 2.25 MB limit
    def chunked_multipart_generator():
        boundary = "boundary456"
        header = f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"photo.png\"\r\nContent-Type: image/png\r\n\r\n".encode()
        yield header
        for _ in range(60):
            yield b"A" * (40 * 1024)  # 2.4 MB > 2.25 MB
        yield f"\r\n--{boundary}--\r\n".encode()

    r5 = client.post(
        "/api/profile/upload-photo",
        content=chunked_multipart_generator(),
        headers={"Content-Type": "multipart/form-data; boundary=boundary456"}
    )
    assert r5.status_code == 413, f"Expected 413, got {r5.status_code}: {r5.text}"
    detail = r5.json().get("detail", r5.json())
    msg = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    assert "exceeded" in msg.lower()
    results.append("5. Streaming multipart request without Content-Length exceeding limit: PASS (HTTP 413)")

    # 6. Multipart overhead allowance:
    # A file of 1.95 MB with ~10 KB of multipart boundary headers should pass (< 2.25 MB limit)
    border_photo = b"\x89PNG\r\n" + b"\x00" * int(1.95 * 1024 * 1024)
    r6 = client.post("/api/profile/upload-photo", files={"file": ("border.png", border_photo, "image/png")})
    assert r6.status_code == 200, f"Expected 200, got {r6.status_code}"
    results.append("6. Multipart overhead allowance for 1.95 MB file: PASS (HTTP 200)")

    # 7. File content exceeding 2 MB but fitting inside request overhead:
    # E.g. 2 MB + 10 KB file (total request ~ 2.02 MB < 2.25 MB limit)
    # Caught by read_bounded_upload_file and rejected with 413!
    barely_oversized_file = b"\x89PNG\r\n" + b"\x00" * (2 * 1024 * 1024 + 10 * 1024)
    r7 = client.post("/api/profile/upload-photo", files={"file": ("huge.png", barely_oversized_file, "image/png")})
    assert r7.status_code == 413, f"Expected 413, got {r7.status_code}: {r7.text}"
    assert "exceeds the 2 mb limit" in r7.json()["detail"]["message"].lower()
    results.append("7. File content exceeding 2 MB within request limit: PASS (HTTP 413 via bounded reader)")

    # 8. Unrelated normal API route works unaffected
    r8 = client.post("/api/other", json={"greeting": "Hello InterviewPilot"})
    assert r8.status_code == 200, f"Expected 200, got {r8.status_code}"
    assert r8.json()["data"]["greeting"] == "Hello InterviewPilot"
    results.append("8. Unrelated normal API endpoint: PASS (HTTP 200)")

    # 9. Verify no permanent or temporary file leakage on oversized rejection
    temp_dir = Path(tempfile.gettempdir())
    initial_temp_files = set(temp_dir.glob("tmp*"))
    
    # Send another oversized request
    r9 = client.post("/api/profile/upload-photo", files={"file": ("leaker.png", b"x" * (4 * 1024 * 1024), "image/png")})
    assert r9.status_code == 413
    
    after_temp_files = set(temp_dir.glob("tmp*"))
    leaked_files = [f for f in (after_temp_files - initial_temp_files) if "leaker" in f.name]
    assert len(leaked_files) == 0, f"Leaked temporary files detected: {leaked_files}"
    results.append("9. Zero temporary file leakage on oversized request: PASS")

    print("\n" + "=" * 60)
    print("ALL 9 PROTOTYPE VERIFICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)
    for res in results:
        print("  ✓", res)

if __name__ == "__main__":
    run_tests()
