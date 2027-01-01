import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from starlette.testclient import TestClient
from main import app
from services_py.aptitude_service import aptitude_service, is_valid_mcq, is_hr_or_behavioral, CANONICAL_PARENT_CHILDREN

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# 1. quantitative-aptitude default Practice request
def test_quantitative_aptitude_default_practice(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&mode=practice&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data["questions"]
    assert len(questions) == 10
    assert data["availableCount"] == 10
    assert data["appliedDifficulty"] == "Easy"
    for q in questions:
        assert q["category"] == "Aptitude"
        assert is_valid_mcq(q)
        assert not is_hr_or_behavioral(q)

# 2. Easy difficulty with TCS target
def test_easy_difficulty_with_tcs_target(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&companyName=TCS&mode=practice&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data["questions"]
    assert len(questions) == 10
    # Since DB TCS questions are Medium, appliedDifficulty adapts to Medium
    assert data["appliedDifficulty"] == "Medium"
    # Company questions are returned
    has_tcs = any(q.get("companyName") == "TCS" or "TCS" in (q.get("companies") or []) for q in questions)
    assert has_tcs

# 3. Medium difficulty with TCS target
def test_medium_difficulty_with_tcs_target(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Medium&companyName=TCS&mode=practice&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data["questions"]
    assert len(questions) == 10
    assert data["appliedDifficulty"] == "Medium"
    for q in questions[:3]:
        assert q["difficulty"] == "Medium"

# 4. TCS NQT 2026 target mapping
def test_tcs_nqt_2026_target_mapping(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&examName=TCS%20NQT%202026&mode=practice&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data["questions"]
    assert len(questions) == 10
    # Verify TCS questions are returned via the mapped target
    tcs_count = sum(1 for q in questions if q.get("companyName") == "TCS" or "TCS" in (q.get("companies") or []))
    assert tcs_count > 0

# 5. parent-topic aggregation
def test_parent_topic_aggregation(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&limit=10")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    topic_ids = {q.get("topicId") for q in questions}
    # Should contain questions from legitimate child topics like percentages, profit-and-loss, etc.
    valid_children = set(CANONICAL_PARENT_CHILDREN["quantitative-aptitude"])
    assert any(tid in valid_children for tid in topic_ids)
    for tid in topic_ids:
        assert tid in valid_children or tid == "quantitative-aptitude"

# 6. zero-result filter behavior
def test_zero_result_filter_behavior(client):
    # Requesting a strict source that has 0 questions
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&sourceType=official_sample&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["availableCount"] == 0
    assert len(data["questions"]) == 0

# 7. no global fallback
def test_no_global_fallback(client):
    res = client.get("/api/aptitude/topics/completely-fictional-topic-404/practice?difficulty=Easy&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["availableCount"] == 0
    assert len(data["questions"]) == 0

# 8. no HR/behavioral leakage
def test_no_hr_behavioral_leakage(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=all&limit=20")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    for q in questions:
        assert q["category"] == "Aptitude"
        assert not is_hr_or_behavioral(q)
        text = (q.get("questionText") or q.get("title") or "").lower()
        assert "tell me about a time" not in text
        assert "behavioral" not in text

# 9. child-topic isolation
def test_child_topic_isolation(client):
    # Request percentages topic specifically
    res = client.get("/api/aptitude/topics/percentages/practice?difficulty=all&limit=10")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    for q in questions:
        topic_lower = (q.get("topic") or "").lower()
        subcat_lower = (q.get("subCategory") or "").lower()
        assert "percent" in topic_lower or "percent" in subcat_lower or q.get("topicId") == "percentages"
        # Must not contain time and work
        assert "work" not in topic_lower and "work" not in subcat_lower

# 10. sourceDistribution correctness
def test_source_distribution_correctness(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    dist = data["sourceDistribution"]
    assert isinstance(dist, dict)
    assert "previous_year" in dist
    assert "company_style" in dist
    assert "curated" in dist
    total_in_dist = sum(dist.values())
    assert total_in_dist == len(data["questions"])

# 11. appliedDifficulty correctness
def test_applied_difficulty_correctness(client):
    # When requesting Easy TCS where only Medium exists:
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&companyName=TCS&limit=10")
    assert res.status_code == 200
    assert res.json()["data"]["appliedDifficulty"] == "Medium"

    # When requesting Easy without company filter (where Easy questions exist):
    res2 = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&limit=10")
    assert res2.status_code == 200
    assert res2.json()["data"]["appliedDifficulty"] == "Easy"

# 12. manual difficulty switching
def test_manual_difficulty_switching(client):
    # User can request Easy, Medium, and Hard explicitly
    for diff in ["Easy", "Medium", "Hard"]:
        res = client.get(f"/api/aptitude/topics/quantitative-aptitude/practice?difficulty={diff}&limit=10")
        assert res.status_code == 200
        assert len(res.json()["data"]["questions"]) > 0
