from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from core.database import get_database, to_object_id, serialize_doc
from core.event_bus import event_bus
from services_py.learning_paths_catalog import (
    get_catalog_overview,
    get_extension_topic,
    get_merged_curriculum_topics,
    get_path_detail,
    get_topic_enrichment,
)
from services_py.full_domain_catalog import (
    FULL_DOMAIN_ARCHITECTURE,
    get_course_context_for_topic,
    get_sql_lesson,
    get_full_domains_overview,
    execute_sandbox_sql,
)

class LearningService:
    CURRICULUM_TOPICS = [
        {"topicId": "arrays", "title": "Arrays & Memory Contiguity", "category": "DSA Linear", "difficulty": "Easy", "duration": "30 mins", "summary": "Master O(1) index math, sub-arrays, and contiguous memory scanning."},
        {"topicId": "strings", "title": "Strings & Pattern Matching", "category": "DSA Linear", "difficulty": "Easy", "duration": "35 mins", "summary": "Immutability, pattern scans, KMP structures, and palindromes."},
        {"topicId": "linked-lists", "title": "Linked Lists & Pointers", "category": "DSA Linear", "difficulty": "Medium", "duration": "35 mins", "summary": "Non-contiguous nodes, pointer manipulation, and cycle detection."},
        {"topicId": "stack", "title": "Stack (LIFO) & Monotonic Stacks", "category": "DSA Linear", "difficulty": "Medium", "duration": "30 mins", "summary": "LIFO execution, call stacks, and monotonic stack optimizations."},
        {"topicId": "queue", "title": "Queue (FIFO) & Deque", "category": "DSA Linear", "difficulty": "Medium", "duration": "30 mins", "summary": "FIFO scheduling, circular buffers, and sliding window maximums."},
        {"topicId": "hashing", "title": "Hashing & Hash Tables", "category": "DSA Linear", "difficulty": "Easy", "duration": "35 mins", "summary": "Collision resolution, O(1) lookup strategies, and frequency tables."},
        {"topicId": "recursion", "title": "Recursion & Call Stack", "category": "Non-Linear", "difficulty": "Medium", "duration": "35 mins", "summary": "Base cases, recursive subproblem frames, and call stacks."},
        {"topicId": "trees", "title": "Binary Trees & Traversals", "category": "Non-Linear", "difficulty": "Medium", "duration": "45 mins", "summary": "DFS/BFS tree traversals and hierarchical sub-tree divisions."},
        {"topicId": "bst", "title": "Binary Search Trees (BST)", "category": "Non-Linear", "difficulty": "Medium", "duration": "45 mins", "summary": "Sorted property validation, tree insertions, and self-balancing."},
        {"topicId": "heaps", "title": "Heaps & Priority Queues", "category": "Non-Linear", "difficulty": "Medium", "duration": "40 mins", "summary": "Min/Max complete trees, scheduling, and Top-K algorithms."},
        {"topicId": "graphs", "title": "Graphs (BFS, DFS & Route Find)", "category": "Non-Linear", "difficulty": "Hard", "duration": "55 mins", "summary": "Adjacency structures, path explorations, and Dijkstra rules."},
        {"topicId": "sorting", "title": "Sorting Algorithms", "category": "Algorithms", "difficulty": "Medium", "duration": "45 mins", "summary": "MergeSort, QuickSort partition schemes, and stability."},
        {"topicId": "binary-search", "title": "Binary Search Space", "category": "Algorithms", "difficulty": "Easy", "duration": "30 mins", "summary": "Halving search spaces and monotonic range reductions."},
        {"topicId": "greedy", "title": "Greedy Algorithms", "category": "Algorithms", "difficulty": "Medium", "duration": "40 mins", "summary": "Local optimizations, scheduling, and interval fits."},
        {"topicId": "backtracking", "title": "Backtracking Patterns", "category": "Algorithms", "difficulty": "Hard", "duration": "50 mins", "summary": "State space trees, recursive undo paths, and pruning."},
        {"topicId": "dynamic-programming", "title": "Dynamic Programming (DP)", "category": "Algorithms", "difficulty": "Hard", "duration": "60 mins", "summary": "Memoization caches, tabulation matrices, and state updates."},
        {"topicId": "python-programming", "title": "Python Core & Generators", "category": "Language Runtimes", "difficulty": "Easy", "duration": "40 mins", "summary": "GIL mechanics, dynamic typing, and advanced generators."},
        {"topicId": "java-programming", "title": "Java JVM Architecture", "category": "Language Runtimes", "difficulty": "Medium", "duration": "45 mins", "summary": "JVM bytecode, Stack/Heap memory, and multi-threading."},
        {"topicId": "javascript-core", "title": "JavaScript Core & Event Loop", "category": "Language Runtimes", "difficulty": "Medium", "duration": "45 mins", "summary": "V8 engine, microtasks, event loop, and asynchronous primitives."},
        {"topicId": "sql-relations", "title": "SQL Relational Constraints", "category": "CS Core & Architecture", "difficulty": "Easy", "duration": "35 mins", "summary": "ACID properties, join mechanics, schema design, and normal forms."},
        {"topicId": "db-indexing", "title": "Database Indexing Structures", "category": "CS Core & Architecture", "difficulty": "Medium", "duration": "40 mins", "summary": "B-Trees, LSM trees, composite indexes, and query planner optimization."},
        {"topicId": "system-design-intro", "title": "System Design Fundamentals", "category": "CS Core & Architecture", "difficulty": "Medium", "duration": "50 mins", "summary": "Load balancing, horizontal scaling, caching strategies, and CAP theorem."}
    ]

    @classmethod
    async def get_all_topics(cls, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        db = get_database()
        db_topics = []
        if db is not None:
            db_topics = await db["knowledgetopics"].find({}).to_list(200)
            if not db_topics:
                db_topics = await db["learningtopics"].find({}).to_list(200)
        curated = get_merged_curriculum_topics(cls.CURRICULUM_TOPICS)
        if not db_topics:
            return curated
        merged_map: Dict[str, Dict[str, Any]] = {}
        for t in curated:
            merged_map[t["topicId"]] = dict(t)
        for doc in serialize_doc(db_topics):
            tid = doc.get("topicId") or doc.get("_id")
            if tid and tid not in merged_map:
                merged_map[tid] = doc
        return list(merged_map.values())

    @classmethod
    async def get_dashboard_data(cls, user_id: Optional[str], query: Dict[str, Any] = None) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id) if user_id else None

        progresses = await db["learningprogresses"].find({"user": user_oid}).to_list(100) if (db is not None and user_oid) else []
        flashcards = await db["revisionitems"].find({"userId": user_id}).to_list(20) if (db is not None and user_id) else []

        completed_ids = {p.get("topicId") for p in progresses if p.get("status") == "completed" and p.get("topicId")}
        in_progress_ids = {p.get("topicId") for p in progresses if p.get("status") == "in_progress" and p.get("topicId")}
        revision_ids = {p.get("topicId") for p in progresses if p.get("status") == "needs_revision" and p.get("topicId")}
        if db is not None and user_id:
            try:
                m_docs = await db["mistakes"].find({"userId": user_id, "resolved": False}).to_list(50)
                for md in m_docs:
                    if md.get("topicId"):
                        revision_ids.add(md["topicId"])
            except Exception:
                pass
        completed_count = len(completed_ids)
        topics = await cls.get_all_topics(user_id)
        total_topics = max(1, len(topics))
        catalog = get_catalog_overview(
            cls.CURRICULUM_TOPICS,
            completed_ids,
            in_progress_ids=in_progress_ids,
            revision_ids=revision_ids,
        )

        return {
            "progress": {
                "completed": completed_count,
                "total": total_topics,
                "percentage": round((completed_count / total_topics) * 100)
            },
            "topics": topics,
            "categories": catalog["categories"],
            "paths": catalog["paths"],
            "hierarchy": catalog["hierarchy"],
            "revisionQueue": serialize_doc(flashcards),
            "recentTopics": serialize_doc(progresses[:5])
        }

    @classmethod
    async def get_paths_overview(cls, user_id: Optional[str] = None) -> Dict[str, Any]:
        completed_ids = set()
        in_progress_ids = set()
        revision_ids = set()
        if user_id:
            db = get_database()
            user_oid = to_object_id(user_id)
            if db is not None and user_oid:
                progresses = await db["learningprogresses"].find({"user": user_oid}).to_list(150)
                completed_ids = {p.get("topicId") for p in progresses if p.get("status") == "completed" and p.get("topicId")}
                in_progress_ids = {p.get("topicId") for p in progresses if p.get("status") == "in_progress" and p.get("topicId")}
                revision_ids = {p.get("topicId") for p in progresses if p.get("status") == "needs_revision" and p.get("topicId")}
                try:
                    m_docs = await db["mistakes"].find({"userId": user_id, "resolved": False}).to_list(50)
                    for md in m_docs:
                        if md.get("topicId"):
                            revision_ids.add(md["topicId"])
                except Exception:
                    pass
        return get_catalog_overview(
            cls.CURRICULUM_TOPICS,
            completed_ids,
            in_progress_ids=in_progress_ids,
            revision_ids=revision_ids,
        )

    @classmethod
    async def get_path_details(cls, user_id: Optional[str], path_id: str) -> Optional[Dict[str, Any]]:
        completed_ids = set()
        in_progress_ids = set()
        revision_ids = set()
        if user_id:
            db = get_database()
            user_oid = to_object_id(user_id)
            if db is not None and user_oid:
                progresses = await db["learningprogresses"].find({"user": user_oid}).to_list(150)
                completed_ids = {p.get("topicId") for p in progresses if p.get("status") == "completed" and p.get("topicId")}
                in_progress_ids = {p.get("topicId") for p in progresses if p.get("status") == "in_progress" and p.get("topicId")}
                revision_ids = {p.get("topicId") for p in progresses if p.get("status") == "needs_revision" and p.get("topicId")}
        return get_path_detail(
            path_id,
            cls.CURRICULUM_TOPICS,
            completed_ids,
            in_progress_ids=in_progress_ids,
            revision_ids=revision_ids,
        )

    @classmethod
    async def get_domains_overview(cls, user_id: Optional[str] = None) -> Dict[str, Any]:
        completed_ids = set()
        last_visited = None
        enrolled_courses: List[str] = []
        if user_id:
            db = get_database()
            user_oid = to_object_id(user_id)
            if db is not None and user_oid:
                progresses = await db["learningprogresses"].find({"user": user_oid}).to_list(200)
                completed_ids = {p.get("topicId") for p in progresses if p.get("status") == "completed" and p.get("topicId")}
                user_doc = await db["users"].find_one({"_id": user_oid}, {"lastVisitedLearning": 1, "enrolledCourses": 1})
                last_visited = (user_doc or {}).get("lastVisitedLearning")
                enrolled_courses = list((user_doc or {}).get("enrolledCourses") or [])
        topic_meta_map = {t["topicId"]: t for t in get_merged_curriculum_topics(cls.CURRICULUM_TOPICS)}
        return get_full_domains_overview(
            topic_meta_map,
            completed_ids,
            last_visited=last_visited,
            enrolled_courses=enrolled_courses,
        )

    @classmethod
    async def enroll_course(cls, user_id: str, course_id: str) -> Dict[str, Any]:
        valid_course_ids = {
            c["courseId"]: c["title"]
            for d in FULL_DOMAIN_ARCHITECTURE
            for c in d.get("courses", [])
        }
        if course_id not in valid_course_ids:
            raise ValueError(f"Unknown courseId '{course_id}'.")
        db = get_database()
        user_oid = to_object_id(user_id)
        enrolled: List[str] = []
        if db is not None and user_oid:
            user_doc = await db["users"].find_one({"_id": user_oid}, {"enrolledCourses": 1})
            enrolled = list((user_doc or {}).get("enrolledCourses") or [])
            if course_id not in enrolled:
                enrolled.append(course_id)
            await db["users"].update_one(
                {"_id": user_oid},
                {"$set": {"enrolledCourses": enrolled}},
            )
        return {"courseId": course_id, "title": valid_course_ids[course_id], "enrolledCourses": enrolled}

    @classmethod
    async def run_sql_playground(
        cls,
        query: str,
        mode: str = "readonly",
        topic_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        expected_sql = None
        if topic_id:
            lesson = get_sql_lesson(topic_id)
            if lesson:
                expected_sql = lesson.get("sqlPlaygroundStarter")
        return execute_sandbox_sql(query, mode=mode, expected_sql=expected_sql)

    @classmethod
    async def get_topic_details(cls, user_id: Optional[str], topic_id: str, force_regenerate: bool = False) -> Dict[str, Any]:
        db = get_database()
        topic = None
        if db is not None:
            topic = await db["knowledgetopics"].find_one({
                "$or": [{"topicId": topic_id}, {"_id": to_object_id(topic_id)}]
            })
        lesson = None
        if topic and topic.get("lesson") and db is not None:
            lesson = await db["lessons"].find_one({"_id": topic["lesson"]})

        sql_lesson = get_sql_lesson(topic_id)
        ext = None if sql_lesson else get_extension_topic(topic_id)

        if not topic:
            if sql_lesson:
                topic = dict(sql_lesson)
                lesson = {
                    "beginnerExplanation": sql_lesson["levels"]["beginner"],
                    "intermediateExplanation": sql_lesson["levels"]["intermediate"],
                    "advancedExplanation": sql_lesson["levels"]["advanced"],
                    "realLifeAnalogy": sql_lesson["realWorldApplication"],
                    "codeSnippet": sql_lesson["syntaxOrArchitecture"],
                    "interviewTips": sql_lesson.get("commonMistakes", []),
                }
            elif ext:
                code_map = ext.get("code", {})
                examples_list = ext.get("examples", [])
                why_text = ext.get("whyItMatters") or ext.get("beginnerExplanation") or ext.get("summary")
                analogy_text = ext.get("realWorldAnalogy") or ext.get("overview") or ""
                topic = {
                    "topicId": ext["topicId"],
                    "title": ext["title"],
                    "category": ext["category"],
                    "difficulty": ext["difficulty"],
                    "duration": ext["duration"],
                    "summary": ext["summary"],
                    "definition": ext.get("definition") or ext["conceptOverview"],
                    "conceptOverview": ext["conceptOverview"],
                    "learningObjectives": ext.get("learningObjectives", []),
                    "prerequisites": ext.get("prerequisites", []),
                    "whyItMatters": why_text,
                    "beginnerExplanation": why_text,
                    "realWorldAnalogy": analogy_text,
                    "overview": analogy_text,
                    "stepByStep": ext.get("stepByStep", []),
                    "practicalExamples": examples_list,
                    "examples": examples_list,
                    "exercises": ext.get("exercises", []),
                    "realWorldApplication": ext.get("realWorldApplication") or why_text,
                    "summaryRecap": ext.get("summaryRecap") or ext["summary"],
                    "levels": ext.get("levels") or {
                        "beginner": ext["conceptOverview"],
                        "intermediate": why_text,
                        "advanced": ext.get("realWorldApplication") or ext["conceptOverview"],
                    },
                    "code": code_map,
                    "codeExamples": code_map,
                    "complexity": ext.get("complexity", {}),
                    "commonMistakes": ext.get("commonMistakes", []),
                    "interviewTips": ext.get("interviewTips", []),
                    "quiz": ext.get("quiz", []),
                }
                lesson = {
                    "beginnerExplanation": ext["conceptOverview"],
                    "realLifeAnalogy": analogy_text,
                    "timeComplexity": ext.get("complexity", {}).get("time", "Depends on workload"),
                    "spaceComplexity": ext.get("complexity", {}).get("space", "Depends on workload"),
                    "codeSnippet": code_map.get("python") or code_map.get("javascript") or code_map.get("java") or "",
                    "interviewTips": ext.get("interviewTips", []),
                }
            else:
                meta = next((t for t in cls.CURRICULUM_TOPICS if t["topicId"] == topic_id), None)
                clean_title = meta["title"] if meta else topic_id.replace("-", " ").title()
                topic = {
                    "topicId": topic_id,
                    "title": clean_title,
                    "category": meta["category"] if meta else "DSA",
                    "difficulty": meta["difficulty"] if meta else "Medium",
                    "duration": meta.get("duration", "30 mins") if meta else "30 mins",
                    "summary": meta["summary"] if meta else f"Comprehensive guide to mastering {clean_title}.",
                }
                lesson = {
                    "beginnerExplanation": f"{clean_title} is a core computer science concept frequently tested in technical placement rounds.",
                    "realLifeAnalogy": "Think of it like an organized library catalogue where items can be looked up predictably.",
                    "timeComplexity": "O(log n) to O(n) depending on operation",
                    "spaceComplexity": "O(1) auxiliary",
                    "codeSnippet": f"// Optimized implementation of {clean_title}\nfunction solve() {{\n  return true;\n}}",
                    "interviewTips": ["Check boundary conditions and empty inputs.", "State time and space complexity upfront."]
                }
        elif sql_lesson or ext:
            curated_src = sql_lesson or ext
            for fld in (
                "definition", "conceptOverview", "learningObjectives", "prerequisites",
                "beginnerExplanation", "overview", "stepByStep", "commonMistakes",
                "interviewTips", "quiz", "sqlPlaygroundStarter", "levels", "summaryRecap",
                "realWorldApplication"
            ):
                if not topic.get(fld) and curated_src.get(fld):
                    topic[fld] = curated_src[fld]
            if not topic.get("codeExamples") and curated_src.get("code"):
                topic["codeExamples"] = curated_src["code"]
            if not topic.get("practicalExamples") and curated_src.get("examples"):
                topic["practicalExamples"] = curated_src["examples"]

        enrichment = get_topic_enrichment(topic_id, cls.CURRICULUM_TOPICS)
        completed_ids = set()
        user_progress_doc = None
        # Track last visited lesson persistently for authenticated users
        if db is not None and user_id:
            user_oid = to_object_id(user_id)
            if user_oid:
                try:
                    progresses = await db["learningprogresses"].find({"user": user_oid}).to_list(200)
                    completed_ids = {p.get("topicId") for p in progresses if p.get("status") == "completed" and p.get("topicId")}
                    user_progress_doc = next((p for p in progresses if p.get("topicId") == topic_id), None)
                    await db["users"].update_one(
                        {"_id": user_oid},
                        {
                            "$set": {
                                "lastVisitedLearning": {
                                    "topicId": topic_id,
                                    "title": topic.get("title", topic_id),
                                    "courseId": topic.get("courseId"),
                                    "visitedAt": datetime.utcnow().isoformat(),
                                }
                            }
                        }
                    )
                except Exception:
                    pass

        topic_meta_map = {t["topicId"]: t for t in get_merged_curriculum_topics(cls.CURRICULUM_TOPICS)}
        course_context = get_course_context_for_topic(topic_id, topic_meta_map, completed_ids)

        return {
            "topic": serialize_doc(topic),
            "lesson": serialize_doc(lesson),
            "progress": serialize_doc(user_progress_doc) if user_progress_doc else None,
            "courseContext": course_context,
            **enrichment,
        }

    @classmethod
    async def evaluate_quiz(cls, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        answers = payload.get("answers", [])
        topic_id = payload.get("topicId", "DSA")
        db = get_database()
        user_oid = to_object_id(user_id)

        results: List[Dict[str, Any]] = []
        correct = 0

        if answers and all(isinstance(a, int) for a in answers):
            # TopicQuiz.jsx sends integer option indices
            topic_doc = await db["knowledgetopics"].find_one({"topicId": topic_id}) if db is not None else None
            quiz_questions = (
                (topic_doc or {}).get("quiz")
                or (get_sql_lesson(topic_id) or {}).get("quiz")
                or (get_extension_topic(topic_id) or {}).get("quiz", [])
            )
            total = max(1, len(quiz_questions) or len(answers))
            for idx, selected_idx in enumerate(answers):
                q = quiz_questions[idx] if idx < len(quiz_questions) else {}
                correct_idx = q.get("correctOptionIndex", 0)
                is_correct = selected_idx == correct_idx
                if is_correct:
                    correct += 1
                results.append({
                    "questionIndex": idx,
                    "selectedOptionIndex": selected_idx,
                    "correctOptionIndex": correct_idx,
                    "isCorrect": is_correct,
                    "explanation": q.get("explanation", ""),
                })
        else:
            total = max(1, len(answers))
            for idx, a in enumerate(answers):
                if isinstance(a, dict):
                    is_c = bool(a.get("isCorrect") or (a.get("selected") is not None and a.get("selected") == a.get("correct")))
                else:
                    is_c = False
                if is_c:
                    correct += 1
                results.append({"questionIndex": idx, "isCorrect": is_c})

        score = round((correct / total) * 100)
        sql_lesson = get_sql_lesson(topic_id)
        course_id = payload.get("courseId") or (sql_lesson or {}).get("courseId")
        explanation_level = payload.get("explanationLevel") or "beginner"

        progress_doc = {
            "user": user_oid,
            "topicId": topic_id,
            "score": score,
            "quizScore": score,
            "quizCompleted": True,
            "status": "completed" if score >= 60 else "needs_revision",
            "overallCompletionPercentage": max(80, score) if score >= 60 else max(40, score),
            "explanationLevel": explanation_level,
            "updatedAt": datetime.utcnow(),
        }
        if course_id:
            progress_doc["courseId"] = course_id
        if db is not None and user_oid:
            await db["learningprogresses"].update_one(
                {"user": user_oid, "topicId": topic_id},
                {"$set": progress_doc},
                upsert=True
            )
            if score < 60:
                try:
                    topic_title = (sql_lesson or {}).get("title") or (get_extension_topic(topic_id) or {}).get("title") or topic_id
                    await db["mistakes"].update_one(
                        {"userId": user_id, "topicId": topic_id, "source": "learning_quiz"},
                        {
                            "$set": {
                                "userId": user_id,
                                "user": user_oid,
                                "topicId": topic_id,
                                "topic": topic_title,
                                "domain": (sql_lesson or {}).get("domainTitle") or "Learning",
                                "category": (sql_lesson or {}).get("domainTitle") or "Learning Quiz",
                                "source": "learning_quiz",
                                "question": f"Quiz revision needed for {topic_title} (Score: {score}%)",
                                "resolved": False,
                                "updatedAt": datetime.utcnow(),
                            },
                            "$inc": {"attemptCount": 1},
                            "$setOnInsert": {"createdAt": datetime.utcnow()},
                        },
                        upsert=True,
                    )
                except Exception:
                    pass

        event_bus.emit("learning.completed", {"userId": user_id, "score": score, "topicCategory": (sql_lesson or {}).get("domainTitle") or "DSA"})

        return {
            "score": score,
            "passed": score >= 60,
            "correctCount": correct,
            "totalQuestions": total,
            "results": results,
            "progress": {
                "quizCompleted": True,
                "quizScore": score,
                "status": progress_doc["status"],
                "overallCompletionPercentage": progress_doc["overallCompletionPercentage"],
            },
        }

    @classmethod
    async def update_section_progress(cls, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)
        topic_id = payload.get("topicId", "DSA")
        req_status = payload.get("status", "completed")
        if req_status not in ("completed", "in_progress", "needs_revision"):
            req_status = "completed"

        sql_lesson = get_sql_lesson(topic_id)
        course_id = payload.get("courseId") or (sql_lesson or {}).get("courseId")
        explanation_level = payload.get("explanationLevel")

        update_fields: Dict[str, Any] = {
            "status": req_status,
            "updatedAt": datetime.utcnow(),
        }
        if course_id:
            update_fields["courseId"] = course_id
        if explanation_level in ("beginner", "intermediate", "advanced"):
            update_fields["explanationLevel"] = explanation_level
        if req_status == "completed":
            update_fields["overallCompletionPercentage"] = 100

        if db is not None and user_oid:
            await db["learningprogresses"].update_one(
                {"user": user_oid, "topicId": topic_id},
                {"$set": update_fields},
                upsert=True
            )
            try:
                await db["users"].update_one(
                    {"_id": user_oid},
                    {
                        "$set": {
                            "lastVisitedLearning": {
                                "topicId": topic_id,
                                "title": (sql_lesson or {}).get("title") or payload.get("title") or topic_id,
                                "courseId": course_id,
                                "explanationLevel": explanation_level or "beginner",
                                "visitedAt": datetime.utcnow().isoformat(),
                            }
                        }
                    }
                )
            except Exception:
                pass

        event_bus.emit("learning.completed", {"userId": user_id, "score": 1 if req_status == "completed" else 0, "topicCategory": payload.get("category", "DSA")})
        return {"topicId": topic_id, "status": req_status, "courseId": course_id, "explanationLevel": explanation_level}

    @classmethod
    async def review_flashcard(cls, user_id: str, flashcard_id: str, quality: str) -> Dict[str, Any]:
        # Spaced repetition intervals: again (1d), hard (3d), good (7d), easy (14d)
        interval_days = 1
        if quality == "hard": interval_days = 3
        elif quality == "good": interval_days = 7
        elif quality == "easy": interval_days = 14

        next_date = datetime.utcnow() + timedelta(days=interval_days)

        db = get_database()
        f_oid = to_object_id(flashcard_id)
        if f_oid:
            await db["revisionitems"].update_one(
                {"_id": f_oid, "userId": user_id},
                {
                    "$set": {"interval": interval_days, "nextReviewDate": next_date},
                    "$push": {"history": {"date": datetime.utcnow(), "quality": quality}}
                }
            )

        return {"flashcardId": flashcard_id, "interval": interval_days, "nextReviewDate": next_date.isoformat()}

learning_service = LearningService()
