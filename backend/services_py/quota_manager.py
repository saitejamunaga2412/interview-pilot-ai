"""
InterviewPilot AI - Adaptive Gemini Quota & Backoff Manager (Stage 8.5.5 / 8.5.6)

Architecture & Responsibilities:
1. Multi-Process Token-Bucket Rate Limiter:
   - Shared cross-process coordination across independent OS worker processes via MongoDB `system_rate_limits` collection.
   - Atomic token acquisition via Compare-And-Swap (CAS) optimistic concurrency.
   - Configurable RPM limit via `settings.LLM_JUDGE_RPM_LIMIT` (default: 15 RPM for free-tier Gemini).
   - Refills smoothly at `rpm / 60.0` tokens/second up to capacity.
   - Throttles requests gracefully when quota is exhausted without dropping or failing candidate jobs.
   - Graceful fallback to in-memory lock if MongoDB is temporarily unreachable or disabled.
2. Adaptive Exponential Backoff & Jitter:
   - Distinguishes transient (429, 500, 502, 503, 504) from permanent (400, 401, 403, 404) errors.
   - Permanent errors are fast-failed without poison retry loops.
   - Transient errors back off exponentially with uniform random jitter to prevent synchronized retry bursts.
   - Respects provider `Retry-After` headers if present in API responses.
3. Observability & Telemetry:
   - Tracks total throttle wait time, wait counts, provider status error codes, and retries.
"""

import time
import random
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from email.utils import parsedate_to_datetime

from core.config import settings

logger = logging.getLogger("uvicorn.error")


class QuotaManager:
    def __init__(
        self,
        rpm_limit: Optional[int] = None,
        bucket_id: Optional[str] = None,
        use_mongo: bool = True
    ):
        self._rpm_limit = rpm_limit or getattr(settings, "LLM_JUDGE_RPM_LIMIT", 15)
        self._capacity = float(self._rpm_limit)
        self._tokens = float(self._rpm_limit)
        self._last_refill = time.time()
        self._bucket_id = bucket_id or "gemini_judge_quota"
        self._use_mongo = use_mongo
        self._lock = asyncio.Lock()
        self._needs_db_reset = False

        # Telemetry metrics
        self._quota_waits_count = 0
        self._total_throttle_wait_ms = 0.0
        self._provider_errors_by_status: Dict[str, int] = {}
        self._transient_retries_count = 0
        self._permanent_errors_count = 0

    def configure_rpm(self, rpm: int) -> None:
        """Dynamically reconfigures the RPM quota limit."""
        self._rpm_limit = max(1, rpm)
        self._capacity = float(self._rpm_limit)
        self._tokens = min(self._tokens, self._capacity)
        self._needs_db_reset = True

    async def acquire(self) -> float:
        """
        Atomically acquires 1 token from the shared bucket.
        Coordinates across multiple processes via MongoDB 'system_rate_limits' collection
        using atomic Compare-and-Swap (find_one_and_update).
        Falls back to in-process asyncio.Lock if MongoDB is unavailable or disabled.
        Returns total milliseconds waited (0.0 if immediately acquired).
        """
        if self._use_mongo:
            try:
                from core.database import get_database
                db = get_database()
            except Exception:
                db = None

            if db is not None:
                try:
                    return await self._acquire_mongo(db)
                except Exception as e:
                    logger.warning(f"[QuotaManager] Mongo acquire failed ({e}); falling back to local lock.")
                    return await self._acquire_local()

        return await self._acquire_local()

    async def _acquire_mongo(self, db) -> float:
        """Atomic cross-process token acquisition backed by MongoDB system_rate_limits."""
        waited_ms = 0.0
        coll = db["system_rate_limits"]
        doc_id = self._bucket_id

        if self._needs_db_reset:
            now = time.time()
            try:
                await coll.update_one(
                    {"_id": doc_id},
                    {
                        "$set": {
                            "rpm_limit": self._rpm_limit,
                            "capacity": float(self._rpm_limit),
                            "tokens": float(self._rpm_limit),
                            "last_refill": now,
                            "updated_at": datetime.utcnow()
                        }
                    },
                    upsert=True
                )
            except Exception:
                pass
            self._needs_db_reset = False
            self._tokens = float(self._rpm_limit)
            self._last_refill = now

        while True:
            now = time.time()
            doc = await coll.find_one({"_id": doc_id})
            if not doc:
                try:
                    await coll.update_one(
                        {"_id": doc_id},
                        {
                            "$setOnInsert": {
                                "rpm_limit": self._rpm_limit,
                                "capacity": float(self._rpm_limit),
                                "tokens": float(self._rpm_limit),
                                "last_refill": now,
                                "updated_at": datetime.utcnow()
                            }
                        },
                        upsert=True
                    )
                except Exception:
                    pass
                doc = await coll.find_one({"_id": doc_id})
                if not doc:
                    await asyncio.sleep(0.01)
                    continue

            rpm = float(doc.get("rpm_limit", self._rpm_limit))
            capacity = float(doc.get("capacity", rpm))
            last_refill = float(doc.get("last_refill", now))
            tokens = float(doc.get("tokens", capacity))
            refill_rate = rpm / 60.0

            elapsed = max(0.0, now - last_refill)
            refilled = min(capacity, tokens + (elapsed * refill_rate))

            if refilled >= 1.0:
                new_tokens = refilled - 1.0
                # Atomic CAS: update only if last_refill has not changed concurrently
                res = await coll.find_one_and_update(
                    {
                        "_id": doc_id,
                        "last_refill": doc.get("last_refill")
                    },
                    {
                        "$set": {
                            "tokens": new_tokens,
                            "last_refill": now,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                if res is not None:
                    # Successfully acquired 1 token across all processes
                    self._tokens = new_tokens
                    self._last_refill = now
                    return waited_ms
                else:
                    # Race condition with another worker process; brief jitter sleep before retrying
                    await asyncio.sleep(random.uniform(0.005, 0.025))
                    continue
            else:
                # Quota exhausted globally across all processes
                needed = 1.0 - refilled
                sleep_sec = max(needed / refill_rate, 0.05)
                sleep_sec = min(sleep_sec, 60.0)

                self._quota_waits_count += 1
                wait_step_ms = sleep_sec * 1000.0
                self._total_throttle_wait_ms += wait_step_ms
                waited_ms += wait_step_ms

                # Sleep non-blocking so other event loop tasks proceed
                await asyncio.sleep(sleep_sec)

    async def _acquire_local(self) -> float:
        """In-process asyncio.Lock token acquisition (fallback)."""
        waited_ms = 0.0
        while True:
            async with self._lock:
                now = time.time()
                elapsed = now - self._last_refill
                self._last_refill = now

                refill_rate = self._rpm_limit / 60.0
                self._tokens = min(self._capacity, self._tokens + (elapsed * refill_rate))

                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return waited_ms

                needed = 1.0 - self._tokens
                sleep_sec = max(needed / refill_rate, 0.05)
                sleep_sec = min(sleep_sec, 60.0)

                self._quota_waits_count += 1
                wait_step_ms = sleep_sec * 1000.0
                self._total_throttle_wait_ms += wait_step_ms
                waited_ms += wait_step_ms

            await asyncio.sleep(sleep_sec)

    def compute_backoff(
        self,
        status_code: int,
        attempt: int,
        headers: Optional[Dict[str, str]] = None
    ) -> Tuple[float, bool]:
        """
        Determines whether a provider response should be retried and computes
        the adaptive backoff delay with jitter.
        Returns (backoff_delay_sec, should_retry).
        """
        code_str = str(status_code)
        self._provider_errors_by_status[code_str] = self._provider_errors_by_status.get(code_str, 0) + 1

        # 1. Permanent Errors: Do NOT retry
        # 400 (Bad Request / Invalid Model), 401 (Bad API Key), 403 (Permission Denied), 404 (Not Found)
        if status_code in (400, 401, 403, 404):
            self._permanent_errors_count += 1
            logger.error(f"[QuotaManager] Permanent provider error HTTP {status_code}; will NOT retry.")
            return 0.0, False

        # 2. Transient Errors: Retry with backoff
        # 429 (Too Many Requests / Quota Exceeded), 500, 502, 503 (Unavailable), 504 (Gateway Timeout)
        self._transient_retries_count += 1

        # Check for Retry-After header
        retry_after_sec = None
        if headers:
            for k, v in headers.items():
                if k.lower() == "retry-after" and v:
                    try:
                        retry_after_sec = float(v.strip())
                    except ValueError:
                        try:
                            dt = parsedate_to_datetime(v.strip())
                            diff = (dt.timestamp() - time.time())
                            retry_after_sec = max(0.0, diff)
                        except Exception:
                            pass
                    break

        if retry_after_sec is not None and retry_after_sec > 0:
            delay = min(retry_after_sec + random.uniform(0.1, 0.4), 60.0)
            logger.warning(f"[QuotaManager] Respecting provider Retry-After: {delay:.2f}s")
            return delay, True

        # Standard Exponential Backoff with Jitter
        base_backoff = getattr(settings, "LLM_JUDGE_BASE_BACKOFF_SEC", 1.0)
        max_backoff = getattr(settings, "LLM_JUDGE_MAX_BACKOFF_SEC", 30.0)
        jitter = random.uniform(0.1, 0.5)
        delay = min((base_backoff * (2 ** (attempt - 1))) + jitter, max_backoff)

        logger.warning(
            f"[QuotaManager] Transient HTTP {status_code} on attempt {attempt}; "
            f"backing off for {delay:.2f}s (jitter: {jitter:.2f}s)."
        )
        return delay, True

    def get_metrics(self) -> Dict[str, Any]:
        """Returns real-time aggregated quota management telemetry."""
        avg_wait = (
            round(self._total_throttle_wait_ms / self._quota_waits_count, 2)
            if self._quota_waits_count > 0 else 0.0
        )
        return {
            "rpm_limit": self._rpm_limit,
            "available_tokens": round(self._tokens, 2),
            "quota_waits_count": self._quota_waits_count,
            "total_throttle_wait_ms": round(self._total_throttle_wait_ms, 2),
            "avg_throttle_wait_ms": avg_wait,
            "provider_errors_by_status": dict(self._provider_errors_by_status),
            "transient_retries_count": self._transient_retries_count,
            "permanent_errors_count": self._permanent_errors_count
        }

    def reset_metrics(self) -> None:
        """Resets telemetry metrics (useful for isolated tests)."""
        self._quota_waits_count = 0
        self._total_throttle_wait_ms = 0.0
        self._provider_errors_by_status.clear()
        self._transient_retries_count = 0
        self._permanent_errors_count = 0
        self._tokens = float(self._rpm_limit)
        self._last_refill = time.time()
        self._needs_db_reset = True


quota_manager = QuotaManager()
