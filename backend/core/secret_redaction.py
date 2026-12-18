"""Shared secret and credential redaction utilities for logs and error envelopes.

Security invariants (SEC-05 / D-12):
- Scrubs API keys, OAuth secrets, JWTs, Bearer tokens, sensitive query parameters,
  sensitive header/assignment key-value pairs, and literal runtime secret values.
- Handles None and empty values safely by returning "".
"""

import os
import re
from typing import Any, List

from core.config import settings

_RUNTIME_SECRET_KEYS = (
    "GEMINI_API_KEY",
    "JUDGE0_API_KEY",
    "GOOGLE_CLIENT_SECRET",
    "JWT_SECRET",
    "SMTP_PASS",
)

_QUERY_PARAM_PATTERN = re.compile(
    r"([?&](?:key|apiKey|api_key|token|code|ticket|state|secret|password|auth)=)[^&\s\"'<>]+",
    re.IGNORECASE,
)
_BEARER_PATTERN = re.compile(
    r"(Bearer\s+)[A-Za-z0-9._\-+/=]+",
    re.IGNORECASE,
)
_HEADER_OR_ASSIGNMENT_PATTERN = re.compile(
    r"((?:x-goog-api-key|x-rapidapi-key|x-auth-token|api_?key|gemini_api_key|judge0_api_key|"
    r"client_secret|jwt_secret|token|secret|password|auth)[\"']?\s*[:=]\s*[\"']?)[^\s\"'&,;}\]]+",
    re.IGNORECASE,
)
_GOOGLE_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")
_GOOGLE_OAUTH_SECRET_PATTERN = re.compile(r"GOCSPX-[0-9A-Za-z\-_]+")
_JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


def _collect_runtime_secrets() -> List[str]:
    values = set()
    for key in _RUNTIME_SECRET_KEYS:
        s_val = getattr(settings, key, None)
        if isinstance(s_val, str) and len(s_val.strip()) >= 6:
            values.add(s_val.strip())
        e_val = os.environ.get(key)
        if isinstance(e_val, str) and len(e_val.strip()) >= 6:
            values.add(e_val.strip())
    return sorted(values, key=len, reverse=True)


def sanitize_error_message(msg: Any) -> str:
    """Scrub secrets, tokens, API keys, and sensitive assignments from error text."""
    if msg is None:
        return ""
    sanitized = str(msg)
    if not sanitized:
        return ""

    # 1. Scrub exact literal runtime secret values first (longest-first)
    for secret_val in _collect_runtime_secrets():
        if secret_val in sanitized:
            sanitized = sanitized.replace(secret_val, "[REDACTED_SECRET]")

    # 2. Scrub structured URL query parameters, Bearer headers, and assignments
    sanitized = _QUERY_PARAM_PATTERN.sub(r"\1[REDACTED]", sanitized)
    sanitized = _BEARER_PATTERN.sub(r"\1[REDACTED]", sanitized)
    sanitized = _HEADER_OR_ASSIGNMENT_PATTERN.sub(r"\1[REDACTED]", sanitized)

    # 3. Scrub recognizable token/key shapes even when unlabeled
    sanitized = _GOOGLE_API_KEY_PATTERN.sub("[REDACTED_API_KEY]", sanitized)
    sanitized = _GOOGLE_OAUTH_SECRET_PATTERN.sub("[REDACTED_OAUTH_SECRET]", sanitized)
    sanitized = _JWT_PATTERN.sub("[REDACTED_JWT]", sanitized)

    return sanitized


def redact_secrets(msg: Any) -> str:
    """Alias for sanitize_error_message."""
    return sanitize_error_message(msg)
