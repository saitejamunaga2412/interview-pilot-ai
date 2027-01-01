import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import asyncio
import json
from collections import Counter
from core.database import get_database

async def post_audit():
    db = get_database()
    questions = await db["questions"].find({}).to_list(200)
    l_topics = await db["learningtopics"].find({}).to_list(200)
    valid_topic_ids = {t["topicId"] for t in l_topics}

    total = len(questions)
    assert total == 67, f"Expected 67 questions, found {total}"

    null_topic_ids = [str(q["_id"]) for q in questions if not q.get("topicId")]
    assert len(null_topic_ids) == 0, f"Found null topicIds: {null_topic_ids}"

    invalid_topic_ids = [q["topicId"] for q in questions if q.get("topicId") not in valid_topic_ids]
    assert len(invalid_topic_ids) == 0, f"Found invalid topicIds: {invalid_topic_ids}"

    # Category checks
    cats = Counter(q.get("category") for q in questions)
    types = Counter(q.get("type") for q in questions)

    # Check: no HR questions categorized as Aptitude
    hr_in_apt = [
        str(q["_id"]) for q in questions
        if q.get("category") == "Aptitude" and (
            "tell me about a time" in (q.get("questionText") or "").lower() or
            "why do you want to work here" in (q.get("questionText") or "").lower() or
            "teamwork" in (q.get("questionText") or "").lower()
        )
    ]
    assert len(hr_in_apt) == 0, f"Found HR in Aptitude: {hr_in_apt}"

    # Check: no coding questions categorized as HR
    coding_in_hr = [
        str(q["_id"]) for q in questions
        if q.get("category") == "HR" and q.get("type") == "coding"
    ]
    assert len(coding_in_hr) == 0, f"Found coding in HR: {coding_in_hr}"

    # Check: coding records remain coding records
    coding_records = [q for q in questions if q.get("type") == "coding"]
    assert len(coding_records) == 2, f"Expected 2 coding records, found {len(coding_records)}"
    for cr in coding_records:
        assert cr.get("category") == "DSA"
        assert cr.get("topicId") in ["sliding-window", "two-pointers"]
        assert len(cr.get("options", [])) == 0

    # MCQ structure validation
    mcq_records = [q for q in questions if q.get("type") == "MCQ"]
    assert len(mcq_records) == 65
    for m in mcq_records:
        assert isinstance(m.get("options"), list) and len(m["options"]) >= 2
        assert m.get("correctAnswer") in m["options"]
        assert m.get("questionText") or m.get("title")

    summary = {
        "status": "ALL_PASSED",
        "total_questions": total,
        "categories": dict(cats),
        "types": dict(types),
        "topicId_coverage": f"{total - len(null_topic_ids)}/{total} (100%)",
        "valid_topicIds_in_catalog": f"{total - len(invalid_topic_ids)}/{total} (100%)"
    }
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    asyncio.run(post_audit())
