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

# 1. Category Isolation
def test_category_isolation(client):
    # Aptitude route must only return Aptitude questions
    res_apt = client.get("/api/aptitude/topics/percentages/practice?difficulty=all")
    assert res_apt.status_code == 200
    for q in res_apt.json()["data"]["questions"]:
        assert q["category"] == "Aptitude"
        assert q["category"] not in ("Reasoning", "HR", "DSA")

    # Reasoning route must only return Reasoning questions
    res_rsn = client.get("/api/reasoning/topics/syllogisms/practice?difficulty=all")
    assert res_rsn.status_code == 200
    for q in res_rsn.json()["data"]["questions"]:
        assert q["category"] == "Reasoning"
        assert q["category"] not in ("Aptitude", "HR", "DSA")

    # Cross-domain leak prevention: asking for reasoning topic on aptitude router returns empty
    res_cross = client.get("/api/aptitude/topics/syllogisms/practice?difficulty=all")
    assert res_cross.status_code == 200
    assert res_cross.json()["data"]["questions"] == []

# 2. Parent-Child Topic Aggregation
def test_parent_child_topic_aggregation(client):
    # Quantitative Aptitude parent aggregation
    res_quant = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=all&limit=20")
    assert res_quant.status_code == 200
    quant_qs = res_quant.json()["data"]["questions"]
    assert len(quant_qs) >= 10
    quant_topics = {q.get("topic") for q in quant_qs}
    assert len(quant_topics) > 1  # Aggregates across multiple child topics
    for q in quant_qs:
        assert q["category"] == "Aptitude"

    # Logical Reasoning parent aggregation
    res_rsn = client.get("/api/reasoning/topics/logical-reasoning/practice?difficulty=all&limit=20")
    assert res_rsn.status_code == 200
    rsn_qs = res_rsn.json()["data"]["questions"]
    assert len(rsn_qs) == 9  # All 9 reasoning questions aggregated
    rsn_topics = {q.get("topic") for q in rsn_qs}
    assert "Syllogisms" in rsn_topics
    assert "Blood Relations" in rsn_topics
    assert "Number Series" in rsn_topics
    for q in rsn_qs:
        assert q["category"] == "Reasoning"

# 3. Canonical Topic ID Mapping
def test_canonical_topic_id_mapping(client):
    # Child topic Percentages (Example A)
    res_p = client.get("/api/aptitude/topics/percentages/practice?difficulty=all")
    assert res_p.status_code == 200
    for q in res_p.json()["data"]["questions"]:
        t = (q.get("topic") or "").lower()
        sub = (q.get("subCategory") or "").lower()
        assert "percent" in t or "percent" in sub
        assert "work" not in t and "work" not in sub

    # Child topic Time and Work (Example B)
    res_tw = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all")
    assert res_tw.status_code == 200
    for q in res_tw.json()["data"]["questions"]:
        t = (q.get("topic") or "").lower()
        sub = (q.get("subCategory") or "").lower()
        assert "work" in t or "work" in sub
        assert "profit" not in t and "loss" not in t

# 4. Difficulty Filtering (Easy, Medium, Hard independently)
def test_difficulty_filtering_independent(client):
    # Test Hard on Percentages (has 2 Hard questions)
    res_hard = client.get("/api/aptitude/topics/percentages/practice?difficulty=Hard&limit=10")
    assert res_hard.status_code == 200
    data_hard = res_hard.json()["data"]
    assert data_hard["appliedDifficulty"] == "Hard"
    assert data_hard["availableCount"] == 2
    for q in data_hard["questions"]:
        assert q["difficulty"] == "Hard"

    # Test Easy on Time and Work (has 1 Easy question)
    res_easy = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy&limit=10")
    assert res_easy.status_code == 200
    data_easy = res_easy.json()["data"]
    assert data_easy["appliedDifficulty"] == "Easy"
    assert data_easy["availableCount"] == 1
    assert data_easy["questions"][0]["difficulty"] == "Easy"

# 5. Insufficient-Question Fallback
def test_insufficient_question_fallback(client):
    # Number System has 0 Easy questions (has Medium and Hard)
    res = client.get("/api/aptitude/topics/number-system/practice?difficulty=Easy&limit=10")
    assert res.status_code == 200
    data = res.json()["data"]
    # Fallback policy: adapts to Medium
    assert data["appliedDifficulty"] == "Medium"
    assert data["availableCount"] == 2
    for q in data["questions"]:
        assert q["difficulty"] == "Medium"

# 6. Exam Pattern Mapping
def test_exam_pattern_mapping(client):
    # TCS company mapping on percentages
    res_tcs = client.get("/api/aptitude/topics/percentages/practice?companyName=TCS&difficulty=all&limit=10")
    assert res_tcs.status_code == 200
    data_tcs = res_tcs.json()["data"]
    assert len(data_tcs["questions"]) == 1
    assert data_tcs["questions"][0]["companyName"] == "TCS"
    assert "TCS" in data_tcs["questions"][0]["companies"]

    # SSC CGL exam pattern mapping on Time and Work
    res_ssc = client.get("/api/aptitude/topics/time-and-work/practice?examName=SSC%20CGL&difficulty=all&limit=10")
    assert res_ssc.status_code == 200
    data_ssc = res_ssc.json()["data"]
    assert len(data_ssc["questions"]) == 1
    assert data_ssc["questions"][0]["examName"] == "SSC CGL"

# 7. Source Filtering
def test_source_filtering(client):
    # previous_year filter
    res_py = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&sourceType=previous_year")
    assert res_py.status_code == 200
    data_py = res_py.json()["data"]
    assert len(data_py["questions"]) == 1
    assert data_py["questions"][0]["questionSource"] == "previous_year"

    # company_style filter
    res_cs = client.get("/api/aptitude/topics/percentages/practice?difficulty=all&sourceType=company_style")
    assert res_cs.status_code == 200
    data_cs = res_cs.json()["data"]
    assert len(data_cs["questions"]) == 1
    assert data_cs["questions"][0]["questionSource"] == "company_style"

# 8. Exclusion of HR Questions
def test_exclusion_of_hr_questions(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=all&limit=50")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    for q in questions:
        assert q["category"] != "HR"
        assert not is_hr_or_behavioral(q)
        text = (q.get("questionText") or q.get("title") or "").lower()
        assert "tell me about a time" not in text
        assert "behavioral" not in text

# 9. Exclusion of DSA Coding Questions
def test_exclusion_of_dsa_coding_questions(client):
    res = client.get("/api/aptitude/topics/quantitative-aptitude/practice?difficulty=all&limit=50")
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    for q in questions:
        assert q["category"] != "DSA"
        assert q.get("type") in ("MCQ", "mcq")
        assert q.get("type") != "coding"

# 10. Empty-Result Behavior
def test_empty_result_behavior(client):
    # Nonexistent topic returns controlled 200 OK with empty questions list
    res = client.get("/api/aptitude/topics/completely-fictional-topic-999/practice?difficulty=Easy")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["data"]["questions"] == []
    assert data["data"]["availableCount"] == 0

# 11. Question Provenance Display & Verification Preservation
def test_question_provenance_metadata(client):
    # Verify synthetic company questions have verified=false
    res = client.get("/api/aptitude/topics/percentages/practice?companyName=TCS&difficulty=all")
    assert res.status_code == 200
    q = res.json()["data"]["questions"][0]
    assert q["questionSource"] == "company_style"
    prov = q.get("provenance") or {}
    assert prov.get("verified") is False
    assert q.get("verified") is False

