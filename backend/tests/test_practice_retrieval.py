import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from starlette.testclient import TestClient
from main import app
from services_py.aptitude_service import aptitude_service, is_valid_mcq, is_hr_or_behavioral

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# 1. Category Filtering: Aptitude vs Reasoning vs HR separation
def test_category_filtering(client):
    # Aptitude request must only yield Aptitude category
    res_apt = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy")
    assert res_apt.status_code == 200
    apt_questions = res_apt.json()["data"]["questions"]
    assert len(apt_questions) > 0
    for q in apt_questions:
        assert q["category"] == "Aptitude"
        assert q["category"] != "HR"
        assert q["category"] != "Reasoning"

    # Reasoning request must only yield Reasoning category
    res_reason = client.get("/api/reasoning/topics/number-series/practice?difficulty=Easy")
    assert res_reason.status_code == 200
    reason_questions = res_reason.json()["data"]["questions"]
    assert len(reason_questions) > 0
    for q in reason_questions:
        assert q["category"] == "Reasoning"
        assert q["category"] != "Aptitude"
        assert q["category"] != "HR"

# 2. Topic Filtering: questions match requested topic, not other topics
def test_topic_filtering(client):
    res = client.get("/api/aptitude/topics/percentages/practice?difficulty=all")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    assert len(questions) > 0
    for q in questions:
        topic_lower = (q.get("topic") or "").lower()
        subcat_lower = (q.get("subCategory") or "").lower()
        assert "percent" in topic_lower or "percent" in subcat_lower
        # Must not contain time and work
        assert "work" not in topic_lower and "work" not in subcat_lower

# 3. Difficulty Filtering: requested difficulty is prioritized
def test_difficulty_filtering(client):
    # When Easy is requested for time-and-work, the first question must be Easy
    res_easy = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy")
    assert res_easy.status_code == 200
    q_easy = res_easy.json()["data"]["questions"]
    assert len(q_easy) > 0
    assert q_easy[0]["difficulty"].lower() == "easy"

    # When Hard is requested for time-and-work, the first question must be Hard
    res_hard = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Hard")
    assert res_hard.status_code == 200
    q_hard = res_hard.json()["data"]["questions"]
    assert len(q_hard) > 0
    assert q_hard[0]["difficulty"].lower() == "hard"

# 4. Target / Source Parameters: preserves and applies sourceType, companyName, examName
def test_target_source_parameters(client):
    # Test examName filter
    res_exam = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&examName=SSC%20CGL")
    assert res_exam.status_code == 200
    q_exam = res_exam.json()["data"]["questions"]
    assert len(q_exam) > 0
    assert q_exam[0].get("examName") == "SSC CGL"

    # Test companyName filter
    res_co = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&companyName=Amazon")
    assert res_co.status_code == 200
    q_co = res_co.json()["data"]["questions"]
    assert len(q_co) > 0
    # First question should match Amazon
    first = q_co[0]
    is_amazon = (first.get("companyName") == "Amazon" or "Amazon" in (first.get("companies") or []))
    assert is_amazon

    # Test sourceType filter
    res_src = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&sourceType=previous_year")
    assert res_src.status_code == 200
    data_src = res_src.json()["data"]
    assert len(data_src["questions"]) == 1
    assert data_src["questions"][0].get("questionSource") == "previous_year"
    assert data_src["sourceDistribution"]["previous_year"] == 1
    assert data_src["insufficientVerified"] is True

# 5. Safe Fallback Hierarchy: target miss falls back within SAME topic, never globally
def test_safe_fallback_hierarchy(client):
    # Requesting a company not present in time-and-work (e.g. NonexistentCo)
    res = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&companyName=NonexistentCo")
    assert res.status_code == 200
    data = res.json()
    questions = data["data"]["questions"]
    # Falls back safely within Time and Work
    assert len(questions) > 0
    for q in questions:
        topic_lower = (q.get("topic") or "").lower()
        subcat_lower = (q.get("subCategory") or "").lower()
        assert "work" in topic_lower or "work" in subcat_lower
        assert q["category"] == "Aptitude"

# 6. No Global find({}) Fallback
def test_no_global_find_fallback(client):
    # Nonexistent topic must return 0 questions, NEVER fall back to random database questions
    res = client.get("/api/aptitude/topics/completely-unknown-topic-xyz/practice?difficulty=Easy")
    assert res.status_code == 200
    data = res.json()
    assert data["data"]["questions"] == []
    assert data["data"]["availableCount"] == 0

# 7. Nonexistent Topic: returns controlled 200 OK with empty questions list
def test_nonexistent_topic(client):
    res = client.get("/api/aptitude/topics/nonexistent-topic/practice?difficulty=Easy")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["data"]["questions"] == []
    assert data["data"]["availableCount"] == 0

# 8. MCQ Format Validation and HR Exclusion
def test_mcq_format_and_hr_exclusion(client):
    # Verify the exact bug: HR question must never be returned
    res = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    assert len(questions) > 0

    for q in questions:
        # Every question must be a valid MCQ
        assert is_valid_mcq(q) is True
        assert is_hr_or_behavioral(q) is False
        assert len(q.get("options", [])) >= 2
        assert q.get("type") == "MCQ"

        # Explicitly verify the observed defective HR question is not present
        text = (q.get("questionText") or q.get("title") or "").lower()
        assert "tell me about a time you failed or made a mistake" not in text
        assert "why do you want to work here" not in text
        assert "teamwork question" not in text

# 9. Multiple Topics: verify multiple aptitude and reasoning topics
@pytest.mark.parametrize("topic_slug,domain,expected_keyword", [
    ("time-and-work", "aptitude", "work"),
    ("profit-and-loss", "aptitude", "profit"),
    ("percentages", "aptitude", "percent"),
    ("number-series", "reasoning", "number series"),
    ("blood-relations", "reasoning", "blood relations"),
    ("syllogisms", "reasoning", "syllogism"),
])
def test_multiple_topics(client, topic_slug, domain, expected_keyword):
    res = client.get(f"/api/{domain}/topics/{topic_slug}/practice?difficulty=all")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    questions = data["data"]["questions"]
    assert len(questions) > 0
    for q in questions:
        assert q["category"].lower() == domain.lower()
        assert q["type"] == "MCQ"
        assert is_hr_or_behavioral(q) is False
        topic_lower = (q.get("topic") or "").lower()
        subcat_lower = (q.get("subCategory") or "").lower()
        assert expected_keyword in topic_lower or expected_keyword in subcat_lower
