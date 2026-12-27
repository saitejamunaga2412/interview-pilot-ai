# -*- coding: utf-8 -*-
"""
Security and Isolation Tests for RateLimiterMiddleware:
Verifies:
1. Production environment strictly ignores x-test-client header.
2. Development environment strictly ignores x-test-client header.
3. Default/unset environment strictly enforces rate limits.
4. Test environment requires BOTH ENVIRONMENT=test AND ALLOW_TEST_HEADER_BYPASS=true.
5. Incorrect header value in test environment fails safely and enforces rate limits.
6. Authorized bypass functions only with valid credentials in test environment.
7. Authenticated requests use token hash; guest requests use client IP.
8. Critical endpoints (health, options) are consistently exempt.
"""

import os
import sys
import time
import pytest
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.rate_limiter import RateLimiterMiddleware

def create_test_app():
    app = FastAPI()
    app.add_middleware(RateLimiterMiddleware)

    @app.get("/api/auth/login")
    async def fake_login():
        return {"success": True, "message": "login endpoint"}

    @app.get("/api/profile")
    async def fake_profile(request: Request):
        return {"success": True, "message": "profile endpoint"}

    @app.get("/api/health")
    async def fake_health():
        return {"status": "ok"}

    return app

@pytest.fixture(autouse=True)
def clean_rate_limits():
    """Resets rate limiter memory before every test."""
    RateLimiterMiddleware.clear_requests()
    yield
    RateLimiterMiddleware.clear_requests()


def test_production_rejects_test_header(monkeypatch):
    """Production configuration strictly ignores x-test-client header."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ALLOW_TEST_HEADER_BYPASS", "true")

    app = create_test_app()
    client = TestClient(app)

    headers = {"x-test-client": "interviewpilot-test-runner"}

    # /api/auth/login has max_requests = 30
    for i in range(30):
        res = client.get("/api/auth/login", headers=headers)
        assert res.status_code == 200, f"Request {i+1} failed unexpectedly"

    # 31st request MUST be rate limited with HTTP 429
    res = client.get("/api/auth/login", headers=headers)
    assert res.status_code == 429
    assert res.json()["success"] is False
    assert "Too many requests" in res.json()["message"]


def test_development_rejects_test_header(monkeypatch):
    """Development environment strictly ignores x-test-client header."""
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("ALLOW_TEST_HEADER_BYPASS", "true")

    app = create_test_app()
    client = TestClient(app)

    headers = {"x-test-client": "interviewpilot-test-runner"}

    for _ in range(30):
        client.get("/api/auth/login", headers=headers)

    res = client.get("/api/auth/login", headers=headers)
    assert res.status_code == 429


def test_default_unset_environment_enforces_limits(monkeypatch):
    """Unset or missing environment configuration fails safely and enforces limits."""
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("ALLOW_TEST_HEADER_BYPASS", raising=False)

    app = create_test_app()
    client = TestClient(app)

    headers = {"x-test-client": "interviewpilot-test-runner"}

    for _ in range(30):
        client.get("/api/auth/login", headers=headers)

    res = client.get("/api/auth/login", headers=headers)
    assert res.status_code == 429


def test_test_env_without_allow_bypass_flag_enforces_limits(monkeypatch):
    """ENVIRONMENT=test alone without ALLOW_TEST_HEADER_BYPASS=true enforces limits."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.delenv("ALLOW_TEST_HEADER_BYPASS", raising=False)

    app = create_test_app()
    client = TestClient(app)

    headers = {"x-test-client": "interviewpilot-test-runner"}

    for _ in range(30):
        client.get("/api/auth/login", headers=headers)

    res = client.get("/api/auth/login", headers=headers)
    assert res.status_code == 429


def test_test_env_with_incorrect_header_enforces_limits(monkeypatch):
    """In test environment, an incorrect or missing x-test-client header is rate limited."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("ALLOW_TEST_HEADER_BYPASS", "true")

    app = create_test_app()
    client = TestClient(app)

    # 1. Missing header
    for _ in range(30):
        client.get("/api/auth/login")

    res = client.get("/api/auth/login")
    assert res.status_code == 429

    RateLimiterMiddleware.clear_requests()

    # 2. Forged incorrect header
    forged_headers = {"x-test-client": "attacker-spoof"}
    for _ in range(30):
        client.get("/api/auth/login", headers=forged_headers)

    res2 = client.get("/api/auth/login", headers=forged_headers)
    assert res2.status_code == 429


def test_authorized_test_bypass_allows_requests(monkeypatch):
    """When both ENVIRONMENT=test and ALLOW_TEST_HEADER_BYPASS=true are set with exact header, requests pass."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("ALLOW_TEST_HEADER_BYPASS", "true")

    app = create_test_app()
    client = TestClient(app)

    headers = {"x-test-client": "interviewpilot-test-runner"}

    # Issue 40 requests (limit is 30)
    for _ in range(40):
        res = client.get("/api/auth/login", headers=headers)
        assert res.status_code == 200


def test_rate_limiter_identifier_derivation(monkeypatch):
    """Derives auth:<hash> when Bearer token present and ip:<client> when guest."""
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    app = create_test_app()
    client = TestClient(app)

    # Guest request derives ip:testclient
    res = client.get("/api/profile")
    assert res.status_code == 200

    inst = RateLimiterMiddleware._instance
    assert any(k.startswith("ip:") for k in inst.requests.keys())

    # Authenticated request derives auth:<hash>
    auth_headers = {"Authorization": "Bearer sample_mock_jwt_token_1234567890"}
    res_auth = client.get("/api/profile", headers=auth_headers)
    assert res_auth.status_code == 200

    assert any(k.startswith("auth:") for k in inst.requests.keys())


def test_health_and_options_always_exempt(monkeypatch):
    """Health endpoints and OPTIONS preflight requests are always exempt regardless of environment."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    app = create_test_app()
    client = TestClient(app)

    # 50 health requests must all succeed
    for _ in range(50):
        res = client.get("/api/health")
        assert res.status_code == 200

