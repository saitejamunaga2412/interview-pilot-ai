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
