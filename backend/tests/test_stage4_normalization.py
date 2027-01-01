import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from starlette.testclient import TestClient
from main import app
from core.database import get_database
from services_py.aptitude_service import is_valid_mcq, is_hr_or_behavioral

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# 1. Canonical Topic Mapping Test
@pytest.mark.asyncio
async def test_canonical_topic_mapping():
    db = get_database()
    l_topics = await db["learningtopics"].find({}).to_list(200)
    catalog_ids = {t["topicId"] for t in l_topics}

    # Verify key canonical IDs exist in catalog
    expected_ids = [
        "time-and-work", "profit-and-loss", "percentages", "pipes-and-cisterns",
        "ratio-and-proportion", "time-speed-distance", "problems-on-trains",
        "number-system", "averages", "simple-interest", "compound-interest",
        "permutation-and-combination", "probability", "data-interpretation",
        "number-series", "blood-relations", "syllogisms", "coding-decoding",
        "hr-interview", "sliding-window", "two-pointers"
    ]
    for cid in expected_ids:
        assert cid in catalog_ids, f"Canonical topicId '{cid}' missing from learningtopics catalog"

# 2. TopicId Normalization Test
@pytest.mark.asyncio
async def test_topic_id_normalization():
    db = get_database()
    questions = await db["questions"].find({}).to_list(200)
    assert len(questions) == 67

    for q in questions:
        assert q.get("topicId") is not None, f"Question {q['_id']} has null topicId"
        assert isinstance(q["topicId"], str) and len(q["topicId"]) > 0

# 3. Category Normalization Test
@pytest.mark.asyncio
async def test_category_normalization():
    db = get_database()
    # HR questions must be in HR category, not Aptitude
    hr_questions = await db["questions"].find({"topicId": "hr-interview"}).to_list(100)
    assert len(hr_questions) == 12
    for q in hr_questions:
        assert q["category"] == "HR"

    # Coding questions must be in DSA category, not HR
    coding_questions = await db["questions"].find({"type": "coding"}).to_list(100)
    assert len(coding_questions) == 2
    for q in coding_questions:
        assert q["category"] == "DSA"
        assert q["topicId"] in ["sliding-window", "two-pointers"]

    # Aptitude questions must be in Aptitude category
    apt_questions = await db["questions"].find({"category": "Aptitude"}).to_list(100)
    assert len(apt_questions) == 44
    for q in apt_questions:
        assert not is_hr_or_behavioral(q)

# 4. Question Type Validation Test
@pytest.mark.asyncio
async def test_question_type_validation():
    db = get_database()
    questions = await db["questions"].find({}).to_list(200)
    
    for q in questions:
        if q.get("type") == "MCQ":
            assert is_valid_mcq(q) is True
            assert isinstance(q.get("options"), list)
            assert len(q["options"]) >= 2
            assert q.get("correctAnswer") in q["options"]
        elif q.get("type") == "coding":
            assert q.get("category") == "DSA"
            assert len(q.get("options", [])) == 0
            assert q.get("starterCode") is not None
        elif q.get("type") == "Behavioral":
            assert q.get("category") == "HR"
            assert len(q.get("options", [])) == 0
            assert "correctAnswer" not in q or q.get("correctAnswer") is None
        elif q.get("type") == "SJT":
            assert q.get("category") == "HR"
            assert len(q.get("options", [])) == 4
            assert q.get("correctAnswer") in q["options"]

# 5. Placeholder Invariant Test (Updated in Stage 6 to assert 0 placeholders remain)
@pytest.mark.asyncio
async def test_placeholder_detection():
    db = get_database()
    cursor = db["questions"].find({
        "$or": [
            {"questionText": {"$regex": "standard problem on", "$options": "i"}},
            {"questionText": {"$regex": "what is the answer\\?", "$options": "i"}},
            {"title": {"$regex": "standard problem on", "$options": "i"}},
            {"title": {"$regex": "what is the answer", "$options": "i"}},
            {"options": ["A", "B", "C", "D"]},
            {"explanation": {"$regex": "^Explanation for", "$options": "i"}}
        ]
    })
    placeholders = await cursor.to_list(100)
    assert len(placeholders) == 0, f"Expected 0 placeholder questions, found {len(placeholders)}: {[p.get('_id') for p in placeholders]}"

# 6. Duplicate Detection Test
@pytest.mark.asyncio
async def test_duplicate_detection():
    db = get_database()
    questions = await db["questions"].find({}).to_list(200)
    seen_texts = set()
    duplicates = []
    for q in questions:
        text = (q.get("questionText") or q.get("title") or "").strip().lower()
        if text in seen_texts:
            duplicates.append(text)
        seen_texts.add(text)
    assert len(duplicates) == 0, f"Found duplicate question texts: {duplicates}"

# 7. Migration Idempotency Test
@pytest.mark.asyncio
async def test_migration_idempotency():
    from scripts.migrate_question_metadata import MIGRATION_MAPPINGS
    db = get_database()
    # Check that applying migration rules produces zero pending changes
    pending_updates = 0
    for qid_str, target_meta in MIGRATION_MAPPINGS.items():
        from core.database import to_object_id
        doc = await db["questions"].find_one({"_id": to_object_id(qid_str)})
        assert doc is not None
        for k, v in target_meta.items():
            if doc.get(k) != v:
                pending_updates += 1
    assert pending_updates == 0, f"Database is not idempotent; {pending_updates} fields differ from target mapping"

# 8. Post-Migration API Filtering Test (including all tested topics & TCS)
def test_post_migration_api_filtering(client):
    topics = [
        ("time-and-work", "aptitude", "time-and-work"),
        ("profit-and-loss", "aptitude", "profit-and-loss"),
        ("percentages", "aptitude", "percentages"),
        ("pipes-and-cisterns", "aptitude", "pipes-and-cisterns"),
        ("number-series", "reasoning", "number-series"),
        ("blood-relations", "reasoning", "blood-relations"),
        ("syllogisms", "reasoning", "syllogisms"),
    ]
    for slug, domain, expected_topic_id in topics:
        res = client.get(f"/api/{domain}/topics/{slug}/practice?difficulty=all")
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        questions = data["data"]["questions"]
        assert len(questions) > 0
        for q in questions:
            assert q["category"].lower() == domain.lower()
            assert q["type"] == "MCQ"
            assert q["topicId"] == expected_topic_id

def test_tcs_target_filtering(client):
    # Test TCS target-aware request: should return TCS question first if available,
    # and safe fallback within the same topic (never returning unrelated topics or HR)
    res = client.get("/api/aptitude/topics/probability/practice?difficulty=all&companyName=TCS")
    assert res.status_code == 200
    data = res.json()
    questions = data["data"]["questions"]
    assert len(questions) > 0
    # First question is TCS NQT Style Probability
    assert "TCS" in (questions[0].get("companies") or []) or questions[0].get("companyName") == "TCS" or "tcs" in questions[0].get("title", "").lower()
    for q in questions:
        assert q["category"] == "Aptitude"
        assert q["topicId"] == "probability"
        assert q["type"] == "MCQ"
