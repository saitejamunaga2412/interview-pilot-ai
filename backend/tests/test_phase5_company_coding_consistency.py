"""
Phase 5 (TEST-04): Regression tests for companyTags / companies and questions / problems
query consistency across CodingService (Coding Arena) and CompanyService (Company Preparation).

Runs strictly against local interview_ai_test.
"""

import pytest
from bson import ObjectId
from httpx import ASGITransport, AsyncClient

from core.database import get_database
from core.security import create_access_token, hash_password
from main import app


@pytest.mark.asyncio
async def test_coding_arena_company_filter_supports_company_tags_companies_and_deduplicates():
    db = get_database()
    assert db.name == "interview_ai_test"

    tag_only_id = ObjectId()
    comp_only_id = ObjectId()
    both_id = ObjectId()
    other_id = ObjectId()

    await db["questions"].insert_many([
        {
            "_id": tag_only_id,
            "title": "Tag Only Challenge",
            "slug": "tag-only-challenge",
            "type": "coding",
            "difficulty": "Easy",
            "companyTags": ["Phase5Corp"],
        },
        {
            "_id": comp_only_id,
            "title": "Companies Only Challenge",
            "slug": "companies-only-challenge",
            "type": "coding",
            "difficulty": "Medium",
            "companies": ["Phase5Corp"],
        },
        {
            "_id": both_id,
            "title": "Both Fields Challenge",
            "slug": "both-fields-challenge",
            "type": "coding",
            "difficulty": "Hard",
            "companyTags": ["Phase5Corp"],
            "companies": ["Phase5Corp"],
        },
        {
            "_id": other_id,
            "title": "Other Corp Challenge",
            "slug": "other-corp-challenge",
            "type": "coding",
            "difficulty": "Easy",
            "companyTags": ["OtherCorp"],
        },
    ])

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.get("/api/coding/problems?company=Phase5Corp")
            assert res.status_code == 200
            items = res.json()["data"]
            returned_ids = [item["id"] for item in items]

            assert len(returned_ids) == 3
            assert set(returned_ids) == {str(tag_only_id), str(comp_only_id), str(both_id)}

            empty_res = await client.get("/api/coding/problems?company=NonExistentCorp")
            assert empty_res.status_code == 200
            assert empty_res.json()["data"] == []
    finally:
        await db["questions"].delete_many(
            {"_id": {"$in": [tag_only_id, comp_only_id, both_id, other_id]}}
        )


@pytest.mark.asyncio
async def test_company_preparation_supports_company_tags_companies_all_and_empty_directory():
    db = get_database()
    assert db.name == "interview_ai_test"

    user_id = ObjectId()
    comp_id = ObjectId()
    q_tag_id = ObjectId()
    q_comp_id = ObjectId()
    q_both_id = ObjectId()
    q_all_id = ObjectId()
    p_comp_id = ObjectId()
    p_tag_id = ObjectId()
    p_both_id = ObjectId()
    p_all_id = ObjectId()

    await db["users"].insert_one({
        "_id": user_id,
        "name": "Phase5 Tester",
        "email": "phase5_company_tester@example.test",
        "password": hash_password("TestPass123!"),
        "role": "student",
        "isActive": True,
        "tokenVersion": 0,
    })
    token = create_access_token({"id": str(user_id), "role": "student", "tokenVersion": 0})
    headers = {"Authorization": f"Bearer {token}"}

    # Verify empty directory returns [] cleanly when no companyprofiles exist
    prev_profiles = await db["companyprofiles"].find({}).to_list(50)
    await db["companyprofiles"].delete_many({})
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            empty_dir = await client.get("/api/company/all", headers=headers)
            assert empty_dir.status_code == 200
            assert empty_dir.json()["data"]["companies"] == []

        await db["companyprofiles"].insert_one({
            "_id": comp_id,
            "name": "Phase5Tech",
            "category": "Product",
            "difficulty": "Medium",
        })
        await db["questions"].insert_many([
            {
                "_id": q_tag_id,
                "title": "Aptitude via companyTags",
                "category": "Aptitude",
                "difficulty": "Easy",
                "companyTags": ["Phase5Tech"],
            },
            {
                "_id": q_comp_id,
                "title": "Reasoning via companies",
                "category": "Reasoning",
                "difficulty": "Medium",
                "companies": ["Phase5Tech"],
            },
            {
                "_id": q_both_id,
                "title": "Aptitude via both fields",
                "category": "Aptitude",
                "difficulty": "Hard",
                "companyTags": ["Phase5Tech"],
                "companies": ["Phase5Tech"],
            },
            {
                "_id": q_all_id,
                "title": "General Aptitude All",
                "category": "Aptitude",
                "difficulty": "Easy",
                "companies": ["All"],
            },
        ])
        await db["problems"].insert_many([
            {
                "_id": p_comp_id,
                "title": "Problem via companies",
                "slug": "p-comp-phase5",
                "difficulty": "Easy",
                "companies": ["Phase5Tech"],
            },
            {
                "_id": p_tag_id,
                "title": "Problem via companyTags",
                "slug": "p-tag-phase5",
                "difficulty": "Medium",
                "companyTags": ["Phase5Tech"],
            },
            {
                "_id": p_both_id,
                "title": "Problem via both",
                "slug": "p-both-phase5",
                "difficulty": "Hard",
                "companies": ["Phase5Tech"],
                "companyTags": ["Phase5Tech"],
            },
            {
                "_id": p_all_id,
                "title": "Problem tagged All (should not match Phase5Tech problems)",
                "slug": "p-all-phase5",
                "difficulty": "Easy",
                "companies": ["All"],
            },
        ])

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            all_res = await client.get("/api/company/all?search=Phase5Tech", headers=headers)
            assert all_res.status_code == 200
            companies_list = all_res.json()["data"]["companies"]
            assert len(companies_list) == 1
            assert companies_list[0]["codingProblemCount"] == 3
            assert companies_list[0]["questionCount"] == 4

            detail_res = await client.get("/api/company/Phase5Tech", headers=headers)
            assert detail_res.status_code == 200
            counts = detail_res.json()["data"]["resourceCounts"]
            assert counts["codingProblems"] == 3
            assert counts["questions"] == 4

            resources_res = await client.get("/api/company/Phase5Tech/resources", headers=headers)
            assert resources_res.status_code == 200
            res_data = resources_res.json()["data"]

            problem_ids = [p["id"] for p in res_data["codingProblems"]]
            assert len(problem_ids) == 3
            assert set(problem_ids) == {str(p_comp_id), str(p_tag_id), str(p_both_id)}

            question_ids = [q["id"] for q in res_data["questions"]]
            assert len(question_ids) == 4
            assert set(question_ids) == {str(q_tag_id), str(q_comp_id), str(q_both_id), str(q_all_id)}

            no_match = await client.get("/api/company/all?search=NoSuchCompanyXYZ", headers=headers)
            assert no_match.status_code == 200
            assert no_match.json()["data"]["companies"] == []
    finally:
        await db["users"].delete_one({"_id": user_id})
        await db["companyprofiles"].delete_many({"_id": comp_id})
        if prev_profiles:
            await db["companyprofiles"].insert_many(prev_profiles)
        await db["questions"].delete_many(
            {"_id": {"$in": [q_tag_id, q_comp_id, q_both_id, q_all_id]}}
        )
        await db["problems"].delete_many(
            {"_id": {"$in": [p_comp_id, p_tag_id, p_both_id, p_all_id]}}
        )
