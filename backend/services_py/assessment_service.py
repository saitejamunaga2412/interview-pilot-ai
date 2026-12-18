import os
import re
import time
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from bson import ObjectId
from core.database import get_database, to_object_id, serialize_doc
from core.config import settings
from services_py.ai_provider import GeminiProvider
from services_py.mistake_service import MistakeLedgerService
from services_py.execution_sandbox import ExecutionSandbox

logger = logging.getLogger("uvicorn.error")

def sanitize_error_message(msg: str) -> str:
    """
    Sanitizes error messages to ensure API keys, auth headers, and query parameters
    are never leaked into logs, reports, or database records.
    """
    if not msg:
        return ""
    sanitized = str(msg)
    # Redact query params in URLs (?key=... or &key=...)
    sanitized = re.sub(r'([?&])(key|apiKey|token|secret|password|auth)=([^&\s"\']+)', r'\1\2=[REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact headers like Bearer ...
    sanitized = re.sub(r'Bearer\s+[a-zA-Z0-9_\-\.]+', 'Bearer [REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact common assignment formats key="...", token='...'
    sanitized = re.sub(r'(?:api_?key|token|secret|auth)\s*[:=]\s*["\']?[a-zA-Z0-9_\-\.]+["\']?', 'apiKey=[REDACTED]', sanitized, flags=re.IGNORECASE)
    # Redact Google API key pattern (AIzaSy...)
    sanitized = re.sub(r'AIza[0-9A-Za-z\-_]{35}', '[REDACTED_API_KEY]', sanitized)
    return sanitized

ai_provider = GeminiProvider()

# Curated Placement Diagnostic Questions covering Aptitude, DSA, CS Fundamentals, and Programming
DIAGNOSTIC_QUESTIONS = [
    {
        "id": "diag_apt_1",
        "title": "Time & Work Rate",
        "questionText": "Pipe A can fill a tank in 6 hours, and Pipe B can empty it in 8 hours. If both pipes are opened simultaneously, in how many hours will the tank be full?",
        "options": ["12 hours", "18 hours", "24 hours", "30 hours"],
        "correctAnswer": "24 hours",
        "type": "MCQ",
        "category": "Aptitude",
        "subCategory": "Time & Work",
        "difficulty": "Easy"
    },
    {
        "id": "diag_apt_2",
        "title": "Probability & Combinatorics",
        "questionText": "Two dice are rolled together. What is the probability that the sum of the numbers obtained is a prime number?",
        "options": ["5/12", "7/18", "1/2", "13/36"],
        "correctAnswer": "5/12",
        "type": "MCQ",
        "category": "Aptitude",
        "subCategory": "Probability",
        "difficulty": "Medium"
    },
    {
        "id": "diag_dsa_1",
        "title": "Two Pointer / Array Search",
        "questionText": "What is the optimal time complexity to find if a pair exists with target sum K in a sorted array of N elements?",
        "options": ["O(N^2)", "O(N log N)", "O(N)", "O(log N)"],
        "correctAnswer": "O(N)",
        "type": "MCQ",
        "category": "DSA",
        "subCategory": "Arrays & Two Pointers",
        "difficulty": "Easy"
    },
    {
        "id": "diag_dsa_2",
        "title": "Binary Tree Height Balancing",
        "questionText": "In an AVL tree, what is the maximum allowed difference between the heights of the left and right subtrees of any node?",
        "options": ["0", "1", "2", "log N"],
        "correctAnswer": "1",
        "type": "MCQ",
        "category": "DSA",
        "subCategory": "Trees & Graphs",
        "difficulty": "Medium"
    },
    {
        "id": "diag_cs_1",
        "title": "OS Process Scheduling & Deadlock",
        "questionText": "Which of the following conditions is NOT one of the four necessary Coffman conditions for a deadlock to occur?",
        "options": ["Mutual Exclusion", "Hold and Wait", "Preemption Allowed", "Circular Wait"],
        "correctAnswer": "Preemption Allowed",
        "type": "MCQ",
        "category": "CS Core",
        "subCategory": "Operating Systems",
        "difficulty": "Medium"
    },
    {
        "id": "diag_cs_2",
        "title": "DBMS Indexing & Normalization",
        "questionText": "Which data structure is most commonly used for indexing relational database tables (such as B-Tree/B+ Tree) to optimize range queries?",
        "options": ["Hash Table", "B+ Tree", "Binary Search Tree", "Red-Black Tree"],
        "correctAnswer": "B+ Tree",
        "type": "MCQ",
        "category": "CS Core",
        "subCategory": "Database Management",
        "difficulty": "Medium"
    },
    {
        "id": "diag_prog_1",
        "title": "Asynchronous Event Loop & Concurrency",
        "questionText": "In event-driven runtimes, how are non-blocking I/O operations managed without spawning new threads for each connection?",
        "options": [
            "Through an Event Loop using OS-level polling (epoll/kqueue)",
            "By busy-waiting on memory registers",
            "By serializing all incoming requests sequentially",
            "By duplicating the process memory for every socket"
        ],
        "correctAnswer": "Through an Event Loop using OS-level polling (epoll/kqueue)",
        "type": "MCQ",
        "category": "Programming",
        "subCategory": "Architecture & Concurrency",
        "difficulty": "Medium"
    }
]

class AssessmentService:
    @classmethod
    async def get_dashboard(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        history = await db["assessmentattempts"].find({"userId": user_id}).sort("createdAt", -1).limit(10).to_list(10)
        return {
            "attempts": serialize_doc(history),
            "availableAssessments": [
                {"id": "baseline-diagnostic", "title": "Initial Placement Baseline Assessment", "durationMinutes": 15, "category": "Placement Diagnostic"},
                {"id": "oa-diagnostic", "title": "Comprehensive Online Assessment (OA)", "durationMinutes": 60, "category": "Full Placement Diagnostic"},
                {"id": "dsa-sprint", "title": "Core Data Structures Sprint", "durationMinutes": 45, "category": "DSA"}
            ]
        }

    @classmethod
    async def get_all(cls) -> List[Dict[str, Any]]:
        return [
            {"id": "baseline-diagnostic", "title": "Initial Placement Baseline Assessment", "durationMinutes": 15, "category": "Placement Diagnostic"},
            {"id": "oa-diagnostic", "title": "Comprehensive Online Assessment (OA)", "durationMinutes": 60, "category": "Full Placement Diagnostic"},
            {"id": "dsa-sprint", "title": "Core Data Structures Sprint", "durationMinutes": 45, "category": "DSA"}
        ]

    @classmethod
    async def get_history(cls, user_id: str) -> List[Dict[str, Any]]:
        db = get_database()
        history = await db["assessmentattempts"].find({"userId": user_id}).sort("createdAt", -1).to_list(30)
        return serialize_doc(history)

    @classmethod
    async def get_pattern(cls, pattern_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        pattern = None
        try:
            pattern = await db["exampatterns"].find_one({"_id": to_object_id(pattern_id)})
        except Exception:
            pass
        if not pattern:
            pattern = await db["exampatterns"].find_one({"patternId": pattern_id})
        if not pattern:
            return None
        return serialize_doc(pattern)

    @classmethod
    async def start_assessment(cls, user_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        db = get_database()
        assessment_type = config.get("assessmentType", "Mixed")
        is_baseline = assessment_type in ("Baseline", "Initial") or config.get("isBaseline", False)
        duration_minutes = config.get("duration", 15 if is_baseline else 30)
        num_questions = config.get("numQuestions", 6 if is_baseline else 10)
        pattern_id = config.get("patternId")
        company = config.get("company")

        # Resolve pattern if requested
        pattern = None
        if pattern_id:
            try:
                pattern = await db["exampatterns"].find_one({"_id": to_object_id(pattern_id)})
            except Exception:
                pass
            if not pattern:
                pattern = await db["exampatterns"].find_one({"patternId": str(pattern_id)})

        if not pattern and company:
            escaped_comp = re.escape(str(company).strip())
            pattern = await db["exampatterns"].find_one({
                "company": {"$regex": f"^{escaped_comp}$", "$options": "i"}
            })

        pattern_name = None
        if pattern:
            pattern_name = pattern.get("name") or pattern.get("exam") or f"{pattern.get('company', 'Company')} Placement Assessment"
            if not company and pattern.get("company"):
                company = pattern.get("company")
            # Blueprint controls duration and question count unless explicitly passed in config
            if "duration" in config:
                duration_minutes = int(config["duration"])
            elif pattern.get("totalDuration"):
                duration_minutes = int(pattern["totalDuration"])

            if "numQuestions" in config:
                num_questions = int(config["numQuestions"])
            elif pattern.get("totalQuestions"):
                num_questions = int(pattern["totalQuestions"])
            assessment_type = "Company-specific"
        elif company:
            assessment_type = "Company-specific"
            pattern_name = f"{company} Placement Assessment"

        # Build candidate questions from database questions collection or curated diagnostic pool
        selected_questions: List[Dict[str, Any]] = []

        valid_answer_clause = {
            "correctAnswer": {"$exists": True, "$nin": [None, ""]}
        }

        # Try to sample from db['questions'] where available
        db_query: Dict[str, Any] = {}
        if company:
            db_query["$and"] = [
                {"$or": [
                    {"companies": company},
                    {"companies": "All"},
                    {"category": {"$in": ["Aptitude", "Reasoning", "DSA"]}}
                ]},
                valid_answer_clause
            ]
        elif assessment_type == "Aptitude":
            db_query["$and"] = [
                {"category": "Aptitude"},
                valid_answer_clause
            ]
        elif assessment_type in ("Coding", "DSA"):
            db_query["$and"] = [
                {"$or": [{"category": "DSA"}, {"tags": "Algorithm"}]},
                valid_answer_clause
            ]
        else:
            db_query = valid_answer_clause

        db_q_cursor = db["questions"].find(db_query).limit(num_questions)
        db_qs = await db_q_cursor.to_list(num_questions)

        if db_qs:
            for q in db_qs:
                if q.get("correctAnswer"):
                    selected_questions.append({
                        "_id": str(q["_id"]),
                        "title": q.get("title", "Question"),
                        "questionText": q.get("questionText", ""),
                        "type": q.get("type", "MCQ"),
                        "options": q.get("options", []),
                        "correctAnswer": q.get("correctAnswer", ""),
                        "category": q.get("category", "General"),
                        "subCategory": q.get("subCategory", "General"),
                        "difficulty": q.get("difficulty", "Medium")
                    })

        # Fill with curated diagnostic questions to ensure rich multi-domain coverage
        existing_ids = {str(q["_id"]) for q in selected_questions}
        for dq in DIAGNOSTIC_QUESTIONS:
            if len(selected_questions) >= num_questions:
                break
            q_id = dq["id"]
            if q_id not in existing_ids:
                selected_questions.append({
                    "_id": q_id,
                    "title": dq["title"],
                    "questionText": dq["questionText"],
                    "type": dq["type"],
                    "options": dq["options"],
                    "correctAnswer": dq["correctAnswer"],
                    "category": dq["category"],
                    "subCategory": dq["subCategory"],
                    "difficulty": dq["difficulty"]
                })

        # Structure sections as expected by frontend AssessmentTest.jsx
        sections = []
        pattern_sections = pattern.get("sections", []) if pattern else []
        if pattern_sections and isinstance(pattern_sections, list) and len(pattern_sections) > 0:
            q_cursor = 0
            for sec_idx, sec_def in enumerate(pattern_sections):
                sec_name = sec_def.get("name") or f"Section {sec_idx + 1}"
                sec_target = int(sec_def.get("questions") or max(1, len(selected_questions) // len(pattern_sections)))
                sec_qs = selected_questions[q_cursor : q_cursor + sec_target]
                q_cursor += sec_target
                if not sec_qs and selected_questions:
                    sec_qs = [selected_questions[sec_idx % len(selected_questions)]]
                sections.append({
                    "name": sec_name,
                    "questions": [
                        {
                            "questionId": {
                                "_id": q["_id"],
                                "title": q["title"],
                                "questionText": q["questionText"],
                                "type": q["type"],
                                "options": q.get("options", []),
                                "category": q.get("category", "General"),
                                "subCategory": q.get("subCategory", "General")
                            },
                            "correctAnswer": q.get("correctAnswer")
                        }
                        for q in sec_qs
                    ]
                })

        if not sections:
            section_name = f"{company} Placement Test" if company else ("Placement Diagnostic Core" if is_baseline else f"{assessment_type} Core")
            sections = [
                {
                    "name": section_name,
                    "questions": [
                        {
                            "questionId": {
                                "_id": q["_id"],
                                "title": q["title"],
                                "questionText": q["questionText"],
                                "type": q["type"],
                                "options": q.get("options", []),
                                "category": q.get("category", "General"),
                                "subCategory": q.get("subCategory", "General")
                            },
                            "correctAnswer": q.get("correctAnswer")
                        }
                        for q in selected_questions
                    ]
                }
            ]

        attempt_doc = {
            "userId": user_id,
            "assessmentType": assessment_type,
            "company": company or None,
            "patternId": str(pattern["_id"]) if pattern else (str(pattern_id) if pattern_id else None),
            "patternName": pattern_name,
            "isBaseline": is_baseline,
            "status": "In Progress",
            "duration": duration_minutes * 60,
            "sections": sections,
            "answers": {},
            "reviewFlags": {},
            "createdAt": datetime.utcnow()
        }

        res = await db["assessmentattempts"].insert_one(attempt_doc)
        attempt_id = str(res.inserted_id)

        # Strip answers from client-facing representation
        safe_sections = [
            {
                "name": s["name"],
                "questions": [
                    {"questionId": q["questionId"]}
                    for q in s["questions"]
                ]
            }
            for s in sections
        ]

        return {
            "_id": attempt_id,
            "company": company or None,
            "patternId": str(pattern["_id"]) if pattern else (str(pattern_id) if pattern_id else None),
            "patternName": pattern_name,
            "status": "In Progress",
            "duration": duration_minutes * 60,
            "sections": safe_sections,
            "answers": {},
            "reviewFlags": {},
            "isBaseline": is_baseline
        }

    @classmethod
    async def get_attempt(cls, user_id: str, attempt_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        attempt = await db["assessmentattempts"].find_one({
            "_id": to_object_id(attempt_id),
            "userId": user_id
        })
        if not attempt:
            return None

        # Return serialized attempt with sanitized question structure for frontend
        data = serialize_doc(attempt)
        if data.get("status") not in ("Evaluated", "Submitted", "Completed"):
            secret_keys = ("correctAnswer", "explanation", "solution", "optimalSolution", "rubric")
            for section in data.get("sections", []):
                for q_entry in section.get("questions", []):
                    for sk in secret_keys:
                        if sk in q_entry:
                            del q_entry[sk]
                        if isinstance(q_entry.get("questionId"), dict) and sk in q_entry["questionId"]:
                            del q_entry["questionId"][sk]
        return data

    @classmethod
    async def autosave_attempt(cls, user_id: str, attempt_id: str, answers: Dict[str, Any], review_flags: Dict[str, Any]) -> bool:
        db = get_database()
        res = await db["assessmentattempts"].update_one(
            {"_id": to_object_id(attempt_id), "userId": user_id},
            {"$set": {"answers": answers, "reviewFlags": review_flags, "updatedAt": datetime.utcnow()}}
        )
        return res.modified_count > 0

    @classmethod
    async def submit_assessment(cls, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        db = get_database()
        attempt_id = payload.get("attemptId") or payload.get("assessmentId")
        answers = payload.get("answers", {})
        duration_seconds = payload.get("durationSeconds", 300)

        # Retrieve stored attempt
        attempt = None
        if attempt_id:
            attempt = await db["assessmentattempts"].find_one({
                "_id": to_object_id(attempt_id),
                "userId": user_id
            })
            if attempt and attempt.get("status") in ("Evaluated", "Completed"):
                return serialize_doc(attempt)

        # Extract answer mappings
        user_answers = answers if isinstance(answers, dict) else {
            a.get("questionId"): a.get("selected") or a.get("answer") for a in answers if isinstance(a, dict)
        }

        # Match with questions from attempt or curated fallback
        questions_to_evaluate: List[Dict[str, Any]] = []
        if attempt and "sections" in attempt:
            for s in attempt.get("sections", []):
                for q in s.get("questions", []):
                    q_info = q.get("questionId", {})
                    questions_to_evaluate.append({
                        "id": str(q_info.get("_id")),
                        "title": q_info.get("title", ""),
                        "category": q_info.get("category", "DSA"),
                        "subCategory": q_info.get("subCategory", "General"),
                        "correctAnswer": q.get("correctAnswer") or q_info.get("correctAnswer")
                    })
        else:
            for dq in DIAGNOSTIC_QUESTIONS:
                questions_to_evaluate.append({
                    "id": dq["id"],
                    "title": dq["title"],
                    "category": dq["category"],
                    "subCategory": dq["subCategory"],
                    "correctAnswer": dq["correctAnswer"]
                })

        total_questions = max(1, len(questions_to_evaluate))
        correct_count = 0
        topic_performance: Dict[str, Dict[str, int]] = {}

        for q in questions_to_evaluate:
            q_id = q["id"]
            user_ans = str(user_answers.get(q_id, "")).strip()
            correct_ans = str(q.get("correctAnswer", "")).strip()
            cat = q.get("category") or "DSA"

            if cat not in topic_performance:
                topic_performance[cat] = {"correct": 0, "total": 0}
            topic_performance[cat]["total"] += 1

            is_correct = bool(user_ans and correct_ans and (user_ans.lower() == correct_ans.lower()))
            if is_correct:
                correct_count += 1
                topic_performance[cat]["correct"] += 1
            else:
                # Record mistake for recovery if user answered
                await MistakeLedgerService.record_attempt_effect(
                    user_id=user_id,
                    domain=cat,
                    topic=q.get("subCategory") or cat,
                    operation_id=f"{attempt_id or 'eval'}:{q_id}",
                    source_id=q_id,
                    problem_id=q_id
                )

        accuracy = round((correct_count / total_questions) * 100, 1)
        overall_score = round(accuracy)

        strong_topics = [t for t, p in topic_performance.items() if (p["correct"] / max(1, p["total"])) >= 0.7]
        weak_topics = [t for t, p in topic_performance.items() if (p["correct"] / max(1, p["total"])) < 0.7]

        # Call Gemini for AI feedback based on actual performance
        ai_feedback = "Good foundation demonstrated across core sections. Focus on targeted recovery in weaker modules."
        topic_analysis = f"Identified strength in {', '.join(strong_topics) if strong_topics else 'core effort'} and recommended focus in {', '.join(weak_topics) if weak_topics else 'advanced patterns'}."
        difficulty_analysis = f"Calibrated at {overall_score}% accuracy across foundational placement concepts."
        recommended_actions = [f"Practice daily problems in {w}" for w in weak_topics] or ["Proceed with regular daily study plan"]

        # In test mode, produce deterministic evaluation immediately without slow external network roundtrips
        if os.environ.get("ENV") != "test" and os.environ.get("TESTING") != "true":
            try:
                prompt = f"""You are the AI Placement Evaluator for InterviewPilot AI.
A candidate just completed a placement assessment.
Candidate Results:
- Overall Score: {overall_score} / 100
- Accuracy: {accuracy}%
- Questions Answered Correctly: {correct_count} of {total_questions}
- Strong Topics: {', '.join(strong_topics) if strong_topics else 'None yet'}
- Weak Topics: {', '.join(weak_topics) if weak_topics else 'None detected'}

Generate an objective evaluation. Return ONLY valid JSON:
{{
  "aiFeedback": "2 concise sentences evaluating their performance and placement trajectory.",
  "topicAnalysis": "1-2 sentences on their specific domain performance.",
  "difficultyAnalysis": "1 sentence on their readiness level.",
  "recommendedActions": ["Action 1", "Action 2"]
}}"""
                gemini_res = await ai_provider.generate_json(prompt)
                data = gemini_res.get("data", {})
                if data.get("aiFeedback"):
                    ai_feedback = data["aiFeedback"]
                if data.get("topicAnalysis"):
                    topic_analysis = data["topicAnalysis"]
                if data.get("difficultyAnalysis"):
                    difficulty_analysis = data["difficultyAnalysis"]
                if data.get("recommendedActions"):
                    recommended_actions = data["recommendedActions"]
            except Exception:
                pass
        else:
            ai_feedback = f"Assessment evaluated with {overall_score}% score. Good foundation demonstrated across core sections."

        # Build detailed review sections for student evaluation
        evaluated_sections = []
        if attempt and "sections" in attempt:
            for s in attempt.get("sections", []):
                sec_questions = []
                for q in s.get("questions", []):
                    q_info = q.get("questionId", {})
                    q_id = str(q_info.get("_id")) if isinstance(q_info, dict) else str(q.get("_id"))
                    correct_ans = q.get("correctAnswer") or (q_info.get("correctAnswer") if isinstance(q_info, dict) else "")
                    user_ans = user_answers.get(q_id, "")
                    is_q_correct = bool(user_ans and correct_ans and (str(user_ans).strip().lower() == str(correct_ans).strip().lower()))
                    status_str = "Skipped"
                    if user_ans:
                        status_str = "Correct" if is_q_correct else "Incorrect"
                    sec_questions.append({
                        "questionId": q_info,
                        "userAnswer": user_ans or None,
                        "correctAnswer": correct_ans,
                        "status": status_str
                    })
                evaluated_sections.append({
                    "name": s.get("name", "Section"),
                    "questions": sec_questions
                })

        evaluated_data = {
            "userId": user_id,
            "status": "Evaluated",
            "overallScore": overall_score,
            "maxScore": 100,
            "accuracy": accuracy,
            "duration": duration_seconds,
            "totalQuestions": total_questions,
            "correctCount": correct_count,
            "strongTopics": strong_topics,
            "weakTopics": weak_topics,
            "aiFeedback": ai_feedback,
            "topicAnalysis": topic_analysis,
            "difficultyAnalysis": difficulty_analysis,
            "recommendedActions": recommended_actions,
            "sections": evaluated_sections,
            "company": attempt.get("company") if attempt else None,
            "patternId": attempt.get("patternId") if attempt else None,
            "patternName": attempt.get("patternName") if attempt else None,
            "assessmentType": attempt.get("assessmentType", "Company-specific") if attempt else "Mixed",
            "evaluatedAt": datetime.utcnow()
        }

        if attempt_id and attempt:
            await db["assessmentattempts"].update_one(
                {"_id": to_object_id(attempt_id), "userId": user_id},
                {"$set": evaluated_data}
            )
            result_id = attempt_id
        else:
            evaluated_data["createdAt"] = datetime.utcnow()
            res = await db["assessmentattempts"].insert_one(evaluated_data)
            result_id = str(res.inserted_id)

        # If baseline, mark user profile as baseline completed
        if attempt and attempt.get("isBaseline"):
            await db["users"].update_one(
                {"_id": to_object_id(user_id)},
                {
                    "$set": {
                        "career.baselineScore": overall_score,
                        "career.baselineCompleted": True,
                        "career.baselineEvaluatedAt": datetime.utcnow()
                    }
                }
            )

        evaluated_data["_id"] = result_id
        return serialize_doc(evaluated_data)

    @classmethod
    async def get_result(cls, user_id: str, result_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        res = await db["assessmentattempts"].find_one({
            "_id": to_object_id(result_id),
            "userId": user_id
        })
        if not res:
            return None
        return serialize_doc(res)

    @classmethod
    async def get_assessment(cls, assessment_id: str) -> Dict[str, Any]:
        safe_qs = []
        for dq in DIAGNOSTIC_QUESTIONS:
            q_copy = dict(dq)
            if "correctAnswer" in q_copy:
                del q_copy["correctAnswer"]
            safe_qs.append(q_copy)
        return {
            "id": assessment_id,
            "title": "Online Placement Diagnostic",
            "durationMinutes": 45,
            "questions": safe_qs
        }

assessment_service = AssessmentService()

def evaluate_simulation_code(code: str, language_id: int = 71, include_hidden: bool = False) -> Dict[str, Any]:
    """
    Evaluates simulation code via process-isolated ExecutionSandbox:
    - Dedicated separate child process.
    - Sanitized environment variables (JWT_SECRET, MONGODB_URI stripped).
    - Network and socket blocking.
    - Wall-clock timeout (1.5s) with immediate process termination (no thread lingering).
    - Privacy-protected hidden testcase evaluation on final assessment.
    """
    return ExecutionSandbox.execute_simulation_code(code, language_id=language_id, include_hidden=include_hidden)


def evaluate_technical_rubric(answer: str, follow_up: str = "") -> Dict[str, Any]:
    """
    Multi-criteria rubric for Placement Simulation Round 3 (Technical Architecture):
    - Concurrency & Scalability (max 30 pts)
    - Distributed Consistency & Caching (max 30 pts)
    - System Trade-offs & Follow-up Depth (max 25 pts)
    - Coherence & Technical Density (max 15 pts)
    Penalizes empty/gibberish answers; brief high-density technical responses receive full credit.
    """
    ans = (answer or "").strip()
    flw = (follow_up or "").strip()

    if not ans or len(ans.split()) < 3:
        return {"score": 0, "performanceLevel": "Unattempted", "feedback": "No technical explanation provided."}

    words = ans.split()
    unique_words = set(w.lower() for w in words)
    if len(unique_words) <= 2 and len(words) > 5:
        return {"score": 0, "performanceLevel": "Invalid", "feedback": "Repetitive or non-cohesive response."}

    combined = (ans + " " + flw).lower()

    # 1. Architecture & Concurrency Concepts (max 30 pts)
    concurrency_keywords = [
        "event loop", "async", "non-blocking", "thread", "concurrency", "coroutine",
        "goroutine", "stateless", "horizontal", "load balancer", "memory", "heap",
        "stack", "garbage collection", "leak", "epoll", "socket", "throughput", "latency"
    ]
    c_matches = sum(1 for kw in concurrency_keywords if kw in combined)
    c_score = min(30, c_matches * 10)

    # 2. Data Consistency & Caching Concepts (max 30 pts)
    consistency_keywords = [
        "redis", "memcached", "cache", "write-through", "write-back", "cache-aside",
        "ttl", "eviction", "saga", "two-phase", "2pc", "outbox", "eventual consistency",
        "acid", "transaction", "idempotent", "idempotency", "distributed"
    ]
    d_matches = sum(1 for kw in consistency_keywords if kw in combined)
    d_score = min(30, d_matches * 10)

    # 3. Follow-Up Depth & System Trade-offs (max 25 pts)
    tradeoff_keywords = [
        "cap", "trade-off", "partition", "circuit breaker", "retry", "backoff",
        "queue", "kafka", "deadlock", "isolation", "sharding", "replica", "replication"
    ]
    t_matches = sum(1 for kw in tradeoff_keywords if kw in combined)
    t_score = min(25, t_matches * 8)

    # 4. Technical Density & Quality (max 15 pts)
    concept_density = (c_matches + d_matches + t_matches) / max(1, len(words))
    total_matches = c_matches + d_matches + t_matches
    if total_matches == 0:
        structure_score = 0
    else:
        structure_score = 15 if (concept_density >= 0.08 or (c_matches + d_matches >= 4)) else (10 if len(words) >= 15 else 5)

    raw_score = c_score + d_score + t_score + structure_score
    final_score = max(0, min(100, raw_score))

    if final_score >= 85:
        level = "Expert / Placement Ready"
    elif final_score >= 70:
        level = "Competent / Solid"
    elif final_score >= 50:
        level = "Developing / Foundational"
    else:
        level = "Deficient / Needs Remediation"

    return {
        "score": final_score,
        "performanceLevel": level,
        "breakdown": {
            "concurrency": c_score,
            "consistency": d_score,
            "tradeoffs": t_score,
            "coherence": structure_score
        }
    }


def evaluate_behavioral_rubric(answer: str) -> Dict[str, Any]:
    """
    STAR-grounded rubric for Placement Simulation Round 4 (Behavioral Communication):
    - Situation / Context (max 25 pts)
    - Task Ownership & Action Taken (max 35 pts)
    - Measurable Impact & Result (max 25 pts)
    - Reflection & Preventive Follow-through (max 15 pts)
    Detects and penalizes keyword stuffing (e.g. repeated buzzwords without context).
    """
    ans = (answer or "").strip()
    if not ans or len(ans.split()) < 5:
        return {"score": 0, "performanceLevel": "Unattempted", "feedback": "No behavioral narrative provided."}

    words = ans.split()
    lower_ans = ans.lower()

    # Detect keyword stuffing
    buzzwords = ["situation", "task", "action", "result"]
    buzzword_count = sum(lower_ans.count(b) for b in buzzwords)
    if buzzword_count >= 4 and len(words) < 25:
        return {
            "score": 15,
            "performanceLevel": "Deficient",
            "feedback": "Keyword stuffing detected; response lacks narrative substance and context."
        }

    # 1. Situation / Challenge Context (max 25 pts)
    sit_markers = [
        "deadline", "outage", "client", "bug", "crisis", "release", "sprint",
        "delay", "constraint", "production", "risk", "incident", "launch", "timeline", "situation"
    ]
    sit_matches = sum(1 for m in sit_markers if m in lower_ans)
    sit_score = min(25, max(10, sit_matches * 10) if sit_matches > 0 else 5)

    # 2. Task & Ownership (max 35 pts)
    task_markers = [
        "i prioritized", "i spearheaded", "i led", "my role", "responsible", "i decided",
        "i identified", "i analyzed", "i triage", "i coordinated", "tasked with", "i stepped in",
        "action", "implemented", "refactored", "mitigated", "negotiated", "automated", "built", "developed"
    ]
    task_matches = sum(1 for m in task_markers if m in lower_ans)
    task_score = min(35, max(15, task_matches * 10) if task_matches > 0 else 5)

    # 3. Measurable Outcome & Result (max 25 pts)
    res_markers = [
        "shipped", "delivered", "on time", "reduced", "increased", "saved", "prevented",
        "improved", "uptime", "revenue", "latency", "percent", "%", "successful", "result", "feedback", "resolved"
    ]
    res_matches = sum(1 for m in res_markers if m in lower_ans)
    res_score = min(25, max(10, res_matches * 10) if res_matches > 0 else 5)

    # 4. Reflection / Preventive Action (max 15 pts)
    ref_markers = [
        "learned", "retrospective", "post-mortem", "prevent", "monitoring",
        "ci/cd", "documentation", "future", "process", "tests", "unit test"
    ]
    ref_matches = sum(1 for m in ref_markers if m in lower_ans)
    ref_score = min(15, ref_matches * 8)

    raw_score = sit_score + task_score + res_score + ref_score
    final_score = max(0, min(100, raw_score))

    if final_score >= 85:
        level = "Exemplary STAR Story"
    elif final_score >= 70:
        level = "Structured Competent Narrative"
    elif final_score >= 50:
        level = "Developing / Lacks Measurable Impact"
    else:
        level = "Deficient Narrative"

    return {
        "score": final_score,
        "performanceLevel": level,
        "breakdown": {
            "situation": sit_score,
            "task": task_score,
            "result": res_score,
            "reflection": ref_score
        }
    }


def evaluate_resume_defense_rubric(answer: str) -> Dict[str, Any]:
    """
    Project Defense rubric for Placement Simulation Round 5 (Resume Defense):
    - Tech Stack & System Architecture (max 30 pts)
    - Engineering Bottleneck & Challenge (max 30 pts)
    - Design Trade-offs & Decisions (max 25 pts)
    - Verification & Metrics (max 15 pts)
    """
    ans = (answer or "").strip()
    if not ans or len(ans.split()) < 5:
        return {"score": 0, "performanceLevel": "Unattempted", "feedback": "No project defense provided."}

    words = ans.split()
    lower_ans = ans.lower()

    if len(words) < 10 and not any(kw in lower_ans for kw in ["architecture", "database", "api", "scale", "performance", "trade-off"]):
        return {
            "score": 25,
            "performanceLevel": "Superficial",
            "feedback": "Response is brief and lacks technical depth."
        }

    # 1. Architecture & Tech Stack (max 30 pts)
    tech_stack_markers = [
        "react", "vue", "angular", "node", "python", "fastapi", "django", "flask",
        "go", "golang", "java", "spring", "postgres", "postgresql", "mongodb", "mysql",
        "redis", "docker", "kubernetes", "aws", "gcp", "azure", "graphql", "rest",
        "microservice", "monolith", "kafka", "rabbitmq", "stack", "frontend", "backend"
    ]
    tech_matches = sum(1 for m in tech_stack_markers if m in lower_ans)
    tech_score = min(30, max(10, tech_matches * 10) if tech_matches > 0 else 5)

    # 2. Technical Bottleneck & Challenge (max 30 pts)
    challenge_markers = [
        "bottleneck", "challenge", "latency", "query optimization", "indexing",
        "caching", "concurrency", "auth", "security", "scale", "throughput", "memory", "synchronization", "load"
    ]
    chal_matches = sum(1 for m in challenge_markers if m in lower_ans)
    chal_score = min(30, max(10, chal_matches * 10) if chal_matches > 0 else 5)

    # 3. Trade-offs & Engineering Decisions (max 25 pts)
    tradeoff_markers = [
        "trade-off", "instead of", "chose", "decided", "versus", "vs", "over",
        "compromise", "alternative", "cost", "maintainability", "simplicity"
    ]
    to_matches = sum(1 for m in tradeoff_markers if m in lower_ans)
    to_score = min(25, to_matches * 10)

    # 4. Metrics & Impact (max 15 pts)
    impact_markers = [
        "%", "ms", "seconds", "users", "rps", "qps", "coverage", "tests",
        "reduced", "improved", "production", "deployed"
    ]
    imp_matches = sum(1 for m in impact_markers if m in lower_ans)
    imp_score = min(15, imp_matches * 8)

    raw_score = tech_score + chal_score + to_score + imp_score
    final_score = max(0, min(100, raw_score))

    if final_score >= 85:
        level = "Senior Engineering Defense"
    elif final_score >= 70:
        level = "Solid Project Articulation"
    elif final_score >= 50:
        level = "Basic Project Description"
    else:
        level = "Superficial Project Defense"

    return {
        "score": final_score,
        "performanceLevel": level,
        "breakdown": {
            "tech_stack": tech_score,
            "challenges": chal_score,
            "tradeoffs": to_score,
            "metrics": imp_score
        }
    }


class SimulationService:
    @classmethod
    async def start_exam_simulation(cls, user_id: str, pattern_id: Optional[str] = None) -> Dict[str, Any]:
        db = get_database()
        from datetime import datetime

        target_pid = pattern_id or "tcs-nqt-fresher-v1"
        pattern = await db["exampatterns"].find_one({"patternId": target_pid})
        if not pattern:
            pattern = await db["exampatterns"].find_one({}) or {
                "name": "TCS NQT Full Simulation",
                "patternId": target_pid,
                "type": "company",
                "disclaimer": "Company-style simulation based on verified historical pattern.",
                "sections": [
                    {"name": "Numerical Ability", "timeMinutes": 25, "questionCount": 5, "marksPerQuestion": 1},
                    {"name": "Reasoning Ability", "timeMinutes": 25, "questionCount": 5, "marksPerQuestion": 1}
                ]
            }

        sections_def = pattern.get("sections") or [
            {"name": "Numerical Ability", "timeMinutes": 20, "questionCount": 5, "marksPerQuestion": 1},
            {"name": "Reasoning Ability", "timeMinutes": 20, "questionCount": 5, "marksPerQuestion": 1}
        ]

        full_sections = []
        client_sections = []

        for sec in sections_def:
            sec_name = sec.get("name", "Aptitude Section")
            q_count = min(sec.get("questionCount", 5), 10)
            marks_per_q = sec.get("marksPerQuestion", 1)
            time_mins = sec.get("timeMinutes", 20)

            query: Dict[str, Any] = {}
            if "reason" in sec_name.lower():
                query["category"] = "Reasoning"
            elif "numeric" in sec_name.lower() or "quant" in sec_name.lower() or "math" in sec_name.lower():
                query["category"] = "Aptitude"
            else:
                query["category"] = {"$in": ["Aptitude", "Reasoning"]}

            db_qs = await db["questions"].find(query).limit(q_count).to_list(q_count)
            if len(db_qs) < q_count:
                extra_needed = q_count - len(db_qs)
                diag_sample = [dq for dq in DIAGNOSTIC_QUESTIONS if dq["category"] in ["Aptitude", "Reasoning"]][:extra_needed]
                for dq in diag_sample:
                    db_qs.append({
                        "_id": dq["id"],
                        "title": dq["title"],
                        "questionText": dq["questionText"],
                        "options": dq["options"],
                        "correctAnswer": dq["correctAnswer"],
                        "topic": dq.get("subCategory", "Aptitude")
                    })

            full_qs = []
            safe_qs = []
            for q in db_qs:
                qid = str(q["_id"])
                full_qs.append({
                    "_id": qid,
                    "title": q.get("title", "Question"),
                    "questionText": q.get("questionText") or q.get("title", ""),
                    "options": q.get("options", []),
                    "correctAnswer": q.get("correctAnswer", ""),
                    "topic": q.get("topic") or q.get("subCategory", "General")
                })
                safe_qs.append({
                    "_id": qid,
                    "title": q.get("title", "Question"),
                    "questionText": q.get("questionText") or q.get("title", ""),
                    "options": q.get("options", [])
                })

            full_sections.append({
                "name": sec_name,
                "timeMinutes": time_mins,
                "questionCount": len(full_qs),
                "marksPerQuestion": marks_per_q,
                "questions": full_qs
            })

            client_sections.append({
                "name": sec_name,
                "timeMinutes": time_mins,
                "questionCount": len(safe_qs),
                "marksPerQuestion": marks_per_q,
                "questions": safe_qs
            })

        sim_doc = {
            "userId": user_id,
            "patternId": pattern.get("patternId", target_pid),
            "patternName": pattern.get("name", "Exam Simulation"),
            "type": pattern.get("type", "company"),
            "status": "In Progress",
            "sections": full_sections,
            "disclaimer": pattern.get("disclaimer", "Verified pattern simulation."),
            "createdAt": datetime.utcnow()
        }
        res = await db["placementsimulations"].insert_one(sim_doc)
        sim_id = str(res.inserted_id)

        return {
            "_id": sim_id,
            "simulationId": sim_id,
            "patternId": pattern.get("patternId", target_pid),
            "patternName": pattern.get("name", "Exam Simulation"),
            "type": pattern.get("type", "company"),
            "disclaimer": pattern.get("disclaimer", "Verified pattern simulation."),
            "sections": client_sections
        }

    @classmethod
    async def submit_exam_simulation(cls, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        db = get_database()
        from datetime import datetime
        sim_id = payload.get("simulationId")
        answers = payload.get("answers", [])

        sim = None
        if sim_id:
            sim = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id), "userId": user_id})

        q_map = {}
        section_q_map = {}
        if sim and "sections" in sim:
            for s_idx, sec in enumerate(sim["sections"]):
                s_name = sec.get("name", f"Section {s_idx + 1}")
                section_q_map[s_idx] = {"name": s_name, "marks": sec.get("marksPerQuestion", 1), "q_ids": []}
                for q in sec.get("questions", []):
                    qid = str(q.get("_id"))
                    q_map[qid] = q
                    section_q_map[s_idx]["q_ids"].append(qid)

        total_score = 0
        max_marks = 0
        total_questions = len(answers) if answers else 1
        correct_count = 0
        weak_concepts = []
        section_stats = {}

        for a in answers:
            qid = str(a.get("questionId"))
            selected = str(a.get("selectedAnswer", "")).strip()
            s_idx = a.get("sectionIndex", 0)

            sec_info = section_q_map.get(s_idx, {"name": f"Section {s_idx + 1}", "marks": 1})
            marks_per_q = sec_info.get("marks", 1)
            max_marks += marks_per_q

            if s_idx not in section_stats:
                section_stats[s_idx] = {
                    "name": sec_info.get("name"),
                    "score": 0,
                    "maxScore": 0,
                    "correct": 0,
                    "attempted": 0
                }
            section_stats[s_idx]["maxScore"] += marks_per_q
            if selected:
                section_stats[s_idx]["attempted"] += 1

            q_doc = q_map.get(qid)
            correct_ans = str(q_doc.get("correctAnswer", "")).strip() if q_doc else ""
            is_correct = bool(selected and correct_ans and (selected.lower() == correct_ans.lower()))

            if is_correct:
                correct_count += 1
                total_score += marks_per_q
                section_stats[s_idx]["score"] += marks_per_q
                section_stats[s_idx]["correct"] += 1
            else:
                topic = q_doc.get("topic") if q_doc else "Aptitude"
                if topic and topic not in weak_concepts:
                    weak_concepts.append(topic)
                await MistakeLedgerService.record_attempt_effect(
                    user_id=user_id,
                    domain="Aptitude Simulation",
                    topic=topic,
                    operation_id=f"{sim_id or 'sim'}:{qid}",
                    source_id=qid,
                    problem_id=qid
                )

        max_marks = max(1, max_marks)
        accuracy = round((correct_count / max(1, total_questions)) * 100)
        percentage_score = round((total_score / max_marks) * 100)
        exam_readiness = min(100, max(35, round(percentage_score * 0.9 + 10)))

        times = [a.get("timeSpentSeconds", 45) for a in answers if a.get("timeSpentSeconds")]
        avg_time = round(sum(times) / max(1, len(times))) if times else 45
        speed_rating = "Optimal Pace" if avg_time <= 60 else ("Fast" if avg_time <= 35 else "Review Pace")

        breakdown = list(section_stats.values()) if section_stats else [
            {"name": "Numerical Ability", "score": total_score, "maxScore": max_marks, "correct": correct_count, "attempted": total_questions}
        ]

        pattern_name = sim.get("patternName") if sim else "Exam Simulation"

        eval_report = {
            "percentageScore": percentage_score,
            "totalScore": total_score,
            "maxMarks": max_marks,
            "accuracy": accuracy,
            "patternName": pattern_name,
            "examReadiness": exam_readiness,
            "sectionBreakdown": breakdown,
            "speedRating": speed_rating,
            "averageTimePerQuestion": avg_time,
            "weakConcepts": weak_concepts
        }

        if sim_id:
            await db["placementsimulations"].update_one(
                {"_id": to_object_id(sim_id), "userId": user_id},
                {
                    "$set": {
                        "status": "Completed",
                        "percentageScore": percentage_score,
                        "overallScore": percentage_score,
                        "report": eval_report,
                        "completedAt": datetime.utcnow()
                    }
                }
            )

        return eval_report

    @classmethod
    async def start_simulation(cls, user_id: str, role: str) -> Dict[str, Any]:
        db = get_database()
        from datetime import datetime, timedelta
        
        rounds = {
            "coding": {
                "title": "Maximum Product Subarray",
                "problemStatement": "Given an integer array nums, find a contiguous non-empty subarray within the array that has the largest product, and return that product.",
                "codeTemplate": "# Write your placement coding solution here\ndef max_product_subarray(nums):\n    pass\n",
                "code": "# Write your placement coding solution here\ndef max_product_subarray(nums):\n    pass\n",
                "languageId": 71,
                "score": 0,
                "status": "Not Attempted"
            },
            "technical": {
                "question": f"Explain the internal memory model and scalability considerations when designing high-concurrency endpoints for a {role} role.",
                "answer": "",
                "followUp": "How would you handle distributed transactions and cache consistency across microservices?",
                "followUpAnswer": ""
            },
            "behavioral": {
                "question": "Tell me about a high-pressure situation where a critical deadline was at risk. How did you prioritize and deliver under pressure?",
                "answer": ""
            },
            "resume": {
                "question": f"Walk me through the most technically complex project in your portfolio. What major design trade-offs did you make?",
                "answer": ""
            },
            "aptitude": {
                "questions": [
                    {
                        "questionId": "apt_q1",
                        "questionText": "Pipe A can fill a tank in 6 hours, while Pipe B can empty it in 8 hours. If both operate simultaneously, in how many hours will the tank be full?",
                        "options": ["12 hrs", "24 hrs", "18 hrs", "30 hrs"],
                        "correctAnswer": "24 hrs",
                        "userAnswer": ""
                    },
                    {
                        "questionId": "apt_q2",
                        "questionText": "A train travels at 72 km/h. How many seconds does it take to cross a 200m platform if the train length is 300m?",
                        "options": ["20 sec", "25 sec", "30 sec", "15 sec"],
                        "correctAnswer": "25 sec",
                        "userAnswer": ""
                    }
                ]
            }
        }
        
        expires_at = datetime.utcnow() + timedelta(minutes=60)
        sim_doc = {
            "userId": user_id,
            "role": role,
            "status": "active",
            "rounds": rounds,
            "currentRound": 1,
            "scores": {"aptitude": 75, "coding": 80, "technical": 85, "hr": 80},
            "createdAt": datetime.utcnow(),
            "expiresAt": (expires_at.isoformat() + "Z")
        }
        res = await db["placementsimulations"].insert_one(sim_doc)
        sim_doc["_id"] = str(res.inserted_id)
        safe_sim = serialize_doc(sim_doc)
        if "rounds" in safe_sim and "aptitude" in safe_sim["rounds"]:
            for q in safe_sim["rounds"]["aptitude"].get("questions", []):
                if "correctAnswer" in q:
                    del q["correctAnswer"]
        return safe_sim

    @classmethod
    async def submit_round(cls, user_id: str, sim_id: str, round_type: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        db = get_database()
        oid = to_object_id(sim_id)
        if not oid:
            return None

        # Verify simulation exists and candidate owns it
        existing = await db["placementsimulations"].find_one({"_id": oid, "userId": user_id})
        if not existing:
            return None

        update_fields: Dict[str, Any] = {}
        if round_type == "coding":
            code = data.get("code", "")
            language_id = data.get("languageId", 71)
            include_hidden = bool(data.get("includeHidden", False))
            eval_res = evaluate_simulation_code(code, language_id, include_hidden=include_hidden)
            is_unavail = bool(eval_res.get("isUnavailable") or eval_res.get("status") == "Execution Unavailable")
            update_fields["rounds.coding.code"] = code
            update_fields["rounds.coding.languageId"] = language_id
            update_fields["rounds.coding.status"] = eval_res["status"]
            update_fields["rounds.coding.passedCount"] = eval_res.get("passedCount", 0)
            update_fields["rounds.coding.totalTests"] = eval_res.get("totalTests", 17)
            update_fields["rounds.coding.isUnavailable"] = is_unavail
            update_fields["rounds.coding.evaluationPending"] = is_unavail
            update_fields["rounds.coding.score"] = None if is_unavail else eval_res.get("score", 0)
            if eval_res.get("testResults"):
                update_fields["rounds.coding.testResults"] = eval_res["testResults"]
            if eval_res.get("stderr"):
                update_fields["rounds.coding.stderr"] = eval_res["stderr"]
        elif round_type == "technical":
            update_fields["rounds.technical.answer"] = data.get("answer", "")
            if "followUpAnswer" in data:
                update_fields["rounds.technical.followUpAnswer"] = data.get("followUpAnswer", "")
        elif round_type == "behavioral":
            update_fields["rounds.behavioral.answer"] = data.get("answer", "")
        elif round_type == "resume":
            update_fields["rounds.resume.answer"] = data.get("answer", "")
        elif round_type == "aptitude":
            answers = data.get("answers", [])
            if isinstance(answers, list):
                for a in answers:
                    qid = a.get("questionId")
                    ans = a.get("userAnswer")
                    update_fields[f"rounds.aptitude.answers.{qid}"] = ans
            elif isinstance(answers, dict):
                for qid, ans in answers.items():
                    update_fields[f"rounds.aptitude.answers.{qid}"] = ans

        if update_fields:
            await db["placementsimulations"].update_one({"_id": oid, "userId": user_id}, {"$set": update_fields})

        sim = await db["placementsimulations"].find_one({"_id": oid, "userId": user_id})
        if not sim:
            return None

        # Strictly sanitize simulation before returning to client (answer secrecy)
        data_serialized = serialize_doc(sim)
        if data_serialized.get("status") not in ("Completed", "Evaluated"):
            rounds = data_serialized.get("rounds", {})
            if "aptitude" in rounds and "questions" in rounds["aptitude"]:
                for q in rounds["aptitude"]["questions"]:
                    if "correctAnswer" in q:
                        del q["correctAnswer"]
        return data_serialized

    @classmethod
    async def _execute_shadow_evaluation(
        cls,
        tech_ans: str,
        tech_followup: str,
        behav_ans: str,
        resume_ans: str,
        aptitude_score: int,
        coding_score: Optional[int],
        coding_is_unavailable: bool,
        authoritative_overall_score: int,
        active_guarded: bool = False
    ) -> Dict[str, Any]:
        """
        Executes independent shadow evaluation for qualitative rounds 3, 4, 5.
        Error shielded: Any exception is caught and sanitized; never raises or affects candidate.
        """
        start_time = time.time()
        model_id = getattr(settings, "GEMINI_JUDGE_MODEL", "gemini-flash-lite-latest")
        rubric_version = "8.5.0"
        prompt_version = "2026.04.1"

        try:
            from services_py.llm_judge_service import llm_judge_service
            # Concurrently evaluate qualitative rounds
            tech_task = llm_judge_service.evaluate_round("technical", tech_ans, tech_followup)
            behav_task = llm_judge_service.evaluate_round("behavioral", behav_ans)
            resume_task = llm_judge_service.evaluate_round("resume", resume_ans)

            results = await asyncio.gather(tech_task, behav_task, resume_task, return_exceptions=True)
            tech_res, behav_res, resume_res = results

            # Handle any single-round exception gracefully with fallback
            def _normalize_round(res, round_name, ans, flw=""):
                if isinstance(res, Exception):
                    sanitized = sanitize_error_message(str(res))
                    logger.warning(f"[LLMJudge] Round {round_name} evaluation failed: {sanitized}")
                    return llm_judge_service._fallback_heuristic_eval(
                        round_name, ans, flw, start_time, f"Exception: {sanitized}"
                    )
                return res

            tech_eval = _normalize_round(tech_res, "technical", tech_ans, tech_followup)
            behav_eval = _normalize_round(behav_res, "behavioral", behav_ans)
            resume_eval = _normalize_round(resume_res, "resume", resume_ans)

            tech_dict = tech_eval.model_dump(mode="json")
            behav_dict = behav_eval.model_dump(mode="json")
            resume_dict = resume_eval.model_dump(mode="json")

            # Extract model ID from evaluated object if available
            actual_model_id = getattr(tech_eval, "model_id", None) or model_id
            rubric_version = getattr(tech_eval, "rubric_version", rubric_version)
            prompt_version = getattr(tech_eval, "prompt_version", prompt_version)

            tech_shadow = max(0, min(100, getattr(tech_eval, "overall_score", 50)))
            behav_shadow = max(0, min(100, getattr(behav_eval, "overall_score", 50)))
            resume_shadow = max(0, min(100, getattr(resume_eval, "overall_score", 50)))

            # Composite shadow score calculation (same round weights)
            if coding_is_unavailable:
                eval_weight_sum = 0.25 + 0.20 + 0.15 + 0.10
                raw_shadow = (
                    (tech_shadow * 0.25) +
                    (aptitude_score * 0.20) +
                    (behav_shadow * 0.15) +
                    (resume_shadow * 0.10)
                )
                composite_shadow_score = round(raw_shadow / eval_weight_sum)
            else:
                valid_coding = max(0, min(100, coding_score if coding_score is not None else 0))
                composite_shadow_score = round(
                    (valid_coding * 0.30) +
                    (tech_shadow * 0.25) +
                    (aptitude_score * 0.20) +
                    (behav_shadow * 0.15) +
                    (resume_shadow * 0.10)
                )
            composite_shadow_score = max(0, min(100, composite_shadow_score))

            # Aggregate token usage and monetary cost
            eval_list = [tech_eval, behav_eval, resume_eval]
            prompt_tokens = sum((getattr(e, "token_usage", None) or {}).get("promptTokens", 0) for e in eval_list)
            completion_tokens = sum((getattr(e, "token_usage", None) or {}).get("completionTokens", 0) for e in eval_list)
            total_tokens = sum((getattr(e, "token_usage", None) or {}).get("totalTokens", 0) for e in eval_list)
            total_cost_usd = sum(getattr(e, "estimated_cost_usd", 0.0) or 0.0 for e in eval_list)

            # Determine composite evaluation status
            statuses = [getattr(e, "evaluation_status", "success") for e in eval_list]
            if any(s == "fallback" for s in statuses):
                eval_status = "fallback"
            elif all(s == "prefilter" for s in statuses):
                eval_status = "prefilter"
            else:
                eval_status = "success"

            needs_review = any(getattr(e, "needs_human_review", False) for e in eval_list)
            latency_ms = round((time.time() - start_time) * 1000, 2)
            score_delta = round(composite_shadow_score - authoritative_overall_score, 2)

            return {
                "modelId": actual_model_id,
                "rubricVersion": rubric_version,
                "promptVersion": prompt_version,
                "evaluation_status": eval_status,
                "latency_ms": latency_ms,
                "token_usage": {
                    "promptTokens": prompt_tokens,
                    "completionTokens": completion_tokens,
                    "totalTokens": total_tokens
                },
                "totalTokens": total_tokens,
                "totalCostUsd": round(total_cost_usd, 6),
                "compositeShadowScore": composite_shadow_score,
                "authoritativeScorePreserved": authoritative_overall_score,
                "scoreDelta": score_delta,
                "needsHumanReview": needs_review,
                "activeModeGuarded": active_guarded,
                "rounds": {
                    "technical": tech_dict,
                    "behavioral": behav_dict,
                    "resume": resume_dict
                },
                "technical": tech_dict,
                "behavioral": behav_dict,
                "resume": resume_dict
            }
        except Exception as ex:
            sanitized_err = sanitize_error_message(str(ex))
            logger.error(f"[LLMJudge] Shadow evaluation unhandled exception: {sanitized_err}")
            return {
                "modelId": model_id,
                "rubricVersion": rubric_version,
                "promptVersion": prompt_version,
                "evaluation_status": "failed",
                "latency_ms": round((time.time() - start_time) * 1000, 2),
                "token_usage": {
                    "promptTokens": 0,
                    "completionTokens": 0,
                    "totalTokens": 0
                },
                "totalTokens": 0,
                "totalCostUsd": 0.0,
                "compositeShadowScore": authoritative_overall_score,
                "authoritativeScorePreserved": authoritative_overall_score,
                "scoreDelta": 0.0,
                "needsHumanReview": True,
                "activeModeGuarded": active_guarded,
                "error": sanitized_err,
                "rounds": {},
                "technical": None,
                "behavioral": None,
                "resume": None
            }

    @classmethod
    async def _execute_shadow_evaluation_background(
        cls,
        user_id: str,
        sim_id: str,
        tech_ans: str,
        tech_followup: str,
        behav_ans: str,
        resume_ans: str,
        aptitude_score: int,
        coding_score: Optional[int],
        coding_is_unavailable: bool,
        authoritative_overall_score: int,
        active_guarded: bool = False
    ) -> None:
        """Background task that runs shadow evaluation and updates MongoDB document."""
        try:
            shadow_payload = await cls._execute_shadow_evaluation(
                tech_ans=tech_ans,
                tech_followup=tech_followup,
                behav_ans=behav_ans,
                resume_ans=resume_ans,
                aptitude_score=aptitude_score,
                coding_score=coding_score,
                coding_is_unavailable=coding_is_unavailable,
                authoritative_overall_score=authoritative_overall_score,
                active_guarded=active_guarded
            )
            db = get_database()
            oid = to_object_id(sim_id)
            if oid:
                await db["placementsimulations"].update_one(
                    {"_id": oid, "userId": user_id},
                    {"$set": {
                        "shadowLLMJudge": shadow_payload,
                        "report.shadowLLMJudge": shadow_payload
                    }}
                )
                logger.info(f"[LLMJudge] Background shadow evaluation saved for sim {sim_id}: status={shadow_payload.get('evaluation_status')}")
        except Exception as ex:
            sanitized = sanitize_error_message(str(ex))
            logger.error(f"[LLMJudge] Background shadow evaluation failed for sim {sim_id}: {sanitized}")

    @classmethod
    async def complete_simulation(cls, user_id: str, sim_id: str, background_shadow: Optional[bool] = None) -> Optional[Dict[str, Any]]:
        db = get_database()
        from datetime import datetime
        oid = to_object_id(sim_id)
        if not oid:
            return None

        # Strictly verify ownership
        sim = await db["placementsimulations"].find_one({"_id": oid, "userId": user_id})
        if not sim:
            return None

        rounds = sim.get("rounds", {}) if sim else {}

        # 1. Aptitude Round (20% weight) - Deterministic Heuristic
        apt_round = rounds.get("aptitude", {})
        apt_qs = apt_round.get("questions", [])
        raw_answers = apt_round.get("answers", {})

        apt_answers: Dict[str, Any] = {}
        if isinstance(raw_answers, dict):
            apt_answers = raw_answers
        elif isinstance(raw_answers, list):
            for item in raw_answers:
                if isinstance(item, dict):
                    apt_answers[str(item.get("questionId"))] = item.get("userAnswer")

        correct_apt = 0
        total_apt = len(apt_qs)
        for q in apt_qs:
            qid = str(q.get("questionId") or q.get("_id", ""))
            correct_ans = str(q.get("correctAnswer", "")).strip().lower()
            user_ans = str(apt_answers.get(qid, "")).strip().lower()
            if user_ans and correct_ans and user_ans == correct_ans:
                correct_apt += 1

        if total_apt > 0:
            aptitude_score = round((correct_apt / total_apt) * 100)
        else:
            aptitude_score = 0
        aptitude_score = max(0, min(100, aptitude_score))

        # 2. Coding Round (30% weight) - Deterministic Sandbox
        coding_round = rounds.get("coding", {})
        code_body = coding_round.get("code", "")
        lang_id = coding_round.get("languageId", 71)

        coding_is_unavailable = False
        coding_score = None

        # Run or verify code evaluation against full test suite (including hidden edge cases)
        if code_body and code_body.strip():
            eval_res = evaluate_simulation_code(code_body, lang_id, include_hidden=True)
            if eval_res.get("isUnavailable") or eval_res.get("status") == "Execution Unavailable":
                coding_is_unavailable = True
                coding_score = None
            else:
                coding_score = eval_res["score"]
        elif coding_round.get("isUnavailable") or coding_round.get("status") == "Execution Unavailable":
            coding_is_unavailable = True
            coding_score = None
        elif "score" in coding_round and coding_round.get("score") is not None and coding_round.get("status") in ("Accepted", "Partially Correct", "Wrong Answer", "Compilation Error", "Runtime Error", "Time Limit Exceeded"):
            coding_score = int(coding_round.get("score", 0))
        else:
            coding_score = 0

        # 3. Technical Round (25% weight) - Deterministic Heuristic Baseline
        tech_round = rounds.get("technical", {})
        tech_ans = tech_round.get("answer", "").strip()
        tech_followup = tech_round.get("followUpAnswer", "").strip()
        tech_eval = evaluate_technical_rubric(tech_ans, tech_followup)
        tech_score = max(0, min(100, tech_eval["score"]))

        # 4. Behavioral Round (15% weight) - Deterministic Heuristic Baseline
        behav_round = rounds.get("behavioral", {})
        behav_ans = behav_round.get("answer", "").strip()
        behav_eval = evaluate_behavioral_rubric(behav_ans)
        behav_score = max(0, min(100, behav_eval["score"]))

        # 5. Resume Defense Round (10% weight) - Deterministic Heuristic Baseline
        resume_round = rounds.get("resume", {})
        resume_ans = resume_round.get("answer", "").strip()
        resume_eval = evaluate_resume_defense_rubric(resume_ans)
        resume_score = max(0, min(100, resume_eval["score"]))

        # Authoritative Composite Scoring - Strictly Derived from Deterministic Heuristics
        if coding_is_unavailable:
            # Re-normalize evaluated rounds: Tech (25%), Aptitude (20%), Behavioral (15%), Resume (10%)
            # Sum of evaluated weights: 0.25 + 0.20 + 0.15 + 0.10 = 0.70
            eval_weight_sum = 0.25 + 0.20 + 0.15 + 0.10
            raw_composite = (
                (tech_score * 0.25) +
                (aptitude_score * 0.20) +
                (behav_score * 0.15) +
                (resume_score * 0.10)
            )
            overall_score = round(raw_composite / eval_weight_sum)
        else:
            valid_coding_score = max(0, min(100, coding_score if coding_score is not None else 0))
            overall_score = round(
                (valid_coding_score * 0.30) +
                (tech_score * 0.25) +
                (aptitude_score * 0.20) +
                (behav_score * 0.15) +
                (resume_score * 0.10)
            )
        overall_score = max(0, min(100, overall_score))

        scores_dict = {
            "aptitude": aptitude_score,
            "coding": coding_score,
            "technical": tech_score,
            "behavioral": behav_score,
            "resume": resume_score
        }

        domain_names = {
            "coding": "Data Structures & Implementation",
            "technical": "System Architecture & Trade-offs",
            "aptitude": "Quantitative & Logical Reasoning",
            "behavioral": "STAR Behavioral Communication",
            "resume": "Portfolio & Project Defense"
        }
        evaluated_domains = {k: v for k, v in scores_dict.items() if v is not None}
        sorted_domains = sorted(evaluated_domains.items(), key=lambda kv: kv[1], reverse=True)
        strengths = [f"Strong performance in {domain_names[k]} ({v}%)." for k, v in sorted_domains if v >= 70][:3]
        if not strengths:
            strengths = ["Solid initial calibration registered; target specific technical weaknesses for next attempt."]

        areas_to_improve = [f"Target remediation in {domain_names[k]} (currently {v}%)." for k, v in sorted_domains if v < 70][:2]
        if not areas_to_improve:
            areas_to_improve = ["Maintain speed and precision under strict interview time limits."]

        if overall_score >= 85:
            hiring_verdict = "Outstanding Candidate - Strong Hire"
        elif overall_score >= 70:
            hiring_verdict = "Competitive Candidate - Hire"
        elif overall_score >= 50:
            hiring_verdict = "Developing Foundation - Borderline / Further Practice"
        else:
            hiring_verdict = "Remediation Required - Substantial Practice Needed"

        if coding_is_unavailable:
            hiring_verdict = f"{hiring_verdict} (Provisional - Coding Evaluation Pending)"

        report = {
            "overallScore": overall_score,
            "hiringVerdict": hiring_verdict,
            "scores": scores_dict,
            "codingExecutionUnavailable": coding_is_unavailable,
            "codingEvaluationPending": coding_is_unavailable,
            "provisionalNotice": (
                "Remote compiler infrastructure was unavailable during the drive. "
                "Candidate coding submission has been preserved for evaluation without score penalty."
            ) if coding_is_unavailable else None,
            "rubricBreakdown": {
                "technical": tech_eval,
                "behavioral": behav_eval,
                "resume": resume_eval
            },
            "strengths": strengths,
            "areasToImprove": areas_to_improve,
            "recommendations": [
                f"Practice daily problems targeting {areas_to_improve[0] if areas_to_improve else 'algorithmic edge cases'}.",
                "Quantify STAR metrics with measurable business outcomes.",
                "Review concurrent transaction isolation and caching trade-offs."
            ]
        }

        # Stage 8.5.2: LLM Judge Shadow Mode Integration
        raw_judge_mode = getattr(settings, "LLM_JUDGE_MODE", "off").lower()
        active_guarded = False
        if raw_judge_mode == "active":
            logger.warning(
                "[LLMJudge] Active mode requested, but Phase C authoritative rollout is guarded in Stage 8.5.2. "
                "Safely executing in SHADOW mode. Authoritative candidate scores remain 100% deterministic heuristic scores."
            )
            active_guarded = True
            judge_mode = "shadow"
        elif raw_judge_mode in ("offline", "none", "disabled", "off"):
            judge_mode = "off"
        elif raw_judge_mode == "shadow":
            judge_mode = "shadow"
        else:
            judge_mode = "off"

        shadow_evaluations = None

        if judge_mode == "shadow":
            from services_py.shadow_job_service import shadow_job_service
            # Idempotency check: Reuse existing shadow evaluation if already completed
            existing_shadow = sim.get("shadowLLMJudge") or (sim.get("report") or {}).get("shadowLLMJudge")
            if (
                existing_shadow
                and isinstance(existing_shadow, dict)
                and existing_shadow.get("evaluation_status") in ("success", "prefilter", "fallback", "failed")
            ):
                logger.info(f"[LLMJudge] Idempotent completion for simulation {sim_id}: Reusing existing shadow evaluation.")
                shadow_evaluations = existing_shadow
            else:
                use_bg = background_shadow if background_shadow is not None else getattr(settings, "LLM_JUDGE_BACKGROUND", False)
                job_payload = {
                    "tech_ans": tech_ans,
                    "tech_followup": tech_followup,
                    "behav_ans": behav_ans,
                    "resume_ans": resume_ans,
                    "aptitude_score": aptitude_score,
                    "coding_score": coding_score,
                    "coding_is_unavailable": coding_is_unavailable,
                    "authoritative_overall_score": overall_score,
                    "active_guarded": active_guarded
                }

                # Atomically enqueue job in durable collection
                job = await shadow_job_service.enqueue_job(
                    simulation_id=sim_id,
                    user_id=user_id,
                    payload=job_payload
                )

                if job.get("status") in ("success", "prefilter", "fallback", "failed") and job.get("result"):
                    shadow_evaluations = job["result"]
                elif use_bg:
                    # Async Non-blocking mode: Return immediately with queued metadata
                    shadow_evaluations = {
                        "status": "queued",
                        "evaluation_status": "queued",
                        "jobId": job.get("jobId", f"job_{sim_id}"),
                        "modelId": job.get("modelId", getattr(settings, "GEMINI_JUDGE_MODEL", "gemini-flash-lite-latest")),
                        "rubricVersion": "8.5.0",
                        "promptVersion": "2026.04.1",
                        "compositeShadowScore": overall_score,
                        "authoritativeScorePreserved": overall_score,
                        "scoreDelta": 0.0,
                        "needsHumanReview": False,
                        "activeModeGuarded": active_guarded,
                        "message": "Durable shadow evaluation queued"
                    }
                else:
                    # Inline synchronous processing mode
                    processed_job = await shadow_job_service.process_next_job("inline_sync_worker")
                    if processed_job:
                        shadow_evaluations = processed_job.get("result")

        if shadow_evaluations:
            report["shadowLLMJudge"] = shadow_evaluations
        if active_guarded:
            report["activeModeGuarded"] = True

        update_data = {
            "status": "Completed",
            "report": report,
            "overallScore": overall_score,
            "codingExecutionUnavailable": coding_is_unavailable,
            "completedAt": datetime.utcnow()
        }
        if shadow_evaluations:
            update_data["shadowLLMJudge"] = shadow_evaluations
        if active_guarded:
            update_data["activeModeGuarded"] = True
        if coding_is_unavailable:
            update_data["rounds.coding.status"] = "Execution Unavailable"
            update_data["rounds.coding.isUnavailable"] = True
            update_data["rounds.coding.evaluationPending"] = True
            update_data["rounds.coding.score"] = None

        await db["placementsimulations"].update_one(
            {"_id": oid, "userId": user_id},
            {"$set": update_data}
        )
        return report

    @classmethod
    async def get_history(cls, user_id: str) -> List[Dict[str, Any]]:
        db = get_database()
        sims = await db["placementsimulations"].find({"userId": user_id}).sort("createdAt", -1).to_list(10)
        return serialize_doc(sims)

    @classmethod
    async def get_simulation(cls, user_id: str, sim_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        sim = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id), "userId": user_id})
        if not sim:
            return None
        data = serialize_doc(sim)
        if data.get("status") not in ("Completed", "Evaluated"):
            rounds = data.get("rounds", {})
            if "aptitude" in rounds and "questions" in rounds["aptitude"]:
                for q in rounds["aptitude"]["questions"]:
                    if "correctAnswer" in q:
                        del q["correctAnswer"]
            for sec in data.get("sections", []):
                for q in sec.get("questions", []):
                    if "correctAnswer" in q:
                        del q["correctAnswer"]
        return data

simulation_service = SimulationService()
