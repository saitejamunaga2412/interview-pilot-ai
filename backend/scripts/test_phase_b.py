import sys
from pathlib import Path
sys.path.insert(0, r"d:\Interview-Pilot-AI\backend")

from starlette.testclient import TestClient
from main import app

def run_tests():
    test_cases = [
        {
            "num": 1,
            "url": "/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&mode=practice&limit=10",
            "req_diff": "Easy",
            "req_target": "None (mode=practice)"
        },
        {
            "num": 2,
            "url": "/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&companyName=TCS&mode=practice&limit=10",
            "req_diff": "Easy",
            "req_target": "companyName=TCS"
        },
        {
            "num": 3,
            "url": "/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Easy&examName=TCS%20NQT%202026&mode=practice&limit=10",
            "req_diff": "Easy",
            "req_target": "examName=TCS NQT 2026"
        },
        {
            "num": 4,
            "url": "/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Medium&companyName=TCS&mode=practice&limit=10",
            "req_diff": "Medium",
            "req_target": "companyName=TCS"
        },
        {
            "num": 5,
            "url": "/api/aptitude/topics/quantitative-aptitude/practice?difficulty=Medium&mode=practice&limit=10",
            "req_diff": "Medium",
            "req_target": "None (mode=practice)"
        }
    ]

    with TestClient(app) as client:
        for tc in test_cases:
            print(f"\n=======================================================")
            print(f"TEST {tc['num']}: {tc['url']}")
            print(f"=======================================================")
            res = client.get(tc['url'])
            status = res.status_code
            print(f"HTTP status: {status}")
            print(f"requested difficulty: {tc['req_diff']}")
            print(f"requested target/source: {tc['req_target']}")

            if status != 200:
                print("ERROR:", res.text)
                continue

            body = res.json()
            data = body.get("data", {})
            questions = data.get("questions", [])

            print(f"availableCount: {data.get('availableCount')}")
            print(f"appliedDifficulty: {data.get('appliedDifficulty')}")
            print(f"appliedTarget/filter information if returned: companyName/examName requested: {tc['req_target']}, insufficientVerified: {data.get('insufficientVerified')}")
            print(f"sourceDistribution: {data.get('sourceDistribution')}")

            first_3 = questions[:3]
            titles = [q.get("title") or q.get("questionText", "")[:40] for q in first_3]
            diffs = [q.get("difficulty") for q in first_3]
            topic_ids = [q.get("topicId") or q.get("topic") for q in first_3]
            sources = [
                f"company:{q.get('companyName') or q.get('companies')}|exam:{q.get('examName')}|source:{q.get('questionSource') or (q.get('provenance') or {}).get('sourceType')}"
                for q in first_3
            ]

            print(f"first 3 question titles: {titles}")
            print(f"first 3 question difficulty values: {diffs}")
            print(f"first 3 topicIds: {topic_ids}")
            print(f"first 3 company/exam/source values: {sources}")

if __name__ == "__main__":
    run_tests()
