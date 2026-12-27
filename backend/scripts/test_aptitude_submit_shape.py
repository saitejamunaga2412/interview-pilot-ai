import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

from fastapi.testclient import TestClient
from main import app
from core.security import create_access_token
import json

client = TestClient(app, raise_server_exceptions=False)
token = create_access_token({"id": "6a240f93ad13b23e263211aa"})
headers = {
    "Authorization": f"Bearer {token}",
    "x-test-client": "interviewpilot-test-runner"
}

# Fetch a question first
r = client.get("/api/aptitude/topics/percentages/practice?difficulty=Easy&limit=1", headers=headers)
q = r.json()["data"]["questions"][0]
print("Question ID:", q["_id"])
print("Question text:", q["questionText"])

# Submit an answer
submit_payload = {
    "attemptId": "test_attempt_001",
    "topicId": "percentages",
    "mode": "practice",
    "answers": [
        {
            "questionId": q["_id"],
            "answer": q["options"][0],
            "timeSpentSeconds": 15
        }
    ]
}

sub_res = client.post("/api/aptitude/practice/submit", json=submit_payload, headers=headers)
print("Submit Status:", sub_res.status_code)
print("Submit Response:", json.dumps(sub_res.json(), indent=2))

