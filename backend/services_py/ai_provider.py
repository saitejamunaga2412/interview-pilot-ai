import os
import json
import re
import logging
import httpx
from typing import Optional, Dict, Any, List
from core.config import settings
from core.secret_redaction import redact_secrets

logger = logging.getLogger("uvicorn.error")

class GeminiProvider:
    def __init__(self):
        self.timeout = settings.GEMINI_TIMEOUT

    def get_api_key(self) -> str:
        key = (settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")).strip().strip("'\"")
        if not key or len(key) < 10:
            from pathlib import Path
            from dotenv import dotenv_values
            env_path = Path(__file__).resolve().parent.parent / ".env"
            env_vals = dotenv_values(env_path) if env_path.exists() else {}
            key = (env_vals.get("GEMINI_API_KEY") or "").strip().strip("'\"")
        return key

    def get_model_candidates(self) -> List[str]:
        configured = (settings.GEMINI_MODEL or os.environ.get("GEMINI_MODEL", "") or "gemini-3.1-flash-lite").strip()
        fallback_csv = (
            getattr(settings, "GEMINI_MODEL_FALLBACKS", "")
            or os.environ.get("GEMINI_MODEL_FALLBACKS", "")
            or "gemini-3.1-flash-lite,gemini-flash-lite-latest,gemini-3.8-flash,gemini-3-flash-preview"
        )
        candidate_list: List[str] = [configured] if configured else []
        for raw in fallback_csv.split(","):
            m = raw.strip()
            if m and m not in candidate_list:
                candidate_list.append(m)
        return candidate_list[:5]

    async def generate(
        self,
        prompt: str,
        is_json: bool = False,
        system_instruction: Optional[str] = None,
        history_turns: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, str]:
        if (not prompt or not prompt.strip()) and not history_turns:
            return {"text": "" if not is_json else "{}", "provider": "gemini", "model": "none"}

        # Safe cap for extremely large prompts to prevent payload overflow
        safe_prompt = (prompt or "").strip()[:30000]
        api_key = self.get_api_key()
        if not api_key or len(api_key.strip()) < 10:
            raise RuntimeError("Gemini API key is not configured.")

        models = self.get_model_candidates()
        last_error = None

        contents: List[Dict[str, Any]] = []
        if history_turns and isinstance(history_turns, list):
            for turn in history_turns[-10:]:
                if not isinstance(turn, dict):
                    continue
                t_text = str(turn.get("content", "")).strip()[:2000]
                if not t_text:
                    continue
                raw_role = str(turn.get("role", "user")).lower().strip()
                gemini_role = "model" if raw_role in ("assistant", "model") else "user"
                contents.append({"role": gemini_role, "parts": [{"text": t_text}]})
        if safe_prompt:
            contents.append({"role": "user", "parts": [{"text": safe_prompt}]})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.35,
                "maxOutputTokens": 2048 if is_json else 2500
            }
        }
        if system_instruction and system_instruction.strip():
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction.strip()[:16000]}]
            }
        if is_json:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        # Allow bounded per-model timeout and safe retries on transient 503 overload
        max_attempts_per_model = max(1, min(int(getattr(settings, "GEMINI_MAX_RETRIES", 2) or 2), 3))
        per_model_timeout = httpx.Timeout(min(self.timeout, 15.0), connect=5.0)
        async with httpx.AsyncClient(timeout=per_model_timeout) as client:
            for model_name in models:
                for attempt in range(max_attempts_per_model):
                    try:
                        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                        resp = await client.post(
                            url,
                            json=payload,
                            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                        )

                        if resp.status_code == 200:
                            data = resp.json()
                            candidates = data.get("candidates", [])
                            if candidates and len(candidates) > 0:
                                parts = candidates[0].get("content", {}).get("parts", [])
                                if parts and len(parts) > 0:
                                    return {"text": parts[0].get("text", "").strip(), "provider": "gemini", "model": model_name}
                        elif resp.status_code == 401:
                            logger.warning(f"[GeminiProvider] Model {model_name} HTTP 401: Invalid or unauthorized API key.")
                            last_error = RuntimeError("Gemini API authentication failed (HTTP 401).")
                            return_early = True
                            break
                        elif resp.status_code == 429:
                            logger.warning(f"[GeminiProvider] Project quota reached (HTTP 429). Switching cleanly to fallback.")
                            last_error = RuntimeError("Gemini API quota limit reached (HTTP 429).")
                            return_early = True
                            break
                        elif resp.status_code == 404:
                            logger.warning(f"[GeminiProvider] Model {model_name} unavailable (HTTP 404); skipping candidate.")
                            last_error = RuntimeError(f"Gemini model {model_name} unavailable (404).")
                            break
                        elif resp.status_code == 503 and attempt + 1 < max_attempts_per_model:
                            import asyncio
                            logger.warning(f"[GeminiProvider] Model {model_name} transient overload (503); retrying once...")
                            await asyncio.sleep(0.5)
                            continue
                        else:
                            clean_err = redact_secrets(resp.text[:120])
                            logger.warning(f"[GeminiProvider] Model {model_name} HTTP {resp.status_code}: {clean_err}")
                            last_error = RuntimeError(f"Gemini {model_name} returned HTTP {resp.status_code}.")
                            break
                    except Exception as ex:
                        clean_ex = redact_secrets(ex)
                        logger.warning(f"[GeminiProvider] Model {model_name} failed: {clean_ex}")
                        last_error = RuntimeError("Gemini provider request failed.")
                        break
                if locals().get("return_early"):
                    break

        raise last_error or RuntimeError("All Gemini model candidates failed.")

    async def generate_json(self, prompt: str) -> Dict[str, Any]:
        result = await self.generate(prompt, is_json=True)
        raw_text = result["text"]
        used_model = result.get("model", "gemini")

        # 1. Try direct parse
        try:
            return {"data": json.loads(raw_text), "provider": "gemini", "model": used_model}
        except Exception:
            pass

        # 2. Try balanced extraction
        clean_json = self.extract_balanced_json(raw_text)
        if clean_json:
            try:
                return {"data": json.loads(clean_json), "provider": "gemini", "model": used_model}
            except Exception as ex:
                logger.error(f"[GeminiProvider] JSON parse error: {ex}. Raw: {raw_text[:200]}")
                raise RuntimeError(f"AI generated invalid JSON: {ex}")

        raise RuntimeError("No valid JSON structure found in Gemini response.")

    def extract_balanced_json(self, text: str) -> Optional[str]:
        if not text:
            return None
            
        # Strip markdown fences
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
        if fence_match:
            text = fence_match.group(1).strip()

        first_brace = text.find("{")
        first_bracket = text.find("[")
        if first_brace == -1 and first_bracket == -1:
            return None

        if first_brace != -1 and (first_bracket == -1 or first_brace < first_bracket):
            start_char, end_char = "{", "}"
            start = first_brace
        else:
            start_char, end_char = "[", "]"
            start = first_bracket

        count = 0
        in_string = False
        escape = False
        end = -1

        for i in range(start, len(text)):
            c = text[i]
            if escape:
                escape = False
                continue
            if c == "\\":
                escape = True
                continue
            if c == '"':
                in_string = not in_string
                continue
            if not in_string:
                if c == start_char:
                    count += 1
                elif c == end_char:
                    count -= 1
                    if count == 0:
                        end = i
                        break

        if end != -1:
            return text[start : end + 1]
        return None

ai_provider = GeminiProvider()
