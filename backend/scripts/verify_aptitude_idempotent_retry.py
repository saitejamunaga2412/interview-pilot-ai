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
from pymongo import MongoClient

client = TestClient(app, raise_server_exceptions=False)
user_id = "6a240f93ad13b23e263211aa"
token = create_access_token({"id": user_id})
headers = {
    "Authorization": f"Bearer {token}",
    "x-test-client": "interviewpilot-test-runner"
}

c = MongoClient("mongodb://127.0.0.1:27017")
db = c["interview_ai_test"]

q_id = "6a8b246935b19070e8167bae"
attempt_id = "idempotent_test_attempt_999"

# Count effects before
effects_before = db["mistake_effects"].count_documents({"userId": user_id, "sourceId": q_id})
print("Effects before:", effects_before)

# First submission
payload = {
    "attemptId": attempt_id,
    "topicId": "percentages",
    "mode": "practice",
    "answers": [{
        "questionId": q_id,
        "answer": "120", # Wrong
        "timeSpentSeconds": 20
    }]
}
r1 = client.post("/api/aptitude/practice/submit", json=payload, headers=headers)
assert r1.status_code == 200
effects_after_1 = db["mistake_effects"].count_documents({"userId": user_id, "sourceId": q_id})
print("Effects after 1st submit:", effects_after_1)

# Replay with identical attemptId
r2 = client.post("/api/aptitude/practice/submit", json=payload, headers=headers)
assert r2.status_code == 200
effects_after_2 = db["mistake_effects"].count_documents({"userId": user_id, "sourceId": q_id})
print("Effects after 2nd (replayed) submit:", effects_after_2)

assert effects_after_2 == effects_after_1, f"DUPLICATE EFFECT CREATED! {effects_after_1} vs {effects_after_2}"
print("IDEMPOTENT RETRY VERIFIED: Zero duplicate effects created on retry!")
c.close()

