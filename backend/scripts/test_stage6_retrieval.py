import sys
from pathlib import Path
sys.path.insert(0, r"d:\Interview-Pilot-AI\backend")

import asyncio
from services_py.aptitude_service import AptitudeService, is_valid_mcq, is_hr_or_behavioral

TEST_TOPICS = [
    "number-system",
    "percentages",
    "ratio-and-proportion",
    "averages",
    "profit-and-loss",
    "simple-interest",
    "time-and-work",
    "pipes-and-cisterns",
    "time-speed-distance",
    "problems-on-trains",
    "permutation-and-combination",
    "probability",
    "data-interpretation"
]

async def test_retrievals():
    print("=== TESTING PRACTICE RETRIEVAL ACROSS 13 TOPICS ===")
    
    total_checked = 0
    
    for tid in TEST_TOPICS:
        questions = await AptitudeService.get_practice_questions(tid, {"domain": "Aptitude", "difficulty": "All", "limit": 10})
        
        assert len(questions) > 0, f"No questions returned for topic {tid}"
        
        print(f"\n[TOPIC: {tid}] -> Returned {len(questions)} questions:")
        for q in questions:
            total_checked += 1
            qid = q.get("_id") or q.get("id")
            title = q.get("title")
            qtext = q.get("questionText") or ""
            opts = q.get("options") or []
            ans = q.get("correctAnswer")
            cat = q.get("category")
            q_tid = q.get("topicId")
            
            # 1. Topic match
            assert q_tid == tid, f"Question {qid} topicId '{q_tid}' != requested '{tid}'"
            
            # 2. No HR / Behavioral
            assert not is_hr_or_behavioral(q), f"Question {qid} is HR/behavioral!"
            assert cat.lower() == "aptitude", f"Question {qid} category '{cat}' != 'Aptitude'"
            
            # 3. No placeholder text
            assert "standard problem on" not in qtext.lower(), f"Placeholder detected in {qid}"
            assert "what is the answer" not in qtext.lower(), f"Placeholder detected in {qid}"
            
            # 4. MCQ structure valid
            assert is_valid_mcq(q) is True, f"Question {qid} invalid MCQ format"
            assert len(opts) >= 4, f"Question {qid} has fewer than 4 options ({len(opts)})"
            assert ans in opts, f"Question {qid} correctAnswer '{ans}' not in options"
            
            print(f"  - {qid} | {title} | Ans: {ans} | Opts: {len(opts)} | Valid MCQ: True")
            
    print(f"\nALL 13 TOPICS PASSED RETRIEVAL TESTS! Total questions checked: {total_checked}")

if __name__ == "__main__":
    asyncio.run(test_retrievals())
