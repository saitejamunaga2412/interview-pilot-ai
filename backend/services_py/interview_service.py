import re
import hashlib
from datetime import datetime
from typing import Dict, Any, List, Optional
from core.database import get_database, to_object_id, serialize_doc, is_results_unique_index_valid
from core.event_bus import event_bus
from services_py.mistake_service import MistakeLedgerService
from .ai_provider import ai_provider

ALLOWED_DURATIONS = [15, 30, 45, 60]

class SJTValidationError(ValueError):
    """Raised when an SJT submission fails validation (missing sessionId, invalid questionIndex, empty/invalid option)."""
    pass

class SJTAttemptConflictError(Exception):
    """Raised when a candidate attempts to submit a different answer to an already evaluated SJT question."""
    pass

class SessionNotFoundError(ValueError):
    """Raised when an interview session is not found in the database."""
    pass

class SJTIndexUnavailableError(RuntimeError):
    """Raised when the results unique index is missing, incompatible, or unverified on the active database."""
    pass

class InterviewService:
    @classmethod
    async def create_session(
        cls,
        user_id: str,
        role: str,
        level: str,
        is_timed: bool = False,
        duration: int = 30,
        interview_mode: str = "technical",
        use_resume: bool = False,
        company: Optional[str] = None
    ) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        norm_role = (role or "Software Engineer").strip()
        norm_level = (level or "Junior").strip()
        norm_company = (company or "").strip()

        if is_timed and duration not in ALLOWED_DURATIONS:
            duration = 30

        user = await db["users"].find_one({"_id": user_oid})
        resume_data = user.get("resumeData") if (user and (use_resume or user.get("resumeData"))) else None

        resume_prompt_context = ""
        if resume_data:
            skills = ", ".join(resume_data.get("skills", []))
            projects = str(resume_data.get("projects", []))[:800]
            resume_prompt_context = (
                f"\nCandidate Resume Skills: {skills}\n"
                f"Candidate Projects: {projects}\n"
                f"Ground at least 2 questions directly in candidate's declared projects and tech stack."
            )

        company_prompt_context = f"\nTarget Company: {norm_company}. Align questions with interview standards at {norm_company}." if norm_company else ""

        questions = []
        mode_lower = (interview_mode or "technical").strip().lower()

        # Connect curated question-bank for behavioral, HR, SJT and mixed modes
        if mode_lower == "sjt":
            cursor = db["questions"].find({"category": "HR", "type": "SJT"})
            sjt_docs = await cursor.to_list(10)
            if sjt_docs:
                questions = [
                    {
                        "id": str(d["_id"]),
                        "title": d.get("title", ""),
                        "questionText": d.get("questionText", d.get("title", "")),
                        "type": "SJT",
                        "responseFormat": "single_choice",
                        "questionPurpose": "sjt",
                        "options": d.get("options", []),
                        "competency": d.get("competency", "")
                    }
                    for d in sjt_docs
                ]
        elif mode_lower in ["behavioral", "hr"]:
            cursor = db["questions"].find({"category": "HR", "type": "Behavioral"}).limit(5)
            beh_docs = await cursor.to_list(10)
            if beh_docs:
                questions = [
                    {
                        "id": str(d["_id"]),
                        "title": d.get("title", ""),
                        "questionText": d.get("questionText", d.get("title", "")),
                        "type": "Behavioral",
                        "responseFormat": "open_ended",
                        "questionPurpose": d.get("questionPurpose", "behavioral"),
                        "options": [],
                        "competency": d.get("competency", "")
                    }
                    for d in beh_docs
                ]
        elif mode_lower == "mixed":
            cursor_beh = db["questions"].find({"category": "HR", "type": "Behavioral"}).limit(2)
            cursor_sjt = db["questions"].find({"category": "HR", "type": "SJT"}).limit(1)
            b_docs = await cursor_beh.to_list(10)
            s_docs = await cursor_sjt.to_list(10)
            for d in b_docs:
                questions.append({
                    "id": str(d["_id"]),
                    "title": d.get("title", ""),
                    "questionText": d.get("questionText", d.get("title", "")),
                    "type": "Behavioral",
                    "responseFormat": "open_ended",
                    "questionPurpose": d.get("questionPurpose", "behavioral"),
                    "options": [],
                    "competency": d.get("competency", "")
                })
            for d in s_docs:
                questions.append({
                    "id": str(d["_id"]),
                    "title": d.get("title", ""),
                    "questionText": d.get("questionText", d.get("title", "")),
                    "type": "SJT",
                    "responseFormat": "single_choice",
                    "questionPurpose": "sjt",
                    "options": d.get("options", []),
                    "competency": d.get("competency", "")
                })

        # Technical mode or fallback to AI generation
        if not questions:
            prompt = f"""You are an expert technical interviewer for InterviewPilot AI.
Role: {norm_role}
Level: {norm_level}{company_prompt_context}
{resume_prompt_context}

Generate EXACTLY 5 high-quality interview questions assessing practical engineering competence, system understanding, and problem solving.
Output ONLY a JSON object:
{{
  "questions": [
    "Question 1...",
    "Question 2...",
    "Question 3...",
    "Question 4...",
    "Question 5..."
  ]
}}"""
            try:
                res = await ai_provider.generate_json(prompt)
                q_data = res.get("data", {}).get("questions", [])
                if isinstance(q_data, list) and len(q_data) == 5:
                    questions = [q.strip() for q in q_data]
            except Exception:
                pass

        if len(questions) < 5 and mode_lower != "sjt":
            # Resilient fallback question set tailored to role
            tech_fallbacks = [
                f"Explain the core architectural components and design patterns in a modern {norm_role} system.",
                "How do you diagnose and optimize database queries and server bottlenecks?",
                "Describe a difficult concurrency, memory, or state management bug you resolved.",
                "How do you design resilient APIs and ensure zero-downtime deployments?",
                "What testing strategies (unit, integration, e2e) do you implement for production readiness?"
            ]
            for tf in tech_fallbacks:
                if len(questions) >= 5:
                    break
                questions.append(tf)

        start_time = datetime.utcnow() if is_timed else None

        session_doc = {
            "userId": user_id,
            "role": norm_role,
            "level": norm_level,
            "company": norm_company or None,
            "interviewMode": interview_mode,
            "questions": questions,
            "totalQuestions": len(questions),
            "isTimedInterview": is_timed,
            "duration": duration if is_timed else None,
            "startTime": start_time,
            "status": "In Progress",
            "createdAt": datetime.utcnow()
        }

        insert_res = await db["interviewsessions"].insert_one(session_doc)
        session_id = str(insert_res.inserted_id)

        # DO NOT emit interview.completed here — only emit when submitted!
        return {
            "sessionId": session_id,
            "questions": questions,
            "isTimedInterview": is_timed,
            "duration": duration,
            "startTime": start_time.isoformat() if start_time else None,
            "isResumeGrounded": bool(resume_data),
            "company": norm_company or None
        }

    @classmethod
    async def evaluate_answer(cls, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        db = get_database()
        session_id = payload.get("sessionId")
        question = payload.get("question", "")
        answer = (payload.get("answer") or "").strip()
        role = payload.get("role", "Software Engineer")
        level = payload.get("level", "Junior")
        question_index = payload.get("questionIndex")
        doc_question = question

        # Pre-resolve question document from questionId or question text if available
        q_doc = None
        q_id = payload.get("questionId")
        if q_id:
            try:
                q_doc = await db["questions"].find_one({"_id": to_object_id(q_id)})
            except Exception:
                pass
        if not q_doc and question:
            clean_q = question.strip()
            q_doc = await db["questions"].find_one({
                "$or": [
                    {"questionText": clean_q},
                    {"title": clean_q}
                ]
            })
            if not q_doc and len(clean_q) > 25:
                q_doc = await db["questions"].find_one({
                    "$or": [
                        {"questionText": {"$regex": f"^{re.escape(clean_q[:35])}", "$options": "i"}},
                        {"title": {"$regex": f"^{re.escape(clean_q[:35])}", "$options": "i"}}
                    ]
                })

        # Pre-fetch session if sessionId provided
        sess = None
        if session_id:
            sess_oid = to_object_id(session_id)
            if sess_oid:
                sess_any = await db["interviewsessions"].find_one({"_id": sess_oid})
                if sess_any:
                    if sess_any.get("userId") != user_id:
                        raise PermissionError("Unauthorized access to interview session: session belongs to another candidate.")
                    sess = sess_any

        # Determine whether question is SJT / single_choice
        is_sjt = False
        if q_doc and q_doc.get("responseFormat") == "single_choice":
            is_sjt = True
        elif sess and "questions" in sess and question_index is not None:
            try:
                idx_check = int(question_index)
                if 0 <= idx_check < len(sess["questions"]):
                    q_item = sess["questions"][idx_check]
                    if isinstance(q_item, dict) and q_item.get("responseFormat") == "single_choice":
                        is_sjt = True
            except (ValueError, TypeError, AttributeError):
                pass

        # =========================================================================
        # 1. SJT STRICT SESSION & QUESTION VALIDATION (responseFormat == single_choice)
        # =========================================================================
        if is_sjt:
            # Step 0: Fail-closed index guard — required uniqueness index must be active on the database
            if not await is_results_unique_index_valid(db):
                raise SJTIndexUnavailableError(
                    "Situational Judgement evaluation is temporarily unavailable because database integrity enforcement is not ready."
                )

            # Rule 1: Non-empty sessionId required
            if not session_id or not str(session_id).strip():
                raise SJTValidationError("sessionId is required for Situational Judgement single-choice questions.")

            # Rule 2: Valid ObjectId format
            sess_oid = to_object_id(session_id)
            if not sess_oid:
                raise SJTValidationError(f"Invalid sessionId format: '{session_id}'.")

            # Rule 3 & 4: Existing session belonging to authenticated user
            if not sess:
                sess_exists_any = await db["interviewsessions"].find_one({"_id": sess_oid})
                if not sess_exists_any:
                    raise SessionNotFoundError(f"Interview session '{session_id}' not found.")
                else:
                    raise PermissionError("Unauthorized access to interview session: session belongs to another candidate.")

            # Rule 5: Question index required, must be valid integer, and within bounds
            if question_index is None:
                raise SJTValidationError("questionIndex is required for Situational Judgement single-choice questions.")
            try:
                q_idx = int(question_index)
            except (ValueError, TypeError):
                raise SJTValidationError("questionIndex must be a valid integer.")

            sess_questions = sess.get("questions", [])
            if q_idx < 0 or q_idx >= len(sess_questions):
                raise SJTValidationError(
                    f"questionIndex {q_idx} is out of bounds for session containing {len(sess_questions)} questions."
                )

            # Rule 6: Indexed session question must actually be single_choice
            stored_q = sess_questions[q_idx]
            stored_format = stored_q.get("responseFormat") if isinstance(stored_q, dict) else None
            if stored_format != "single_choice":
                raise SJTValidationError(
                    f"Indexed session question at index {q_idx} is not a single-choice question."
                )

            # Rule 7: Question identity must match the stored question associated with that session entry
            stored_qid = str(stored_q.get("id") or stored_q.get("_id") or "").strip()
            if payload.get("questionId"):
                client_qid = str(payload["questionId"]).strip()
                if stored_qid and client_qid != stored_qid:
                    raise SJTValidationError(
                        f"Client-supplied questionId '{client_qid}' does not match the stored session questionId '{stored_qid}' at index {q_idx}."
                    )

            stored_qtext = (stored_q.get("questionText") or stored_q.get("title") or "").strip() if isinstance(stored_q, dict) else str(stored_q).strip()
            if question:
                client_qtext = question.strip()
                if stored_qtext and client_qtext != stored_qtext:
                    raise SJTValidationError(
                        f"Client-supplied question text does not match the stored session question text at index {q_idx}."
                    )

            # Use verified stored question text & document from DB
            doc_question = stored_qtext or doc_question
            if not q_doc or (stored_qid and str(q_doc.get("_id")) != stored_qid):
                if stored_qid:
                    q_doc = await db["questions"].find_one({"_id": to_object_id(stored_qid)})
                if not q_doc:
                    q_doc = stored_q

            # Validate options: require exactly 4 options
            options = q_doc.get("options")
            if not isinstance(options, list) or len(options) != 4:
                raise SJTValidationError(
                    f"Single-choice question configuration error: exactly 4 options required, found {len(options) if isinstance(options, list) else 0}."
                )

            # Validate answer: require non-empty valid option
            if not answer or answer.strip() not in [opt.strip() for opt in options]:
                raise SJTValidationError(
                    "Submission rejected: A valid option from the provided 4 choices must be selected."
                )

            # Check existing attempt for this (userId, sessionId, questionIndex)
            existing = await db["results"].find_one({
                "userId": user_id,
                "sessionId": session_id,
                "questionIndex": q_idx
            })
            if existing:
                existing_ans = (existing.get("answer") or "").strip().lower()
                submitted_ans = answer.strip().lower()
                if existing_ans == submitted_ans:
                    # Same-answer retry: return existing evaluation idempotently without disclosure
                    return {
                        "sessionId": session_id,
                        "questionIndex": existing.get("questionIndex", q_idx),
                        "score": existing.get("score", 0),
                        "attemptStatus": existing.get("attemptStatus", "Attempted"),
                        "status": "Correct" if existing.get("score", 0) == 100 else "Incorrect",
                        "feedback": existing.get("feedback", ""),
                        "strengths": existing.get("strengths", []),
                        "weaknesses": existing.get("weaknesses", []),
                        "correctAnswer": existing.get("correctAnswer"),
                        "topicCategory": existing.get("topicCategory", q_doc.get("topic", "Behavioral Interview")),
                        "isVerifiedAiEvaluation": existing.get("isVerifiedAiEvaluation", True),
                        "evaluationStatus": existing.get("evaluationStatus", "Objective Evaluation"),
                        "evaluationDisclaimer": existing.get("evaluationDisclaimer", "Objective Situational Judgement scoring based on verified engineering workplace rubric."),
                        "retryAllowed": False
                    }
                else:
                    # Different-answer retry: reject with 409 without answer-key disclosure
                    raise SJTAttemptConflictError(
                        "Attempt already completed: Only one attempt is permitted per Situational Judgement question per session."
                    )

            # Evaluate valid attempt
            correct_ans = q_doc.get("correctAnswer", "").strip()
            explanation_text = q_doc.get("explanation", "")
            is_correct = answer.strip().lower() == correct_ans.lower()
            score = 100 if is_correct else 0

            eval_result = {
                "score": score,
                "attemptStatus": "Attempted",
                "status": "Correct" if is_correct else "Incorrect",
                "feedback": f"{'Optimal course of action chosen.' if is_correct else 'Suboptimal course of action selected.'} {explanation_text}",
                "strengths": ["Selected the optimal workplace response upholding engineering best practices"] if is_correct else [],
                "weaknesses": [] if is_correct else ["Action chosen does not effectively mitigate workplace or engineering risk"],
                "correctAnswer": correct_ans,
                "topicCategory": q_doc.get("topic", "Behavioral Interview"),
                "isVerifiedAiEvaluation": True,
                "evaluationStatus": "Objective Evaluation",
                "evaluationDisclaimer": "Objective Situational Judgement scoring based on verified engineering workplace rubric."
            }

            res_doc = {
                "userId": user_id,
                "sessionId": session_id,
                "questionIndex": q_idx,
                "question": doc_question,
                "answer": answer,
                "score": score,
                "isVerifiedAiEvaluation": True,
                "evaluationStatus": eval_result["evaluationStatus"],
                "evaluationDisclaimer": eval_result["evaluationDisclaimer"],
                "feedback": eval_result.get("feedback"),
                "strengths": eval_result.get("strengths", []),
                "weaknesses": eval_result.get("weaknesses", []),
                "correctAnswer": eval_result.get("correctAnswer"),
                "attemptStatus": "Attempted",
                "updatedAt": datetime.utcnow()
            }

            # Atomic persistence with unique constraint race protection
            try:
                res_doc["createdAt"] = datetime.utcnow()
                await db["results"].insert_one(res_doc)
            except Exception as exc:
                if "duplicate key" in str(exc).lower() or "e11000" in str(exc).lower():
                    winner = await db["results"].find_one({
                        "userId": user_id,
                        "sessionId": session_id,
                        "questionIndex": q_idx
                    })
                    if winner:
                        if (winner.get("answer") or "").strip().lower() == answer.strip().lower():
                            return {
                                "sessionId": session_id,
                                "questionIndex": winner.get("questionIndex", q_idx),
                                "score": winner.get("score", 0),
                                "attemptStatus": winner.get("attemptStatus", "Attempted"),
                                "status": "Correct" if winner.get("score", 0) == 100 else "Incorrect",
                                "feedback": winner.get("feedback", ""),
                                "strengths": winner.get("strengths", []),
                                "weaknesses": winner.get("weaknesses", []),
                                "correctAnswer": winner.get("correctAnswer"),
                                "topicCategory": winner.get("topicCategory", q_doc.get("topic", "Behavioral Interview")),
                                "isVerifiedAiEvaluation": winner.get("isVerifiedAiEvaluation", True),
                                "evaluationStatus": winner.get("evaluationStatus", "Objective Evaluation"),
                                "evaluationDisclaimer": winner.get("evaluationDisclaimer", "Objective Situational Judgement scoring based on verified engineering workplace rubric."),
                                "retryAllowed": False
                            }
                        else:
                            raise SJTAttemptConflictError(
                                "Attempt already completed: Only one attempt is permitted per Situational Judgement question per session."
                            )
                raise

            # Update mistakes if score < 60
            if score < 60:
                await MistakeLedgerService.record_attempt_effect(
                    user_id=user_id,
                    domain="Interview",
                    topic=eval_result.get("topicCategory", "Behavioral Interview"),
                    operation_id=f"{session_id}:sjt_{q_idx}",
                    source_id=f"{session_id}_{q_idx}",
                    extra_fields={"question": doc_question[:120]}
                )

            # Update overall session score
            user_session = await db["interviewsessions"].find_one({"_id": sess_oid, "userId": user_id})
            if user_session:
                all_results = await db["results"].find({"sessionId": session_id, "userId": user_id}).to_list(20)
                if all_results:
                    avg_score = round(sum(r.get("score", 0) for r in all_results) / len(all_results))
                    total_expected = user_session.get("totalQuestions") or len(user_session.get("questions", [])) or 5
                    is_completed = len(all_results) >= total_expected
                    update_data = {
                        "overallScore": avg_score,
                        "status": "Completed" if is_completed else user_session.get("status", "In Progress")
                    }
                    if is_completed and not user_session.get("completedAt"):
                        update_data["completedAt"] = datetime.utcnow()
                    await db["interviewsessions"].update_one(
                        {"_id": sess_oid, "userId": user_id},
                        {"$set": update_data}
                    )

            event_bus.emit("interview.completed", {"userId": user_id, "score": score})
            eval_result["sessionId"] = session_id
            eval_result["questionIndex"] = q_idx
            return eval_result

        # =========================================================================
        # 2. OPEN-ENDED & TECHNICAL EVALUATION PATH (Iterative practice permitted)
        # =========================================================================
        # Canonical questionIndex resolution for open-ended session questions
        if sess and "questions" in sess:
            sess_questions = sess["questions"]
            if question_index is None and question:
                clean_q_txt = question.strip()
                for idx, sq in enumerate(sess_questions):
                    sq_txt = (sq.get("questionText") or sq.get("title") or "").strip() if isinstance(sq, dict) else str(sq).strip()
                    if sq_txt == clean_q_txt:
                        question_index = idx
                        break
            if question_index is not None:
                clean_questions = [
                    (q.get("questionText") or q.get("title") or "").strip() if isinstance(q, dict) else str(q).strip()
                    for q in sess_questions
                ]
                if clean_questions.count(question.strip()) > 1:
                    doc_question = f"{question.strip()} (Part {question_index + 1})"

        if question_index is None:
            question_index = 0

        if not question and q_doc:
            question = (q_doc.get("questionText") or q_doc.get("title") or "").strip()
            doc_question = question

        if not answer:
            empty_result = {
                "sessionId": session_id,
                "questionIndex": question_index if question_index is not None else 0,
                "score": 0,
                "attemptStatus": "Not Attempted",
                "feedback": "No answer provided.",
                "strengths": [],
                "weaknesses": ["Question was skipped."],
                "correctAnswer": "A comprehensive answer addressing core concepts and real-world trade-offs.",
                "isVerifiedAiEvaluation": False,
                "evaluationStatus": "Not Attempted",
                "evaluationDisclaimer": "Question was skipped or empty.",
                "retryAllowed": True
            }
            return empty_result

        eval_result = None
        is_verified_ai = False

        # Open-ended evaluation with question-specific rubric
        rubric = q_doc.get("rubric") if q_doc else None
        purpose = q_doc.get("questionPurpose", "behavioral") if q_doc else "general"

        rubric_section = ""
        if rubric and isinstance(rubric, dict):
            rubric_section = f"\nSpecific Evaluation Rubric (Purpose: {purpose.replace('_', ' ').title()}):\n"
            for crit, desc in rubric.items():
                rubric_section += f"- {crit.replace('_', ' ').title()}: {desc}\n"

        eval_prompt = f"""You are an expert interviewer evaluating a candidate answer for InterviewPilot AI.
Role: {role}
Level: {level}
Question: {question}
Question Purpose: {purpose}
{rubric_section}
Candidate Answer: {answer}

Evaluate the response rigorously based on the provided evaluation criteria.
Return ONLY valid JSON matching:
{{
  "score": 85,
  "attemptStatus": "Attempted",
  "feedback": "Concise 2-3 sentence evaluation summarizing how the candidate satisfied the rubric.",
  "strengths": ["Strength 1", "Strength 2"],
  "weaknesses": ["Area for improvement 1"],
  "correctAnswer": "Ideal high-scoring model response.",
  "topicCategory": "Behavioral Interview"
}}"""

        try:
            res = await ai_provider.generate_json(eval_prompt)
            eval_data = res.get("data")
            if isinstance(eval_data, dict) and "score" in eval_data:
                eval_result = eval_data
                is_verified_ai = True
        except Exception:
            eval_result = None
            is_verified_ai = False

        if not eval_result or not isinstance(eval_result, dict):
            # Substantive heuristic evaluation: evaluate question relevance, technical vocabulary, and explanatory depth
            q_lower = question.lower()
            ans_lower = answer.lower()
            words = ans_lower.split()
            word_count = len(words)

            # Extract meaningful question terms (including 3-letter technical acronyms like DNS, SQL, API, CPU, RAM)
            stopwords = {
                "what", "how", "why", "when", "where", "which", "with", "from", "that", "this",
                "your", "have", "been", "will", "would", "could", "should", "explain", "describe",
                "discuss", "the", "and", "for", "are", "you", "can", "use", "not", "any", "all",
                "out", "new", "its", "has", "had", "did", "was", "who", "whom", "into", "their"
            }
            q_raw_terms = [
                w.strip("?,.:;\"'()-_")
                for w in q_lower.split()
                if (len(w.strip("?,.:;\"'()-_")) >= 3) and (w.strip("?,.:;\"'()-_") not in stopwords)
            ]

            def stem_word(w: str) -> str:
                clean = w.strip("?,.:;\"'()-_").lower()
                for suf in ["ing", "tion", "tions", "ies", "es", "ed", "s"]:
                    if len(clean) > len(suf) + 3 and clean.endswith(suf):
                        return clean[:-len(suf)]
                return clean

            q_terms = [stem_word(t) for t in q_raw_terms if len(stem_word(t)) >= 3]
            ans_stems = [stem_word(w) for w in words]

            matched_q_terms = [
                term for term in q_terms
                if term in ans_lower or any(term in s or s in term for s in ans_stems if len(s) >= 4)
            ]


            # Domain-specific technical signals
            tech_vocabulary = {
                "api", "rest", "graphql", "grpc", "cache", "redis", "memcached", "database", "sql", "nosql",
                "query", "index", "b-tree", "hash", "latency", "throughput", "concurrency", "thread",
                "async", "await", "promise", "component", "state", "props", "hook", "dom", "algorithm",
                "complexity", "memory", "cpu", "server", "microservice", "docker", "kubernetes", "pipeline",
                "test", "deploy", "git", "schema", "architecture", "security", "token", "jwt", "scale",
                "scalability", "load", "optimization", "optimize", "distributed", "performance", "metric",
                "monitoring", "framework", "lifecycle", "queue", "kafka", "rabbitmq", "sharding", "replica",
                "replication", "transaction", "acid", "mutex", "lock", "deadlock", "dns", "tcp", "http",
                "tree", "graph", "heap", "stack", "linkedlist", "array", "binary", "sorting", "search",
                "linear", "logarithmic", "constant", "star", "loadbalancer", "cdn", "gateway", "resolver", "nameserver"
            }
            ans_words_clean = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", ans_lower))
            matched_tech = [t for t in tech_vocabulary if (t in ans_words_clean if len(t) <= 4 else t in ans_lower)]

            # Domain clusters for domain-mismatch protection
            domain_clusters = {
                "networking": {"dns", "ip", "tcp", "udp", "http", "https", "ssl", "tls", "resolver", "lookup", "nameserver", "packet", "socket", "network", "gateway", "cdn", "proxy", "loadbalancer"},
                "database": {"database", "sql", "nosql", "query", "index", "b-tree", "table", "schema", "transaction", "acid", "shard", "sharding", "replica", "replication", "deadlock", "redis", "cache"},
                "frontend": {"react", "hook", "props", "state", "dom", "component", "redux", "css", "html", "render", "jsx", "vdom", "reconcil"},
                "dsa": {"tree", "graph", "binary", "heap", "stack", "linkedlist", "array", "sorting", "search", "complexity", "algorithm", "travers", "recursion"}
            }
            q_words_clean = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", q_lower))

            q_cluster_names = [
                d for d, terms in domain_clusters.items()
                if any(t in q_words_clean or (len(t) > 4 and any(w.startswith(t) for w in q_words_clean)) for t in terms)
            ]
            has_domain_mismatch = False
            if q_cluster_names:
                ans_matches_q_cluster = any(
                    any((t in ans_words_clean or (len(t) > 4 and any(w.startswith(t) for w in ans_words_clean))) and t not in q_words_clean for t in domain_clusters[c])
                    for c in q_cluster_names
                )
                if not ans_matches_q_cluster:
                    other_clusters = [c for c in domain_clusters if c not in q_cluster_names]
                    other_matches = sum(
                        1 for c in other_clusters
                        if sum(1 for t in domain_clusters[c] if t in ans_words_clean or (len(t) > 4 and any(w.startswith(t) for w in ans_words_clean))) >= 2
                    )
                    if other_matches > 0:
                        has_domain_mismatch = True

            # Structural/depth indicators
            has_cause_effect = any(
                phr in ans_lower
                for phr in [
                    "because", "since", "as a result", "therefore", "in order to", "so that",
                    "instead of", "leads to", "resulting in", "trade-off", "tradeoff", "reduces",
                    "improves", "optimizes", "speeds up", "prevents", "ensures", "allows",
                    "avoids", "by using", "by storing", "enables", "causes", "meaning that"
                ]
            )
            has_metrics = bool(re.search(r"\b(o\([0-9a-z\s\^\*\+\-\/\(\)]+\)|\d+([%xX]|ms|s|gb|mb|kb|k)?)\b", answer, re.IGNORECASE))
            sentences = [s.strip() for s in re.split(r"[.!?]+", answer) if len(s.strip().split()) >= 3]

            # Anti-Keyword-Stuffing & Gibberish Protection:
            tech_density = (len(matched_tech) / max(1, word_count)) if word_count > 0 else 0
            is_keyword_stuffing = (tech_density > 0.4 and len(sentences) <= 1) or (word_count >= 10 and len(set(words)) / word_count < 0.4)

            if is_keyword_stuffing:
                calculated_score = 15
                feedback_text = "Answer appears to be isolated keywords or repetitive terms without coherent explanatory sentences. Use full sentences explaining technical decisions and trade-offs."
                strengths_list = ["Recognized relevant terminology"]
                weaknesses_list = ["Lacks sentence structure and context", "No problem-solving methodology demonstrated"]
            elif has_domain_mismatch:
                calculated_score = min(25, 10 + len(matched_tech) * 2)
                feedback_text = "Answer references technical concepts from an unrelated architectural domain. Please address the specific technology domain of the question directly."
                strengths_list = ["Demonstrates general technical vocabulary"]
                weaknesses_list = ["Concepts used belong to an unrelated domain", "Does not answer the core question asked"]
            elif word_count < 8:
                calculated_score = min(20, 10 + len(matched_tech) * 2)
                feedback_text = "Answer is too brief to demonstrate engineering competence. Elaborate with architecture details and implementation steps."
                strengths_list = ["Brief response"]
                weaknesses_list = ["Insufficient detail and depth"]
            elif len(matched_q_terms) == 0:
                # Off-topic / Irrelevant answer: does not address the question even if it mentions other tech concepts
                calculated_score = min(20, 10 + len(matched_tech) * 2)
                feedback_text = f"Answer does not address the core question topic ({', '.join(q_terms[:3]) if q_terms else 'the subject'}). Please answer the specific question directly."
                strengths_list = ["Attempted response"]
                weaknesses_list = ["Does not answer the core question asked", "Off-topic concepts discussed"]

            elif word_count < 15:
                # Concise, technically accurate answer
                if len(matched_q_terms) >= 1 and (len(matched_tech) >= 1 or has_metrics):
                    calculated_score = min(55, 30 + len(matched_q_terms) * 10 + (15 if has_metrics else 5))
                    feedback_text = "Concise and technically accurate core answer. Elaborate with architectural reasoning, edge cases, and trade-offs to achieve a higher score."
                    strengths_list = ["Accurate core concept", "Direct response to question"]
                    weaknesses_list = ["Provide more detailed architectural reasoning and trade-offs"]
                else:
                    calculated_score = min(25, 10 + len(matched_tech) * 3)
                    feedback_text = "Answer is brief and lacks sufficient technical depth. Provide concrete examples and detailed explanation."
                    strengths_list = ["Brief initial response"]
                    weaknesses_list = ["Lacks specific technical depth"]
            else:
                # Calibrated substantive scoring based on criteria:
                # Relevance (0-35), Technical Depth (0-35), Articulation/Explanation/Metrics (0-30)
                relevance_score = min(35, 12 + len(matched_q_terms) * 10) if (q_terms and matched_q_terms) else 20
                tech_score = min(35, len(matched_tech) * 7)
                has_coherent_sentences = len(sentences) >= 2 and word_count >= 25
                depth_score = (18 if (has_cause_effect or has_coherent_sentences) else 10) + (12 if has_metrics else 6)

                length_mult = 0.8 if word_count < 25 else 1.0
                calculated_score = int((relevance_score + tech_score + depth_score) * length_mult)
                calculated_score = min(90, max(30, calculated_score))
                feedback_text = "Answer demonstrates technical relevance and foundational understanding. Further detail on edge cases and failure modes would strengthen it."
                strengths_list = [f"Incorporates relevant engineering concepts ({', '.join(matched_tech[:3]) or 'technical focus'})", "Clear problem context"]
                weaknesses_list = ["Elaborate on production failure modes or scaling trade-offs"]

            eval_result = {
                "score": calculated_score,
                "attemptStatus": "Attempted",
                "feedback": feedback_text,
                "strengths": strengths_list,
                "weaknesses": weaknesses_list,
                "correctAnswer": f"A comprehensive model response addressing {q_terms[0] if q_terms else 'the core concept'} with architecture, performance trade-offs, and implementation metrics.",
                "topicCategory": "Engineering Fundamentals"
            }
        else:
            eval_result["attemptStatus"] = "Attempted"

        raw_score = eval_result.get("score")
        try:
            score = int(raw_score) if raw_score is not None else 70
        except (ValueError, TypeError):
            score = 70

        # Bound score properly between 0 and 100 without artificial inflation
        score = max(0, min(100, score))
        eval_result["score"] = score
        eval_result["isVerifiedAiEvaluation"] = is_verified_ai
        eval_result["evaluationStatus"] = "Verified" if is_verified_ai else "Heuristic Fallback"
        eval_result["evaluationDisclaimer"] = (
            "Verified evaluation generated by Google Gemini technical assessment engine."
            if is_verified_ai
            else "Automated heuristic estimate (AI evaluation offline). Not equivalent to human or expert assessment. Retry available."
        )
        eval_result["retryAllowed"] = True
        eval_result["questionIndex"] = question_index if question_index is not None else 0

        # Store individual result in results collection (upsert for idempotency & safe retries)
        res_doc = {
            "userId": user_id,
            "sessionId": session_id,
            "questionIndex": question_index if question_index is not None else 0,
            "question": doc_question,
            "answer": answer,
            "score": score,
            "isVerifiedAiEvaluation": is_verified_ai,
            "evaluationStatus": eval_result["evaluationStatus"],
            "evaluationDisclaimer": eval_result["evaluationDisclaimer"],
            "feedback": eval_result.get("feedback"),
            "strengths": eval_result.get("strengths", []),
            "weaknesses": eval_result.get("weaknesses", []),
            "correctAnswer": eval_result.get("correctAnswer"),
            "attemptStatus": "Attempted",
            "updatedAt": datetime.utcnow()
        }

        # Open-ended answer persistence (upsert enables iterative practice)
        if session_id and question_index is not None:
            upsert_filter = {
                "userId": user_id,
                "sessionId": session_id,
                "questionIndex": question_index
            }
        elif session_id:
            upsert_filter = {
                "userId": user_id,
                "sessionId": session_id,
                "question": question
            }
        else:
            upsert_filter = {
                "userId": user_id,
                "sessionId": None,
                "question": question
            }

        try:
            await db["results"].update_one(
                upsert_filter,
                {
                    "$set": res_doc,
                    "$setOnInsert": {"createdAt": datetime.utcnow()}
                },
                upsert=True
            )
        except Exception as exc:
            # Handle potential duplicate key race condition on concurrent inserts
            if "duplicate key" in str(exc).lower() or "e11000" in str(exc).lower():
                await db["results"].update_one(
                    upsert_filter,
                    {"$set": res_doc}
                )
            else:
                raise

        if score < 60:
            tech_op_suffix = f"q_{question_index}" if question_index is not None else hashlib.md5(question.strip().encode()).hexdigest()[:12]
            await MistakeLedgerService.record_attempt_effect(
                user_id=user_id,
                domain="Interview",
                topic=eval_result.get("topicCategory", "Interview Fundamentals"),
                operation_id=f"{session_id or 'tech'}:{tech_op_suffix}",
                source_id=f"{session_id or 'tech'}_{tech_op_suffix}",
                extra_fields={"question": question[:120]}
            )

        # Update overall session score only when all expected questions are evaluated
        if session_id:
            user_session = await db["interviewsessions"].find_one({"_id": to_object_id(session_id), "userId": user_id})
            if user_session:
                all_results = await db["results"].find({"sessionId": session_id, "userId": user_id}).to_list(20)
                if all_results:
                    avg_score = round(sum(r.get("score", 0) for r in all_results) / len(all_results))
                    total_expected = user_session.get("totalQuestions") or len(user_session.get("questions", [])) or 5
                    is_completed = len(all_results) >= total_expected
                    update_data = {
                        "overallScore": avg_score,
                        "status": "Completed" if is_completed else user_session.get("status", "In Progress")
                    }
                    if is_completed and not user_session.get("completedAt"):
                        update_data["completedAt"] = datetime.utcnow()
                    await db["interviewsessions"].update_one(
                        {"_id": to_object_id(session_id), "userId": user_id},
                        {"$set": update_data}
                    )


        # Emit completion milestone event
        event_bus.emit("interview.completed", {"userId": user_id, "score": score})

        return eval_result

    @classmethod
    async def get_history(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        sessions = await db["interviewsessions"].find({"userId": user_id}).sort("createdAt", -1).to_list(20)
        return {"sessions": serialize_doc(sessions)}

    @classmethod
    async def get_session_details(cls, user_id: str, session_id: str) -> Dict[str, Any]:
        db = get_database()
        sess_oid = to_object_id(session_id)
        session = await db["interviewsessions"].find_one({"_id": sess_oid, "userId": user_id})
        if not session:
            raise ValueError("Session not found")

        questions_results = await db["results"].find({"sessionId": session_id, "userId": user_id}).to_list(30)

        # Align results 1-to-1 with session questions
        session_questions = session.get("questions", [])
        ordered_results = []
        result_by_q = {r.get("question", "").strip(): r for r in questions_results}
        result_by_idx = {r.get("questionIndex"): r for r in questions_results if r.get("questionIndex") is not None}

        for idx, q_text in enumerate(session_questions):
            q_clean = (q_text.get("questionText") or q_text.get("title") or "").strip() if isinstance(q_text, dict) else str(q_text).strip()
            # Prioritize exact questionIndex match, which is the stable unique identifier
            if idx in result_by_idx:
                ordered_results.append(result_by_idx[idx])
            elif q_clean in result_by_q:
                r = result_by_q[q_clean]
                r["questionIndex"] = idx
                ordered_results.append(r)

        # Include any remaining results that didn't match directly
        matched_ids = {str(r.get("_id")) for r in ordered_results}
        for r in questions_results:
            if str(r.get("_id")) not in matched_ids:
                ordered_results.append(r)

        return {
            "session": serialize_doc(session),
            "questions": serialize_doc(ordered_results)
        }


    @classmethod
    async def delete_session(cls, user_id: str, session_id: str) -> Dict[str, str]:
        db = get_database()
        sess_oid = to_object_id(session_id)
        res = await db["interviewsessions"].delete_one({"_id": sess_oid, "userId": user_id})
        if res.deleted_count == 0:
            raise ValueError("Session not found")
        await db["results"].delete_many({"sessionId": session_id, "userId": user_id})
        return {"message": "Interview session deleted successfully"}

interview_service = InterviewService()
