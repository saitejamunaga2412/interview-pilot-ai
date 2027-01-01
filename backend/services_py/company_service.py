import re
from datetime import datetime
from typing import Dict, Any, List, Optional
from core.database import get_database, to_object_id, serialize_doc
from .ai_provider import ai_provider

class CompanyService:
    @classmethod
    async def get_all_companies(
        cls,
        search: Optional[str] = None,
        tier: Optional[str] = None,
        difficulty: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        db = get_database()

        query: Dict[str, Any] = {"name": {"$ne": "list"}}

        if search and search.strip():
            escaped_search = re.escape(search.strip())
            query["name"] = {"$regex": escaped_search, "$options": "i", "$ne": "list"}

        if tier and tier.strip() and tier.strip().lower() != "all":
            escaped_tier = re.escape(tier.strip())
            query["tier"] = {"$regex": escaped_tier, "$options": "i"}

        if difficulty is not None:
            query["difficultyLevel"] = int(difficulty)

        comps = await db["companyprofiles"].find(
            query,
            {
                "name": 1,
                "tier": 1,
                "difficultyLevel": 1,
                "eligibility": 1,
                "focus": 1,
                "hiringProcess": 1,
                "requiredSkills": 1,
                "preferredProjects": 1,
                "pattern": 1,
                "salaryRange": 1,
                "tips": 1,
                "faqs": 1,
                "createdAt": 1,
                "updatedAt": 1
            }
        ).sort("name", 1).to_list(50)

        # In-memory safety filter ensuring historical artifact 'list' is never returned
        filtered_comps = [c for c in comps if c.get("name") != "list"]

        # Cache exam patterns with company presets for fast projection
        patterns_cursor = db["exampatterns"].find({"company": {"$exists": True, "$ne": None}})
        patterns = await patterns_cursor.to_list(50)
        pattern_map = {}
        for p in patterns:
            comp_key = (p.get("company") or "").strip().lower()
            if comp_key:
                pattern_map[comp_key] = {
                    "patternId": str(p["_id"]),
                    "name": p.get("name", "Company Exam Pattern")
                }

        results = []
        for c in filtered_comps:
            doc = serialize_doc(c)
            comp_name = doc.get("name", "")
            comp_name_lower = comp_name.strip().lower()

            # Exam pattern availability
            ep_info = pattern_map.get(comp_name_lower)
            doc["hasExamPattern"] = bool(ep_info)
            doc["examPatternId"] = ep_info["patternId"] if ep_info else None
            doc["examPatternName"] = ep_info["name"] if ep_info else None

            # Real resource counts from database
            coding_count = await db["problems"].count_documents(
                {"$or": [{"companies": comp_name}, {"companyTags": comp_name}]}
            )
            q_count = await db["questions"].count_documents(
                {"$or": [
                    {"companies": {"$in": [comp_name, "All"]}},
                    {"companyTags": {"$in": [comp_name, "All"]}},
                ]}
            )
            doc["codingProblemCount"] = coding_count
            doc["questionCount"] = q_count

            results.append(doc)

        return results

    @classmethod
    async def get_company_details(cls, company_name: str, user_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        clean_name = (company_name or "").strip()
        if not clean_name or clean_name.lower() == "list":
            return None

        escaped_name = re.escape(clean_name)
        comp = await db["companyprofiles"].find_one({"name": {"$regex": f"^{escaped_name}$", "$options": "i"}})
        if not comp or comp.get("name") == "list":
            # Strictly read-only: return None; do NOT insert stub documents on GET
            return None

        comp_id = str(comp["_id"])
        comp_name = comp.get("name", clean_name)

        progress = await db["companyprogresses"].find_one({"userId": user_id, "companyId": comp_id})
        if not progress:
            # In-memory default structure: do NOT insert into companyprogresses on a GET request
            progress = {
                "userId": user_id,
                "companyId": comp_id,
                "roadmaps": {},
                "weakAreas": [],
                "strongAreas": []
            }

        # Check for company exam pattern in exampatterns
        pattern = await db["exampatterns"].find_one({
            "company": {"$regex": f"^{escaped_name}$", "$options": "i"}
        })
        exam_pattern_data = None
        if pattern:
            pattern_name = pattern.get("name") or pattern.get("exam") or f"{comp_name} Placement Assessment"
            exam_pattern_data = {
                "available": True,
                "patternId": str(pattern["_id"]),
                "name": pattern_name,
                "totalDuration": pattern.get("totalDuration", 60),
                "totalQuestions": pattern.get("totalQuestions", 30),
                "sections": pattern.get("sections", []),
                "assessmentRoute": f"/assessment/{str(pattern['_id'])}"
            }
        else:
            exam_pattern_data = {
                "available": False,
                "patternId": None,
                "name": None,
                "message": "Company-specific exam pattern not available"
            }

        coding_count = await db["problems"].count_documents(
            {"$or": [{"companies": comp_name}, {"companyTags": comp_name}]}
        )
        q_count = await db["questions"].count_documents(
            {"$or": [
                {"companies": {"$in": [comp_name, "All"]}},
                {"companyTags": {"$in": [comp_name, "All"]}},
            ]}
        )

        from services_py.learning_service import LearningService
        from services_py.learning_paths_catalog import match_topics_for_keywords
        skill_tokens = list(comp.get("requiredSkills") or []) + (
            comp.get("focus") if isinstance(comp.get("focus"), list) else ([comp.get("focus")] if comp.get("focus") else [])
        )
        recommended_lessons = match_topics_for_keywords(
            [str(s) for s in skill_tokens if s],
            LearningService.CURRICULUM_TOPICS,
            limit=4,
        )

        return {
            "company": serialize_doc(comp),
            "progress": serialize_doc(progress),
            "examPattern": exam_pattern_data,
            "recommendedLessons": recommended_lessons,
            "resourceCounts": {
                "codingProblems": coding_count,
                "questions": q_count
            }
        }

    @classmethod
    async def get_company_resources(cls, company_name: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves authentic preparation resources tagged for this company:
        - Real company exam pattern from exampatterns (if supported)
        - Real coding problems from problems collection with safe projection
        - Real questions from questions collection with strict answer secrecy
        - Interview preparation navigation context
        Strictly read-only; zero database writes.
        """
        db = get_database()
        clean_name = (company_name or "").strip()
        if not clean_name or clean_name.lower() == "list":
            return None

        escaped_name = re.escape(clean_name)
        comp = await db["companyprofiles"].find_one({"name": {"$regex": f"^{escaped_name}$", "$options": "i"}})
        if not comp or comp.get("name") == "list":
            return None

        comp_name = comp.get("name", clean_name)

        # 1. Exam pattern
        pattern = await db["exampatterns"].find_one({
            "company": {"$regex": f"^{escaped_name}$", "$options": "i"}
        })
        exam_pattern = None
        if pattern:
            exam_pattern = {
                "available": True,
                "patternId": str(pattern["_id"]),
                "name": pattern.get("name", f"{comp_name} Assessment"),
                "totalDuration": pattern.get("totalDuration", 60),
                "totalQuestions": pattern.get("totalQuestions", 30),
                "sections": pattern.get("sections", []),
                "assessmentRoute": f"/assessment/{str(pattern['_id'])}"
            }
        else:
            exam_pattern = {
                "available": False,
                "patternId": None,
                "name": None,
                "message": "Company-specific exam pattern not available"
            }

        # 2. Coding problems (Real problem documents with safe projection)
        coding_problems_raw = await db["problems"].find(
            {"$or": [{"companies": comp_name}, {"companyTags": comp_name}]},
            {
                "title": 1,
                "slug": 1,
                "difficulty": 1,
                "tags": 1,
                "pattern": 1,
                "description": 1
            }
        ).to_list(10)
        coding_problems = []
        for p in coding_problems_raw:
            slug = p.get("slug") or str(p["_id"])
            p_id = str(p["_id"])
            coding_problems.append({
                "id": p_id,
                "title": p.get("title", "Coding Problem"),
                "slug": slug,
                "difficulty": p.get("difficulty", "Easy"),
                "tags": p.get("tags", []),
                "pattern": str(p.get("pattern", "")),
                "arenaRoute": f"/arena/{p_id}"
            })

        # 3. Practice questions (Aptitude & Reasoning)
        # STRICT ANSWER SECRECY: Never expose correctAnswer, explanation, rubric, or testCases
        q_cursor = db["questions"].find(
            {
                "$or": [
                    {"companies": {"$in": [comp_name, "All"]}},
                    {"companyTags": {"$in": [comp_name, "All"]}},
                ],
                "category": {"$in": ["Aptitude", "Reasoning"]}
            },
            {
                "title": 1,
                "category": 1,
                "subCategory": 1,
                "difficulty": 1,
                "topic": 1,
                "topicId": 1,
                "type": 1,
                "questionPurpose": 1
            }
        ).limit(30)
        questions_raw = await q_cursor.to_list(30)
        questions = []
        for q in questions_raw:
            cat = q.get("category", "Aptitude")
            t_id = q.get("topicId") or "quantitative-aptitude"
            route_prefix = "/reasoning" if cat.lower() == "reasoning" else "/aptitude"
            q_id = str(q["_id"])
            questions.append({
                "id": q_id,
                "title": q.get("title", ""),
                "category": cat,
                "subCategory": q.get("subCategory", ""),
                "difficulty": q.get("difficulty", "Medium"),
                "topic": q.get("topic", ""),
                "topicId": t_id,
                "practiceRoute": f"{route_prefix}/{t_id}?questionId={q_id}&companyName={comp_name}"
            })

        # 4. Interview preparation context
        suggested_roles = comp.get("preferredProjects") or ["Software Engineer", "Full Stack Developer"]
        interview_context = {
            "supported": True,
            "company": comp_name,
            "suggestedRoles": suggested_roles,
            "interviewRoute": f"/interview?company={comp_name}"
        }

        return {
            "companyName": comp_name,
            "examPattern": exam_pattern,
            "codingProblems": coding_problems,
            "questions": questions,
            "interviewContext": interview_context
        }

    @classmethod
    async def generate_roadmap(cls, user_id: str, company_id: str, timeframe_days: int = 30, student_level: str = "Junior") -> List[Dict[str, Any]]:
        db = get_database()
        comp = await db["companyprofiles"].find_one({"_id": to_object_id(company_id)})
        comp_name = comp.get("name", "Target Company") if comp else "Target Company"

        prompt = f"""You are a career mentor at InterviewPilot AI.
Create a detailed {timeframe_days}-day preparation roadmap for a {student_level} student preparing for {comp_name}.
Output ONLY a valid JSON array of phases:
[
  {{
    "phase": "Week 1-2: Core DSA Foundations",
    "focus": "Arrays, Strings, and Two Pointers",
    "tasks": ["Solve 10 Array problems", "Review Big O complexity", "Implement Two Sum variations"]
  }},
  {{
    "phase": "Week 3-4: Advanced Structures & Mock",
    "focus": "Trees, Graphs, and System Design basics",
    "tasks": ["Solve 5 Tree traversals", "Practice 1 Mock Interview in studio"]
  }}
]"""

        roadmap_data = None
        try:
            res = await ai_provider.generate_json(prompt)
            data = res.get("data")
            if isinstance(data, list):
                roadmap_data = data
            elif isinstance(data, dict) and "roadmap" in data:
                roadmap_data = data["roadmap"]
        except Exception:
            pass

        if not roadmap_data:
            roadmap_data = [
                {
                    "phase": "Week 1: Algorithmic Foundations",
                    "focus": f"{comp_name} Coding Pattern Fundamentals",
                    "tasks": ["Master Two Pointers & Binary Search", "Practice Hash Map problem patterns"]
                },
                {
                    "phase": "Week 2: Technical Interview Calibration",
                    "focus": "STAR Framework & Deep Traversal",
                    "tasks": ["Practice 15-min AI Technical Mock", "Review repeated mistakes in Mistake Book"]
                }
            ]

        # Save to progress
        map_key = "thirtyDay" if timeframe_days == 30 else ("sixtyDay" if timeframe_days == 60 else "ninetyDay")
        await db["companyprogresses"].update_one(
            {"userId": user_id, "companyId": company_id},
            {
                "$set": {
                    f"roadmaps.{map_key}": roadmap_data,
                    "companyName": comp_name,
                    "updatedAt": datetime.utcnow()
                },
                "$setOnInsert": {
                    "createdAt": datetime.utcnow()
                }
            },
            upsert=True
        )

        return roadmap_data

    @classmethod
    async def get_company_roadmap(cls, user_id: str, company_name: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves persisted preparation roadmap for authenticated user and target company.
        Strictly read-only; zero database writes.
        """
        db = get_database()
        clean_name = (company_name or "").strip()
        if not clean_name or clean_name.lower() == "list":
            return None

        escaped_name = re.escape(clean_name)
        comp = await db["companyprofiles"].find_one({"name": {"$regex": f"^{escaped_name}$", "$options": "i"}})
        if not comp or comp.get("name") == "list":
            return None

        comp_id = str(comp["_id"])
        comp_name = comp.get("name", clean_name)

        progress = await db["companyprogresses"].find_one({"userId": user_id, "companyId": comp_id})
        roadmaps = progress.get("roadmaps", {}) if progress else {}
        active_roadmap = roadmaps.get("thirtyDay") or roadmaps.get("sixtyDay") or roadmaps.get("ninetyDay") or None

        return {
            "companyName": comp_name,
            "companyId": comp_id,
            "roadmap": active_roadmap,
            "roadmaps": roadmaps
        }

    @classmethod
    async def generate_company_roadmap(
        cls,
        user_id: str,
        company_name: str,
        timeframe_days: int = 30,
        student_level: str = "Intermediate",
        regenerate: bool = False
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Generates or retrieves existing preparation roadmap for the specified company.
        Prevents redundant regeneration unless explicitly requested via regenerate=True.
        """
        db = get_database()
        clean_name = (company_name or "").strip()
        if not clean_name or clean_name.lower() == "list":
            return None

        escaped_name = re.escape(clean_name)
        comp = await db["companyprofiles"].find_one({"name": {"$regex": f"^{escaped_name}$", "$options": "i"}})
        if not comp or comp.get("name") == "list":
            return None

        comp_id = str(comp["_id"])
        map_key = "thirtyDay" if timeframe_days == 30 else ("sixtyDay" if timeframe_days == 60 else "ninetyDay")

        if not regenerate:
            existing = await db["companyprogresses"].find_one({"userId": user_id, "companyId": comp_id})
            if existing and existing.get("roadmaps", {}).get(map_key):
                return existing["roadmaps"][map_key]

        return await cls.generate_roadmap(
            user_id=user_id,
            company_id=comp_id,
            timeframe_days=timeframe_days,
            student_level=student_level
        )

    @classmethod
    async def mentor_chat(cls, company_name: str, user_level: str, history: List[Dict[str, str]], current_message: str) -> str:
        prompt = f"""You are a senior hiring mentor at {company_name} advising a {user_level} candidate for InterviewPilot AI.
Candidate Question: {current_message}
Provide a crisp, actionable, placement-oriented response (3-5 sentences maximum). Focus directly on recruitment standards at {company_name}."""
        try:
            res = await ai_provider.generate(prompt)
            return res.get("text", "Focus on clean code, edge cases, and structured STAR explanations for your interviews.")
        except Exception:
            return f"To succeed at {company_name}, master high-frequency data structures, communicate your trade-offs clearly, and maintain a consistent coding streak."

company_service = CompanyService()
