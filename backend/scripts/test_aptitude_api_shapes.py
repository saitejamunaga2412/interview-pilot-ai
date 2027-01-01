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

print("1. GET /api/aptitude/topics")
r1 = client.get("/api/aptitude/topics", headers=headers)
print("Status:", r1.status_code, "Count:", len(r1.json().get("data", [])))
if r1.json().get("data"):
    print("Sample topic:", json.dumps(r1.json()["data"][0], indent=2)[:300])

print("\n2. GET /api/reasoning/topics")
r2 = client.get("/api/reasoning/topics", headers=headers)
print("Status:", r2.status_code, "Count:", len(r2.json().get("data", [])))
if r2.json().get("data"):
    print("Sample topic:", json.dumps(r2.json()["data"][0], indent=2)[:300])

print("\n3. GET /api/aptitude/topics/percentages")
r3 = client.get("/api/aptitude/topics/percentages", headers=headers)
print("Status:", r3.status_code)
if r3.status_code == 200:
    t_data = r3.json().get("data", {}).get("topic", {})
    print("Title:", t_data.get("title"))
    print("Formulas count:", len(t_data.get("formulas", [])))
    print("Shortcuts count:", len(t_data.get("shortcuts", [])))
    print("Worked examples count:", len(t_data.get("workedExamples", [])))

print("\n4. GET /api/reasoning/topics/number-series")
r4 = client.get("/api/reasoning/topics/number-series", headers=headers)
print("Status:", r4.status_code)
if r4.status_code == 200:
    t_data = r4.json().get("data", {}).get("topic", {})
    print("Title:", t_data.get("title"))
    print("Formulas count:", len(t_data.get("formulas", [])))
    print("Shortcuts count:", len(t_data.get("shortcuts", [])))

print("\n5. GET /api/aptitude/topics/percentages/practice")
r5 = client.get("/api/aptitude/topics/percentages/practice?difficulty=Easy&limit=3", headers=headers)
print("Status:", r5.status_code)
if r5.status_code == 200:
    q_data = r5.json().get("data", {}).get("questions", [])
    print("Questions count:", len(q_data))
    if q_data:
        print("Q1 Title:", q_data[0].get("title"))
        print("Q1 Options:", q_data[0].get("options"))
        print("Q1 Text:", q_data[0].get("questionText"))

print("\n6. GET /api/reasoning/topics/number-series/practice")
r6 = client.get("/api/reasoning/topics/number-series/practice?difficulty=Easy&limit=3", headers=headers)
print("Status:", r6.status_code)
if r6.status_code == 200:
    q_data = r6.json().get("data", {}).get("questions", [])
    print("Questions count:", len(q_data))
    if q_data:
        print("Q1 Title:", q_data[0].get("title"))
        print("Q1 Options:", q_data[0].get("options"))
        print("Q1 Text:", q_data[0].get("questionText"))
