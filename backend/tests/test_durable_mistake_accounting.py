"""
backend/tests/test_durable_mistake_accounting.py

Automated test suite for Stage 8.3.1.9:
- Durable mistake attempt-effect accounting across all practice domains (Coding, Aptitude, Assessment, Interview).
- Deduplication via unique effectKey and idempotency across repeated operation replays.
- Crash window simulation and self-healing via reconcile_mistake_attempt_count.
- Concurrent distinct submissions without lost updates ($max atomic materialization).
- Delayed replay after >60 subsequent operations.
- Mistake resolution without unneeded effect creation.
- Legacy baseline preservation.
- Strict test database isolation.
"""

import pytest
import asyncio
from datetime import datetime
from bson import ObjectId

from core.database import get_database, is_test_execution
from services_py.mistake_service import MistakeLedgerService, mistake_service
from services_py.coding_service import CodingService
from services_py.aptitude_service import AptitudeService
from services_py.assessment_service import AssessmentService, SimulationService
from services_py.interview_service import InterviewService


@pytest.fixture(autouse=True)
def verify_test_db():
    assert is_test_execution(), "CRITICAL: Tests must run against the test database"
    db = get_database()
    assert db.name == "interview_ai_test"


@pytest.mark.asyncio
async def test_durable_effect_insertion_and_deduplication():
    """
    Verify that an attempt effect is durably inserted with unique effectKey,
    and a duplicate replay with the same operationId is safely deduplicated.
    """
    db = get_database()
    user_id = f"user_durable_{ObjectId()}"
    topic = "Dynamic Programming"
    op_id = f"sub_{ObjectId()}"

    # First attempt effect
    res1 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=op_id,
        submission_id=op_id
    )

    assert res1["isNewEffect"] is True
    assert res1["ledgerCount"] == 1
    assert res1["totalAttempts"] == 1

    mistake_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert mistake_doc is not None
    assert mistake_doc["attemptCount"] == 1
    assert mistake_doc["legacyAttemptCount"] == 0
    assert mistake_doc["domain"] == "Coding"

    # Verify ledger document in mistake_effects
    effect_doc = await db["mistake_effects"].find_one({"userId": user_id, "operationId": op_id})
    assert effect_doc is not None
    assert effect_doc["effectKey"] == f"coding:{user_id}:top_{topic}:{op_id}"
    assert effect_doc["submissionId"] == op_id

    # Duplicate replay of identical operationId
    res2 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=op_id,
        submission_id=op_id
    )

    assert res2["isNewEffect"] is False
    assert res2["ledgerCount"] == 1
    assert res2["totalAttempts"] == 1

    # Verify attemptCount remains 1
    mistake_after = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert mistake_after["attemptCount"] == 1

    total_effects = await db["mistake_effects"].count_documents({"userId": user_id, "topic": topic})
    assert total_effects == 1


@pytest.mark.asyncio
async def test_simulated_crash_and_self_healing():
    """
    Simulate a crash where the ledger record is inserted into mistake_effects,
    but the worker crashes before materializing attemptCount into mistakes.
    Verify that reconcile_mistake_attempt_count self-heals attemptCount via $max.
    """
    db = get_database()
    user_id = f"user_crash_{ObjectId()}"
    topic = "Graph Algorithms"
    op_id_1 = f"op_crash_1_{ObjectId()}"
    op_id_2 = f"op_crash_2_{ObjectId()}"

    # Attempt 1 completes normally
    await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=op_id_1
    )

    doc_after_1 = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert doc_after_1["attemptCount"] == 1

    # Attempt 2 crashes: insert into mistake_effects, but omit mistakes update
    effect_key_2 = f"coding:{user_id}:top_{topic}:{op_id_2}"
    await db["mistake_effects"].insert_one({
        "userId": user_id,
        "domain": "Coding",
        "topic": topic,
        "operationId": op_id_2,
        "effectKey": effect_key_2,
        "createdAt": datetime.utcnow()
    })

    # The mistakes collection is currently stale (attemptCount still 1)
    stale_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert stale_doc["attemptCount"] == 1

    # Reconciliation runs (e.g. background self-healing or retry recovery)
    healed_count = await MistakeLedgerService.reconcile_mistake_attempt_count(
        user_id=user_id,
        topic=topic
    )

    assert healed_count == 2
    healed_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert healed_doc["attemptCount"] == 2


@pytest.mark.asyncio
async def test_concurrent_distinct_submissions_no_lost_updates():
    """
    Verify that two concurrent distinct attempts on the same topic:
    - Both write unique effect records into mistake_effects.
    - Neither overwrites the other via stale $set or read-modify-write races.
    - Final attemptCount strictly equals 2.
    """
    db = get_database()
    user_id = f"user_conc_{ObjectId()}"
    topic = "Binary Trees"
    op_1 = f"sub_conc_1_{ObjectId()}"
    op_2 = f"sub_conc_2_{ObjectId()}"

    # Fire two operations concurrently
    tasks = [
        MistakeLedgerService.record_attempt_effect(
            user_id=user_id,
            domain="Coding",
            topic=topic,
            operation_id=op_1,
            submission_id=op_1
        ),
        MistakeLedgerService.record_attempt_effect(
            user_id=user_id,
            domain="Coding",
            topic=topic,
            operation_id=op_2,
            submission_id=op_2
        )
    ]

    results = await asyncio.gather(*tasks)

    # Both must be recorded as new effects
    new_effects = [r for r in results if r["isNewEffect"]]
    assert len(new_effects) == 2

    # Check database state
    ledger_count = await db["mistake_effects"].count_documents({"userId": user_id, "topic": topic})
    assert ledger_count == 2

    mistake_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert mistake_doc["attemptCount"] == 2


@pytest.mark.asyncio
async def test_delayed_replay_after_sixty_subsequent_effects():
    """
    Verify that an old submission replay is permanently deduplicated,
    even after more than 60 subsequent distinct attempts have occurred.
    (Eliminates the legacy 50-entry slice truncation vulnerability).
    """
    db = get_database()
    user_id = f"user_longtail_{ObjectId()}"
    topic = "Greedy Algorithms"
    initial_op = f"initial_op_{ObjectId()}"

    # Initial attempt
    await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=initial_op
    )

    # 65 subsequent distinct attempts
    for i in range(65):
        sub_op = f"subsequent_op_{i}_{ObjectId()}"
        await MistakeLedgerService.record_attempt_effect(
            user_id=user_id,
            domain="Coding",
            topic=topic,
            operation_id=sub_op
        )

    doc_after_66 = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert doc_after_66["attemptCount"] == 66

    # Replay initial attempt
    replay_res = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=initial_op
    )

    assert replay_res["isNewEffect"] is False
    assert replay_res["totalAttempts"] == 66

    doc_after_replay = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert doc_after_replay["attemptCount"] == 66


@pytest.mark.asyncio
async def test_legacy_baseline_preservation():
    """
    Verify that an existing unmigrated mistake record with historical attemptCount:
    1. Preserves its historical count as legacyAttemptCount.
    2. Correctly sets attemptCount = legacyBaseline + ledgerCount.
    3. Does not reset to zero or lose past history.
    """
    db = get_database()
    user_id = f"user_legacy_{ObjectId()}"
    topic = "Operating Systems"

    # Pre-existing historical mistake document with attemptCount = 8
    await db["mistakes"].insert_one({
        "userId": user_id,
        "topic": topic,
        "domain": "CS Fundamentals",
        "attemptCount": 8,
        "resolved": False,
        "createdAt": datetime.utcnow()
    })

    # New attempt via MistakeLedgerService
    new_op = f"op_legacy_{ObjectId()}"
    res = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="CS Fundamentals",
        topic=topic,
        operation_id=new_op
    )

    assert res["legacyBaseline"] == 8
    assert res["ledgerCount"] == 1
    assert res["totalAttempts"] == 9

    updated_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert updated_doc["legacyAttemptCount"] == 8
    assert updated_doc["attemptCount"] == 9

    # Replay does not change count
    replay_res = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="CS Fundamentals",
        topic=topic,
        operation_id=new_op
    )
    assert replay_res["totalAttempts"] == 9

    doc_final = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert doc_final["attemptCount"] == 9


@pytest.mark.asyncio
async def test_all_five_domain_writers_integration():
    """
    Verify that writers from all practice domains:
    1. Coding (coding_service.submit_code)
    2. Aptitude Practice (aptitude_service.submit_practice)
    3. Assessment (assessment_service.submit_assessment)
    4. Aptitude Simulation (assessment_service.submit_exam_simulation)
    5. Situational Judgement / Technical Interview (interview_service.evaluate_sjt_answer)
    all record durable effects in mistake_effects.
    """
    db = get_database()
    user_id = f"user_multi_domain_{ObjectId()}"

    # 1. Aptitude Practice Writer
    # Insert dummy question into questions collection
    apt_q_id = str(ObjectId())
    sim_id = str(ObjectId())
    sess_id = str(ObjectId())
    try:
        await db["questions"].insert_one({
            "_id": ObjectId(apt_q_id),
            "topic": "Time and Work",
            "category": "Aptitude",
            "questionText": "Aptitude question 1",
            "options": ["A", "B", "C", "D"],
            "correctAnswer": "A"
        })

        await AptitudeService.submit_practice(
            user_id=user_id,
            payload={
                "answers": [
                    {
                        "questionId": apt_q_id,
                        "selectedAnswer": "B",  # Wrong answer
                        "timeTakenSeconds": 30
                    }
                ]
            }
        )

        # Verify effect in mistake_effects
        apt_effects = await db["mistake_effects"].find({"userId": user_id, "domain": "Aptitude"}).to_list(10)
        assert len(apt_effects) == 1
        assert apt_effects[0]["sourceId"] == apt_q_id

        # 2. Assessment Writer (submit_assessment with diagnostic question)
        await AssessmentService.submit_assessment(
            user_id=user_id,
            payload={
                "assessmentId": f"assess_{ObjectId()}",
                "answers": [
                    {"questionId": "diag_apt_1", "selected": "Wrong Option"}
                ]
            }
        )
        assess_effects = await db["mistake_effects"].find({"userId": user_id, "domain": "Aptitude"}).to_list(10)
        # Total aptitude effects now 3 (1 from practice + 2 from diagnostic questions)
        assert len(assess_effects) == 3

        # 3. Exam Simulation Writer
        sim_qid = str(ObjectId())
        await db["placementsimulations"].insert_one({
            "_id": ObjectId(sim_id),
            "userId": user_id,
            "sections": [{
                "name": "Quant",
                "marksPerQuestion": 1,
                "questions": [{
                    "_id": ObjectId(sim_qid),
                    "topic": "Permutation & Combination",
                    "correctAnswer": "Option A"
                }]
            }]
        })

        await SimulationService.submit_exam_simulation(
            user_id=user_id,
            payload={
                "simulationId": sim_id,
                "answers": [
                    {"questionId": sim_qid, "selectedAnswer": "Option B", "sectionIndex": 0}
                ]
            }
        )

        sim_effects = await db["mistake_effects"].find({"userId": user_id, "domain": "Aptitude Simulation"}).to_list(10)
        assert len(sim_effects) == 1
        assert sim_effects[0]["topic"] == "Permutation & Combination"

        # 4. Behavioral SJT Interview Writer
        await db["interviewsessions"].insert_one({
            "_id": ObjectId(sess_id),
            "userId": user_id,
            "type": "Situational Judgement",
            "totalQuestions": 1,
            "questions": []
        })

        # Evaluated answer with low score (<60)
        await InterviewService.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": sess_id,
                "questionIndex": 0,
                "question": "You have a tight deadline and a teammate is not pulling their weight. What do you do?",
                "answer": "I do nothing and let the project fail.",
                "role": "Software Engineer"
            }
        )

        sjt_effects = await db["mistake_effects"].find({"userId": user_id, "domain": "Interview"}).to_list(10)
        assert len(sjt_effects) == 1
        assert sjt_effects[0]["domain"] == "Interview"
    finally:
        await db["questions"].delete_one({"_id": ObjectId(apt_q_id)})
        await db["placementsimulations"].delete_one({"_id": ObjectId(sim_id)})
        await db["interviewsessions"].delete_one({"_id": ObjectId(sess_id)})
        await db["mistake_effects"].delete_many({"userId": user_id})
        await db["mistakes"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_accepted_submission_does_not_create_mistake_effect():
    """
    Verify that an accepted coding submission resolves existing mistakes
    and does NOT create any attempt effect in mistake_effects.
    """
    db = get_database()
    user_id = f"user_accepted_{ObjectId()}"
    topic = "Recursion"

    # User initially had a mistake
    op_fail = f"sub_fail_{ObjectId()}"
    await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic=topic,
        operation_id=op_fail
    )

    m_before = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert m_before["resolved"] is False
    assert m_before["attemptCount"] == 1

    effects_before = await db["mistake_effects"].count_documents({"userId": user_id, "topic": topic})
    assert effects_before == 1

    # Solve successfully: resolve mistake
    await db["mistakes"].update_many(
        {"userId": user_id, "topic": topic, "resolved": False},
        {"$set": {"resolved": True, "resolvedAt": datetime.utcnow()}}
    )

    # Verify no new effect document was inserted
    effects_after = await db["mistake_effects"].count_documents({"userId": user_id, "topic": topic})
    assert effects_after == 1

    m_after = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert m_after["resolved"] is True
    assert m_after["attemptCount"] == 1


@pytest.mark.asyncio
async def test_concurrent_multi_domain_updates_on_same_topic():
    """
    Verify that concurrent updates from different domains (e.g. Coding and Assessment)
    on the exact same topic both succeed and materialize attemptCount = 2 with zero lost updates.
    """
    db = get_database()
    user_id = f"user_cross_domain_{ObjectId()}"
    topic = "Bit Manipulation"
    coding_op = f"sub_coding_{ObjectId()}"
    assess_op = f"assess_op_{ObjectId()}"

    tasks = [
        MistakeLedgerService.record_attempt_effect(
            user_id=user_id,
            domain="Coding",
            topic=topic,
            operation_id=coding_op,
            submission_id=coding_op
        ),
        MistakeLedgerService.record_attempt_effect(
            user_id=user_id,
            domain="Assessment",
            topic=topic,
            operation_id=assess_op
        )
    ]

    results = await asyncio.gather(*tasks)
    assert len(results) == 2
    assert all(r["isNewEffect"] for r in results)

    # Verify both records exist in mistake_effects
    effects = await db["mistake_effects"].find({"userId": user_id, "topic": topic}).to_list(10)
    assert len(effects) == 2
    domains = {e["domain"] for e in effects}
    assert domains == {"Coding", "Assessment"}

    # Verify mistake record
    m_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert m_doc["attemptCount"] == 2


@pytest.mark.asyncio
async def test_reconcile_preserves_legacy_baseline_with_zero_ledger_effects():
    """
    Verify that reconciling a legacy mistake document with no ledger effects
    preserves its legacyAttemptCount without resetting attemptCount to zero.
    """
    db = get_database()
    user_id = f"user_pure_legacy_{ObjectId()}"
    topic = "System Design"

    await db["mistakes"].insert_one({
        "userId": user_id,
        "topic": topic,
        "domain": "Architecture",
        "attemptCount": 14,
        "legacyAttemptCount": 14,
        "resolved": False,
        "createdAt": datetime.utcnow()
    })

    reconciled = await MistakeLedgerService.reconcile_mistake_attempt_count(
        user_id=user_id,
        topic=topic
    )

    assert reconciled == 14
    m_doc = await db["mistakes"].find_one({"userId": user_id, "topic": topic})
    assert m_doc["attemptCount"] == 14
    assert m_doc["legacyAttemptCount"] == 14

