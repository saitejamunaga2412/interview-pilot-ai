import asyncio
import logging
import math
import re
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from core.database import get_database, to_object_id, serialize_doc
from core.secret_redaction import sanitize_error_message
from services_py.ai_provider import ai_provider

logger = logging.getLogger("uvicorn.error")

class MistakeService:
    @classmethod
    def _user_query_filter(cls, user_id: str) -> Any:
        u_oid = to_object_id(user_id)
        if u_oid:
            return {"$in": [str(user_id), u_oid]}
        return str(user_id)

    @classmethod
    async def get_mistakes(
        cls,
        user_id: str,
        resolved: Optional[bool] = None,
        domain: Optional[str] = None,
        status: Optional[str] = None,
        difficulty: Optional[str] = None,
        search: Optional[str] = None,
        sort: str = "recent",
        page: int = 1,
        limit: int = 20
    ) -> Dict[str, Any]:
        db = get_database()
        user_filter = cls._user_query_filter(user_id)
        query: Dict[str, Any] = {"userId": user_filter}

        # Status resolution
        if status:
            s_clean = status.lower()
            if s_clean == "resolved":
                query["resolved"] = True
            elif s_clean == "unresolved":
                query["resolved"] = False
        elif resolved is not None:
            query["resolved"] = resolved

        # Domain filter
        if domain and domain.lower() != "all":
            d_clean = domain.strip()
            if d_clean.lower() == "simulation":
                query["$or"] = [
                    {"domain": {"$regex": "simulation", "$options": "i"}},
                    {"sourceType": "simulation"},
                    {"sourceId": {"$regex": "^sim_", "$options": "i"}}
                ]
            elif d_clean.lower() == "reasoning":
                query["$or"] = [
                    {"domain": {"$regex": "reasoning", "$options": "i"}},
                    {"sourceType": "reasoning"},
                    {"topic": {"$regex": "reasoning|syllogism|blood relation", "$options": "i"}}
                ]
            elif d_clean.lower() == "assessment":
                query["$or"] = [
                    {"domain": {"$regex": "assessment", "$options": "i"}},
                    {"sourceType": "assessment"},
                    {"sourceId": {"$regex": "^eval_|^assess_", "$options": "i"}}
                ]
            else:
                query["$or"] = [
                    {"domain": {"$regex": f"^{d_clean}", "$options": "i"}},
                    {"sourceType": {"$regex": f"^{d_clean}", "$options": "i"}}
                ]

        # Difficulty filter
        if difficulty and difficulty.lower() != "all":
            query["difficulty"] = {"$regex": f"^{difficulty.strip()}$", "$options": "i"}

        # Search filter across topic, question, explanation, mistakeType
        if search and search.strip():
            s_pattern = {"$regex": search.strip(), "$options": "i"}
            search_clause = [
                {"topic": s_pattern},
                {"question": s_pattern},
                {"explanation": s_pattern},
                {"mistakeType": s_pattern}
            ]
            if "$or" in query:
                domain_or = query.pop("$or")
                query["$and"] = [{"$or": domain_or}, {"$or": search_clause}]
            else:
                query["$or"] = search_clause

        # Sort criteria
        sort_criteria: List[tuple] = [("lastAttemptAt", -1), ("createdAt", -1)]
        if sort == "repeated":
            sort_criteria = [("attemptCount", -1), ("lastAttemptAt", -1)]
        elif sort == "priority":
            sort_criteria = [("priority", -1), ("attemptCount", -1), ("lastAttemptAt", -1)]
        elif sort == "unresolvedFirst":
            sort_criteria = [("resolved", 1), ("lastAttemptAt", -1)]
        elif sort == "recent":
            sort_criteria = [("lastAttemptAt", -1), ("createdAt", -1)]

        total = await db["mistakes"].count_documents(query)
        page = max(1, page)
        limit = max(1, min(limit, 100))
        skip = (page - 1) * limit

        cursor = db["mistakes"].find(query).sort(sort_criteria).skip(skip).limit(limit)
        docs = await cursor.to_list(limit)

        total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1

        return {
            "mistakes": serialize_doc(docs),
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": total_pages
            }
        }

    @classmethod
    async def get_stats(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_filter = cls._user_query_filter(user_id)
        base_query = {"userId": user_filter}

        total = await db["mistakes"].count_documents(base_query)
        resolved = await db["mistakes"].count_documents({**base_query, "resolved": True})
        unresolved = total - resolved
        repeated = await db["mistakes"].count_documents({**base_query, "resolved": False, "attemptCount": {"$gte": 2}})

        # Real domain breakdown via aggregation
        pipeline = [
            {"$match": base_query},
            {
                "$project": {
                    "effectiveDomain": {
                        "$switch": {
                            "branches": [
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "simulation", "options": "i"}}, "then": "Simulation"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "reasoning", "options": "i"}}, "then": "Reasoning"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$sourceType", ""]}, "regex": "reasoning", "options": "i"}}, "then": "Reasoning"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "coding|dsa", "options": "i"}}, "then": "Coding"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$sourceType", ""]}, "regex": "coding", "options": "i"}}, "then": "Coding"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "interview|hr", "options": "i"}}, "then": "Interview"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$sourceType", ""]}, "regex": "interview", "options": "i"}}, "then": "Interview"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "assessment", "options": "i"}}, "then": "Assessment"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$domain", ""]}, "regex": "aptitude", "options": "i"}}, "then": "Aptitude"},
                                {"case": {"$regexMatch": {"input": {"$ifNull": ["$sourceType", ""]}, "regex": "aptitude", "options": "i"}}, "then": "Aptitude"}
                            ],
                            "default": "Other"
                        }
                    }
                }
            },
            {"$group": {"_id": "$effectiveDomain", "count": {"$sum": 1}}}
        ]
        domain_counts = {"Coding": 0, "Aptitude": 0, "Reasoning": 0, "Interview": 0, "Assessment": 0, "Simulation": 0}
        try:
            agg_results = await db["mistakes"].aggregate(pipeline).to_list(20)
            for item in agg_results:
                dom_name = item.get("_id")
                if dom_name in domain_counts:
                    domain_counts[dom_name] = item.get("count", 0)
        except Exception:
            pass

        # Top repeated topics (actual attemptCount >= 2)
        top_repeated = []
        try:
            repeated_cursor = db["mistakes"].find(
                {**base_query, "attemptCount": {"$gte": 2}},
                {"topic": 1, "attemptCount": 1, "domain": 1, "sourceType": 1, "resolved": 1}
            ).sort("attemptCount", -1).limit(5)
            top_repeated = serialize_doc(await repeated_cursor.to_list(5))
        except Exception:
            pass

        return {
            "totalMistakes": total,
            "resolvedCount": resolved,
            "unresolvedCount": unresolved,
            "repeatedCount": repeated,
            # Backward-compatible keys
            "resolvedMistakes": resolved,
            "unresolvedMistakes": unresolved,
            "repeatedMistakes": repeated,
            "byDomain": domain_counts,
            "topRepeatedTopics": top_repeated
        }

    @classmethod
    async def get_mistake_by_id(cls, user_id: str, mistake_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        m_oid = to_object_id(mistake_id)
        if not m_oid:
            return None
        user_filter = cls._user_query_filter(user_id)
        doc = await db["mistakes"].find_one({"_id": m_oid, "userId": user_filter})
        if not doc:
            return None

        # Data enrichment if question or explanation is absent/minimal
        source_id = doc.get("sourceId") or doc.get("problemId")
        domain = doc.get("domain") or doc.get("sourceType") or ""

        # Enrich Coding
        if source_id and (not doc.get("question") or not doc.get("explanation")):
            if "coding" in domain.lower() or "dsa" in domain.lower() or doc.get("sourceType") == "coding":
                prob_oid = to_object_id(source_id)
                p_query = []
                if prob_oid:
                    p_query.append({"_id": prob_oid})
                p_query.extend([{"id": str(source_id)}, {"slug": str(source_id)}])
                prob = await db["problems"].find_one({"$or": p_query})
                if prob:
                    if not doc.get("question"):
                        doc["question"] = prob.get("title") or prob.get("description", "")[:200]
                    if not doc.get("difficulty"):
                        doc["difficulty"] = prob.get("difficulty", "Medium")
            else:
                q_oid = to_object_id(source_id)
                q_query = []
                if q_oid:
                    q_query.append({"_id": q_oid})
                q_query.append({"id": str(source_id)})
                q_doc = await db["questions"].find_one({"$or": q_query})
                if q_doc:
                    if not doc.get("question"):
                        doc["question"] = q_doc.get("questionText") or q_doc.get("title")
                    if not doc.get("explanation"):
                        doc["explanation"] = q_doc.get("explanation")
                    if not doc.get("correctAnswer"):
                        doc["correctAnswer"] = q_doc.get("correctAnswer")
                    if not doc.get("options") and q_doc.get("options"):
                        doc["options"] = q_doc.get("options")

        # Enrich Interview
        if "interview" in domain.lower() or doc.get("sourceType") == "interview":
            sess_id = doc.get("sourceId", "").split("_")[0] if "_" in str(doc.get("sourceId", "")) else doc.get("sourceId")
            if sess_id:
                res_doc = await db["results"].find_one({"sessionId": str(sess_id), "userId": str(user_id)})
                if res_doc:
                    if not doc.get("explanation") and res_doc.get("feedback"):
                        doc["explanation"] = res_doc.get("feedback")
                    if not doc.get("studentAnswer") and res_doc.get("userAnswer"):
                        doc["studentAnswer"] = res_doc.get("userAnswer")

        return serialize_doc(doc)

    @classmethod
    async def resolve_mistake(cls, user_id: str, mistake_id: str, resolved: bool = True) -> bool:
        db = get_database()
        m_oid = to_object_id(mistake_id)
        if not m_oid:
            return False
        user_filter = cls._user_query_filter(user_id)
        update_doc: Dict[str, Any] = {
            "resolved": resolved,
            "resolvedAt": datetime.utcnow() if resolved else None,
            "priority": "LOW" if resolved else "HIGH",
            "updatedAt": datetime.utcnow()
        }
        res = await db["mistakes"].update_one(
            {"_id": m_oid, "userId": user_filter},
            {"$set": update_doc}
        )
        return res.modified_count > 0 or res.matched_count > 0

    @classmethod
    async def get_remediation(cls, user_id: str, mistake_id: str) -> Optional[Dict[str, Any]]:
        db = get_database()
        mistake = await cls.get_mistake_by_id(user_id, mistake_id)
        if not mistake:
            return None

        topic = mistake.get("topic", "")
        domain = mistake.get("domain") or mistake.get("sourceType") or ""
        source_id = mistake.get("sourceId") or mistake.get("problemId") or ""

        # Build practice route
        practice_route = mistake.get("practiceRoute")
        if not practice_route:
            if "coding" in domain.lower() or "dsa" in domain.lower():
                practice_route = f"/arena?topic={topic}" if topic else "/arena"
            elif "aptitude" in domain.lower():
                practice_route = f"/aptitude?topic={topic}" if topic else "/aptitude"
            elif "reasoning" in domain.lower():
                practice_route = f"/reasoning?topic={topic}" if topic else "/reasoning"
            elif "interview" in domain.lower():
                practice_route = "/interview"
            else:
                practice_route = "/learning"

        # Find similar practice questions, strictly excluding original source_id
        similar_questions = []
        try:
            if "coding" in domain.lower() or "dsa" in domain.lower():
                p_exclude = []
                s_oid = to_object_id(source_id)
                if s_oid:
                    p_exclude.append({"_id": {"$ne": s_oid}})
                if source_id:
                    p_exclude.append({"id": {"$ne": str(source_id)}})

                similar_cursor = db["problems"].find({
                    "$and": [
                        {"$or": [{"topics": topic}, {"category": topic}, {"title": {"$regex": topic, "$options": "i"}}]},
                        *p_exclude
                    ]
                }).limit(3)
                p_list = await similar_cursor.to_list(3)
                for p in p_list:
                    similar_questions.append({
                        "id": str(p.get("_id")),
                        "title": p.get("title", "Practice Problem"),
                        "difficulty": p.get("difficulty", "Medium"),
                        "route": f"/arena/{p.get('_id')}"
                    })
            else:
                q_exclude = []
                s_oid = to_object_id(source_id)
                if s_oid:
                    q_exclude.append({"_id": {"$ne": s_oid}})
                if source_id:
                    q_exclude.append({"id": {"$ne": str(source_id)}})

                similar_cursor = db["questions"].find({
                    "$and": [
                        {"$or": [{"topic": topic}, {"topicId": topic.lower().replace(" ", "-")}, {"category": {"$regex": f"^{domain}", "$options": "i"}}]},
                        *q_exclude
                    ]
                }).limit(3)
                q_list = await similar_cursor.to_list(3)
                for q in q_list:
                    similar_questions.append({
                        "id": str(q.get("_id")),
                        "title": q.get("title") or q.get("questionText", "")[:60],
                        "difficulty": q.get("difficulty", "Medium"),
                        "route": f"/aptitude/{q.get('topicId', 'general')}"
                    })
        except Exception:
            pass

        return {
            "mistakeId": mistake_id,
            "topic": topic,
            "domain": domain,
            "practiceRoute": practice_route,
            "explanation": mistake.get("explanation") or "Explanation not available.",
            "correctApproach": mistake.get("correctApproach") or "Review key invariants and verify edge cases before finalizing solution.",
            "keyConcept": mistake.get("keyConcept") or f"{topic} Core Principles",
            "commonTrap": mistake.get("commonTrap") or "Rushing execution without dry-running base cases.",
            "howToAvoid": mistake.get("howToAvoid") or "Trace representative examples and check boundary constraints.",
            "similarQuestions": similar_questions
        }

mistake_service = MistakeService()


class MistakeLedgerService:
    @classmethod
    async def record_attempt_effect(
        cls,
        user_id: str,
        domain: str,
        topic: str,
        operation_id: str,
        source_id: Optional[str] = None,
        problem_id: Optional[str] = None,
        submission_id: Optional[str] = None,
        extra_fields: Optional[Dict[str, Any]] = None,
        target_by_source: bool = False
    ) -> Dict[str, Any]:
        """
        Durable, crash-safe, idempotent mistake attempt accounting across all practice domains:
        1. Inserts unique effect record into db['mistake_effects'].
        2. Authoritatively calculates total attempts: legacy_baseline + count(mistake_effects).
        3. Updates db['mistakes'] using $max on attemptCount to prevent stale concurrent overwrites.
        """
        db = get_database()
        sec_now = datetime.utcnow()
        user_id_str = str(user_id)
        topic_str = str(topic or "General")

        if target_by_source and source_id:
            effect_key = f"{domain.lower()}:{user_id_str}:src_{source_id}:{operation_id}"
            m_query = {"userId": user_id_str, "sourceId": str(source_id)}
            ledger_query = {"userId": user_id_str, "sourceId": str(source_id)}
        else:
            effect_key = f"{domain.lower()}:{user_id_str}:top_{topic_str}:{operation_id}"
            m_query = {"userId": user_id_str, "topic": topic_str}
            ledger_query = {"userId": user_id_str, "topic": topic_str}

        # Step 1: Durable Effect Insertion
        effect_doc = {
            "userId": user_id_str,
            "domain": domain,
            "topic": topic_str,
            "operationId": str(operation_id),
            "effectKey": effect_key,
            "createdAt": sec_now
        }
        if source_id:
            effect_doc["sourceId"] = str(source_id)
        if problem_id:
            effect_doc["problemId"] = str(problem_id)
        if submission_id:
            effect_doc["submissionId"] = str(submission_id)
        elif domain == "Coding":
            effect_doc["submissionId"] = str(operation_id)

        is_new_effect = False
        try:
            await db["mistake_effects"].insert_one(effect_doc)
            is_new_effect = True
        except Exception as ledger_err:
            if "duplicate key" not in str(ledger_err).lower() and getattr(ledger_err, "code", None) != 11000:
                raise
            is_new_effect = False

        # Step 2: Read current aggregate state for baseline preservation
        existing_m = await db["mistakes"].find_one(m_query)
        if existing_m and "legacyAttemptCount" in existing_m:
            legacy_baseline = int(existing_m["legacyAttemptCount"])
        else:
            legacy_baseline = int(existing_m.get("attemptCount", 0)) if existing_m else 0

        existing_attempts = int(existing_m.get("attemptCount", 0)) if existing_m else 0

        # Step 3: Authoritative count from durable ledger
        ledger_count = await db["mistake_effects"].count_documents(ledger_query)
        prior_ledger_count = (ledger_count - 1) if is_new_effect else ledger_count

        # Preserve legacy baseline and account for any unledgered legacy updates
        unledgered_delta = max(0, existing_attempts - (legacy_baseline + prior_ledger_count))
        total_attempts = legacy_baseline + ledger_count + unledgered_delta

        # Step 4: Atomic materialization with $max
        update_set: Dict[str, Any] = {
            "domain": domain,
            "topic": topic_str,
            "lastAttemptAt": sec_now,
            "resolved": False,
            "legacyAttemptCount": legacy_baseline,
            "lastAppliedOperationId": str(operation_id)
        }
        if source_id:
            update_set["sourceId"] = str(source_id)
        if problem_id:
            update_set["problemId"] = str(problem_id)
        if domain == "Coding":
            update_set["lastAppliedSubmissionId"] = str(operation_id)

        if extra_fields:
            update_set.update(extra_fields)

        await db["mistakes"].update_one(
            m_query,
            {
                "$set": update_set,
                "$max": {"attemptCount": total_attempts},
                "$setOnInsert": {"createdAt": sec_now}
            },
            upsert=True
        )

        return {
            "isNewEffect": is_new_effect,
            "legacyBaseline": legacy_baseline,
            "ledgerCount": ledger_count,
            "totalAttempts": total_attempts
        }

    @classmethod
    async def reconcile_mistake_attempt_count(
        cls,
        user_id: str,
        topic: Optional[str] = None,
        source_id: Optional[str] = None
    ) -> int:
        """
        Crash-recovery reconciliation: recomputes authoritative attemptCount from ledger
        and legacy baseline, applying $max to self-heal any incomplete update.
        """
        db = get_database()
        user_id_str = str(user_id)
        if source_id:
            m_query = {"userId": user_id_str, "sourceId": str(source_id)}
            ledger_query = {"userId": user_id_str, "sourceId": str(source_id)}
        else:
            m_query = {"userId": user_id_str, "topic": str(topic)}
            ledger_query = {"userId": user_id_str, "topic": str(topic)}

        existing_m = await db["mistakes"].find_one(m_query)
        if existing_m and "legacyAttemptCount" in existing_m:
            legacy_baseline = int(existing_m["legacyAttemptCount"])
        else:
            legacy_baseline = int(existing_m.get("attemptCount", 0)) if existing_m else 0

        existing_attempts = int(existing_m.get("attemptCount", 0)) if existing_m else 0
        ledger_count = await db["mistake_effects"].count_documents(ledger_query)
        unledgered_delta = max(0, existing_attempts - (legacy_baseline + ledger_count))
        total_attempts = legacy_baseline + ledger_count + unledgered_delta

        await db["mistakes"].update_one(
            m_query,
            {
                "$max": {"attemptCount": total_attempts},
                "$set": {"legacyAttemptCount": legacy_baseline}
            }
        )
        return total_attempts

mistake_ledger_service = MistakeLedgerService()

class CareerAdvisorService:
    @classmethod
    def _build_heuristic_roadmap(
        cls,
        target_role: str,
        timeline_weeks: int,
        readiness: Dict[str, Any],
        weakness: Dict[str, Any],
        unresolved_mistakes: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        has_activity = bool(readiness.get("hasActivity"))
        dimensions = list(readiness.get("dimensions") or [])
        sorted_dims = sorted(dimensions, key=lambda d: d.get("score", 0))
        weak_topic = (
            (weakness.get("primaryWeakness") or {}).get("topic")
            if weakness.get("hasData")
            else None
        )
        mistake_topics = [
            str(m.get("topic")).strip()
            for m in unresolved_mistakes
            if m.get("topic")
        ][:4]

        if not has_activity:
            base_phases = [
                {
                    "focus": f"{target_role} Baseline Calibration",
                    "tasks": [
                        f"Complete 1 diagnostic assessment aligned to {target_role}",
                        "Solve 5 Easy-to-Medium coding problems to establish a measured baseline",
                    ],
                    "reason": "Insufficient measured activity recorded yet; initial calibration establishes your baseline.",
                },
                {
                    "focus": "Core CS & Problem-Solving Foundations",
                    "tasks": [
                        "Complete 2 core CS fundamentals modules",
                        "Review problem-solving patterns for Arrays, Hashing, and Trees",
                    ],
                    "reason": "Builds initial verified evidence across Coding and CS Fundamentals.",
                },
                {
                    "focus": f"{target_role} Resume & Mock Readiness",
                    "tasks": [
                        "Upload your resume for ATS verification",
                        f"Complete 1 mock interview tailored to {target_role}",
                    ],
                    "reason": "Activates Resume and AI Interview readiness dimensions.",
                },
                {
                    "focus": "Targeted Consolidation & Re-Evaluation",
                    "tasks": [
                        "Resolve any logged mistakes from practice sessions",
                        "Refresh Career Intelligence to measure readiness progression",
                    ],
                    "reason": "Closes the initial calibration loop with updated readiness metrics.",
                },
            ]
        else:
            lowest_dim = sorted_dims[0] if sorted_dims else {"name": "Coding", "score": 0}
            second_dim = sorted_dims[1] if len(sorted_dims) > 1 else {"name": "AI Interview", "score": 0}
            focus_topic = weak_topic or (mistake_topics[0] if mistake_topics else f"{target_role} Core Patterns")
            secondary_topic = mistake_topics[1] if len(mistake_topics) > 1 else f"{second_dim.get('name', 'Interview')} Practice"

            base_phases = [
                {
                    "focus": f"Remediate {focus_topic}",
                    "tasks": [
                        f"Review core concepts and edge cases for {focus_topic}",
                        f"Solve 5 targeted problems or drills on {focus_topic}",
                    ],
                    "reason": (
                        f"Prioritized based on your recorded weakness in {focus_topic} "
                        f"and {lowest_dim.get('name', 'Coding')} score ({lowest_dim.get('score', 0)}%)."
                    ),
                },
                {
                    "focus": f"Strengthen {lowest_dim.get('name', 'Coding')} ({lowest_dim.get('score', 0)}%)",
                    "tasks": [
                        f"Complete 2 timed {lowest_dim.get('name', 'Coding')} sessions",
                        f"Address {secondary_topic} gaps from recent attempts",
                    ],
                    "reason": f"{lowest_dim.get('name', 'Coding')} is currently your lowest-scoring readiness dimension.",
                },
                {
                    "focus": f"Elevate {second_dim.get('name', 'AI Interview')} ({second_dim.get('score', 0)}%)",
                    "tasks": [
                        f"Complete 2 {target_role}-focused {second_dim.get('name', 'AI Interview')} drills",
                        "Verify resume alignment and project talking points",
                    ],
                    "reason": f"Balances your second-lowest dimension ({second_dim.get('name', 'AI Interview')}) toward {target_role} thresholds.",
                },
                {
                    "focus": f"{target_role} Mock Simulation & Verification",
                    "tasks": [
                        f"Complete 1 full {target_role} mock interview or placement simulation",
                        "Re-run Career Intelligence to confirm readiness improvement",
                    ],
                    "reason": f"Validates end-to-end readiness for {target_role} (current overall readiness: {readiness.get('overallReadiness', 0)}%).",
                },
            ]

        roadmap: List[Dict[str, Any]] = []
        for idx in range(timeline_weeks):
            template = base_phases[idx % len(base_phases)]
            roadmap.append({
                "week": str(idx + 1),
                "focus": template["focus"],
                "tasks": list(template["tasks"]),
                "reason": template["reason"],
            })
        return roadmap

    @classmethod
    def _sanitize_target_role(cls, value: str) -> str:
        cleaned = re.sub(r"[\r\n\x00-\x1f\x7f]+", " ", value)
        return re.sub(r"\s+", " ", cleaned).strip()[:120]

    @classmethod
    def _validate_ai_roadmap(
        cls,
        ai_out: Any,
        timeline_weeks: int,
        resolved_target_role: str,
    ) -> Optional[List[Dict[str, Any]]]:
        raw_items = ai_out.get("roadmap") if isinstance(ai_out, dict) else ai_out
        if not isinstance(raw_items, list) or len(raw_items) < timeline_weeks:
            return None

        normalized: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw_items[:timeline_weeks], start=1):
            if not isinstance(item, dict):
                return None

            raw_week = item.get("week")
            if isinstance(raw_week, bool):
                return None
            if isinstance(raw_week, int):
                if raw_week < 1 or raw_week > 52:
                    return None
            elif isinstance(raw_week, str) and raw_week.strip() and len(raw_week.strip()) <= 20:
                pass
            else:
                return None

            raw_focus = item.get("focus")
            if not isinstance(raw_focus, str) or not raw_focus.strip():
                return None
            focus_str = raw_focus.strip()[:160]

            raw_tasks = item.get("tasks")
            if not isinstance(raw_tasks, list) or len(raw_tasks) == 0:
                return None
            tasks: List[str] = []
            for t in raw_tasks[:5]:
                if not isinstance(t, str) or not t.strip():
                    return None
                tasks.append(t.strip()[:240])

            raw_reason = item.get("reason")
            if not isinstance(raw_reason, str) or not raw_reason.strip():
                return None
            reason_str = raw_reason.strip()[:300]

            normalized.append({
                "week": str(idx),
                "focus": focus_str,
                "tasks": tasks,
                "reason": reason_str,
            })

        return normalized if len(normalized) == timeline_weeks else None

    @classmethod
    async def generate_roadmap(
        cls,
        user_id: str,
        target_role: Optional[str] = None,
        timeline_weeks: Any = 4,
    ) -> Dict[str, Any]:
        """
        Generate a personalized multi-week career roadmap from verified readiness signals,
        weakness analysis, unresolved mistakes, and persisted career memory.
        """
        if target_role is not None:
            if not isinstance(target_role, str):
                raise ValueError("targetRole must be a string.")
            cleaned_role = cls._sanitize_target_role(target_role)
        else:
            cleaned_role = ""

        if isinstance(timeline_weeks, bool) or not isinstance(timeline_weeks, int):
            raise ValueError("timelineWeeks must be an integer between 1 and 24.")
        if timeline_weeks < 1 or timeline_weeks > 24:
            raise ValueError("timelineWeeks must be an integer between 1 and 24.")

        from services_py.dashboard_service import intelligence_service

        db = get_database()
        user_oid = to_object_id(user_id)
        user_query = {"_id": user_oid} if user_oid else {"_id": user_id}
        user_filter = MistakeService._user_query_filter(user_id)

        user, mem, readiness, weakness, unresolved_mistakes = await asyncio.gather(
            db["users"].find_one(user_query),
            db["careermemories"].find_one({"userId": user_filter}),
            intelligence_service.get_readiness_report(str(user_id)),
            intelligence_service.get_weakness_analysis(str(user_id)),
            db["mistakes"].find({"userId": user_filter, "resolved": False}).sort("attemptCount", -1).to_list(10),
        )

        resolved_target_role = (
            cleaned_role
            or cls._sanitize_target_role(str(((user or {}).get("career") or {}).get("targetRole") or ""))
            or cls._sanitize_target_role(str((mem or {}).get("targetRole") or ""))
            or "Software Engineer"
        )[:120]

        dim_summary = [
            {"name": d.get("name"), "score": d.get("score", 0), "metricType": d.get("metricType")}
            for d in (readiness.get("dimensions") or [])
        ]
        mistake_topics = [str(m.get("topic")).strip() for m in unresolved_mistakes if m.get("topic")][:6]
        weak_topic = (weakness.get("primaryWeakness") or {}).get("topic") if weakness.get("hasData") else None

        system_instruction = (
            "You are an InterviewPilot AI career strategist. "
            "Return ONLY valid JSON with a top-level 'roadmap' array of length equal to timelineWeeks. "
            "Each item must contain: 'week' (string), 'focus' (string), 'tasks' (array of 2-4 concise actionable strings), "
            "and 'reason' (string referencing the user's verified signals). "
            "Do not invent unrecorded achievements or scores."
        )
        prompt = (
            f"Target Role: {resolved_target_role}\n"
            f"Timeline Weeks: {timeline_weeks}\n"
            f"Has Measured Activity: {bool(readiness.get('hasActivity'))}\n"
            f"Overall Readiness: {readiness.get('overallReadiness', 0)}% ({readiness.get('readinessStatus', 'INSUFFICIENT DATA')})\n"
            f"Main Blocker: {readiness.get('mainBlocker')}\n"
            f"Dimensions: {dim_summary}\n"
            f"Primary Weakness Topic: {weak_topic}\n"
            f"Unresolved Mistake Topics: {mistake_topics}\n"
        )

        normalized_roadmap: List[Dict[str, Any]] = []
        source = "heuristic"
        try:
            ai_out = await ai_provider.generate_json(prompt, system_instruction=system_instruction)
            validated = cls._validate_ai_roadmap(ai_out, timeline_weeks, resolved_target_role)
            if validated:
                normalized_roadmap = validated
                source = "ai"
        except Exception as exc:
            logger.warning(
                "[CareerAdvisorService] Falling back to heuristic roadmap (%s): %s",
                type(exc).__name__,
                sanitize_error_message(exc)[:200],
            )

        if not normalized_roadmap:
            source = "heuristic"
            normalized_roadmap = cls._build_heuristic_roadmap(
                target_role=resolved_target_role,
                timeline_weeks=timeline_weeks,
                readiness=readiness,
                weakness=weakness,
                unresolved_mistakes=unresolved_mistakes,
            )

        return {
            "targetRole": resolved_target_role,
            "timelineWeeks": timeline_weeks,
            "readinessScore": readiness.get("overallReadiness", 0),
            "readinessStatus": readiness.get("readinessStatus", "INSUFFICIENT DATA"),
            "hasActivity": bool(readiness.get("hasActivity")),
            "source": source,
            "roadmap": normalized_roadmap,
        }

    @classmethod
    async def get_dashboard(cls, user_id: str) -> Dict[str, Any]:
        from services_py.dashboard_service import intelligence_service

        db = get_database()
        user_oid = to_object_id(user_id)
        user_query = {"_id": user_oid} if user_oid else {"_id": user_id}
        user_filter = MistakeService._user_query_filter(user_id)

        user, mem, readiness, weakness, unresolved_mistakes = await asyncio.gather(
            db["users"].find_one(user_query),
            db["careermemories"].find_one({"userId": user_filter}),
            intelligence_service.get_readiness_report(str(user_id)),
            intelligence_service.get_weakness_analysis(str(user_id)),
            db["mistakes"].find({"userId": user_filter, "resolved": False}).sort("attemptCount", -1).to_list(10),
        )

        target_role = (
            cls._sanitize_target_role(str(((user or {}).get("career") or {}).get("targetRole") or ""))
            or cls._sanitize_target_role(str((mem or {}).get("targetRole") or ""))
            or "Software Engineer"
        )[:120]

        has_activity = bool(readiness.get("hasActivity"))
        readiness_score = readiness.get("overallReadiness", 0) if has_activity else 0

        skills: List[Dict[str, Any]] = []
        seen_skills = set()
        for dim in readiness.get("dimensions") or []:
            if dim.get("metricType") == "baseline_pending":
                continue
            dim_name = str(dim.get("name") or "").strip()
            if not dim_name:
                continue
            score = int(dim.get("score") or 0)
            if score >= 85:
                level = "Expert"
            elif score >= 65:
                level = "Advanced"
            elif score >= 40:
                level = "Intermediate"
            else:
                level = "Beginner"
            skills.append({
                "name": dim_name,
                "level": level,
                "score": score,
                "metricType": dim.get("metricType"),
            })
            seen_skills.add(dim_name.lower())

        for m in unresolved_mistakes:
            topic = str(m.get("topic") or "").strip()
            if not topic or topic.lower() in seen_skills:
                continue
            attempts = int(m.get("attemptCount") or 1)
            level = "Beginner" if attempts >= 3 else "Intermediate"
            skills.append({
                "name": topic,
                "level": level,
                "metricType": "mistake_signal",
            })
            seen_skills.add(topic.lower())

        skill_gap = [
            {
                "skill": s["name"],
                "level": s["level"],
                "gap": "High" if s["level"] == "Beginner" else "Medium",
            }
            for s in skills
            if s["level"] in ("Beginner", "Intermediate")
        ]

        study_plan: List[Dict[str, Any]] = []
        seen_topics = set()
        for m in unresolved_mistakes:
            topic = str(m.get("topic") or "").strip()
            if not topic or topic.lower() in seen_topics:
                continue
            attempts = int(m.get("attemptCount") or 1)
            study_plan.append({
                "topic": topic,
                "priority": "High" if attempts >= 3 else "Medium",
                "status": "Pending",
                "description": f"Address {attempts} unresolved attempt(s) recorded in {topic}.",
                "recommendedResources": [f"Practice targeted {topic} drills and review edge cases."],
            })
            seen_topics.add(topic.lower())

        if weakness.get("hasData"):
            for step in weakness.get("recoveryPlan") or []:
                title = str(step.get("title") or "").strip()
                if not title or title.lower() in seen_topics:
                    continue
                study_plan.append({
                    "topic": title,
                    "priority": "Medium",
                    "status": "Pending",
                    "description": f"Recommended recovery session ({step.get('duration', '30 min')}).",
                    "recommendedResources": [title],
                })
                seen_topics.add(title.lower())

        heuristic_weeks = cls._build_heuristic_roadmap(
            target_role=target_role,
            timeline_weeks=2,
            readiness=readiness,
            weakness=weakness,
            unresolved_mistakes=unresolved_mistakes,
        )
        recommended_roadmap = [
            {
                "step": w["focus"],
                "duration": f"Week {w['week']}",
                "goal": w["tasks"][0] if w["tasks"] else w["reason"],
            }
            for w in heuristic_weeks
        ]

        return {
            "targetRole": target_role,
            "skillGap": skill_gap,
            "recommendedRoadmap": recommended_roadmap,
            "careerGoal": {
                "targetRole": target_role,
                "readinessScore": readiness_score,
                "readinessStatus": readiness.get("readinessStatus", "INSUFFICIENT DATA"),
                "hasActivity": has_activity,
            },
            "skillAssessment": {
                "skills": skills,
            },
            "studyPlan": study_plan,
        }

career_advisor_service = CareerAdvisorService()
