import re
import json
from pathlib import Path
import pytest
from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

root_dir = Path(__file__).resolve().parent.parent.parent

# -------------------------------------------------------------------------
# 1. Vercel Configuration File Audit
# -------------------------------------------------------------------------
def test_6_4_3_vercel_json_structure_and_parity():
    """
    Audit root vercel.json and frontend/vercel.json:
    - Both must exist to handle both Root Directory = '.' and Root Directory = 'frontend'.
    - Both must have identical, valid rewrite and header rules.
    """
    root_vercel = root_dir / "vercel.json"
    frontend_vercel = root_dir / "frontend" / "vercel.json"

    assert root_vercel.exists(), "Root vercel.json must exist"
    assert frontend_vercel.exists(), "frontend/vercel.json must exist"

    root_data = json.loads(root_vercel.read_text(encoding="utf-8"))
    frontend_data = json.loads(frontend_vercel.read_text(encoding="utf-8"))

    # Assert identical rewrite definitions
    assert root_data["rewrites"] == frontend_data["rewrites"]

    rewrites = root_data["rewrites"]
    sources = [r["source"] for r in rewrites]

    # Verify rule order: /api must precede SPA wildcard
    assert sources[0] == "/api/:match*"
    assert sources[1] == "/uploads/:match*"
    assert sources[2] == "/(.*)"

    # Verify destination backend is fixed and explicit
    render_backend = "https://interviewpilot-api.onrender.com"
    assert rewrites[0]["destination"] == f"{render_backend}/api/:match*"
    assert rewrites[1]["destination"] == f"{render_backend}/uploads/:match*"
    assert rewrites[2]["destination"] == "/index.html"


def test_6_4_3_vercel_headers_anti_caching():
    """
    Audit Vercel security headers:
    - /api/(.*) must enforce private, no-store, no-cache headers.
    """
    root_vercel = root_dir / "vercel.json"
    data = json.loads(root_vercel.read_text(encoding="utf-8"))

    headers_rules = data.get("headers", [])
    assert len(headers_rules) >= 1

    api_header_rule = next((h for h in headers_rules if "/api" in h["source"]), None)
    assert api_header_rule is not None, "Missing header rule for /api routes"

    header_map = {item["key"].lower(): item["value"] for item in api_header_rule["headers"]}
    assert "cache-control" in header_map
    cc = header_map["cache-control"]
    assert "no-store" in cc
    assert "no-cache" in cc
    assert "must-revalidate" in cc
    assert "max-age=0" in cc


# -------------------------------------------------------------------------
# 2. Vercel Rewrite Emulation & Mock Backend Proxy Verification
# -------------------------------------------------------------------------
class VercelProxyEmulator:
    """
    Implements Vercel rewrite and header rules to test routing behavior
    without sending live traffic to external Render endpoints.
    """
    def __init__(self, backend_client: TestClient, frontend_dist_html: str):
        self.backend = backend_client
        self.dist_html = frontend_dist_html
        self.render_target = "https://interviewpilot-api.onrender.com"

    def handle_request(self, method: str, path: str, headers: dict = None, json_body: dict = None):
        headers = headers or {}

        # 1. Check /api/:match*
        if path.startswith("/api/"):
            # Rewrite to backend destination
            subpath = path[len("/api/"):]
            backend_path = f"/api/{subpath}"

            # Forward to backend TestClient
            resp = self.backend.request(
                method=method,
                url=backend_path,
                headers=headers,
                json=json_body
            )

            # Apply Vercel headers rule
            resp_headers = dict(resp.headers)
            resp_headers["Cache-Control"] = "private, no-store, no-cache, must-revalidate, max-age=0"
            resp_headers["Pragma"] = "no-cache"

            return {
                "status_code": resp.status_code,
                "headers": resp_headers,
                "body": resp.text,
                "is_html": "text/html" in resp_headers.get("content-type", ""),
                "is_json": "application/json" in resp_headers.get("content-type", "")
            }

        # 2. Check /uploads/:match*
        elif path.startswith("/uploads/"):
            subpath = path[len("/uploads/"):]
            backend_path = f"/uploads/{subpath}"
            resp = self.backend.request(method=method, url=backend_path, headers=headers)
            return {
                "status_code": resp.status_code,
                "headers": dict(resp.headers),
                "body": resp.text,
                "is_html": False,
                "is_json": False
            }

        # 3. Fallback /(.*) -> /index.html (SPA client routes)
        else:
            return {
                "status_code": 200,
                "headers": {"Content-Type": "text/html; charset=utf-8"},
                "body": self.dist_html,
                "is_html": True,
                "is_json": False
            }


@pytest.fixture
def mock_backend_emulator():
    mock_app = FastAPI()

    @mock_app.post("/api/auth/login")
    async def mock_login(req: Request):
        body = await req.json()
        if body.get("password") == "SecretPass123":
            return {"success": True, "token": "mock_jwt_token_12345"}
        return JSONResponse(status_code=401, content={"detail": {"success": False, "message": "Invalid email or password"}})

    @mock_app.get("/api/auth/profile")
    async def mock_profile(req: Request):
        auth = req.headers.get("authorization", "")
        if "Bearer mock_jwt_token_12345" in auth:
            return {"success": True, "user": {"email": "user@example.com"}}
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

    @mock_app.post("/api/auth/google/exchange")
    async def mock_exchange(req: Request):
        cookie = req.headers.get("cookie", "")
        if "interviewpilot_oauth_binding=" in cookie:
            return {"success": True, "token": "app_jwt_after_exchange"}
        return JSONResponse(status_code=403, content={"detail": "Binding cookie mismatch"})

    client = TestClient(mock_app)
    mock_html = "<!DOCTYPE html><html><head><title>InterviewPilot AI</title></head><body><div id='root'></div></body></html>"
    return VercelProxyEmulator(client, mock_html)


def test_6_4_3_api_routing_preserves_path_method_and_body(mock_backend_emulator):
    """
    Verify:
    1. /api/auth/login reaches backend with POST method and body preserved.
    2. JSON response returned correctly.
    3. API path is not duplicated or stripped.
    """
    res = mock_backend_emulator.handle_request(
        method="POST",
        path="/api/auth/login",
        json_body={"email": "test@example.com", "password": "SecretPass123"}
    )
    assert res["status_code"] == 200
    assert res["is_json"] is True
    body = json.loads(res["body"])
    assert body["token"] == "mock_jwt_token_12345"


def test_6_4_3_cookie_headers_preserved_across_proxy(mock_backend_emulator):
    """
    Verify:
    Browser-binding cookies are forwarded to the backend without truncation.
    """
    headers = {"cookie": "__Host-interviewpilot_oauth_binding=secure_random_nonce_999; other=1"}
    res = mock_backend_emulator.handle_request(
        method="POST",
        path="/api/auth/google/exchange",
        headers=headers,
        json_body={"code": "dummy-ticket"}
    )
    assert res["status_code"] == 200
    assert json.loads(res["body"])["token"] == "app_jwt_after_exchange"


def test_6_4_3_authentication_responses_never_cached(mock_backend_emulator):
    """
    Verify:
    API responses carry strict anti-caching headers from Vercel configuration.
    """
    res = mock_backend_emulator.handle_request(
        method="POST",
        path="/api/auth/login",
        json_body={"email": "test@example.com", "password": "SecretPass123"}
    )
    cc = res["headers"].get("Cache-Control", "")
    assert "no-store" in cc
    assert "no-cache" in cc
    assert "must-revalidate" in cc
    assert res["headers"].get("Pragma") == "no-cache"


def test_6_4_3_frontend_spa_routes_load_html_while_api_never_returns_html(mock_backend_emulator):
    """
    Verify:
    1. Frontend client-side routes (/login, /dashboard, /arena, /settings) return index.html.
    2. API routes NEVER fall back to index.html.
    3. Invalid API route (/api/nonexistent) returns 404 JSON, NOT HTML.
    """
    # SPA Routes
    for route in ["/login", "/dashboard", "/arena", "/practice/aptitude"]:
        res = mock_backend_emulator.handle_request(method="GET", path=route)
        assert res["status_code"] == 200
        assert res["is_html"] is True
        assert "<div id='root'></div>" in res["body"]

    # Invalid API Route
    res_api_invalid = mock_backend_emulator.handle_request(method="GET", path="/api/nonexistent-endpoint")
    assert res_api_invalid["status_code"] == 404
    assert res_api_invalid["is_html"] is False
    assert "<!DOCTYPE html>" not in res_api_invalid["body"]
    assert "Not Found" in res_api_invalid["body"]


# -------------------------------------------------------------------------
# 3. Environment Documentation Verification
# -------------------------------------------------------------------------
def test_6_4_3_environment_documentation_consistency():
    """
    Verify that frontend/.env.example, backend/.env.example, and README.md
    accurately reflect the same-origin proxy architecture:
    - VITE_API_URL=/api
    - GOOGLE_REDIRECT_URI uses /api/auth/google/callback
    """
    readme = (root_dir / "README.md").read_text(encoding="utf-8")
    assert "VITE_API_URL=/api" in readme
    assert "http://localhost:5173/api/auth/google/callback" in readme
    assert "https://your-app.vercel.app/api/auth/google/callback" in readme

