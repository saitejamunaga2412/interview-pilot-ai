import asyncio
import base64
import logging
import httpx
from typing import Dict, Any, Optional
from core.config import settings
from core.secret_redaction import redact_secrets

logger = logging.getLogger("uvicorn.error")

def _b64_encode(val: str) -> str:
    return base64.b64encode((val or "").encode("utf-8")).decode("ascii")

def _b64_decode(val: Optional[str]) -> Optional[str]:
    if not val:
        return val
    try:
        return base64.b64decode(val).decode("utf-8", errors="replace")
    except Exception:
        return val

MAX_CODE_BYTES = 64 * 1024  # 65536 UTF-8 bytes
MAX_STDIN_BYTES = 16 * 1024  # 16384 UTF-8 bytes

ALLOWED_LANGUAGE_IDS = {71, 63, 74, 62, 54, 50}

LANGUAGE_MAP = {
    "python": 71,
    "python3": 71,
    "py": 71,
    "javascript": 63,
    "js": 63,
    "nodejs": 63,
    "java": 62,
    "cpp": 54,
    "c++": 54,
    "c": 50,
    "typescript": 74,
    "ts": 74
}

class Judge0Service:
    def __init__(self):
        self.base_url = (settings.JUDGE0_URL or "").strip().rstrip("/")
        self.api_key = (settings.JUDGE0_API_KEY or "").strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.base_url.startswith("http"))

    def resolve_language_id(self, lang: Any) -> int:
        if isinstance(lang, bool):
            raise ValueError(f"Unsupported language: '{lang}'. Supported: python, javascript, java, cpp, c, typescript.")
        if isinstance(lang, int):
            if lang in ALLOWED_LANGUAGE_IDS:
                return lang
            raise ValueError(f"Unsupported language ID: '{lang}'. Allowed IDs: {sorted(ALLOWED_LANGUAGE_IDS)}.")
        if isinstance(lang, str):
            try:
                parsed = int(lang.strip())
                if parsed in ALLOWED_LANGUAGE_IDS:
                    return parsed
                raise ValueError(f"Unsupported language ID: '{lang}'. Allowed IDs: {sorted(ALLOWED_LANGUAGE_IDS)}.")
            except ValueError as err:
                if "Unsupported language ID" in str(err):
                    raise
            normalized = lang.strip().lower()
            if normalized in LANGUAGE_MAP:
                return LANGUAGE_MAP[normalized]
        raise ValueError(f"Unsupported language: '{lang}'. Supported: python, javascript, java, cpp, c, typescript.")

    def get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-RapidAPI-Key"] = self.api_key
            try:
                from urllib.parse import urlparse
                host = urlparse(self.base_url).netloc
                headers["X-RapidAPI-Host"] = host
            except Exception:
                headers["X-Auth-Token"] = self.api_key
        return headers

    async def poll_submission(self, client: httpx.AsyncClient, token: str, max_attempts: int = 15, delay: float = 1.0) -> Dict[str, Any]:
        for _ in range(max_attempts):
            await asyncio.sleep(delay)
            try:
                url = f"{self.base_url}/submissions/{token}?base64_encoded=true"
                resp = await client.get(url, headers=self.get_headers(), timeout=10.0)
                if resp.status_code == 200:
                    data = resp.json()
                    status_id = data.get("status", {}).get("id", 0)
                    # 1: In Queue, 2: Processing
                    if status_id not in (1, 2):
                        return data
            except Exception as e:
                logger.warning(f"[Judge0] Polling warning: {redact_secrets(e)}")

        return {
            "status": {"id": 5, "description": "Time Limit Exceeded"},
            "stderr": "Time Limit Exceeded (Judge0 queue timeout)",
            "time": "> 10.0",
            "memory": 0
        }

    async def execute(self, source_code: str, language: str, stdin: str = "") -> Dict[str, Any]:
        if not isinstance(source_code, str) or not source_code.strip():
            raise ValueError("Source code is required.")
        if len(source_code.encode("utf-8")) > MAX_CODE_BYTES:
            raise ValueError("Source code exceeds maximum allowed size of 64 KB.")
        stdin_str = stdin or ""
        if not isinstance(stdin_str, str):
            raise ValueError("Standard input (stdin) must be a string.")
        if len(stdin_str.encode("utf-8")) > MAX_STDIN_BYTES:
            raise ValueError("Standard input (stdin) exceeds maximum allowed size of 16 KB.")

        lang_id = self.resolve_language_id(language)

        import os
        mock_requested = os.environ.get("MOCK_JUDGE0", "").lower() in ("true", "1")
        if mock_requested and settings.canonical_env == "production":
            logger.error("[Judge0 Security] MOCK_JUDGE0=true ignored because canonical_env is 'production'.")
        if mock_requested and settings.canonical_env != "production":
            clean_stdin = (stdin or "").strip()
            mock_map = {
                "3 2 1 5 1 3 2": "9",
                "3\n2 1 5 1 3 2": "9",
                "2 2 3 4 1 5": "7",
                "2\n2 3 4 1 5": "7",
                "1 10 20 30": "30",
                "4 1 2 3 4": "10",
                "1 2 3 1": "2",
                "1 2 1 3 5 6 4": "5"
            }
            is_fail = "wrong" in source_code.lower() or "fail" in source_code.lower()
            if is_fail:
                return {
                    "provider": "Judge0-Mock",
                    "submissionToken": "mock_fail_token",
                    "stdout": "999999\n",
                    "stderr": "AssertionError: simulated failure",
                    "compile_output": None,
                    "time": "0.02",
                    "memory": 1024,
                    "status": "Wrong Answer",
                    "statusId": 4
                }
            expected = mock_map.get(clean_stdin, clean_stdin)
            return {
                "provider": "Judge0-Mock",
                "submissionToken": "mock_success_token",
                "stdout": f"{expected}\n",
                "stderr": None,
                "compile_output": None,
                "time": "0.02",
                "memory": 1024,
                "status": "Accepted",
                "statusId": 3
            }

        if not self.is_configured:
            # Clear execution unavailable status when Judge0 URL is not configured
            return {
                "provider": "Judge0",
                "submissionToken": None,
                "stdout": None,
                "stderr": "Code execution service is not configured (JUDGE0_URL is not set). Real code execution is currently unavailable in this environment.",
                "compile_output": None,
                "time": "0.00",
                "memory": 0,
                "status": "Execution Unavailable",
                "statusId": -1
            }

        async with httpx.AsyncClient(timeout=25.0) as client:
            url = f"{self.base_url}/submissions?base64_encoded=true&wait=true"
            payload = {
                "source_code": _b64_encode(source_code),
                "language_id": lang_id,
                "stdin": _b64_encode(stdin_str),
                "cpu_time_limit": 5.0,
                "wall_time_limit": 10.0,
                "memory_limit": 256000,
            }
            try:
                resp = await client.post(url, json=payload, headers=self.get_headers())
                if resp.status_code not in (200, 201):
                    raise RuntimeError(f"Judge0 error ({resp.status_code}): {redact_secrets(resp.text)}")

                res_data = resp.json()
                status_id = res_data.get("status", {}).get("id", 0)
                token = res_data.get("token")

                if status_id in (1, 2) and token:
                    res_data = await self.poll_submission(client, token)

                status_desc = res_data.get("status", {}).get("description", "Unknown")
                return {
                    "provider": "Judge0",
                    "submissionToken": res_data.get("token"),
                    "stdout": _b64_decode(res_data.get("stdout")),
                    "stderr": _b64_decode(res_data.get("stderr")),
                    "compile_output": _b64_decode(res_data.get("compile_output")),
                    "time": res_data.get("time", "0.00"),
                    "memory": res_data.get("memory", 0),
                    "status": status_desc,
                    "statusId": res_data.get("status", {}).get("id", 0)
                }
            except httpx.TimeoutException:
                return {
                    "provider": "Judge0",
                    "submissionToken": None,
                    "stdout": None,
                    "stderr": "Time Limit Exceeded (Execution Timed Out)",
                    "compile_output": None,
                    "time": "> 10.0",
                    "memory": 0,
                    "status": "Time Limit Exceeded",
                    "statusId": 5
                }

judge0_service = Judge0Service()
