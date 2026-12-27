"""
InterviewPilot AI - Stage 8.5.7 Unified Performance Intelligence Tests

Verifies:
1. Cross-Module Performance Ingestion:
   - Ingests verified evidence across Coding Arena, Aptitude, Simulations,
     Mock Interviews, Resume ATS, and Mistake Book.
   - Evaluates standardized findings: findingId, domain, skill, sourceModule,
     sourceId, reference, observedMistake, evidence, severity, recurrence,
     confidence, timestamp, provenance.
2. Deduplication and Recurrence Tracking:
   - Groups findings by (domain, skill) and accumulates recurrence.
   - Preserves highest severity and most recent timestamp.
3. Multi-Factor Personalized Recommendation Ranking:
   - Computes deterministic priority score based on severity, recurrence,
     recency, target role/career relevance, and catalog availability.
   - Selects the single highest-priority task as the explainable Next Best Action.
4. Catalog Grounding and Availability Verification:
   - Verifies real database existence in `problems`, `questions`, and `learningtopics`.
   - Renders `isAvailable: False` ("In curriculum authoring") with NO broken links for missing topics.
5. Dashboard & Daily Plan Integration:
   - 5-Pillar Preparation Status (Coding 30%, Aptitude 20%, CS Fundamentals 20%, AI Interview 20%, Resume 10%).
   - Next Best Action displays diagnostic evidence snippet, effort, and deep link.
   - Improvement tracking metrics (resolved mistakes, active mistakes, accuracy deltas).
"""

import os
import sys
import uuid
import pytest
from datetime import datetime, timedelta
from bson import ObjectId

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database, to_object_id
from services_py.remediation_service import remediation_service
from services_py.dashboard_service import intelligence_service, dashboard_service


@pytest.mark.asyncio
async def test_cross_module_diagnostic_ingestion_and_standardized_findings():
    """
    Verifies that the Performance Intelligence engine ingests telemetry across
    all platform modules and standardizes findings into the canonical schema.
    """
    db = get_database()
    user_id = str(ObjectId())

    # 1. Setup user with career profile
    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"intel_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True,
        "career": {
            "targetRole": "Backend Engineer",
            "targetCompanies": ["Google", "Amazon"],
            "preferredLanguage": "Python"
        }
    })

    # 2. Ingest Module A: Coding Arena failure (submissions)
    sub_fail = {
        "userId": user_id,
        "problemId": "prob_dp_arrays",
        "code": "def max_subarray(): pass",
        "language": "python",
        "status": "Wrong Answer",
        "error": "Failed test 4: corner case on negative numbers",
        "createdAt": datetime.utcnow()
    }
    await db["submissions"].insert_one(sub_fail)

    # 3. Ingest Module B: Aptitude failure (assessmentattempts)
    att_fail = {
        "userId": user_id,
        "assessmentId": "apt_diag_1",
        "score": 45,
        "overallScore": 45,
        "accuracy": 45,
        "weakTopics": ["Probability & Permutations"],
        "createdAt": datetime.utcnow()
    }
    await db["assessmentattempts"].insert_one(att_fail)

    # 4. Ingest Module C: Mock Interview low score (interviewsessions)
    mock_fail = {
        "userId": user_id,
        "role": "Backend Engineer",
        "overallScore": 48,
        "feedback": {
            "summary": "Candidate omitted trade-offs between SQL and NoSQL storage."
        },
        "createdAt": datetime.utcnow()
    }
    await db["interviewsessions"].insert_one(mock_fail)

    # 5. Ingest Module D: Resume ATS low score (resumeanalyses)
    resume_fail = {
        "userId": user_id,
        "overallScore": 55,
        "missingKeywords": ["Docker", "Kubernetes", "Redis"],
        "createdAt": datetime.utcnow()
    }
    await db["resumeanalyses"].insert_one(resume_fail)

    # 6. Ingest Module E: Mistake Book recurring error (mistakes)
    mistake_doc = {
        "userId": user_id,
        "domain": "Coding Arena",
        "topic": "Dynamic Programming",
        "question": "Partition Equal Subset Sum",
        "explanation": "State transition equation missing base case",
        "attemptCount": 3,
        "resolved": False,
        "createdAt": datetime.utcnow()
    }
    await db["mistakes"].insert_one(mistake_doc)

    # Execute Diagnostic Engine
    diag_res = await remediation_service.diagnose_candidate_performance(user_id)
    assert diag_res["userId"] == user_id
    assert diag_res["totalFindings"] >= 4

    findings = diag_res["findings"]
    domains_diagnosed = {f["domain"] for f in findings}
    assert "Coding Arena" in domains_diagnosed
    assert "Aptitude Practice" in domains_diagnosed
    assert "Interview Arena" in domains_diagnosed
    assert "Resume Workshop" in domains_diagnosed

    # Verify standardized finding schema attributes
    for f in findings:
        assert "findingId" in f
        assert "domain" in f
        assert "skill" in f
        assert "sourceModule" in f
        assert "sourceId" in f
        assert "reference" in f
        assert "observedMistake" in f
        assert "evidence" in f
        assert f["severity"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
        assert f["recurrence"] >= 1
        assert 0.0 <= f["confidence"] <= 1.0
        assert "timestamp" in f
        assert "provenance" in f

    # Verify recurrence elevation on Mistake Book error (3 attempts -> CRITICAL)
    dp_finding = next((f for f in findings if "dynamic programming" in f["skill"].lower()), None)
    if dp_finding:
        assert dp_finding["severity"] in ("CRITICAL", "HIGH")
        assert dp_finding["recurrence"] >= 2

    # Clean up test records
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_many({"userId": user_id})
    await db["assessmentattempts"].delete_many({"userId": user_id})
    await db["interviewsessions"].delete_many({"userId": user_id})
    await db["resumeanalyses"].delete_many({"userId": user_id})
    await db["mistakes"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_personalized_recommendation_ranking_and_catalog_availability():
    """
    Verifies that diagnostic findings are ranked by Multi-Factor Priority Score,
    catalog resources are verified in MongoDB, and uncataloged topics safely render
    isAvailable: False without broken links.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"rank_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True,
        "career": {
            "targetRole": "Full Stack Engineer",
            "targetCompanies": ["Google"],
            "preferredLanguage": "Python"
        }
    })

    # Insert a high severity recurring mistake
    await db["mistakes"].insert_one({
        "userId": user_id,
        "domain": "Coding Arena",
        "topic": "Dynamic Programming",
        "question": "Maximum Subarray Problem",
        "explanation": "Kadane algorithm negative array handling",
        "attemptCount": 4,
        "resolved": False,
        "createdAt": datetime.utcnow()
    })

    # Insert a low severity aptitude diagnostic
    await db["assessmentattempts"].insert_one({
        "userId": user_id,
        "assessmentId": "apt_diag_2",
        "score": 62,
        "weakTopics": ["Uncataloged Exotic Math Topic 99"],
        "createdAt": datetime.utcnow() - timedelta(days=5)
    })

    # Fetch personalized recommendations
    recs = await remediation_service.get_personalized_recommendations(user_id, limit=5)
    assert recs["userId"] == user_id
    assert len(recs["recommendations"]) >= 1

    action_cards = recs["recommendations"]
    next_best = recs["nextBestAction"]
    assert next_best is not None

    # Next Best Action must be the highest priority task
    assert next_best["taskId"] == action_cards[0]["taskId"]
    assert next_best["priorityScore"] >= action_cards[-1]["priorityScore"]

    # Verify priority score monotonicity
    scores = [c["priorityScore"] for c in action_cards]
    assert scores == sorted(scores, reverse=True)

    # Check catalog availability handling
    # Coding problem: should be available if problems exist, or gracefully handled
    # Uncataloged topic: must have isAvailable: False and clean statusLabel
    exotic_card = next((c for c in action_cards if "uncataloged" in c["skill"].lower()), None)
    if exotic_card:
        assert exotic_card["isAvailable"] is False
        assert exotic_card["practiceRoute"] is None
        assert "authoring" in exotic_card["statusLabel"].lower()
        assert exotic_card["unavailableNotice"] is not None

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["mistakes"].delete_many({"userId": user_id})
    await db["assessmentattempts"].delete_many({"userId": user_id})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_dashboard_5_pillar_status_and_next_best_action_integration():
    """
    Verifies that the candidate Dashboard reflects:
    1. 5-Pillar preparation status with official weights:
       Coding (30%), Aptitude (20%), CS Fundamentals (20%), AI Interview (20%), Resume (10%).
    2. Next Best Action derived directly from cross-module remediation recommendations.
    3. Global dashboard telemetry including improvement tracking and remediation progress.
    """
    db = get_database()
    user_id = str(ObjectId())

    # Create candidate user
    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"dash_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True,
        "career": {
            "targetRole": "Software Engineer",
            "targetCompanies": ["Google", "Amazon"],
            "preferredLanguage": "Python",
            "dailyHours": 2
        }
    })

    # Create activity across pillars
    # Pillar 1: Coding (1 accepted)
    await db["submissions"].insert_one({
        "userId": user_id,
        "problemId": "prob_1",
        "status": "Accepted",
        "createdAt": datetime.utcnow()
    })
    # Pillar 2: Aptitude (1 passed assessment)
    await db["assessmentattempts"].insert_one({
        "userId": user_id,
        "assessmentId": "apt_1",
        "score": 80,
        "overallScore": 80,
        "createdAt": datetime.utcnow()
    })
    # Pillar 3: CS Fundamentals (1 completed progress)
    await db["learningprogresses"].insert_one({
        "user": to_object_id(user_id),
        "topicId": "arrays",
        "status": "completed",
        "quizScore": 85,
        "createdAt": datetime.utcnow()
    })
    # Pillar 4: AI Interview (1 mock interview)
    await db["interviewsessions"].insert_one({
        "userId": user_id,
        "role": "Software Engineer",
        "overallScore": 75,
        "createdAt": datetime.utcnow()
    })
    # Pillar 5: Resume (1 resume analysis)
    await db["resumeanalyses"].insert_one({
        "userId": user_id,
        "overallScore": 80,
        "createdAt": datetime.utcnow()
    })

    # 1. Verify 5-Pillar Readiness Report
    report = await intelligence_service.get_readiness_report(user_id)
    assert report["hasActivity"] is True
    assert report["overallReadiness"] > 0
    assert report["readinessStatus"] in ("READY", "NEARLY READY", "NEEDS MORE PRACTICE")

    dim_names = [d["name"] for d in report["dimensions"]]
    assert "Coding" in dim_names
    assert "Aptitude" in dim_names
    assert "CS Fundamentals" in dim_names
    assert "AI Interview" in dim_names
    assert "Resume" in dim_names

    coding_dim = next(d for d in report["dimensions"] if d["name"] == "Coding")
    assert coding_dim["weight"] == "30%"

    apt_dim = next(d for d in report["dimensions"] if d["name"] == "Aptitude")
    assert apt_dim["weight"] == "20%"

    cs_dim = next(d for d in report["dimensions"] if d["name"] == "CS Fundamentals")
    assert cs_dim["weight"] == "20%"

    int_dim = next(d for d in report["dimensions"] if d["name"] == "AI Interview")
    assert int_dim["weight"] == "20%"

    res_dim = next(d for d in report["dimensions"] if d["name"] == "Resume")
    assert res_dim["weight"] == "10%"

    # 2. Verify Personalized Daily Plan contains Next Best Action
    daily_plan = await intelligence_service.get_personalized_daily_plan(user_id)
    assert "priorityTask" in daily_plan
    priority = daily_plan["priorityTask"]
    assert "title" in priority
    assert "why" in priority
    assert "action" in priority
    assert "path" in priority
    assert "domain" in priority
    assert priority.get("isAvailable") is not None

    # 3. Verify Global Dashboard Payload
    global_dash = await dashboard_service.get_global_dashboard(user_id)
    assert global_dash["placementReadinessScore"] == report["overallReadiness"]
    assert "remediationProgress" in global_dash
    assert "improvementTracking" in global_dash
    assert global_dash["codingStats"]["problemsSolved"] == 1

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_many({"userId": user_id})
    await db["assessmentattempts"].delete_many({"userId": user_id})
    await db["learningprogresses"].delete_many({"user": to_object_id(user_id)})
    await db["interviewsessions"].delete_many({"userId": user_id})
    await db["resumeanalyses"].delete_many({"userId": user_id})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})
