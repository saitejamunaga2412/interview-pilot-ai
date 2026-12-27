import pytest
import os
from fastapi.testclient import TestClient
from bson import ObjectId

# Ensure we use test environment
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import app
from core.security import create_access_token

client = TestClient(app)

user_id = "6a240f93ad13b23e263211aa"
token = create_access_token({"id": user_id})
auth_headers = {
    "Authorization": f"Bearer {token}",
    "x-test-client": "interviewpilot-test-runner"
}

def test_company_get_empty_path():
    """Verify GET /api/company returns company list."""
    res = client.get("/api/company", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "companies" in data["data"]
    assert isinstance(data["data"]["companies"], list)

def test_company_get_all_alias():
    """Verify GET /api/company/all returns company list identical to /api/company."""
    res_base = client.get("/api/company", headers=auth_headers)
    res_all = client.get("/api/company/all", headers=auth_headers)
    assert res_all.status_code == 200
    data_all = res_all.json()
    assert data_all["success"] is True
    assert "companies" in data_all["data"]
    assert data_all["data"] == res_base.json()["data"]

def test_company_get_details():
    """Verify GET /api/company/Google returns company details and not intercepted by /all."""
    res = client.get("/api/company/Google", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "company" in data["data"]
    assert data["data"]["company"]["name"] == "Google"
    assert "progress" in data["data"]

def test_company_get_details_amazon():
    """Verify GET /api/company/Amazon returns Amazon details."""
    res = client.get("/api/company/Amazon", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["data"]["company"]["name"] == "Amazon"

def test_company_roadmap_generation():
    """Verify POST /api/company/roadmap generates roadmap."""
    # First get company to get an id
    c_res = client.get("/api/company/Google", headers=auth_headers)
    comp_id = c_res.json()["data"]["company"]["_id"]
    
    payload = {
        "companyId": str(comp_id),
        "timeframeDays": 30,
        "studentLevel": "Junior"
    }
    res = client.post("/api/company/roadmap", json=payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "roadmap" in data["data"]

def test_company_mentor_chat():
    """Verify POST /api/company/mentor-chat returns reply."""
    payload = {
        "companyName": "Google",
        "userLevel": "Junior",
        "history": [],
        "currentMessage": "How do I prepare for Google DSA rounds?"
    }
    res = client.post("/api/company/mentor-chat", json=payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "reply" in data["data"]
