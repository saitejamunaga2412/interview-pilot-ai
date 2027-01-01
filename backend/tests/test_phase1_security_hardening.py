# -*- coding: utf-8 -*-
"""
Phase 1 Security, Auth & Environment Hardening Test Suite.
Targets strictly 127.0.0.1:27017/interview_ai_test (enforced by conftest.py and core.database).
"""

import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app
from core.config import (
    CANONICAL_ENV_ALIASES,
    Settings,
    normalize_env,
    resolve_environment_state,
    settings,
    validate_startup_config,
)
from core.database import validate_database_safety


# =============================================================================
# SEC-06: Canonical Environment Resolution & Startup Fail-Closed Guard
# =============================================================================


def test_sec06_normalize_env_aliases_and_unknown():
    assert CANONICAL_ENV_ALIASES["dev"] == "development"
    assert CANONICAL_ENV_ALIASES["development"] == "development"
    assert CANONICAL_ENV_ALIASES["test"] == "test"
    assert CANONICAL_ENV_ALIASES["staging"] == "staging"
    assert CANONICAL_ENV_ALIASES["prod"] == "production"
    assert CANONICAL_ENV_ALIASES["production"] == "production"

    assert normalize_env("dev") == "development"
    assert normalize_env("  DEVELOPMENT  ") == "development"
    assert normalize_env("test") == "test"
    assert normalize_env("Staging") == "staging"
    assert normalize_env("prod") == "production"
    assert normalize_env("PRODUCTION") == "production"
    assert normalize_env("") is None
    assert normalize_env("   ") is None
    assert normalize_env(None) is None

    with pytest.raises(ValueError, match="Unknown environment value"):
        normalize_env("canary")


def test_sec06_resolve_environment_state_single_and_default():
    # Neither explicit -> defaults to development
    assert resolve_environment_state(os_env={}, dotenv_vals={}) == ("development", None)

    # Single ENVIRONMENT=production (Pydantic default ENV="development" must not conflict)
    assert resolve_environment_state(
        os_env={"ENVIRONMENT": "production"}, dotenv_vals={}
    ) == ("production", "ENVIRONMENT")

    # Single ENV=prod
    assert resolve_environment_state(
        os_env={"ENV": "prod"}, dotenv_vals={}
    ) == ("production", "ENV")

    # Matching aliases across OS and .env
    assert resolve_environment_state(
        os_env={"ENV": "prod"}, dotenv_vals={"ENVIRONMENT": "production"}
    ) == ("production", "ENV+ENVIRONMENT")

    # OS overrides .env for the same key
    assert resolve_environment_state(
        os_env={"ENVIRONMENT": "production"},
        dotenv_vals={"ENVIRONMENT": "development"},
    ) == ("production", "ENVIRONMENT")


def test_sec06_resolve_environment_state_conflict_raises():
    with pytest.raises(RuntimeError, match="Conflicting environment variables"):
        resolve_environment_state(
            os_env={"ENV": "development", "ENVIRONMENT": "production"},
            dotenv_vals={},
        )

    with pytest.raises(RuntimeError, match="Conflicting environment variables"):
        resolve_environment_state(
            os_env={"ENV": "dev"},
            dotenv_vals={"ENVIRONMENT": "production"},
        )


def test_sec06_settings_canonical_env_property(monkeypatch):
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)

    s_default = Settings(_env_file=None)
    assert s_default.canonical_env == "development"

    s_env_prod = Settings(_env_file=None, ENV="prod", ENVIRONMENT="")
    assert s_env_prod.canonical_env == "production"

    s_environment_prod = Settings(_env_file=None, ENVIRONMENT="production")
    assert s_environment_prod.canonical_env == "production"

    s_test = Settings(_env_file=None, ENV="test", ENVIRONMENT="")
    assert s_test.canonical_env == "test"

    s_staging = Settings(_env_file=None, ENVIRONMENT="staging")
    assert s_staging.canonical_env == "staging"


def test_sec06_validate_startup_config_production_jwt_and_wildcard_proxy(monkeypatch):
    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    orig_secret = settings.JWT_SECRET
    orig_proxy = settings.TRUSTED_PROXY_IPS

    try:
        # Isolated single-variable ENVIRONMENT=production with weak JWT_SECRET -> RuntimeError
        monkeypatch.delenv("ENV", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "production")
        settings.ENV = "development"
        settings.ENVIRONMENT = "production"
        settings.JWT_SECRET = "default_jwt_secret_key"
        settings.TRUSTED_PROXY_IPS = ""
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            validate_startup_config(settings)

        # Short secret (<16 chars) -> RuntimeError
        settings.JWT_SECRET = "short_secret"
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            validate_startup_config(settings)

        # Placeholder secret -> RuntimeError
        settings.JWT_SECRET = "your_super_secret_jwt_key_here"
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            validate_startup_config(settings)

        # Strong secret -> passes and returns production
        settings.JWT_SECRET = "a_very_strong_test_jwt_secret_value_12345"
        assert validate_startup_config(settings) == "production"

        # Wildcard '*' in TRUSTED_PROXY_IPS -> RuntimeError in any env
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/8, *"
        with pytest.raises(RuntimeError, match="Wildcard '\\*'"):
            validate_startup_config(settings)

        # Single-variable ENV=dev with default JWT_SECRET -> preserved
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.setenv("ENV", "dev")
        settings.ENV = "dev"
        settings.ENVIRONMENT = ""
        settings.JWT_SECRET = "default_jwt_secret_key"
        settings.TRUSTED_PROXY_IPS = ""
        assert validate_startup_config(settings) == "development"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment
        settings.JWT_SECRET = orig_secret
        settings.TRUSTED_PROXY_IPS = orig_proxy


def test_sec06_lifespan_fails_on_conflict_and_passes_in_test(monkeypatch):
    # Normal test environment lifespan succeeds and preserves interview_ai_test guard
    validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200

    # Conflicting explicit ENV + ENVIRONMENT fails ASGI lifespan startup with RuntimeError
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("ENVIRONMENT", "production")
    with pytest.raises(RuntimeError, match="Conflicting environment variables"):
        with TestClient(app):
            pass


def test_sec06_lifespan_single_environment_production_rejects_weak_jwt(monkeypatch):
    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    orig_secret = settings.JWT_SECRET
    try:
        monkeypatch.delenv("ENV", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "production")
        settings.ENV = "development"
        settings.ENVIRONMENT = "production"
        settings.JWT_SECRET = "default_jwt_secret_key"
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            with TestClient(app):
                pass
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment
        settings.JWT_SECRET = orig_secret


# =============================================================================
# SEC-04 Foundation: Shared Trusted-Proxy CIDR & XFF Hop-Walking Utilities
# =============================================================================


def _make_mock_request(client_host=None, headers=None, scheme="http", hostname="localhost"):
    class _Client:
        host = client_host

    class _URL:
        pass

    u = _URL()
    u.scheme = scheme
    u.hostname = hostname

    class _Req:
        client = _Client() if client_host is not None else None
        url = u

    req = _Req()
    req.headers = {k.lower(): v for k, v in (headers or {}).items()}
    return req


def test_sec04_proxy_utils_parse_cidr_and_wildcard_fail_closed():
    from core.proxy_utils import parse_trusted_proxy_networks

    assert parse_trusted_proxy_networks(None) == []
    assert parse_trusted_proxy_networks("") == []
    assert parse_trusted_proxy_networks("   ") == []
    assert parse_trusted_proxy_networks("*") == []
    assert parse_trusted_proxy_networks("10.0.0.0/24, *") == []
    assert parse_trusted_proxy_networks("10.0.0.0/24, not-a-cidr, 192.168.1.5") != []

    nets = parse_trusted_proxy_networks("10.0.0.0/24, not-a-cidr, 192.168.1.5")
    assert len(nets) == 2


def test_sec04_proxy_utils_is_trusted_proxy_peer_and_boundaries(monkeypatch):
    from core.proxy_utils import is_trusted_proxy_peer

    orig_trust = settings.TRUST_PROXY_HEADERS
    orig_ips = settings.TRUSTED_PROXY_IPS
    try:
        monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
        monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)

        # Disabled -> always False
        settings.TRUST_PROXY_HEADERS = False
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/24"
        assert is_trusted_proxy_peer(_make_mock_request("10.0.0.5")) is False

        # Enabled but empty allowlist -> fails closed
        settings.TRUST_PROXY_HEADERS = True
        settings.TRUSTED_PROXY_IPS = ""
        assert is_trusted_proxy_peer(_make_mock_request("10.0.0.5")) is False

        # Enabled with wildcard '*' -> fails closed
        settings.TRUSTED_PROXY_IPS = "*"
        assert is_trusted_proxy_peer(_make_mock_request("10.0.0.5")) is False

        # Enabled with explicit CIDR -> in-subnet True, adjacent False, non-IP/None False
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/24"
        assert is_trusted_proxy_peer(_make_mock_request("10.0.0.1")) is True
        assert is_trusted_proxy_peer(_make_mock_request("10.0.0.254")) is True
        assert is_trusted_proxy_peer(_make_mock_request("10.0.1.1")) is False
        assert is_trusted_proxy_peer(_make_mock_request("testclient")) is False
        assert is_trusted_proxy_peer(_make_mock_request(None)) is False
        assert is_trusted_proxy_peer(None) is False
    finally:
        settings.TRUST_PROXY_HEADERS = orig_trust
        settings.TRUSTED_PROXY_IPS = orig_ips


def test_sec04_proxy_utils_right_to_left_xff_and_forwarded_headers(monkeypatch):
    from core.proxy_utils import get_client_ip, get_forwarded_host, get_forwarded_proto

    orig_trust = settings.TRUST_PROXY_HEADERS
    orig_ips = settings.TRUSTED_PROXY_IPS
    try:
        monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
        monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)
        settings.TRUST_PROXY_HEADERS = True
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/24, 172.16.0.1"

        # Untrusted peer spoofing XFF/proto/host -> completely ignored
        untrusted = _make_mock_request(
            client_host="203.0.113.50",
            headers={
                "X-Forwarded-For": "1.2.3.4",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "evil.example.com",
                "Host": "localhost:5000",
            },
            scheme="http",
            hostname="localhost",
        )
        assert get_client_ip(untrusted) == "203.0.113.50"
        assert get_forwarded_proto(untrusted) == "http"
        assert get_forwarded_host(untrusted) == "localhost:5000"

        # Trusted peer with attacker-spoofed leftmost IP -> returns rightmost untrusted IP
        trusted = _make_mock_request(
            client_host="10.0.0.10",
            headers={
                "X-Forwarded-For": "1.1.1.1, 198.51.100.7, 172.16.0.1, 10.0.0.2",
                "X-Forwarded-Proto": "https, http",
                "X-Forwarded-Host": "app.interviewpilot.ai",
            },
            scheme="http",
            hostname="internal",
        )
        assert get_client_ip(trusted) == "198.51.100.7"
        assert get_forwarded_proto(trusted) == "https"
        assert get_forwarded_host(trusted) == "app.interviewpilot.ai"

        # Empty/whitespace/malformed XFF -> fails closed to peer IP
        assert get_client_ip(_make_mock_request("10.0.0.10", {"X-Forwarded-For": ""})) == "10.0.0.10"
        assert get_client_ip(_make_mock_request("10.0.0.10", {"X-Forwarded-For": "bad-ip"})) == "10.0.0.10"
        assert get_client_ip(_make_mock_request("10.0.0.10", {})) == "10.0.0.10"

        # All hops trusted -> leftmost valid hop
        all_trusted = _make_mock_request("10.0.0.10", {"X-Forwarded-For": "10.0.0.5, 172.16.0.1"})
        assert get_client_ip(all_trusted) == "10.0.0.5"

        # Invalid X-Forwarded-Proto -> falls back to url scheme
        bad_proto = _make_mock_request("10.0.0.10", {"X-Forwarded-Proto": "javascript"}, scheme="http")
        assert get_forwarded_proto(bad_proto) == "http"
    finally:
        settings.TRUST_PROXY_HEADERS = orig_trust
        settings.TRUSTED_PROXY_IPS = orig_ips


# =============================================================================
# SEC-05 Foundation: Shared Secret Redaction Utilities
# =============================================================================


def test_sec05_redaction_empty_null_and_patterns():
    from core.secret_redaction import redact_secrets, sanitize_error_message

    assert sanitize_error_message(None) == ""
    assert sanitize_error_message("") == ""
    assert redact_secrets(None) == ""
    assert redact_secrets("") == ""

    raw = (
        "Failed POST https://example.com/v1?key=super_url_key&code=oauth_code_1&ticket=tkt99 "
        "Authorization: Bearer abc.def.ghi "
        "x-goog-api-key: hdr_key_123 x-rapidapi-key=rapid_456 "
        '{"api_key": "json_secret_789", "client_secret": "cs_xyz"} '
        "AIzaSyFakeGoogleKeyValue1234567890 "
        "GOCSPX-fakeOAuthSecret98765 "
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTYifQ.signaturePart123"
    )
    cleaned = redact_secrets(raw)
    for leak in (
        "super_url_key",
        "oauth_code_1",
        "tkt99",
        "abc.def.ghi",
        "hdr_key_123",
        "rapid_456",
        "json_secret_789",
        "cs_xyz",
        "AIzaSyFakeGoogleKeyValue1234567890",
        "GOCSPX-fakeOAuthSecret98765",
        "signaturePart123",
    ):
        assert leak not in cleaned, f"Secret leaked in redacted output: {leak} -> {cleaned}"
    assert "[REDACTED" in cleaned


def test_sec05_redaction_scrubs_literal_runtime_secrets(monkeypatch):
    from core.secret_redaction import redact_secrets

    orig_gemini = settings.GEMINI_API_KEY
    orig_smtp = settings.SMTP_PASS
    try:
        settings.GEMINI_API_KEY = "CUSTOM_RUNTIME_GEMINI_SECRET_VAL"
        settings.SMTP_PASS = "MY_SMTP_PASS_VALUE_42"
        monkeypatch.setenv("JUDGE0_API_KEY", "ENV_JUDGE0_SECRET_KEY_99")

        msg = (
            "Upstream failed with CUSTOM_RUNTIME_GEMINI_SECRET_VAL, "
            "MY_SMTP_PASS_VALUE_42, and ENV_JUDGE0_SECRET_KEY_99"
        )
        cleaned = redact_secrets(msg)
        assert "CUSTOM_RUNTIME_GEMINI_SECRET_VAL" not in cleaned
        assert "MY_SMTP_PASS_VALUE_42" not in cleaned
        assert "ENV_JUDGE0_SECRET_KEY_99" not in cleaned
        assert cleaned.count("[REDACTED_SECRET]") == 3
    finally:
        settings.GEMINI_API_KEY = orig_gemini
        settings.SMTP_PASS = orig_smtp


# =============================================================================
# SEC-06 Task 3: Unified canonical_env Consumers (oauth, auth, misc, sandbox)
# =============================================================================


def test_sec06_oauth_security_honors_canonical_env(monkeypatch):
    from fastapi import HTTPException
    from core import oauth_security

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    orig_frontend = settings.FRONTEND_URL
    orig_samesite = settings.OAUTH_COOKIE_SAMESITE
    orig_require_hdr = settings.OAUTH_REQUIRE_CUSTOM_HEADER
    try:
        monkeypatch.delenv("ENV", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "production")
        settings.ENV = "development"  # unconfigured default must not mask ENVIRONMENT=production
        settings.ENVIRONMENT = "production"
        settings.FRONTEND_URL = "https://app.interviewpilot.ai"
        settings.OAUTH_COOKIE_SAMESITE = ""
        settings.OAUTH_REQUIRE_CUSTOM_HEADER = True

        # Origins strictly restricted to configured FRONTEND_URL in production
        assert oauth_security.get_allowed_frontend_origins() == {"https://app.interviewpilot.ai"}
        assert oauth_security.is_origin_allowed("https://app.interviewpilot.ai") is True
        assert oauth_security.is_origin_allowed("http://localhost:5173") is False

        # Secure cookie required even if request scheme appears HTTP behind proxy
        http_req = _make_mock_request("127.0.0.1", headers={}, scheme="http", hostname="api.example.com")
        assert oauth_security.is_secure_cookie_required(http_req) is True

        # Missing custom header / Origin / Referer rejected in production
        with pytest.raises(HTTPException) as exc_hdr:
            oauth_security.validate_exchange_csrf(http_req)
        assert exc_hdr.value.status_code == 400

        req_with_hdr = _make_mock_request(
            "127.0.0.1",
            headers={"X-OAuth-Exchange": "1"},
            scheme="https",
            hostname="app.interviewpilot.ai",
        )
        with pytest.raises(HTTPException) as exc_orig:
            oauth_security.validate_exchange_csrf(req_with_hdr)
        assert exc_orig.value.status_code == 403

        # Alias ENV=dev disables production restriction
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.setenv("ENV", "dev")
        settings.ENV = "dev"
        settings.ENVIRONMENT = ""
        assert oauth_security.is_origin_allowed("http://localhost:5173") is True
        assert oauth_security.is_secure_cookie_required(http_req) is False
        assert oauth_security.get_oauth_cookie_samesite(http_req) == "lax"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment
        settings.FRONTEND_URL = orig_frontend
        settings.OAUTH_COOKIE_SAMESITE = orig_samesite
        settings.OAUTH_REQUIRE_CUSTOM_HEADER = orig_require_hdr


def test_sec06_auth_get_frontend_base_url_honors_canonical_env(monkeypatch):
    from routers.auth import get_frontend_base_url

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    orig_frontend = settings.FRONTEND_URL
    try:
        monkeypatch.delenv("ENV", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "production")
        settings.ENV = "development"
        settings.ENVIRONMENT = "production"

        # HTTP or localhost FRONTEND_URL rejected in production
        settings.FRONTEND_URL = "http://insecure.interviewpilot.ai"
        with pytest.raises(RuntimeError, match="HTTPS FRONTEND_URL"):
            get_frontend_base_url()

        settings.FRONTEND_URL = "https://localhost:5173"
        with pytest.raises(RuntimeError, match="HTTPS FRONTEND_URL"):
            get_frontend_base_url()

        # Valid HTTPS FRONTEND_URL accepted
        settings.FRONTEND_URL = "https://app.interviewpilot.ai"
        assert get_frontend_base_url() == "https://app.interviewpilot.ai"

        # Single ENV=prod alias also enforces production mode
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.setenv("ENV", "prod")
        settings.ENV = "prod"
        settings.ENVIRONMENT = ""
        settings.FRONTEND_URL = ""
        with pytest.raises(RuntimeError, match="HTTPS FRONTEND_URL"):
            get_frontend_base_url()

        # Dev/test permits localhost
        settings.ENV = "test"
        settings.ENVIRONMENT = ""
        settings.FRONTEND_URL = "http://localhost:5173"
        assert get_frontend_base_url() == "http://localhost:5173"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment
        settings.FRONTEND_URL = orig_frontend


@pytest.mark.asyncio
async def test_sec06_misc_get_health_returns_canonical_env():
    from routers.misc import get_health

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        settings.ENV = "test"
        settings.ENVIRONMENT = ""
        res = await get_health()
        assert res["environment"] == "test"

        # Verify normalization without touching database safety check (keeps settings.ENV='test' via DB mock)
        settings.ENV = "dev"
        settings.ENVIRONMENT = ""
        assert settings.canonical_env == "development"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment


@pytest.mark.asyncio
async def test_sec06_misc_get_health_normalizes_prod_and_dev_with_mock_db():
    from unittest.mock import AsyncMock, MagicMock, patch
    from routers.misc import get_health

    fake_db = MagicMock()
    fake_db.name = "interview_ai_test"
    fake_db.command = AsyncMock(return_value={"ok": 1})

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        with patch("routers.misc.get_database", return_value=fake_db):
            settings.ENV = "development"
            settings.ENVIRONMENT = "prod"
            assert (await get_health())["environment"] == "production"

            settings.ENV = "dev"
            settings.ENVIRONMENT = ""
            assert (await get_health())["environment"] == "development"

            settings.ENV = "development"
            settings.ENVIRONMENT = "staging"
            assert (await get_health())["environment"] == "staging"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment


def test_sec06_execution_sandbox_is_production_mode_honors_canonical_and_env_override(monkeypatch):
    from services_py.execution_sandbox import is_production_mode

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        monkeypatch.delenv("ENV", raising=False)
        monkeypatch.delenv("ENVIRONMENT", raising=False)

        settings.ENV = "test"
        settings.ENVIRONMENT = ""
        assert is_production_mode() is False

        settings.ENV = "development"
        settings.ENVIRONMENT = "production"
        assert is_production_mode() is True

        settings.ENV = "prod"
        settings.ENVIRONMENT = ""
        assert is_production_mode() is True

        # os.environ override compatibility (matches test_stage8_4_6_production_isolation)
        settings.ENV = "test"
        settings.ENVIRONMENT = ""
        monkeypatch.setenv("ENVIRONMENT", "production")
        assert is_production_mode() is True

        monkeypatch.setenv("ENVIRONMENT", "prod")
        assert is_production_mode() is True

        monkeypatch.delenv("ENVIRONMENT", raising=False)
        monkeypatch.setenv("ENV", "prod")
        assert is_production_mode() is True

        monkeypatch.setenv("ENV", "test")
        assert is_production_mode() is False
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment


# =============================================================================
# SEC-01 & SEC-03: Authoritative Coding Pipeline, Bounds, Auth & Rate Limits
# =============================================================================


@pytest.fixture
def sec01_user_and_problem():
    from bson import ObjectId
    from pymongo import MongoClient
    from core.security import create_access_token

    mongo = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    db = mongo["interview_ai_test"]
    uid = str(ObjectId())
    pid = str(ObjectId())

    db["users"].insert_one({
        "_id": ObjectId(uid),
        "name": "Phase1 Hardening User",
        "email": f"phase1_sec01_{uid}@interviewpilot.test",
        "status": "active",
        "tokenVersion": 0,
    })
    db["questions"].insert_one({
        "_id": ObjectId(pid),
        "title": "Phase1 Test Problem",
        "type": "coding",
        "topics": ["Arrays"],
        "testCases": [
            {"input": "1 2", "expectedOutput": "3", "isHidden": False},
            {"input": "4 5", "expectedOutput": "9", "isHidden": True},
        ],
    })
    token = create_access_token({"id": uid, "email": f"phase1_sec01_{uid}@interviewpilot.test", "tokenVersion": 0})
    headers = {"Authorization": f"Bearer {token}"}
    try:
        yield {"user_id": uid, "problem_id": pid, "headers": headers, "token": token, "db": db}
    finally:
        db["submissions"].delete_many({"userId": uid})
        db["submission_claims"].delete_many({"userId": uid})
        db["mistakes"].delete_many({"userId": uid})
        db["mistake_effects"].delete_many({"userId": uid})
        db["questions"].delete_one({"_id": ObjectId(pid)})
        db["users"].delete_one({"_id": ObjectId(uid)})
        mongo.close()


def test_sec01_rejects_client_supplied_status_on_submit_routes(sec01_user_and_problem):
    with TestClient(app) as client:
        for route in ("/api/coding/submit", "/api/coding/submissions"):
            res = client.post(
                route,
                json={
                    "problemId": sec01_user_and_problem["problem_id"],
                    "code": "print(3)",
                    "language": "python",
                    "status": "Accepted",
                    "topic": "Arrays",
                },
                headers=sec01_user_and_problem["headers"],
            )
            assert res.status_code == 400, f"Expected 400 on {route}, got {res.status_code}: {res.text}"
            assert "forbidden" in res.json().get("detail", "").lower()


def test_sec01_input_size_boundaries_and_language_allowlist():
    from services_py.coding_service import validate_coding_payload

    # 64 KB code boundary
    ok_code = "a" * 65536
    assert validate_coding_payload({"code": ok_code, "language": "python"})["language"] == "python"
    with pytest.raises(ValueError, match="64 KB"):
        validate_coding_payload({"code": "a" * 65537, "language": "python"})

    # 16 KB stdin boundary
    ok_stdin = "x" * 16384
    assert validate_coding_payload({"code": "print(1)", "stdin": ok_stdin})["stdin"] == ok_stdin
    with pytest.raises(ValueError, match="16 KB"):
        validate_coding_payload({"code": "print(1)", "stdin": "x" * 16385})

    # Allowed language names & Judge0 IDs
    expected = {
        "python": 71,
        "javascript": 63,
        "typescript": 74,
        "java": 62,
        "cpp": 54,
        "c": 50,
    }
    for name, lid in expected.items():
        norm_name = validate_coding_payload({"code": "print(1)", "language": name})
        assert norm_name["language"] == name and norm_name["languageId"] == lid
        norm_id = validate_coding_payload({"code": "print(1)", "languageId": lid})
        assert norm_id["language"] == name and norm_id["languageId"] == lid
        norm_both = validate_coding_payload({"code": "print(1)", "language": name, "languageId": lid})
        assert norm_both["language"] == name

    # Disallowed / mismatched languages rejected
    for bad in (
        {"code": "print(1)", "language": "ruby"},
        {"code": "print(1)", "languageId": 999},
        {"code": "print(1)", "languageId": True},
        {"code": "print(1)", "language": "python", "languageId": 63},
    ):
        with pytest.raises(ValueError):
            validate_coding_payload(bad)


@pytest.mark.asyncio
async def test_sec01_judge0_resource_limits_and_production_mock_guard(monkeypatch):
    from unittest.mock import AsyncMock, MagicMock, patch
    from services_py.judge0_service import Judge0Service

    svc = Judge0Service()
    svc.base_url = "https://judge0.example.test"
    svc.api_key = "test-key-value"

    captured = {}

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "token": "tok_123",
        "stdout": "Mw==\n",
        "stderr": None,
        "compile_output": None,
        "time": "0.01",
        "memory": 1024,
        "status": {"id": 3, "description": "Accepted"},
    }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            captured["url"] = url
            captured["json"] = json
            return fake_resp

    monkeypatch.delenv("MOCK_JUDGE0", raising=False)
    with patch("services_py.judge0_service.httpx.AsyncClient", _FakeClient):
        res = await svc.execute("print(3)", "python", "1 2")
        assert res["status"] == "Accepted"
        assert captured["json"]["cpu_time_limit"] == 5.0
        assert captured["json"]["wall_time_limit"] == 10.0
        assert captured["json"]["memory_limit"] == 256000

    # MOCK_JUDGE0=true MUST be ignored when canonical_env == "production"
    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        settings.ENV = "production"
        settings.ENVIRONMENT = ""
        svc_unconf = Judge0Service()
        svc_unconf.base_url = ""
        monkeypatch.setenv("MOCK_JUDGE0", "true")
        prod_res = await svc_unconf.execute("print(3)", "python", "1 2")
        assert prod_res["provider"] != "Judge0-Mock"
        assert prod_res["status"] == "Execution Unavailable"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment

    # Disallowed numeric language ID rejected at Judge0Service level
    with pytest.raises(ValueError, match="Unsupported language ID"):
        svc.resolve_language_id(999)


@pytest.mark.asyncio
async def test_sec01_idempotency_and_concurrent_submit_claims(sec01_user_and_problem):
    import asyncio
    from unittest.mock import patch
    from services_py.coding_service import coding_service
    from services_py.judge0_service import judge0_service

    uid = sec01_user_and_problem["user_id"]
    pid = sec01_user_and_problem["problem_id"]
    db = sec01_user_and_problem["db"]

    call_count = 0

    async def slow_mock_exec(source_code, language, stdin):
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.05)
        expected = "3" if stdin == "1 2" else "9"
        return {
            "status": "Accepted",
            "stdout": f"{expected}\n",
            "stderr": None,
            "time": "0.01",
            "memory": 512,
        }

    # Sequential double submit with same idempotencyKey
    key_seq = f"seq_{uid}"
    with patch.object(judge0_service, "execute", side_effect=slow_mock_exec):
        r1 = await coding_service.submit_code(uid, {"problemId": pid, "code": "print(1)", "language": "python", "idempotencyKey": key_seq})
        calls_after_first = call_count
        r2 = await coding_service.submit_code(uid, {"problemId": pid, "code": "print(1)", "language": "python", "idempotencyKey": key_seq})
        assert r1["status"] == "Accepted"
        assert r2["isIdempotentReplay"] is True
        assert call_count == calls_after_first
        assert db["submissions"].count_documents({"userId": uid, "idempotencyKey": key_seq}) == 1

    # Concurrent parallel submit_code calls with same idempotencyKey
    key_par = f"par_{uid}"
    with patch.object(judge0_service, "execute", side_effect=slow_mock_exec):
        results = await asyncio.gather(
            coding_service.submit_code(uid, {"problemId": pid, "code": "print(1)", "language": "python", "idempotencyKey": key_par}),
            coding_service.submit_code(uid, {"problemId": pid, "code": "print(1)", "language": "python", "idempotencyKey": key_par}),
            coding_service.submit_code(uid, {"problemId": pid, "code": "print(1)", "language": "python", "idempotencyKey": key_par}),
        )
    assert all(r["status"] == "Accepted" for r in results)
    assert db["submissions"].count_documents({"userId": uid, "idempotencyKey": key_par}) == 1


def test_sec03_unauthenticated_401_and_empty_message_and_chat_ownership(sec01_user_and_problem):
    from bson import ObjectId
    from core.security import create_access_token
    from services_py.ai_teacher import AITeacherService

    AITeacherService.clear_pending_chats()
    db = sec01_user_and_problem["db"]
    other_uid = str(ObjectId())
    db["users"].insert_one({
        "_id": ObjectId(other_uid),
        "name": "Other User",
        "email": f"other_{other_uid}@interviewpilot.test",
        "status": "active",
        "tokenVersion": 0,
    })
    other_token = create_access_token({"id": other_uid, "tokenVersion": 0})
    other_headers = {"Authorization": f"Bearer {other_token}"}

    try:
        with TestClient(app) as client:
            # Unauthenticated 401 across all protected AI/coding endpoints
            assert client.post("/api/learning/ai-teacher/ask", json={"currentMessage": "hi"}).status_code == 401
            assert client.post("/api/learning/teacher/chat", json={"currentMessage": "hi"}).status_code == 401
            assert client.get("/api/learning/teacher/status/some-id").status_code == 401
            assert client.get("/api/learning/teacher/chat/some-id").status_code == 401
            assert client.get("/api/learning/ai-teacher/ask/some-id").status_code == 401
            assert client.post("/api/company/mentor-chat", json={"currentMessage": "hi"}).status_code == 401
            assert client.post("/api/coding/execute", json={"code": "print(1)", "language": "python"}).status_code == 401
            assert client.post("/api/coding/hint", json={"problemId": "x"}).status_code == 401

            # Authenticated empty / whitespace / null currentMessage -> 400
            for bad_msg in ("", "   ", None):
                for route in ("/api/learning/ai-teacher/ask", "/api/learning/teacher/chat"):
                    r = client.post(route, json={"currentMessage": bad_msg}, headers=sec01_user_and_problem["headers"])
                    assert r.status_code == 400

            # Chat ownership scoping: owner gets 200, different user gets 404
            chat_id = "sec03_owned_chat_1"
            AITeacherService.record_pending_chat(
                chat_id,
                {"chatId": chat_id, "status": "ready", "reply": "private reply"},
                owner_id=sec01_user_and_problem["user_id"],
            )
            owner_res = client.get(f"/api/learning/teacher/status/{chat_id}", headers=sec01_user_and_problem["headers"])
            assert owner_res.status_code == 200
            other_res = client.get(f"/api/learning/teacher/status/{chat_id}", headers=other_headers)
            assert other_res.status_code == 404
    finally:
        AITeacherService.clear_pending_chats()
        db["users"].delete_one({"_id": ObjectId(other_uid)})


def test_sec03_rate_limiter_45_rpm_boundary_and_alias_normalization():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient as LocalTestClient
    from core.rate_limiter import RateLimiterMiddleware

    mini = FastAPI()
    mini.add_middleware(RateLimiterMiddleware)

    @mini.post("/api/coding/hint")
    async def _hint():
        return {"ok": True}

    @mini.post("/api/company/mentor-chat")
    async def _mentor():
        return {"ok": True}

    @mini.post("/api/interviews/generate")
    async def _int_gen():
        return {"ok": True}

    @mini.post("/api/assessments/start")
    async def _asmt_plural():
        return {"ok": True}

    @mini.post("/api/assessment/start")
    async def _asmt_singular():
        return {"ok": True}

    c = LocalTestClient(mini)
    for route in (
        "/api/coding/hint",
        "/api/company/mentor-chat",
        "/api/interviews/generate",
        "/api/assessments/start",
        "/api/assessment/start",
    ):
        RateLimiterMiddleware.clear_requests()
        for i in range(45):
            assert c.post(route).status_code == 200, f"Expected 200 on request {i+1} to {route}"
        assert c.post(route).status_code == 429, f"Expected 429 on request 46 to {route}"

    RateLimiterMiddleware.clear_requests()


def test_sec03_global_ai_tutor_chatbot_remains_unmounted():
    repo_root = BACKEND_DIR.parent
    for rel in ("frontend/src/App.jsx", "frontend/src/layouts/GlobalLayout.jsx"):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert "GlobalAITutor" not in text, f"GlobalAITutor must remain removed from {rel}"


# =============================================================================
# SEC-04 Integration: Trusted-Proxy Enforcement & $regex Escaping / Bounds
# =============================================================================


def test_sec04_rate_limiter_and_oauth_ignore_spoofed_headers_from_untrusted_peer(monkeypatch):
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient as LocalTestClient
    from core.rate_limiter import RateLimiterMiddleware
    from core import oauth_security

    orig_trust = settings.TRUST_PROXY_HEADERS
    orig_ips = settings.TRUSTED_PROXY_IPS
    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
        monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)
        settings.TRUST_PROXY_HEADERS = True
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/24"
        settings.ENV = "development"
        settings.ENVIRONMENT = ""

        # Untrusted peer spoofing X-Forwarded-Proto: https -> still False (http)
        spoof_req = _make_mock_request(
            client_host="203.0.113.9",
            headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "evil.example.com", "Host": "localhost:5000"},
            scheme="http",
            hostname="localhost",
        )
        assert oauth_security.is_secure_cookie_required(spoof_req) is False

        # Trusted peer inside 10.0.0.0/24 -> honors X-Forwarded-Proto: https
        trusted_req = _make_mock_request(
            client_host="10.0.0.7",
            headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "app.interviewpilot.ai"},
            scheme="http",
            hostname="internal",
        )
        assert oauth_security.is_secure_cookie_required(trusted_req) is True

        # Adjacent peer 10.0.1.1 -> rejected as untrusted
        adj_req = _make_mock_request(
            client_host="10.0.1.1",
            headers={"X-Forwarded-Proto": "https"},
            scheme="http",
            hostname="localhost",
        )
        assert oauth_security.is_secure_cookie_required(adj_req) is False

        # RateLimiterMiddleware ignores spoofed X-Forwarded-For from untrusted testclient peer
        mini = FastAPI()
        mini.add_middleware(RateLimiterMiddleware)

        @mini.post("/api/auth/forgot-password")
        async def _fp(request: Request):
            return {"ip": RateLimiterMiddleware._instance.get_client_ip(request)}

        RateLimiterMiddleware.clear_requests()
        c = LocalTestClient(mini)
        for i in range(30):
            r = c.post("/api/auth/forgot-password", headers={"X-Forwarded-For": f"198.51.100.{i + 1}"})
            assert r.status_code == 200
            assert r.json()["ip"] == "testclient"
        assert c.post("/api/auth/forgot-password", headers={"X-Forwarded-For": "198.51.100.250"}).status_code == 429
        RateLimiterMiddleware.clear_requests()
    finally:
        settings.TRUST_PROXY_HEADERS = orig_trust
        settings.TRUSTED_PROXY_IPS = orig_ips
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment


def test_sec04_forgot_password_uses_trusted_proxy_ip(monkeypatch):
    from routers.auth import get_frontend_base_url
    from core.proxy_utils import get_client_ip

    orig_trust = settings.TRUST_PROXY_HEADERS
    orig_ips = settings.TRUSTED_PROXY_IPS
    try:
        monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
        monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)
        settings.TRUST_PROXY_HEADERS = True
        settings.TRUSTED_PROXY_IPS = "10.0.0.0/24"

        req_trusted = _make_mock_request("10.0.0.5", {"X-Forwarded-For": "203.0.113.42, 10.0.0.2"})
        assert get_client_ip(req_trusted) == "203.0.113.42"
        req_untrusted = _make_mock_request("198.51.100.8", {"X-Forwarded-For": "203.0.113.42"})
        assert get_client_ip(req_untrusted) == "198.51.100.8"

        # Route smoke check verifying /api/auth/forgot-password stays functional
        with TestClient(app) as client:
            res = client.post(
                "/api/auth/forgot-password",
                json={"email": "nonexistent_sec04_check@interviewpilot.io"},
                headers={"X-Forwarded-For": "198.51.100.123"},
            )
            assert res.status_code == 200
            assert res.json()["success"] is True
        assert get_frontend_base_url()
    finally:
        settings.TRUST_PROXY_HEADERS = orig_trust
        settings.TRUSTED_PROXY_IPS = orig_ips


def test_sec04_regex_escaping_and_100_char_bounds(sec01_user_and_problem):
    # Metacharacters (including regex quantifiers & UTF-8) safely accepted up to 100 chars
    meta_100 = ".*+?^$[](){}|é" + ("a" * (100 - 14))
    assert len(meta_100) == 100
    too_long_101 = "a" * 101

    with TestClient(app) as client:
        # 1. /api/knowledge/search
        r_ok = client.get("/api/knowledge/search", params={"q": meta_100})
        assert r_ok.status_code == 200
        assert r_ok.json()["success"] is True

        r_bad = client.get("/api/knowledge/search", params={"q": too_long_101})
        assert r_bad.status_code == 400

        # 2. /api/exam-patterns/similar-question/{topic_id}
        r_sim_ok = client.get("/api/exam-patterns/similar-question/" + ("a" * 100))
        assert r_sim_ok.status_code == 200

        r_sim_meta = client.get("/api/exam-patterns/similar-question/(a+)+$")
        assert r_sim_meta.status_code == 200

        r_sim_bad = client.get("/api/exam-patterns/similar-question/" + too_long_101)
        assert r_sim_bad.status_code == 400

        # 3. /api/projects?status=...
        r_proj_ok = client.get(
            "/api/projects",
            params={"status": meta_100},
            headers=sec01_user_and_problem["headers"],
        )
        assert r_proj_ok.status_code == 200

        r_proj_bad = client.get(
            "/api/projects",
            params={"status": too_long_101},
            headers=sec01_user_and_problem["headers"],
        )
        assert r_proj_bad.status_code == 400


# =============================================================================
# SEC-05 Integration: Gemini Header Auth & Service/Handler Secret Redaction
# =============================================================================


@pytest.mark.asyncio
async def test_sec05_gemini_provider_and_llm_judge_use_header_auth_not_url_key(monkeypatch):
    from unittest.mock import MagicMock, patch
    from services_py.ai_provider import GeminiProvider
    from services_py.llm_judge_service import LLMJudgeService, quota_manager

    fake_key = "AIzaSyFakeHeaderOnlyKeyValue1234567890"
    monkeypatch.setattr(GeminiProvider, "get_api_key", lambda self: fake_key)

    recorded_calls = []

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "hello world"}]}}],
        "modelVersion": "gemini-test-model",
    }

    class _CaptureClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            recorded_calls.append({"url": url, "headers": dict(headers or {})})
            return fake_resp

    # 1. GeminiProvider.generate
    gp = GeminiProvider()
    with patch("services_py.ai_provider.httpx.AsyncClient", _CaptureClient):
        out = await gp.generate("Say hi")
        assert out["text"] == "hello world"
    assert len(recorded_calls) >= 1
    assert "?key=" not in recorded_calls[0]["url"]
    assert fake_key not in recorded_calls[0]["url"]
    assert recorded_calls[0]["headers"]["x-goog-api-key"] == fake_key

    # 2. LLMJudgeService.evaluate_round (with schema-valid mock JSON response)
    recorded_calls.clear()
    fake_judge_json = (
        '{"evaluation_status": "success", "round_type": "technical", '
        '"overall_score": 78, "performance_level": "Level 3 (Competent)", '
        '"dimension_scores": ['
        '{"name": "technical_accuracy", "score": 32, "max_score": 40, "evidence": ["O(1) average lookup"], "explanation": "Solid"},'
        '{"name": "completeness", "score": 26, "max_score": 35, "evidence": ["collision chaining"], "explanation": "Clear"},'
        '{"name": "clarity", "score": 20, "max_score": 25, "evidence": ["load factor 0.75"], "explanation": "Concise"}'
        '], "technical_correctness": "sound", "positive_evidence": ["Clear"], '
        '"missing_evidence": ["Depth"], "factual_concerns": [], '
        '"reasoning_summary": "Accurate overview of hash map lookup and resizing.", '
        '"evaluation_confidence": 0.9, "needs_human_review": false}'
    )
    fake_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": fake_judge_json}]}}],
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 50},
        "modelVersion": "gemini-judge-test",
    }

    async def _noop_acquire():
        return None

    monkeypatch.delenv("MOCK_LLM_JUDGE", raising=False)
    judge = LLMJudgeService()
    with patch("services_py.llm_judge_service.httpx.AsyncClient", _CaptureClient), \
         patch.object(quota_manager, "acquire", _noop_acquire):
        ev = await judge.evaluate_round(
            round_type="technical_oral",
            answer="Hash maps give O(1) average lookup via hashing keys to buckets with collision chaining, handling resizing cleanly when load factor exceeds 0.75.",
            follow_up="Time complexity is O(1) average and O(n) worst case with linear probing or chaining.",
            context={"role": "SWE"},
        )
    assert len(recorded_calls) == 1
    assert "?key=" not in recorded_calls[0]["url"]
    assert fake_key not in recorded_calls[0]["url"]
    assert recorded_calls[0]["headers"]["x-goog-api-key"] == fake_key
    assert ev.evaluation_status in ("success", "fallback")


@pytest.mark.asyncio
async def test_sec05_llm_judge_short_key_fails_closed_without_http(monkeypatch):
    from unittest.mock import patch
    from services_py.ai_provider import GeminiProvider
    from services_py.llm_judge_service import LLMJudgeService

    monkeypatch.delenv("MOCK_LLM_JUDGE", raising=False)
    for bad_key in ("", None, "short"):
        monkeypatch.setattr(GeminiProvider, "get_api_key", lambda self, k=bad_key: k)
        called = False

        class _NeverClient:
            def __init__(self, *a, **kw):
                nonlocal called
                called = True

        judge = LLMJudgeService()
        with patch("services_py.llm_judge_service.httpx.AsyncClient", _NeverClient):
            ev = await judge.evaluate_round(
                round_type="technical_oral",
                answer="Binary search repeatedly halves a sorted array achieving logarithmic runtime complexity and requiring a monotonic search space.",
                follow_up="Space complexity is O(1) iteratively or O(log n) recursively.",
                context={"role": "SWE"},
            )
        assert called is False
        assert ev.evaluation_status == "fallback"


@pytest.mark.asyncio
async def test_sec05_judge0_and_global_exception_handler_scrub_secrets(monkeypatch):
    import asyncio
    from unittest.mock import MagicMock, patch
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    from services_py.judge0_service import Judge0Service
    from core.secret_redaction import redact_secrets

    secret_token = "AIzaSyLeakedJudge0ErrorSecret123456789"
    svc = Judge0Service()
    svc.base_url = "https://judge0.example.test"
    svc.api_key = "rapid_secret_val_999"

    bad_resp = MagicMock()
    bad_resp.status_code = 500
    bad_resp.text = f"Failure with x-rapidapi-key: rapid_secret_val_999 and {secret_token}"

    class _FailClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            return bad_resp

    monkeypatch.delenv("MOCK_JUDGE0", raising=False)
    with patch("services_py.judge0_service.httpx.AsyncClient", _FailClient):
        with pytest.raises(RuntimeError) as exc_info:
            await svc.execute("print(1)", "python", "")
    assert "rapid_secret_val_999" not in str(exc_info.value)
    assert secret_token not in str(exc_info.value)

    # Concurrent scrubbing check through main.global_exception_handler (non-prod)
    from main import global_exception_handler

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    try:
        settings.ENV = "development"
        settings.ENVIRONMENT = ""
        req = _make_mock_request("127.0.0.1", {}, scheme="http", hostname="localhost")
        req.method = "GET"
        req.url.path = "/api/test-boom"
        responses = await asyncio.gather(
            *[
                global_exception_handler(
                    req,
                    RuntimeError(f"boom {i} Bearer jwt_secret_{i} GOCSPX-secretVal{i} {secret_token}"),
                )
                for i in range(5)
            ]
        )
        for i, resp in enumerate(responses):
            assert isinstance(resp, JSONResponse)
            body = resp.body.decode("utf-8")
            assert f"jwt_secret_{i}" not in body
            assert f"GOCSPX-secretVal{i}" not in body
            assert secret_token not in body
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment

    assert redact_secrets(None) == ""


# ---------------------------------------------------------------------------
# SEC-02: Stateful JWT revocation on POST /api/auth/logout
# ---------------------------------------------------------------------------

def _create_sec02_user():
    import os
    from bson import ObjectId
    from pymongo import MongoClient
    from core.security import hash_password
    from core.database import validate_database_safety

    uri = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017/interview_ai_test")
    db_name = os.environ.get("DB_NAME", "interview_ai_test")
    validate_database_safety(target_db_name=db_name, mongo_uri=uri)
    assert db_name == "interview_ai_test", f"Refusing non-test DB: {db_name}"
    mongo = MongoClient(uri)
    db = mongo[db_name]
    uid = str(ObjectId())
    email = f"phase1_sec02_{uid}@interviewpilot.io"
    password = "StrongTestPassword!123"
    db["users"].insert_one({
        "_id": ObjectId(uid),
        "name": "SEC-02 Test User",
        "email": email,
        "password": hash_password(password),
        "role": "student",
        "isActive": True,
        "tokenVersion": 0,
    })
    return mongo, db, uid, email, password


def test_sec02_logout_requires_auth():
    with TestClient(app) as client:
        res = client.post("/api/auth/logout")
        assert res.status_code == 401
        res_bad = client.post(
            "/api/auth/logout",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
        )
        assert res_bad.status_code == 401


def test_sec02_logout_increments_token_version_and_revokes_prior_jwt():
    from bson import ObjectId

    mongo, db, uid, email, password = _create_sec02_user()
    try:
        with TestClient(app) as client:
            login_res = client.post(
                "/api/auth/login",
                json={"email": email, "password": password},
            )
            assert login_res.status_code == 200, login_res.text
            old_token = login_res.json()["data"]["token"]
            old_headers = {"Authorization": f"Bearer {old_token}"}

            # Prior token works before logout
            assert client.get("/api/auth/profile", headers=old_headers).status_code == 200
            assert client.get("/api/profile", headers=old_headers).status_code == 200

            # Logout succeeds and increments tokenVersion
            logout_res = client.post("/api/auth/logout", headers=old_headers)
            assert logout_res.status_code == 200, logout_res.text
            assert logout_res.json() == {
                "success": True,
                "message": "Logged out successfully",
            }
            user_doc = db["users"].find_one({"_id": ObjectId(uid)})
            assert user_doc["tokenVersion"] == 1

            # Old JWT is immediately rejected across protected routes and repeat logout
            assert client.get("/api/auth/profile", headers=old_headers).status_code == 401
            assert client.get("/api/profile", headers=old_headers).status_code == 401
            assert client.post("/api/auth/logout", headers=old_headers).status_code == 401

            # Fresh login issues a new token with tokenVersion=1 that succeeds
            relogin_res = client.post(
                "/api/auth/login",
                json={"email": email, "password": password},
            )
            assert relogin_res.status_code == 200, relogin_res.text
            new_token = relogin_res.json()["data"]["token"]
            new_headers = {"Authorization": f"Bearer {new_token}"}
            assert client.get("/api/auth/profile", headers=new_headers).status_code == 200
            assert client.get("/api/profile", headers=new_headers).status_code == 200
            # Old token remains rejected
            assert client.get("/api/auth/profile", headers=old_headers).status_code == 401
    finally:
        db["users"].delete_one({"_id": ObjectId(uid)})
        mongo.close()


@pytest.mark.asyncio
async def test_sec02_concurrent_logout_and_protected_requests():
    import asyncio
    from bson import ObjectId
    from httpx import AsyncClient, ASGITransport

    mongo, db, uid, email, password = _create_sec02_user()
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            login_res = await client.post(
                "/api/auth/login",
                json={"email": email, "password": password},
            )
            assert login_res.status_code == 200, login_res.text
            old_token = login_res.json()["data"]["token"]
            old_headers = {"Authorization": f"Bearer {old_token}"}

            results = await asyncio.gather(
                client.post("/api/auth/logout", headers=old_headers),
                client.get("/api/auth/profile", headers=old_headers),
                client.get("/api/profile", headers=old_headers),
            )
            assert results[0].status_code == 200
            assert all(r.status_code in (200, 401) for r in results[1:])

            # Every request evaluated after logout completes must return 401
            post_logout_profile = await client.get("/api/auth/profile", headers=old_headers)
            post_logout_api_profile = await client.get("/api/profile", headers=old_headers)
            assert post_logout_profile.status_code == 401
            assert post_logout_api_profile.status_code == 401
            assert db["users"].find_one({"_id": ObjectId(uid)})["tokenVersion"] == 1
    finally:
        db["users"].delete_one({"_id": ObjectId(uid)})
        mongo.close()
