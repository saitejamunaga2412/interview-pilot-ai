"""
Stage 8.5.5 Test Suite: Reviewer Portal, Adaptive Quota Management & Calibration Readiness
Verifies:
1. Token-bucket rate limiter: atomic token consumption, burst exhaustion, and refill.
2. Exponential backoff manager: transient classification (429/500/503), permanent fast-fail (400/401/403/404),
   Retry-After header parsing, bounded exponential backoff with uniform jitter, and quota telemetry.
3. Reviewer Portal RBAC: regular candidate denied (403), reviewer allowed (200), admin allowed.
4. Double-Blind Protocol Integrity: machine scores, shadow LLM scores, deltas, and candidate PII scrubbed.
5. Review submission validation, duplicate rejection, and reviewer history isolation.
6. Multi-rater consensus progression: 1 review (pending consensus) -> 2 reviews (paired consensus) -> queue removal.
7. Calibration mathematical algorithms: ICC(2,1), Bland-Altman mean bias & 95% LoA, Quadratic Weighted Kappa,
   Binary Classification Confusion Matrix, and low-sample fallbacks (INSUFFICIENT DATA).
8. Admin Calibration Dashboard & Phase C Governance Gates: provenance audit, guarded Phase C status.
"""
import os
import sys
import time
import math
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from main import app
from core.database import get_database, to_object_id
from core.security import create_access_token
from services_py.quota_manager import QuotaManager, quota_manager
from services_py.human_review_service import (
    human_review_service,
    calculate_icc,
    calculate_bland_altman,
    calculate_weighted_kappa,
    calculate_classification_metrics,
    calculate_mae,
    calculate_pearson,
    calculate_spearman,
    score_to_level
)


# ─────────────────────────────────────────────────────────────────────────────
# 1. TOKEN-BUCKET RATE LIMITER & ADAPTIVE BACKOFF TESTS
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_quota_manager_token_bucket_acquire_and_throttle():
    """Verifies that QuotaManager accurately dispenses tokens and throttles when exhausted."""
    qm = QuotaManager(rpm_limit=60) # 1 token per second
    qm.reset_metrics()

    # Consume all available tokens immediately
    for _ in range(60):
        wait_ms = await qm.acquire()
        assert wait_ms == 0.0

    # Tokens are now exhausted; next acquire must pause
    start = time.time()
    wait_ms = await qm.acquire()
    elapsed = time.time() - start

    assert wait_ms > 0
    assert elapsed >= 0.7 # Approximately 1 second wait for 1 token at 60 RPM
    assert qm._quota_waits_count >= 1


def test_quota_manager_backoff_classification_and_jitter():
    """Verifies permanent vs transient error classification and exponential backoff growth."""
    qm = QuotaManager()
    qm.reset_metrics()

    # Permanent error: 400, 401, 403, 404 (Do NOT retry)
    for code in (400, 401, 403, 404):
        delay, should_retry = qm.compute_backoff(code, attempt=1)
        assert should_retry is False
        assert delay == 0.0

    # Transient error: 429, 500, 503 (Retry with backoff)
    delay_429, retry_429 = qm.compute_backoff(429, attempt=1)
    assert retry_429 is True
    # Base 1.0 * 2^(1-1) = 1.0 + jitter [0.1, 0.5] -> between 1.0 and 1.6
    assert 1.0 <= delay_429 <= 1.6

    # Attempt 3: Base 1.0 * 2^(3-1) = 4.0 + jitter [0.1, 0.5] -> between 4.0 and 4.6
    delay_att3, retry_att3 = qm.compute_backoff(503, attempt=3)
    assert retry_att3 is True
    assert 4.0 <= delay_att3 <= 4.6

    # Respect Retry-After header
    delay_hdr, retry_hdr = qm.compute_backoff(429, attempt=1, headers={"retry-after": "8"})
    assert retry_hdr is True
    assert 8.0 <= delay_hdr <= 8.5


def test_quota_manager_telemetry_metrics():
    """Verifies quota manager telemetry tracks hits and retries."""
    qm = QuotaManager(rpm_limit=15)
    qm.reset_metrics()
    qm.compute_backoff(429, attempt=1)
    qm.compute_backoff(401, attempt=1)

    metrics = qm.get_metrics()
    assert metrics["rpm_limit"] == 15
    assert metrics["transient_retries_count"] == 1
    assert metrics["permanent_errors_count"] == 1
    assert "429" in metrics["provider_errors_by_status"]
    assert "401" in metrics["provider_errors_by_status"]


# ─────────────────────────────────────────────────────────────────────────────
# 2. STATISTICAL CALIBRATION ALGORITHMS (ICC, BLAND-ALTMAN, WEIGHTED KAPPA)
# ─────────────────────────────────────────────────────────────────────────────

def test_calculate_icc_perfect_agreement():
    """Two raters with identical ratings across multiple candidates yield ICC(2,1) = 1.0."""
    r1 = [80.0, 65.0, 90.0, 55.0]
    r2 = [80.0, 65.0, 90.0, 55.0]
    res = calculate_icc(r1, r2)
    assert res["icc"] is not None
    assert math.isclose(res["icc"], 1.0, rel_tol=1e-4)
    assert res["status"] == "valid"


def test_calculate_icc_low_sample_handling():
    """Sample size N < 3 must return INSUFFICIENT DATA."""
    r1 = [80.0, 75.0]
    r2 = [90.0, 85.0]
    res = calculate_icc(r1, r2)
    assert res["icc"] is None
    assert "insufficient_data" in res["status"]


def test_calculate_icc_zero_variance_handling():
    """Constant ratings across all subjects (no variance) must return ZERO VARIANCE."""
    r1 = [75.0, 75.0, 75.0, 75.0]
    r2 = [75.0, 75.0, 75.0, 75.0]
    res = calculate_icc(r1, r2)
    assert res["icc"] is None
    assert "zero_variance" in res["status"]


def test_calculate_bland_altman_bias_and_limits():
    """Verifies Bland-Altman mean bias and 95% Limits of Agreement calculation."""
    # Rater 1 consistently scores exactly 4 points higher than Rater 2
    r1 = [84.0, 74.0, 94.0, 64.0]
    r2 = [80.0, 70.0, 90.0, 60.0]

    res = calculate_bland_altman(r1, r2)
    assert res["mean_bias"] is not None
    assert math.isclose(res["mean_bias"], 4.0, abs_tol=0.01)
    # Since difference is constant (4.0 everywhere), SD of difference is 0, so LoA = [4.0, 4.0]
    assert math.isclose(res["lower_loa_95"], 4.0, abs_tol=0.01)
    assert math.isclose(res["upper_loa_95"], 4.0, abs_tol=0.01)
    assert res["status"] == "valid"

    # Insufficient data check (N < 3)
    res_small = calculate_bland_altman([80.0, 70.0], [75.0, 68.0])
    assert res_small["mean_bias"] is None
    assert "insufficient_data" in res_small["status"]


def test_calculate_weighted_kappa_ordinal_agreement():
    """Verifies Quadratic Weighted Cohen's Kappa for ordinal performance levels."""
    # Perfect agreement
    levels1 = ["Level 4 (Advanced)", "Level 3 (Competent)", "Level 2 (Developing)", "Level 1 (Basic)"]
    levels2 = ["Level 4 (Advanced)", "Level 3 (Competent)", "Level 2 (Developing)", "Level 1 (Basic)"]

    res = calculate_weighted_kappa(levels1, levels2)
    assert res["weighted_kappa"] is not None
    assert math.isclose(res["weighted_kappa"], 1.0, abs_tol=1e-4)
    assert res["status"] == "valid"

    # Partial disagreement with small quadratic distance
    levels_a = ["Level 4 (Advanced)", "Level 3 (Competent)", "Level 2 (Developing)", "Level 3 (Competent)"]
    levels_b = ["Level 3 (Competent)", "Level 3 (Competent)", "Level 2 (Developing)", "Level 4 (Advanced)"]
    res_partial = calculate_weighted_kappa(levels_a, levels_b)
    assert res_partial["weighted_kappa"] is not None
    assert res_partial["weighted_kappa"] > 0.50

    # Low sample check (N < 2)
    res_single = calculate_weighted_kappa(["Level 3 (Competent)"], ["Level 3 (Competent)"])
    assert res_single["weighted_kappa"] is None
    assert "insufficient_data" in res_single["status"]


def test_calculate_classification_metrics_matrix():
    """Verifies confusion matrix and sensitivity/specificity calculations."""
    # Ground truth (Human >= 70): [True, True, False, False, True]
    # Model prediction (LLM >= 70): [True, False, False, True, True]
    # TP: 2 (indices 0, 4)
    # FN: 1 (index 1)
    # TN: 1 (index 2)
    # FP: 1 (index 3)
    human_scores = [75.0, 72.0, 45.0, 60.0, 85.0]
    llm_scores = [78.0, 65.0, 50.0, 71.0, 90.0]

    human_pass = [s >= 70.0 for s in human_scores]
    llm_pass = [s >= 70.0 for s in llm_scores]

    metrics = calculate_classification_metrics(human_pass, llm_pass)
    assert metrics["confusion_matrix"]["TP"] == 2
    assert metrics["confusion_matrix"]["FN"] == 1
    assert metrics["confusion_matrix"]["TN"] == 1
    assert metrics["confusion_matrix"]["FP"] == 1

    # Sensitivity/Recall = 2 / (2 + 1) = 0.667
    assert math.isclose(metrics["recall_sensitivity"], 2 / 3, abs_tol=0.01)
    # Specificity = 1 / (1 + 1) = 0.50
    assert math.isclose(metrics["specificity"], 0.50, abs_tol=0.01)
    # FPR = 1 - Specificity = 0.50
    assert math.isclose(metrics["false_positive_rate"], 0.50, abs_tol=0.01)
    # FNR = 1 - Recall = 0.333
    assert math.isclose(metrics["false_negative_rate"], 1 / 3, abs_tol=0.01)


# ─────────────────────────────────────────────────────────────────────────────
# 3. END-TO-END REVIEWER PORTAL, RBAC & DOUBLE-BLIND PROTOCOL TESTS
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reviewer_portal_rbac_and_double_blind_isolation():
    """
    Verifies:
    1. Candidate account is denied access (403 Forbidden).
    2. Reviewer account is authorized (200 OK).
    3. Double-blind sanitization: machine scores and candidate PII are permanently scrubbed.
    4. Admin can access calibration dashboard, while Reviewer cannot.
    """
    db = get_database()
    await human_review_service.ensure_indexes()

    cand_user_id = str(ObjectId())
    rev_user_1_id = str(ObjectId())
    rev_user_2_id = str(ObjectId())
    admin_user_id = str(ObjectId())

    # Create users in database
    await db["users"].insert_many([
        {"_id": to_object_id(cand_user_id), "email": "cand_portal@test.com", "role": "student", "isActive": True},
        {"_id": to_object_id(rev_user_1_id), "email": "rev1@test.com", "role": "reviewer", "isActive": True},
        {"_id": to_object_id(rev_user_2_id), "email": "rev2@test.com", "role": "reviewer", "isActive": True},
        {"_id": to_object_id(admin_user_id), "email": "admin_rev@test.com", "role": "admin", "isActive": True}
    ])

    cand_token = create_access_token({"id": cand_user_id})
    rev1_token = create_access_token({"id": rev_user_1_id})
    rev2_token = create_access_token({"id": rev_user_2_id})
    admin_token = create_access_token({"id": admin_user_id})

    # Create a completed simulation with machine scores and shadow LLM judge evaluations
    sim_id = str(ObjectId())
    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": cand_user_id,
        "status": "Completed",
        "targetRole": "Distributed Systems Architect",
        "createdAt": time.time(),
        "rounds": {
            "technical": {
                "question": "Describe Raft consensus log replication.",
                "answer": "Leader appends entries to its log and sends AppendEntries RPCs.",
                "followUp": "How do you handle network partitions?",
                "followUpAnswer": "The minority partition cannot elect a leader or commit entries."
            },
            "behavioral": {
                "question": "Tell me about a difficult incident response.",
                "answer": "During a database failover, I coordinated communication across 4 teams."
            },
            "resume": {
                "question": "Explain the architecture of your distributed cache.",
                "answer": "Implemented consistent hashing with virtual nodes and read-through caching."
            }
        },
        "report": {
            "overallScore": 82,
            "overallPerformanceLevel": "Level 3 (Competent)",
            "roundScores": {"technical": 85, "behavioral": 80, "resume": 80},
            "shadowLLMJudge": {
                "overallScore": 88,
                "needsHumanReview": True,
                "scoreDelta": 6
            }
        }
    })

    client = TestClient(app, raise_server_exceptions=False)

    # 1. Candidate Account -> 403 Forbidden
    res_cand = client.get("/api/simulation/reviewer/queue", headers={"Authorization": f"Bearer {cand_token}"})
    assert res_cand.status_code == 403

    # 2. Reviewer Account -> 200 OK
    res_rev1 = client.get("/api/simulation/reviewer/queue", headers={"Authorization": f"Bearer {rev1_token}"})
    assert res_rev1.status_code == 200
    queue_data = res_rev1.json()["data"]

    # Verify simulation is in the queue
    target_item = next((item for item in queue_data if item["simulationId"] == sim_id), None)
    assert target_item is not None

    # 3. Double-Blind Protocol Integrity Check:
    # Machine scores and candidate PII must be completely absent from response
    assert "userId" not in target_item
    assert "cand_portal@test.com" not in str(target_item)
    assert "overallScore" not in target_item
    assert "shadowLLMJudge" not in target_item
    assert "report" not in target_item
    assert target_item["candidateRef"].startswith("cand_")
    assert target_item["targetRole"] == "Distributed Systems Architect"
    assert target_item["existingReviewsCount"] == 0

    # 4. Calibration Dashboard RBAC Check:
    # Reviewer -> 403 Forbidden
    res_cal_rev = client.get("/api/simulation/admin/calibration-dashboard", headers={"Authorization": f"Bearer {rev1_token}"})
    assert res_cal_rev.status_code == 403

    # Admin -> 200 OK
    res_cal_admin = client.get("/api/simulation/admin/calibration-dashboard", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_cal_admin.status_code == 200
    cal_dash = res_cal_admin.json()["data"]
    assert "provenance_audit" in cal_dash
    assert "governance_gates" in cal_dash
    assert cal_dash["governance_gates"]["phase_c_recommendation"] == "GUARDED_DO_NOT_ACTIVATE"


@pytest.mark.asyncio
async def test_multi_rater_consensus_progression_and_duplicate_rejection():
    """
    Verifies:
    1. Reviewer 1 submits evaluation -> review count becomes 1 (awaiting 2nd rater).
    2. Reviewer 1 cannot submit duplicate review (rejected with 400).
    3. Reviewer 1 no longer sees simulation in their queue.
    4. Reviewer 1 sees evaluation in /api/simulation/reviewer/my-reviews.
    5. Reviewer 2 queries queue -> sees simulation with existingReviewsCount: 1.
    6. Reviewer 2 submits evaluation -> review count becomes 2 (paired consensus achieved).
    7. Target of 2 raters met -> simulation automatically removed from queue for other reviewers.
    """
    db = get_database()
    await human_review_service.ensure_indexes()

    sim_id = str(ObjectId())
    user_id = str(ObjectId())
    r1_id = str(ObjectId())
    r2_id = str(ObjectId())
    r3_id = str(ObjectId())

    await db["users"].insert_many([
        {"_id": to_object_id(user_id), "email": "test_stud2@test.com", "role": "student", "isActive": True},
        {"_id": to_object_id(r1_id), "email": "rater1@test.com", "role": "reviewer", "isActive": True},
        {"_id": to_object_id(r2_id), "email": "rater2@test.com", "role": "reviewer", "isActive": True},
        {"_id": to_object_id(r3_id), "email": "rater3@test.com", "role": "reviewer", "isActive": True}
    ])

    token_r1 = create_access_token({"id": r1_id})
    token_r2 = create_access_token({"id": r2_id})
    token_r3 = create_access_token({"id": r3_id})

    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "Completed",
        "targetRole": "Backend Systems Engineer",
        "createdAt": time.time(),
        "rounds": {
            "technical": {"answer": "High-throughput message pipeline with Kafka partition keys."},
            "behavioral": {"answer": "Handled production degradation with graceful circuit breakers."},
            "resume": {"answer": "Architected low-latency caching cluster."}
        }
    })

    client = TestClient(app, raise_server_exceptions=False)

    # Reviewer 1 Submits Evaluation
    eval_payload_1 = {
        "technicalScore": 85,
        "behavioralScore": 80,
        "resumeScore": 75,
        "technicalCorrectness": "fully_correct",
        "keyStrengths": ["Sound Architectural Principles", "Clear Trade-Off Analysis"],
        "missingEvidence": ["Lacks Error Handling Strategy"],
        "factualErrors": [],
        "justification": "Comprehensive explanation of Kafka partitioning with valid latency trade-offs.",
        "rubricVersion": "8.5.0"
    }

    res_sub1 = client.post(
        f"/api/simulation/reviewer/{sim_id}/review",
        json=eval_payload_1,
        headers={"Authorization": f"Bearer {token_r1}"}
    )
    assert res_sub1.status_code == 200
    doc_1 = res_sub1.json()["data"]
    assert doc_1["scores"]["overallScore"] == 80.5 # (85*0.4 + 80*0.3 + 75*0.3)
    assert doc_1["performanceLevel"] == "Level 3 (Competent)"

    # Duplicate Submission by Reviewer 1 -> 400 Bad Request
    res_dup = client.post(
        f"/api/simulation/reviewer/{sim_id}/review",
        json=eval_payload_1,
        headers={"Authorization": f"Bearer {token_r1}"}
    )
    assert res_dup.status_code == 400
    assert "already submitted" in res_dup.json()["detail"].lower()

    # Reviewer 1 check my-reviews
    res_my_rev = client.get(
        "/api/simulation/reviewer/my-reviews",
        headers={"Authorization": f"Bearer {token_r1}"}
    )
    assert res_my_rev.status_code == 200
    my_reviews = res_my_rev.json()["data"]
    assert any(r["simulationId"] == sim_id for r in my_reviews)

    # Reviewer 1 check queue -> sim_id is NOT in queue for R1
    res_q1 = client.get(
        "/api/simulation/reviewer/queue",
        headers={"Authorization": f"Bearer {token_r1}"}
    )
    assert not any(item["simulationId"] == sim_id for item in res_q1.json()["data"])

    # Reviewer 2 queries queue -> sees sim_id with existingReviewsCount == 1
    res_q2 = client.get(
        "/api/simulation/reviewer/queue",
        headers={"Authorization": f"Bearer {token_r2}"}
    )
    sim_for_r2 = next((item for item in res_q2.json()["data"] if item["simulationId"] == sim_id), None)
    assert sim_for_r2 is not None
    assert sim_for_r2["existingReviewsCount"] == 1

    # Reviewer 2 Submits Independent Evaluation
    eval_payload_2 = {
        "technicalScore": 80,
        "behavioralScore": 85,
        "resumeScore": 70,
        "technicalCorrectness": "minor_errors",
        "keyStrengths": ["Well-Structured STAR Delivery"],
        "missingEvidence": ["No Edge-Case Consideration"],
        "factualErrors": [],
        "justification": "Good structure, but missed edge cases in Kafka partition rebalancing.",
        "rubricVersion": "8.5.0"
    }

    res_sub2 = client.post(
        f"/api/simulation/reviewer/{sim_id}/review",
        json=eval_payload_2,
        headers={"Authorization": f"Bearer {token_r2}"}
    )
    assert res_sub2.status_code == 200

    # Target of 2 independent ratings achieved!
    # Reviewer 3 queries queue -> sim_id must no longer appear (consensus reached)
    res_q3 = client.get(
        "/api/simulation/reviewer/queue",
        headers={"Authorization": f"Bearer {token_r3}"}
    )
    assert not any(item["simulationId"] == sim_id for item in res_q3.json()["data"])

    # Verify both evaluations in database
    eval_count = await db["human_evaluations"].count_documents({"simulationId": sim_id})
    assert eval_count == 2
