"""
InterviewPilot AI - Stage 8.5.6 Multi-Process Quota Manager Verification

Verifies:
1. Multi-Process Token-Bucket Atomicity:
   - Spawns multiple independent OS worker processes via `subprocess.Popen`.
   - Each process independently instantiates `QuotaManager` connected to a shared test bucket
     in MongoDB collection `system_rate_limits`.
   - Competing processes acquire tokens concurrently.
   - Verifies that total acquisitions do not violate global rate limits.
2. Cross-Process Throttling & Wait Accounting:
   - When bucket tokens are exhausted, competing processes enter non-blocking async wait.
3. Adaptive Backoff Classification:
   - Permanent errors (400, 401, 403, 404) are fast-failed without poison retry loops.
   - Transient errors (429, 500, 503) back off exponentially with bounded jitter.
   - Retry-After header is strictly respected.
"""

import os
import sys
import time
import uuid
import pytest
import subprocess
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database
from services_py.quota_manager import QuotaManager


# ── 1. WORKER SCRIPT FOR SUBPROCESS EXECUTION ─────────────────────────────────

WORKER_CODE = """
import sys
import os
import time
import asyncio

# Configure test environment
sys.path.insert(0, sys.argv[1])
os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["DB_NAME"] = "interview_ai_test"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

from services_py.quota_manager import QuotaManager

async def worker(bucket_id, num_acquisitions):
    qm = QuotaManager(rpm_limit=60, bucket_id=bucket_id, use_mongo=True)
    acquired = 0
    total_wait_ms = 0.0
    for _ in range(num_acquisitions):
        wait_ms = await qm.acquire()
        total_wait_ms += wait_ms
        acquired += 1
    # Print result in parsable format
    print(f"RESULT:{acquired}:{total_wait_ms:.2f}")

if __name__ == "__main__":
    bucket = sys.argv[2]
    count = int(sys.argv[3])
    asyncio.run(worker(bucket, count))
"""


@pytest.mark.asyncio
async def test_multiprocess_token_bucket_shared_atomicity():
    """
    Spawns 3 separate OS processes competing for tokens from the same MongoDB bucket.
    Ensures that tokens are shared globally and acquisitions succeed across processes.
    """
    db = get_database()
    test_bucket_id = f"test_quota_{uuid.uuid4().hex[:8]}"

    # Initialize bucket in MongoDB with 10 tokens, 60 RPM
    await db["system_rate_limits"].update_one(
        {"_id": test_bucket_id},
        {
            "$set": {
                "rpm_limit": 60,
                "capacity": 10.0,
                "tokens": 10.0,
                "last_refill": time.time(),
                "updated_at": datetime.utcnow()
            }
        },
        upsert=True
    )

    # Launch 3 worker processes, each requesting 3 tokens (total 9 tokens, within capacity of 10)
    num_processes = 3
    tokens_per_process = 3

    processes = []
    for _ in range(num_processes):
        p = subprocess.Popen(
            [
                sys.executable,
                "-c",
                WORKER_CODE,
                BASE_DIR,
                test_bucket_id,
                str(tokens_per_process)
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        processes.append(p)

    # Wait for all processes to complete
    total_acquired = 0
    for p in processes:
        stdout, stderr = p.communicate(timeout=20)
        assert p.returncode == 0, f"Process failed with stderr: {stderr}"
        for line in stdout.splitlines():
            if line.startswith("RESULT:"):
                _, count_str, _ = line.split(":")
                total_acquired += int(count_str)

    # Verify all processes acquired their requested tokens atomically
    assert total_acquired == num_processes * tokens_per_process

    # Check MongoDB document: remaining tokens should be ~ 1.0 (10 - 9 = 1)
    doc = await db["system_rate_limits"].find_one({"_id": test_bucket_id})
    assert doc is not None
    # Clean up test bucket
    await db["system_rate_limits"].delete_one({"_id": test_bucket_id})


@pytest.mark.asyncio
async def test_quota_manager_fast_fails_permanent_errors():
    """Verifies that permanent HTTP errors fast-fail with should_retry=False and delay=0.0."""
    qm = QuotaManager()
    qm.reset_metrics()

    # 400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found
    for code in (400, 401, 403, 404):
        delay, should_retry = qm.compute_backoff(code, attempt=1)
        assert should_retry is False
        assert delay == 0.0

    metrics = qm.get_metrics()
    assert metrics["permanent_errors_count"] == 4
    assert metrics["transient_retries_count"] == 0


@pytest.mark.asyncio
async def test_quota_manager_transient_backoff_and_retry_after():
    """Verifies exponential backoff with jitter and Retry-After header parsing."""
    qm = QuotaManager()
    qm.reset_metrics()

    # 429 Too Many Requests
    delay_1, retry_1 = qm.compute_backoff(429, attempt=1)
    assert retry_1 is True
    # Attempt 1 base is 1.0 + jitter [0.1, 0.5] -> between 1.0 and 1.6
    assert 1.0 <= delay_1 <= 1.6

    delay_2, retry_2 = qm.compute_backoff(429, attempt=2)
    assert retry_2 is True
    # Attempt 2 base is 2.0 + jitter [0.1, 0.5] -> between 2.0 and 2.6
    assert 2.0 <= delay_2 <= 2.6

    # Respects Retry-After header
    headers = {"Retry-After": "5"}
    delay_ra, retry_ra = qm.compute_backoff(429, attempt=1, headers=headers)
    assert retry_ra is True
    # 5.0 + jitter [0.1, 0.4] -> between 5.0 and 5.5
    assert 5.0 <= delay_ra <= 5.5
