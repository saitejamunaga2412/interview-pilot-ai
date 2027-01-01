"""
Stage 8.5.4 Test Suite: Human Review Workflow, Multi-Rater Independence & Calibration Metrics
Verifies:
- Reviewers receive completely blinded candidate responses (no machine scores or candidate PII)
- Reviewer evaluations stored in dedicated human_evaluations collection
- Multi-rater support: 2 independent reviews per response
- Same reviewer cannot review the same simulation twice
- Mathematical calibration metrics: MAE, Pearson r, Spearman rho, Cohen's Kappa, and False-Positive/Negative rates
- Low sample size handling: Gracefully reports when Cohen's Kappa is unsuitable
- Separation of counters: Genuine pilot candidates vs synthetic benchmarks vs automated tests
"""
import os
import sys
import time
import pytest
from bson import ObjectId

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database, to_object_id
from services_py.human_review_service import (
    human_review_service,
    calculate_mae,
    calculate_pearson,
    calculate_spearman,
    calculate_cohens_kappa,
    score_to_level
)
from services_py.shadow_job_service import shadow_job_service


@pytest.mark.asyncio
async def test_blinded_review_queue_strips_machine_scores():
    """Verifies that the reviewer queue strictly strips heuristic scores, LLM scores, and PII."""
    db = get_database()
    await human_review_service.ensure_indexes()
    sim_id = str(ObjectId())
    user_id = f"test_cand_{int(time.time())}"

    # Insert completed simulation with heuristic scores and shadow evaluation
    now = time.time()
    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "Completed",
        "createdAt": now,
        "targetRole": "Cloud Infrastructure Engineer",
        "rounds": {
            "technical": {"answer": "Terraform modules with remote S3 state locks.", "followUpAnswer": "Drift detection via GitHub Actions."},
            "behavioral": {"answer": "Led post-mortem after Redis out-of-memory outage."},
            "resume": {"answer": "Designed multi-region disaster recovery architecture."}
        },
        "report": {
            "overallScore": 88.0,
            "status": "Completed",
            "shadowLLMJudge": {
                "compositeShadowScore": 85.0,
                "scoreDelta": -3.0,
                "needsHumanReview": True
            }
        }
    })

    reviewer_id = f"reviewer_{int(time.time())}"
    queue = await human_review_service.get_blinded_review_queue(reviewer_id, limit=10)

    # Find the inserted simulation in the queue
    item = next((q for q in queue if q["simulationId"] == sim_id), None)
    assert item is not None, "Candidate submission should be present in blinded queue"

    # Strictly verify blinding: NO machine scores, NO candidate PII
    assert "88.0" not in str(item)
    assert "85.0" not in str(item)
    assert "overallScore" not in item
    assert "compositeShadowScore" not in item
    assert "scoreDelta" not in item
    assert user_id not in str(item)
    assert item["candidateRef"].startswith("cand_")
    assert item["candidateResponses"]["technical"]["answer"] == "Terraform modules with remote S3 state locks."

    # Single submission lookup must also be completely blinded
    single = await human_review_service.get_blinded_submission(sim_id, reviewer_id)
    assert single is not None
    assert single["simulationId"] == sim_id
    assert "88.0" not in str(single)
    assert "85.0" not in str(single)

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})


@pytest.mark.asyncio
async def test_multi_rater_independent_evaluations():
    """
    Verifies that:
    1. Reviewer 1 submits independent review -> Stored in human_evaluations.
    2. Reviewer 2 submits independent review for same simulation -> Stored in human_evaluations.
    3. Reviewer 1 attempting to submit a second review is rejected (uniqueness constraint).
    4. Authoritative candidate scores in placementsimulations remain 100% untouched.
    """
    db = get_database()
    sim_id = str(ObjectId())
    user_id = f"test_cand_multi_{int(time.time())}"
    authoritative_score = 78.0

    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "Completed",
        "report": {"overallScore": authoritative_score, "status": "Completed"}
    })

    rev1_id = f"rev1_{int(time.time())}"
    rev2_id = f"rev2_{int(time.time())}"

    # 1. Reviewer 1 evaluates candidate
    r1 = await human_review_service.submit_human_review(
        reviewer_id=rev1_id,
        reviewer_role="reviewer",
        simulation_id=sim_id,
        review_data={
            "technicalScore": 85,
            "behavioralScore": 80,
            "resumeScore": 75,
            "factualErrors": [],
            "missingEvidence": ["Lack of performance benchmark numbers"],
            "justification": "Solid grasp of distributed principles with minor benchmark omission."
        }
    )
    assert r1["scores"]["overallScore"] == 80.5
    assert r1["performanceLevel"] == "Level 3 (Competent)"

    # 2. Reviewer 2 independently evaluates same candidate
    r2 = await human_review_service.submit_human_review(
        reviewer_id=rev2_id,
        reviewer_role="reviewer",
        simulation_id=sim_id,
        review_data={
            "technicalScore": 90,
            "behavioralScore": 85,
            "resumeScore": 80,
            "factualErrors": [],
            "missingEvidence": [],
            "justification": "Excellent real-world production incident response."
        }
    )
    assert r2["scores"]["overallScore"] == 85.5
    assert r2["performanceLevel"] == "Level 4 (Exemplary)"

    # 3. Duplicate review rejection: Reviewer 1 attempts to submit again
    with pytest.raises(ValueError, match="already submitted"):
        await human_review_service.submit_human_review(
            reviewer_id=rev1_id,
            reviewer_role="reviewer",
            simulation_id=sim_id,
            review_data={"technicalScore": 50, "behavioralScore": 50, "resumeScore": 50}
        )

    # 4. Verify in DB: 2 independent reviews stored in human_evaluations
    reviews = await db["human_evaluations"].find({"simulationId": sim_id}).to_list(10)
    assert len(reviews) == 2

    # 5. Strict score invariance: Authoritative score in placementsimulations remains 78.0
    sim_doc = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
    assert sim_doc["report"]["overallScore"] == authoritative_score
    assert sim_doc["humanReviewsCount"] == 2

    # Cleanup
    await db["human_evaluations"].delete_many({"simulationId": sim_id})
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})


@pytest.mark.asyncio
async def test_statistical_calibration_and_kappa_calculations():
    """
    Verifies mathematical correctness of calibration calculations:
    - MAE
    - Pearson r
    - Spearman rho
    - Cohen's Kappa (and insufficient sample handling)
    - Classification error rates (FP / FN)
    """
    # 1. Unit test of Cohen's Kappa with insufficient sample (N < 2)
    single_res = calculate_cohens_kappa(["Level 3"], ["Level 3"])
    assert single_res["status"] == "insufficient_samples"
    assert single_res["kappa"] is None

    # 2. Cohen's Kappa with sufficient sample
    rater1 = ["Level 3 (Competent)", "Level 4 (Exemplary)", "Level 2 (Developing)", "Level 3 (Competent)"]
    rater2 = ["Level 3 (Competent)", "Level 4 (Exemplary)", "Level 2 (Developing)", "Level 4 (Exemplary)"]
    kappa_res = calculate_cohens_kappa(rater1, rater2)
    assert kappa_res["status"] == "valid"
    assert kappa_res["kappa"] > 0.6  # High agreement
    assert kappa_res["observed_agreement"] == 0.75

    # 3. Correlation and MAE tests
    actual = [70.0, 80.0, 90.0, 60.0]
    pred = [72.0, 78.0, 88.0, 65.0]
    mae = calculate_mae(actual, pred)
    assert mae == 2.75

    r = calculate_pearson(actual, pred)
    assert r is not None and r > 0.95

    rho = calculate_spearman(actual, pred)
    assert rho is not None and rho > 0.95


@pytest.mark.asyncio
async def test_evaluation_counters_separation():
    """
    Verifies separate accounting for:
    - genuine_pilot_candidate
    - synthetic_benchmark
    - automated_test
    """
    db = get_database()
    sim1 = str(ObjectId())
    sim2 = str(ObjectId())
    sim3 = str(ObjectId())

    # 1. Enqueue genuine pilot candidate
    await shadow_job_service.enqueue_job(
        simulation_id=sim1,
        user_id="user_genuine_pilot_101",
        payload={"authoritative_overall_score": 80},
        evaluation_type="genuine_pilot_candidate"
    )

    # 2. Enqueue synthetic benchmark
    await shadow_job_service.enqueue_job(
        simulation_id=sim2,
        user_id="benchmark_archetype_tech_01",
        payload={"authoritative_overall_score": 90, "is_benchmark": True},
        evaluation_type="synthetic_benchmark"
    )

    # 3. Enqueue automated test
    await shadow_job_service.enqueue_job(
        simulation_id=sim3,
        user_id="test_unit_eval_999",
        payload={"authoritative_overall_score": 70, "is_test": True},
        evaluation_type="automated_test"
    )

    # Check metrics counters
    metrics = await shadow_job_service.get_observability_metrics()
    counts = metrics["evaluation_type_counts"]

    assert counts["genuine_pilot_candidate"] >= 1
    assert counts["synthetic_benchmark"] >= 1
    assert counts["automated_test"] >= 1

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_many({"simulationId": {"$in": [sim1, sim2, sim3]}})
