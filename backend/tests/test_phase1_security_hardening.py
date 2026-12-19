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
