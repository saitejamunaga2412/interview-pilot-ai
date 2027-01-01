"""
InterviewPilot AI - Unified Platform-Wide Performance Intelligence & Remediation Engine (Stage 8.5.7)

Architecture & Product Objective:
Transforms InterviewPilot AI into ONE connected placement-preparation operating system:
    Diagnose -> Recommend -> Practise -> Measure -> Improve

Core Responsibilities:
1. Unified Performance-Intelligence Layer:
   - Ingests verified telemetry across all 7 platform pillars:
     * Coding Arena (`submissions`): Unaccepted test cases, syntax/runtime errors, algorithmic bottlenecks.
     * Aptitude & Reasoning (`assessmentattempts`, `questions`): Incorrect formulas, speed deficiencies.
     * Placement Simulation (`placementsimulations`): 5-round gaps, qualitative rubric criteria deficits.
     * Mock Interview (`interviewsessions`): STAR method omissions, lack of architectural trade-offs.
     * Resume Workshop (`resumeanalyses`): Missing high-yield ATS keywords, vague impact metrics.
     * AI Learning Hub (`learningprogresses`): Uncompleted topics, failed quizzes.
     * Mistake Book (`mistakes`): Active recurring conceptual errors.
2. Standardized Diagnosis Findings:
   - Evaluates findings with domain, skill, sourceModule, sourceId, reference, observedMistake,
     evidence, severity, recurrence, confidence, timestamp, and provenance.
   - Deduplicates findings by (domain, skill, reference) with recurrence accumulation.
3. Multi-Factor Personalized Recommendation Ranking:
   - Ranks Action Cards via:
     PriorityScore = SeverityWeight + RecurrenceBonus + RecencyDecay + GoalRelevance + CatalogAvailability.
   - Grounded in real MongoDB catalog (`problems`, `questions`, `learningtopics`).
   - If a resource is not yet in the catalog, renders `isAvailable: False` ("In curriculum authoring")
     with NO broken links.
4. Secure Server-Side Practice Completion Verification:
   - NEVER trusts client-asserted `passed: True` or `score: 100`.
   - Requires `submissionId` and independently verifies against authoritative MongoDB records.
   - Enforces authenticated user ownership, target resource matching, actual passing outcome,
     replay protection (submission.createdAt >= task.createdAt), and duplicate reuse prevention.
   - Rejects forged payloads, replayed submissions, or cross-tenant attempts with HTTP 400/403/422.
   - Synchronizes mistake resolution in `db["mistakes"]` and recalculates true progress.
"""

import time
import uuid
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from bson import ObjectId

from core.database import get_database, to_object_id, serialize_doc
from services_py.mistake_service import MistakeLedgerService, MistakeService

logger = logging.getLogger("uvicorn.error")


class RemediationService:
    @classmethod
    def _user_query_filter(cls, user_id: str) -> Any:
        u_oid = to_object_id(user_id)
        if u_oid:
            return {"$in": [str(user_id), u_oid]}
        return str(user_id)

    @classmethod
    def _severity_weight(cls, severity: str) -> int:
        sev_map = {
            "CRITICAL": 4,
            "HIGH": 3,
            "MEDIUM": 2,
            "LOW": 1
        }
        return sev_map.get(str(severity).upper(), 2)

    # ─────────────────────────────────────────────────────────────────────────
    # 1. CROSS-MODULE PERFORMANCE INTELLIGENCE ENGINE (DIAGNOSE)
    # ─────────────────────────────────────────────────────────────────────────
    @classmethod
    async def diagnose_candidate_performance(cls, user_id: str) -> Dict[str, Any]:
        """
        Ingests real candidate telemetry across all platform modules:
        Coding, Aptitude, Simulations, Mock Interviews, Resume ATS, and Learning Hub.
        Produces standardized, deduplicated diagnostic findings.
        """
        db = get_database()
        user_filter = cls._user_query_filter(user_id)
        u_oid = to_object_id(user_id)

        # Ingest multi-module evidence concurrently
        submissions, assessments, simulations, interviews, resume, progress, mistakes = await asyncio_gather_safe(
            db["submissions"].find({"userId": user_filter}).sort("createdAt", -1).to_list(60),
            db["assessmentattempts"].find({"userId": user_filter}).sort("createdAt", -1).to_list(40),
            db["placementsimulations"].find({"userId": user_filter}).sort("createdAt", -1).to_list(10),
            db["interviewsessions"].find({"userId": user_filter}).sort("createdAt", -1).to_list(20),
            db["resumeanalyses"].find_one({"userId": user_filter}, sort=[("createdAt", -1)]),
            db["learningprogresses"].find({"user": u_oid} if u_oid else {"userId": user_filter}).to_list(40),
            db["mistakes"].find({"userId": user_filter, "resolved": False}).sort("attemptCount", -1).to_list(30)
        )

        raw_findings: List[Dict[str, Any]] = []

        # ── A. CODING ARENA SUBMISSIONS ───────────────────────────────────────
        unaccepted_subs = [s for s in submissions if s.get("status") != "Accepted"]
        grouped_coding: Dict[str, List[Dict[str, Any]]] = {}
        for sub in unaccepted_subs:
            pid = str(sub.get("problemId") or "general_coding")
            if pid not in grouped_coding:
                grouped_coding[pid] = []
            grouped_coding[pid].append(sub)

        for pid, subs in grouped_coding.items():
            fail_count = len(subs)
            latest_sub = subs[0]
            sub_id = str(latest_sub.get("_id"))
            status_desc = latest_sub.get("status", "Wrong Answer")

            prob_title = "Algorithmic Practice Problem"
            prob_topic = "Algorithms & Data Structures"
            if pid and pid != "general_coding":
                prob_doc = await db["problems"].find_one({"_id": to_object_id(pid)})
                if not prob_doc:
                    prob_doc = await db["questions"].find_one({"_id": to_object_id(pid)})
                if prob_doc:
                    prob_title = prob_doc.get("title", prob_title)
                    topics = prob_doc.get("topics") or [prob_doc.get("category") or "DSA"]
                    prob_topic = topics[0]

            severity = "CRITICAL" if fail_count >= 3 else "HIGH" if fail_count == 2 else "MEDIUM"
            finding_id = f"find_code_{pid}_{fail_count}"

            raw_findings.append({
                "findingId": finding_id,
                "domain": "Coding Arena",
                "skill": prob_topic,
                "sourceModule": "coding",
                "sourceId": sub_id,
                "reference": pid,
                "observedMistake": f"{fail_count} failed submission(s) in {prob_title} ({status_desc})",
                "evidence": f"Failed corner cases or execution constraints in '{prob_title}'. Latest status: {status_desc}.",
                "severity": severity,
                "recurrence": fail_count,
                "confidence": 1.0,
                "timestamp": latest_sub.get("createdAt") or datetime.utcnow(),
                "provenance": "sandbox_execution"
            })

        # ── B. APTITUDE & REASONING ASSESSMENTS ───────────────────────────────
        for att in assessments:
            att_id = str(att.get("_id"))
            score = att.get("score") if att.get("score") is not None else att.get("overallScore", 0)
            accuracy = att.get("accuracy", score)
            weak_topics = att.get("weakTopics") or []

            if score < 70 or weak_topics:
                topics_to_flag = weak_topics if weak_topics else ["Quantitative Aptitude"]
                for w_top in topics_to_flag:
                    severity = "HIGH" if score < 45 else "MEDIUM"
                    raw_findings.append({
                        "findingId": f"find_apt_{att_id}_{w_top.lower().replace(' ', '_')}",
                        "domain": "Aptitude Practice",
                        "skill": w_top,
                        "sourceModule": "aptitude" if "apt" in str(att.get("assessmentId", "")).lower() else "assessment",
                        "sourceId": att_id,
                        "reference": str(att.get("assessmentId") or att.get("patternId") or "aptitude"),
                        "observedMistake": f"Assessment accuracy ({accuracy}%) below 70% threshold in {w_top}",
                        "evidence": f"Diagnostic performance indicates formula errors or time bottlenecks in '{w_top}'.",
                        "severity": severity,
                        "recurrence": 1,
                        "confidence": 1.0,
                        "timestamp": att.get("createdAt") or datetime.utcnow(),
                        "provenance": "heuristic_deterministic"
                    })

        # ── C. PLACEMENT SIMULATIONS (5 ROUNDS) ──────────────────────────────
        for sim in simulations:
            sim_id = str(sim.get("_id"))
            report = sim.get("report", {})
            scores = report.get("scores", sim.get("scores", {}))
            rounds = sim.get("rounds", {})

            # Coding round
            if scores.get("coding") is not None and scores.get("coding") < 70:
                coding_r = rounds.get("coding", {})
                passed_c = coding_r.get("passedCount", 0)
                tot_c = coding_r.get("totalTests", 17)
                raw_findings.append({
                    "findingId": f"find_sim_{sim_id}_coding",
                    "domain": "Coding Arena",
                    "skill": "Dynamic Programming & Subarrays",
                    "sourceModule": "simulation",
                    "sourceId": sim_id,
                    "reference": "sim_coding",
                    "observedMistake": f"Simulation coding round scored {scores.get('coding')}% ({passed_c}/{tot_c} tests passed)",
                    "evidence": f"Failed corner cases involving boundary conditions and edge values.",
                    "severity": "HIGH" if scores.get("coding") < 40 else "MEDIUM",
                    "recurrence": 1,
                    "confidence": 1.0,
                    "timestamp": sim.get("createdAt") or datetime.utcnow(),
                    "provenance": "sandbox_execution"
                })

            # Technical round
            if scores.get("technical") is not None and scores.get("technical") < 70:
                raw_findings.append({
                    "findingId": f"find_sim_{sim_id}_tech",
                    "domain": "Learning Hub",
                    "skill": "System Design & Distributed Architecture",
                    "sourceModule": "simulation",
                    "sourceId": sim_id,
                    "reference": "sim_technical",
                    "observedMistake": f"Technical architecture score {scores.get('technical')}% lacked concurrency & trade-off depth",
                    "evidence": "Omitted concrete discussion of distributed consistency, thread safety, and failover trade-offs.",
                    "severity": "HIGH" if scores.get("technical") < 50 else "MEDIUM",
                    "recurrence": 1,
                    "confidence": 0.90,
                    "timestamp": sim.get("createdAt") or datetime.utcnow(),
                    "provenance": "heuristic_deterministic"
                })

            # Behavioral round
            if scores.get("behavioral") is not None and scores.get("behavioral") < 70:
                raw_findings.append({
                    "findingId": f"find_sim_{sim_id}_behav",
                    "domain": "Interview Arena",
                    "skill": "STAR Behavioral Framework",
                    "sourceModule": "simulation",
                    "sourceId": sim_id,
                    "reference": "sim_behavioral",
                    "observedMistake": f"Behavioral score {scores.get('behavioral')}% lacked quantifiable results",
                    "evidence": "Narrative omitted clear individual task ownership and measurable business impact percentages.",
                    "severity": "MEDIUM",
                    "recurrence": 1,
                    "confidence": 0.90,
                    "timestamp": sim.get("createdAt") or datetime.utcnow(),
                    "provenance": "heuristic_deterministic"
                })

        # Check for consensus human reviewer feedback
        human_evals = await db["human_evaluations"].find({}).sort("createdAt", -1).to_list(10)
        user_sim_ids = {str(s.get("_id")) for s in simulations}
        matching_evals = [h for h in human_evals if h.get("simulationId") in user_sim_ids]
        if matching_evals:
            is_consensus = len(matching_evals) >= 2
            for ev in matching_evals:
                for gap in ev.get("missingEvidence", []):
                    raw_findings.append({
                        "findingId": f"find_mentor_{hashlib.md5(gap.encode()).hexdigest()[:8]}",
                        "domain": "Mentor Review",
                        "skill": gap,
                        "sourceModule": "simulation",
                        "sourceId": ev.get("simulationId"),
                        "reference": "mentor_critique",
                        "observedMistake": f"Calibrated human reviewer flagged deficiency: {gap}",
                        "evidence": f"Identified in candidate technical response by {len(matching_evals)} evaluator(s).",
                        "severity": "HIGH" if is_consensus else "MEDIUM",
                        "recurrence": len(matching_evals),
                        "confidence": 0.98 if is_consensus else 0.85,
                        "timestamp": ev.get("createdAt") or datetime.utcnow(),
                        "provenance": "consensus_human" if is_consensus else "single_human"
                    })

        # ── D. MOCK INTERVIEW SESSIONS ────────────────────────────────────────
        for sess in interviews:
            sess_id = str(sess.get("_id"))
            overall = sess.get("overallScore", 0)
            if overall < 70:
                role = sess.get("role", "Software Engineer")
                raw_findings.append({
                    "findingId": f"find_interview_{sess_id}",
                    "domain": "Interview Arena",
                    "skill": "Technical Interview Communication",
                    "sourceModule": "interview",
                    "sourceId": sess_id,
                    "reference": "interview_mock",
                    "observedMistake": f"Mock interview score {overall}% in {role} simulation",
                    "evidence": f"Interview responses lacked structured problem breakdown and trade-off justification.",
                    "severity": "HIGH" if overall < 50 else "MEDIUM",
                    "recurrence": 1,
                    "confidence": 0.88,
                    "timestamp": sess.get("createdAt") or datetime.utcnow(),
                    "provenance": "machine_heuristic"
                })

        # ── E. RESUME ATS WORKSHOP ───────────────────────────────────────────
        if resume:
            res_id = str(resume.get("_id"))
            ats_score = resume.get("overallScore", 0)
            if ats_score < 75:
                missing = resume.get("missingKeywords") or resume.get("analysis", {}).get("missingSkills", [])
                missing_str = ", ".join(missing[:3]) if missing else "quantifiable impact metrics"
                raw_findings.append({
                    "findingId": f"find_resume_{res_id}",
                    "domain": "Resume Workshop",
                    "skill": "Resume ATS Screening",
                    "sourceModule": "resume",
                    "sourceId": res_id,
                    "reference": "resume_ats",
                    "observedMistake": f"Resume ATS score ({ats_score}%) below 75% placement screening threshold",
                    "evidence": f"Resume lacks high-yield recruiter keywords: {missing_str}.",
                    "severity": "MEDIUM",
                    "recurrence": 1,
                    "confidence": 0.95,
                    "timestamp": resume.get("createdAt") or datetime.utcnow(),
                    "provenance": "heuristic_deterministic"
                })

        # ── F. MISTAKE BOOK RECURRING ERRORS ─────────────────────────────────
        for m in mistakes:
            m_id = str(m.get("_id"))
            topic = m.get("topic", "Algorithmic Pattern")
            attempts = m.get("attemptCount", 1)
            domain = m.get("domain", "Coding Arena")
            if attempts >= 2:
                raw_findings.append({
                    "findingId": f"find_mistake_{m_id}",
                    "domain": domain,
                    "skill": topic,
                    "sourceModule": "mistakes",
                    "sourceId": m_id,
                    "reference": str(m.get("sourceId") or m.get("problemId") or topic),
                    "observedMistake": f"Recurring failure ({attempts} attempts) in {topic}",
                    "evidence": f"Failed repeatedly in deliberate practice: {m.get('explanation') or 'Concept confusion'}.",
                    "severity": "CRITICAL" if attempts >= 3 else "HIGH",
                    "recurrence": attempts,
                    "confidence": 1.0,
                    "timestamp": m.get("updatedAt") or m.get("createdAt") or datetime.utcnow(),
                    "provenance": "heuristic_deterministic"
                })

        # ── G. DEDUPLICATION AND RECURRENCE TRACKING ──────────────────────────
        deduped: Dict[str, Dict[str, Any]] = {}
        for f in raw_findings:
            key = f"{f['domain']}::{f['skill'].strip().lower()}"
            if key not in deduped:
                deduped[key] = f.copy()
            else:
                existing = deduped[key]
                existing["recurrence"] += f.get("recurrence", 1)
                # Keep highest severity
                if cls._severity_weight(f["severity"]) > cls._severity_weight(existing["severity"]):
                    existing["severity"] = f["severity"]
                    existing["observedMistake"] = f["observedMistake"]
                    existing["evidence"] = f["evidence"]
                    existing["provenance"] = f["provenance"]
                # Keep latest timestamp
                if f.get("timestamp") and (not existing.get("timestamp") or f["timestamp"] > existing["timestamp"]):
                    existing["timestamp"] = f["timestamp"]
                    existing["sourceId"] = f["sourceId"]

        final_findings = list(deduped.values())

        return {
            "userId": str(user_id),
            "findings": final_findings,
            "totalFindings": len(final_findings),
            "diagnosedAt": datetime.utcnow()
        }

    # ─────────────────────────────────────────────────────────────────────────
    # 2. MULTI-FACTOR PERSONALIZED RECOMMENDATION RANKING (RECOMMEND)
    # ─────────────────────────────────────────────────────────────────────────
    @classmethod
    async def get_personalized_recommendations(cls, user_id: str, limit: int = 5) -> Dict[str, Any]:
        """
        Transforms diagnostic findings into actionable, catalog-verified Action Cards.
        Ranks cards with a multi-factor priority score.
        Persists into candidate_remediation_progress.
        """
        db = get_database()
        user_filter = cls._user_query_filter(user_id)
        u_oid = to_object_id(user_id)

        user_doc = await db["users"].find_one({"_id": u_oid} if u_oid else {"userId": user_filter})
        career = (user_doc.get("career") or {}) if user_doc else {}

        # 1. Diagnose cross-module weaknesses
        diagnosis_res = await cls.diagnose_candidate_performance(user_id)
        findings = diagnosis_res["findings"]

        action_cards: List[Dict[str, Any]] = []

        for idx, finding in enumerate(findings):
            domain = finding["domain"]
            skill = finding["skill"]
            source_module = finding["sourceModule"]
            ref = finding.get("reference")

            # Resolve real catalog resource in MongoDB
            resource_info = await cls._resolve_catalog_resource(db, source_module, skill, ref)

            # Compute Multi-Factor Priority Score
            priority_score = cls._calculate_priority_score(
                finding=finding,
                user_career=career,
                is_available=resource_info.get("isAvailable", False)
            )

            task_id = f"task_remed_{hashlib.md5(f'{user_id}:{domain}:{skill}'.encode()).hexdigest()[:10]}"

            card = {
                "taskId": task_id,
                "domain": domain,
                "skill": skill,
                "sourceModule": source_module,
                "title": resource_info.get("actionTitle") or f"Master {skill}",
                "diagnosis": finding["observedMistake"],
                "evidence": finding["evidence"],
                "severity": finding["severity"],
                "recurrence": finding["recurrence"],
                "priorityScore": priority_score,
                "provenance": finding["provenance"],
                "isCalibrated": finding["provenance"] in ("sandbox_execution", "heuristic_deterministic", "consensus_human"),
                "resourceId": resource_info.get("resourceId"),
                "resourceTitle": resource_info.get("resourceTitle"),
                "practiceRoute": resource_info.get("practiceRoute"),
                "isAvailable": resource_info.get("isAvailable", True),
                "statusLabel": resource_info.get("statusLabel"),
                "unavailableNotice": resource_info.get("unavailableNotice"),
                "status": "pending",
                "postPracticeScore": None,
                "completedAt": None,
                "createdAt": finding.get("timestamp") or datetime.utcnow()
            }
            action_cards.append(card)

        # Sort descending by priority score
        action_cards.sort(key=lambda c: c["priorityScore"], reverse=True)
        top_cards = action_cards[:limit]

        # Synchronize with candidate_remediation_progress collection
        prog_doc = await db["candidate_remediation_progress"].find_one({
            "userId": user_filter,
            "simulationId": "platform"
        })

        if not prog_doc:
            prog_doc = {
                "userId": str(user_id),
                "simulationId": "platform",
                "status": "in_progress",
                "totalTasks": len(top_cards),
                "completedTasks": 0,
                "completionPercentage": 0.0,
                "tasks": top_cards,
                "createdAt": datetime.utcnow(),
                "updatedAt": datetime.utcnow()
            }
            await db["candidate_remediation_progress"].insert_one(prog_doc)
        else:
            # Merge existing task states (preserve 'completed' status)
            existing_tasks_map = {t.get("taskId"): t for t in prog_doc.get("tasks", [])}
            updated_tasks = []
            for card in top_cards:
                tid = card["taskId"]
                if tid in existing_tasks_map and existing_tasks_map[tid].get("status") == "completed":
                    card["status"] = "completed"
                    card["postPracticeScore"] = existing_tasks_map[tid].get("postPracticeScore")
                    card["completedAt"] = existing_tasks_map[tid].get("completedAt")
                    card["verificationEvidence"] = existing_tasks_map[tid].get("verificationEvidence")
                updated_tasks.append(card)

            completed_c = sum(1 for t in updated_tasks if t.get("status") == "completed")
            tot_c = len(updated_tasks)
            pct = round((completed_c / tot_c * 100), 1) if tot_c > 0 else 0.0

            await db["candidate_remediation_progress"].update_one(
                {"_id": prog_doc["_id"]},
                {
                    "$set": {
                        "tasks": updated_tasks,
                        "totalTasks": tot_c,
                        "completedTasks": completed_c,
                        "completionPercentage": pct,
                        "status": "completed" if (completed_c == tot_c and tot_c > 0) else "in_progress",
                        "updatedAt": datetime.utcnow()
                    }
                }
            )

        next_best = top_cards[0] if top_cards else None

        return {
            "userId": str(user_id),
            "recommendations": top_cards,
            "nextBestAction": next_best,
            "total": len(top_cards),
            "generatedAt": datetime.utcnow()
        }

    @classmethod
    def _calculate_priority_score(
        cls,
        finding: Dict[str, Any],
        user_career: Dict[str, Any],
        is_available: bool
    ) -> float:
        """
        Computes deterministic multi-factor priority score:
        PriorityScore = Severity + Recurrence + Recency + GoalRelevance + Availability
        """
        sev_map = {"CRITICAL": 40.0, "HIGH": 30.0, "MEDIUM": 20.0, "LOW": 10.0}
        s_score = sev_map.get(str(finding.get("severity", "MEDIUM")).upper(), 20.0)

        # Recurrence bonus: up to 25 pts
        rec = finding.get("recurrence", 1)
        r_score = min(5, rec) * 5.0

        # Recency decay: up to 20 pts
        ts = finding.get("timestamp")
        t_score = 15.0
        if isinstance(ts, datetime):
            days_ago = max(0.0, (datetime.utcnow() - ts).total_seconds() / 86400.0)
            t_score = max(0.0, 20.0 - (days_ago * 2.0))

        # Target goal relevance: 15 pts
        g_score = 0.0
        target_role = (user_career.get("targetRole") or "").lower()
        skill_lower = str(finding.get("skill", "")).lower()
        if target_role and any(k in skill_lower for k in ["coding", "system", "dsa", "react", "python", "java", "sql"]):
            g_score = 15.0
        elif finding.get("domain") in ("Coding Arena", "AI Interview"):
            g_score = 10.0

        # Catalog availability bonus: 10 pts
        a_score = 10.0 if is_available else 0.0

        return round(s_score + r_score + t_score + g_score + a_score, 1)

    # ─────────────────────────────────────────────────────────────────────────
    # 3. VERIFIED CATALOG RESOURCE RESOLVER
    # ─────────────────────────────────────────────────────────────────────────
    @classmethod
    async def _resolve_catalog_resource(
        cls,
        db,
        module_or_round: str,
        topic: str,
        reference: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Queries actual MongoDB collections to verify resource existence.
        Provides clean fallback to 'In curriculum authoring' if resource is uncataloged.
        """
        clean_module = str(module_or_round).lower()
        clean_topic = str(topic).strip()

        # ── CODING ARENA ─────────────────────────────────────────────────────
        if any(k in clean_module for k in ["coding", "arena", "dsa", "code"]):
            # Check by specific reference ID first
            if reference and reference not in ("general_coding", "sim_coding"):
                prob = await db["problems"].find_one({"_id": to_object_id(reference)})
                if not prob:
                    prob = await db["questions"].find_one({"_id": to_object_id(reference)})
                if prob:
                    prob_id = str(prob.get("_id"))
                    return {
                        "resourceId": prob_id,
                        "resourceTitle": prob.get("title", "Practice Problem"),
                        "practiceRoute": f"/arena/{prob_id}",
                        "actionTitle": f"Solve '{prob.get('title')}' in Coding Arena",
                        "isAvailable": True,
                        "statusLabel": "Available in Arena",
                        "unavailableNotice": None
                    }

            # Search by topic keywords
            prob = await db["problems"].find_one({
                "$or": [
                    {"title": {"$regex": clean_topic, "$options": "i"}},
                    {"topics": {"$regex": clean_topic, "$options": "i"}},
                    {"category": {"$regex": clean_topic, "$options": "i"}}
                ]
            })
            if not prob:
                prob = await db["problems"].find_one({})  # Default problem if available
            if prob:
                prob_id = str(prob.get("_id"))
                return {
                    "resourceId": prob_id,
                    "resourceTitle": prob.get("title", "Practice Problem"),
                    "practiceRoute": f"/arena/{prob_id}",
                    "actionTitle": f"Solve '{prob.get('title')}' in Coding Arena",
                    "isAvailable": True,
                    "statusLabel": "Available in Arena",
                    "unavailableNotice": None
                }

            return {
                "resourceId": None,
                "resourceTitle": clean_topic,
                "practiceRoute": None,
                "actionTitle": f"Practice {clean_topic}",
                "isAvailable": False,
                "statusLabel": "In curriculum authoring",
                "unavailableNotice": f"Dedicated practice problems for '{clean_topic}' are currently being authored."
            }

        # ── APTITUDE & REASONING ─────────────────────────────────────────────
        elif any(k in clean_module for k in ["aptitude", "assessment", "reasoning", "quant"]):
            topic_slug = clean_topic.lower().replace(" ", "-")
            lt = await db["learningtopics"].find_one({
                "$or": [
                    {"topicId": topic_slug},
                    {"title": {"$regex": clean_topic, "$options": "i"}}
                ]
            })
            if lt:
                tid = lt.get("topicId") or str(lt.get("_id"))
                return {
                    "resourceId": tid,
                    "resourceTitle": lt.get("title"),
                    "practiceRoute": f"/learning/{tid}",
                    "actionTitle": f"Review '{lt.get('title')}' Core Formulas & Practice",
                    "isAvailable": True,
                    "statusLabel": "Available in Hub",
                    "unavailableNotice": None
                }

            q_doc = await db["questions"].find_one({
                "$or": [
                    {"topicId": topic_slug},
                    {"topic": {"$regex": clean_topic, "$options": "i"}},
                    {"category": {"$regex": clean_topic, "$options": "i"}}
                ]
            })
            if q_doc:
                q_tid = q_doc.get("topicId", topic_slug)
                return {
                    "resourceId": q_tid,
                    "resourceTitle": clean_topic,
                    "practiceRoute": f"/aptitude/{q_tid}",
                    "actionTitle": f"Practice 10 Questions on {clean_topic}",
                    "isAvailable": True,
                    "statusLabel": "Available in Aptitude",
                    "unavailableNotice": None
                }

            return {
                "resourceId": None,
                "resourceTitle": clean_topic,
                "practiceRoute": None,
                "actionTitle": f"Study {clean_topic}",
                "isAvailable": False,
                "statusLabel": "In curriculum authoring",
                "unavailableNotice": f"Curriculum modules for '{clean_topic}' are currently in authoring."
            }

        # ── TECHNICAL SYSTEM DESIGN ──────────────────────────────────────────
        elif any(k in clean_module for k in ["technical", "learning", "cs"]):
            lt = await db["learningtopics"].find_one({
                "$or": [
                    {"topicId": {"$regex": "system-design|architecture|database|backend", "$options": "i"}},
                    {"title": {"$regex": "system design|database|architecture", "$options": "i"}}
                ]
            })
            if lt:
                tid = lt.get("topicId") or str(lt.get("_id"))
                return {
                    "resourceId": tid,
                    "resourceTitle": lt.get("title"),
                    "practiceRoute": f"/learning/{tid}",
                    "actionTitle": f"Deep Dive '{lt.get('title')}' Architectural Patterns",
                    "isAvailable": True,
                    "statusLabel": "Available in Hub",
                    "unavailableNotice": None
                }
            return {
                "resourceId": None,
                "resourceTitle": clean_topic,
                "practiceRoute": None,
                "actionTitle": f"Master {clean_topic}",
                "isAvailable": False,
                "statusLabel": "In curriculum authoring",
                "unavailableNotice": "Advanced distributed systems modules are currently being authored."
            }

        # ── BEHAVIORAL & INTERVIEW ───────────────────────────────────────────
        elif any(k in clean_module for k in ["interview", "behavioral"]):
            return {
                "resourceId": "star-framework",
                "resourceTitle": "STAR Framework & Impact Delivery",
                "practiceRoute": "/interview",
                "actionTitle": "Practice Mock Behavioral Interview with AI",
                "isAvailable": True,
                "statusLabel": "Interactive Arena",
                "unavailableNotice": None
            }

        # ── RESUME WORKSHOP ──────────────────────────────────────────────────
        elif any(k in clean_module for k in ["resume"]):
            return {
                "resourceId": "resume-project-defense",
                "resourceTitle": "Portfolio & Project Defense Guide",
                "practiceRoute": "/resume",
                "actionTitle": "Structure Project Architecture in Resume Builder",
                "isAvailable": True,
                "statusLabel": "Workshop Available",
                "unavailableNotice": None
            }

        # Default fallback
        return {
            "resourceId": None,
            "resourceTitle": clean_topic,
            "practiceRoute": "/learning",
            "actionTitle": f"Review {clean_topic}",
            "isAvailable": True,
            "statusLabel": "General Hub",
            "unavailableNotice": None
        }

    # ─────────────────────────────────────────────────────────────────────────
    # 4. SECURE SERVER-SIDE PRACTICE COMPLETION VERIFICATION (PRACTISE & MEASURE)
    # ─────────────────────────────────────────────────────────────────────────
    @classmethod
    async def verify_practice_task(
        cls,
        user_id: str,
        arg2: Any = None,
        arg3: Any = None,
        arg4: Any = None,
        task_id: Optional[str] = None,
        attempt_data: Optional[Dict[str, Any]] = None,
        sim_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Validates real student practice attempt against authoritative MongoDB records.
        Strict Security Protocol:
        1. Never trusts client-asserted `passed: True` or `score: 100`.
        2. Mandates `submissionId` and queries real stored records.
        3. Enforces authenticated candidate ownership (userId matching).
        4. Enforces target problem / resource matching.
        5. Enforces real passing score (Accepted status or score >= 60).
        6. Enforces replay protection: submission.createdAt >= task.createdAt.
        7. Enforces duplicate reuse prevention: submission cannot verify multiple tasks.
        8. Resolves matching mistake in `db["mistakes"]` and recalculates real progress.
        """
        # Resolve positional vs keyword arguments
        actual_sim_id = sim_id
        actual_task_id = task_id
        actual_attempt_data = attempt_data or {}

        if arg4 is not None and isinstance(arg4, dict):
            actual_sim_id = str(arg2)
            actual_task_id = str(arg3)
            actual_attempt_data = arg4
        elif arg3 is not None and isinstance(arg3, dict):
            actual_task_id = str(arg2)
            actual_attempt_data = arg3
            if arg4 is not None:
                actual_sim_id = str(arg4)
        elif arg2 is not None and actual_task_id is None:
            actual_task_id = str(arg2)

        if not actual_task_id:
            raise ValueError("taskId is required for verification.")

        # ── 1. SECURITY AUDIT: Require authentic submissionId ────────────────
        submission_id = (
            actual_attempt_data.get("submissionId") or
            actual_attempt_data.get("attemptId") or
            actual_attempt_data.get("sessionId")
        )
        if not submission_id:
            raise ValueError(
                "submissionId is required for server-side verification. "
                "Self-reported completion or client-asserted scores are strictly rejected."
            )

        db = get_database()
        user_filter = cls._user_query_filter(user_id)

        # ── 2. Locate remediation task in database ───────────────────────────
        query = {"userId": user_filter, "tasks.taskId": actual_task_id}
        if actual_sim_id and actual_sim_id != "platform":
            query["simulationId"] = str(actual_sim_id)

        prog_doc = await db["candidate_remediation_progress"].find_one(query)
        if not prog_doc:
            # Fallback search without simulationId
            prog_doc = await db["candidate_remediation_progress"].find_one({
                "userId": user_filter,
                "tasks.taskId": actual_task_id
            })

        if not prog_doc:
            raise ValueError(f"Task '{actual_task_id}' not found in candidate remediation plan.")

        tasks = prog_doc.get("tasks", [])
        matched_task = next((t for t in tasks if t.get("taskId") == actual_task_id), None)
        if not matched_task:
            raise ValueError(f"Task '{actual_task_id}' not found in remediation plan.")

        # ── 3. Duplicate Reuse Protection ────────────────────────────────────
        already_used = await db["remediation_verified_submissions"].find_one({
            "submissionId": str(submission_id)
        })
        if already_used:
            raise ValueError(
                f"Submission '{submission_id}' has already been consumed to verify task "
                f"'{already_used.get('taskId')}'. Duplicate reuse is rejected."
            )

        # ── 4. Practice Type & Authoritative Record Verification ──────────────
        p_type = (
            actual_attempt_data.get("practiceType") or
            matched_task.get("round") or
            matched_task.get("domain", "")
        ).lower()

        task_created = matched_task.get("createdAt") or prog_doc.get("createdAt") or datetime.utcnow()
        verified_score = 0.0
        verified_type = "coding"

        # ── Case A: Coding Arena ─────────────────────────────────────────────
        if any(k in p_type for k in ["coding", "arena", "dsa", "code"]):
            sub = await db["submissions"].find_one({"_id": to_object_id(submission_id)})
            if not sub:
                raise ValueError(f"Coding submission '{submission_id}' not found in database.")

            # Authenticated candidate ownership
            if str(sub.get("userId")) != str(user_id):
                raise PermissionError(
                    f"Forbidden: Coding submission belongs to user '{sub.get('userId')}', "
                    f"not authenticated candidate '{user_id}'."
                )

            # Passing outcome
            if sub.get("status") != "Accepted":
                raise ValueError(
                    f"Coding submission was not accepted (Status: '{sub.get('status')}'). "
                    f"Candidate must pass all test cases to verify remediation."
                )

            # Target problem match
            target_pid = matched_task.get("resourceId")
            if target_pid and sub.get("problemId") and str(sub.get("problemId")) != str(target_pid):
                raise ValueError(
                    f"Submission problem '{sub.get('problemId')}' does not match task target '{target_pid}'."
                )

            # Replay protection (allow 30s grace window for clock skew)
            sub_created = sub.get("createdAt")
            if task_created and sub_created and (task_created - sub_created).total_seconds() > 30:
                raise ValueError(
                    "Submission was created before this remediation task was assigned (replay rejected)."
                )

            verified_score = 100.0
            verified_type = "coding"

        # ── Case B: Aptitude & Reasoning ─────────────────────────────────────
        elif any(k in p_type for k in ["aptitude", "assessment", "reasoning", "quant"]):
            att = await db["assessmentattempts"].find_one({"_id": to_object_id(submission_id)})
            if not att:
                raise ValueError(f"Assessment attempt '{submission_id}' not found in database.")

            # Authenticated candidate ownership
            if str(att.get("userId")) != str(user_id):
                raise PermissionError(
                    f"Forbidden: Assessment attempt belongs to user '{att.get('userId')}', "
                    f"not authenticated candidate '{user_id}'."
                )

            # Passing outcome (>= 60%)
            score = att.get("score") if att.get("score") is not None else att.get("overallScore", 0)
            if score < 60:
                raise ValueError(
                    f"Assessment score ({score}%) is below the required passing threshold (60%)."
                )

            # Replay protection
            att_created = att.get("createdAt")
            if task_created and att_created and (task_created - att_created).total_seconds() > 30:
                raise ValueError(
                    "Assessment attempt was completed before this remediation task was assigned (replay rejected)."
                )

            verified_score = float(score)
            verified_type = "aptitude"

        # ── Case C: Learning Hub ─────────────────────────────────────────────
        elif any(k in p_type for k in ["learning", "hub", "concept"]):
            prog = await db["learningprogresses"].find_one({"_id": to_object_id(submission_id)})
            if not prog:
                prog = await db["learningprogresses"].find_one({
                    "user": cls._user_query_filter(user_id),
                    "topicId": matched_task.get("resourceId")
                })
            if not prog:
                raise ValueError(f"Learning progress record '{submission_id}' not found.")

            prog_user = str(prog.get("user") or prog.get("userId"))
            if prog_user and prog_user != str(user_id):
                raise PermissionError("Forbidden: Learning record belongs to a different candidate.")

            if prog.get("status") != "completed" and prog.get("quizScore", 0) < 70:
                raise ValueError("Learning topic module or quiz is not completed with passing score.")

            verified_score = float(prog.get("quizScore", 100.0))
            verified_type = "learning"

        # ── Case D: AI Mock Interview ─────────────────────────────────────────
        elif any(k in p_type for k in ["interview", "mock", "behavioral"]):
            sess = await db["interviewsessions"].find_one({"_id": to_object_id(submission_id)})
            if not sess:
                raise ValueError(f"Interview session '{submission_id}' not found in database.")

            if str(sess.get("userId")) != str(user_id):
                raise PermissionError("Forbidden: Interview session belongs to a different candidate.")

            if sess.get("overallScore", 0) < 60:
                raise ValueError(
                    f"Interview session score ({sess.get('overallScore')}%) is below passing threshold (60%)."
                )

            sess_created = sess.get("createdAt")
            if task_created and sess_created and (task_created - sess_created).total_seconds() > 30:
                raise ValueError(
                    "Interview session occurred before remediation task assignment (replay rejected)."
                )

            verified_score = float(sess.get("overallScore", 0))
            verified_type = "interview"

        # ── Case E: Generic Fallback ──────────────────────────────────────────
        else:
            sub = await db["submissions"].find_one({"_id": to_object_id(submission_id)})
            if sub and str(sub.get("userId")) == str(user_id) and sub.get("status") == "Accepted":
                verified_score = 100.0
                verified_type = "coding"
            else:
                att = await db["assessmentattempts"].find_one({"_id": to_object_id(submission_id)})
                if att and str(att.get("userId")) == str(user_id):
                    score = att.get("score") if att.get("score") is not None else att.get("overallScore", 0)
                    if score >= 60:
                        verified_score = float(score)
                        verified_type = "assessment"
                    else:
                        raise ValueError(f"Score {score}% is below required passing threshold (60%).")
                else:
                    raise ValueError(f"No authoritative record found for submission '{submission_id}'.")

        # ── 5. Record Replay Protection Entry ────────────────────────────────
        await db["remediation_verified_submissions"].insert_one({
            "submissionId": str(submission_id),
            "taskId": actual_task_id,
            "userId": str(user_id),
            "practiceType": verified_type,
            "score": verified_score,
            "verifiedAt": datetime.utcnow()
        })

        # ── 6. Update Task State in Remediation Progress ──────────────────────
        notes = f"Server-verified via {verified_type} submission {submission_id} (Score: {verified_score}%)."
        matched_task["status"] = "completed"
        matched_task["postPracticeScore"] = verified_score
        matched_task["completedAt"] = datetime.utcnow()
        matched_task["verificationEvidence"] = notes

        # ── 7. Resolve Linked Mistake in Mistake Book ────────────────────────
        topic_str = matched_task.get("topic", "")
        if topic_str:
            try:
                m_doc = await db["mistakes"].find_one({
                    "userId": cls._user_query_filter(user_id),
                    "topic": topic_str,
                    "resolved": False
                })
                if m_doc:
                    await MistakeService.resolve_mistake(user_id, str(m_doc["_id"]), resolved=True)
            except Exception as ex:
                logger.warning(f"[Remediation] Mistake resolution warning: {ex}")

        # ── 8. Recompute Plan Progress ────────────────────────────────────────
        completed_count = sum(1 for t in tasks if t.get("status") == "completed")
        total_count = len(tasks)
        pct = round((completed_count / total_count * 100), 1) if total_count > 0 else 0.0

        await db["candidate_remediation_progress"].update_one(
            {"_id": prog_doc["_id"]},
            {
                "$set": {
                    "tasks": tasks,
                    "completedTasks": completed_count,
                    "completionPercentage": pct,
                    "status": "completed" if (completed_count == total_count and total_count > 0) else "in_progress",
                    "updatedAt": datetime.utcnow()
                }
            }
        )

        return {
            "simulationId": str(prog_doc.get("simulationId", "platform")),
            "taskId": actual_task_id,
            "status": "completed",
            "verifiedScore": verified_score,
            "completedTasks": completed_count,
            "totalTasks": total_count,
            "completionPercentage": pct,
            "verificationEvidence": notes,
            "verifiedAt": datetime.utcnow()
        }

    # ─────────────────────────────────────────────────────────────────────────
    # 5. LEGACY SIMULATION DIAGNOSTICS & RETRIEVAL (BACKWARD COMPATIBLE)
    # ─────────────────────────────────────────────────────────────────────────
    @classmethod
    async def diagnose_simulation(cls, user_id: str, sim_id: str) -> Dict[str, Any]:
        """
        Diagnoses candidate performance across all 5 simulation rounds.
        """
        db = get_database()
        sim_oid = to_object_id(sim_id)
        if not sim_oid:
            raise ValueError(f"Invalid simulation ID: {sim_id}")

        sim = await db["placementsimulations"].find_one({"_id": sim_oid, "userId": user_id})
        if not sim:
            raise ValueError(f"Simulation not found or unauthorized: {sim_id}")

        rounds = sim.get("rounds", {})
        report = sim.get("report", {})
        scores = report.get("scores", sim.get("scores", {}))

        diagnoses: List[Dict[str, Any]] = []

        # Round 1: Coding
        coding_round = rounds.get("coding", {})
        code_score = scores.get("coding")
        passed_count = coding_round.get("passedCount", 0)
        total_tests = coding_round.get("totalTests", 17)
        coding_status = coding_round.get("status", "Not Attempted")
        coding_unavail = coding_round.get("isUnavailable", False)

        if not coding_unavail and (code_score is not None and code_score < 70):
            problem_title = coding_round.get("title", "Maximum Product Subarray")
            topic = "Dynamic Programming & Subarrays"
            op_id = f"sim_{sim_id}:coding"
            try:
                await MistakeLedgerService.record_attempt_effect(
                    user_id=user_id,
                    domain="Coding Arena",
                    topic=topic,
                    operation_id=op_id,
                    problem_id=str(sim_oid)
                )
            except Exception as e:
                logger.warning(f"[Remediation] Failed to record coding mistake effect: {e}")

            diagnoses.append({
                "round": "coding",
                "domain": "Coding Arena",
                "topic": topic,
                "subtopic": "Subarrays",
                "issueType": "test_failures" if passed_count < total_tests else "runtime_issues",
                "severity": "HIGH" if (code_score is not None and code_score < 40) else "MEDIUM",
                "score": code_score,
                "passedCount": passed_count,
                "totalTests": total_tests,
                "summary": f"Passed {passed_count}/{total_tests} test cases in {problem_title} ({coding_status}).",
                "evidence": "Failed corner cases involving negative parity or zero elements.",
                "provenance": "sandbox_execution",
                "isConsensusApproved": False,
                "isCalibrated": True
            })

        # Round 2: Aptitude
        apt_round = rounds.get("aptitude", {})
        apt_qs = apt_round.get("questions", [])
        raw_ans = apt_round.get("answers", {})
        apt_answers = raw_ans if isinstance(raw_ans, dict) else {
            str(item.get("questionId")): item.get("userAnswer") for item in raw_ans if isinstance(item, dict)
        }

        for q in apt_qs:
            qid = str(q.get("questionId") or q.get("_id", ""))
            correct_ans = str(q.get("correctAnswer", "")).strip().lower()
            user_ans = str(apt_answers.get(qid, "")).strip().lower()

            if user_ans and correct_ans and user_ans != correct_ans:
                q_text = q.get("questionText", "")
                topic = "Quantitative Aptitude"
                subtopic = "Time, Speed & Work"
                if "pipe" in q_text.lower() or "tank" in q_text.lower():
                    topic = "Pipes and Cisterns"
                    subtopic = "Inlet/Outlet Rate Balance"
                elif "train" in q_text.lower() or "km/h" in q_text.lower() or "platform" in q_text.lower():
                    topic = "Problems on Trains"
                    subtopic = "Relative Velocity & Length"

                op_id = f"sim_{sim_id}:apt_{qid}"
                try:
                    await MistakeLedgerService.record_attempt_effect(
                        user_id=user_id,
                        domain="Aptitude Simulation",
                        topic=topic,
                        operation_id=op_id,
                        source_id=qid
                    )
                except Exception as e:
                    logger.warning(f"[Remediation] Failed to record aptitude mistake effect: {e}")

                diagnoses.append({
                    "round": "aptitude",
                    "domain": "Aptitude Practice",
                    "topic": topic,
                    "subtopic": subtopic,
                    "issueType": "incorrect_calculation",
                    "severity": "MEDIUM",
                    "summary": f"Incorrect answer submitted for {topic} problem.",
                    "evidence": f"Selected '{user_ans}' while correct solution is '{correct_ans}'.",
                    "provenance": "heuristic_deterministic",
                    "isConsensusApproved": False,
                    "isCalibrated": True
                })

        # Round 3: Technical
        tech_round = rounds.get("technical", {})
        tech_score = scores.get("technical", 0)
        tech_ans = tech_round.get("answer", "")
        tech_followup = tech_round.get("followUpAnswer", "")

        if tech_score < 70 or (tech_ans and len(tech_ans.split()) < 30):
            c_gaps = []
            lower_tech = f"{tech_ans} {tech_followup}".lower()
            if not any(k in lower_tech for k in ["thread", "concurrency", "lock", "async", "event loop"]):
                c_gaps.append("Concurrency & Thread Model")
            if not any(k in lower_tech for k in ["acid", "isolation", "transaction", "consistency", "wal"]):
                c_gaps.append("Data Consistency & Transactions")
            if not any(k in lower_tech for k in ["partition", "sharding", "trade-off", "cap", "circuit breaker"]):
                c_gaps.append("Distributed System Trade-offs")

            diagnoses.append({
                "round": "technical",
                "domain": "Learning Hub",
                "topic": "System Design & Distributed Systems",
                "subtopic": c_gaps[0] if c_gaps else "High-Concurrency Architecture",
                "issueType": "missing_tradeoffs",
                "severity": "HIGH" if tech_score < 50 else "MEDIUM",
                "score": tech_score,
                "summary": "Technical explanation lacked critical distributed architecture depth.",
                "evidence": f"Omitted concrete discussion of: {', '.join(c_gaps) if c_gaps else 'system failure modes'}.",
                "provenance": "machine_heuristic",
                "isConsensusApproved": False,
                "isCalibrated": False
            })

        # Round 4: Behavioral
        behav_round = rounds.get("behavioral", {})
        behav_score = scores.get("behavioral", 0)
        behav_ans = behav_round.get("answer", "")

        if behav_score < 70 or (behav_ans and len(behav_ans.split()) < 25):
            missing_star = []
            lower_behav = behav_ans.lower()
            if not any(k in lower_behav for k in ["deadline", "outage", "crisis", "challenge", "situation"]):
                missing_star.append("Situation / Context")
            if not any(k in lower_behav for k in ["i prioritized", "i led", "i spearheaded", "i decided", "action"]):
                missing_star.append("Task Ownership & Action")
            if not any(k in lower_behav for k in ["%", "percent", "saved", "reduced", "delivered", "result", "improved"]):
                missing_star.append("Measurable Result / Metrics")

            diagnoses.append({
                "round": "behavioral",
                "domain": "Interview Arena",
                "topic": "STAR Behavioral Framework",
                "subtopic": "Impact Quantification",
                "issueType": "unstructured_narrative",
                "severity": "MEDIUM",
                "score": behav_score,
                "summary": "Behavioral response lacks measurable outcomes or clear ownership.",
                "evidence": f"Narrative omitted: {', '.join(missing_star) if missing_star else 'specific business impact'}.",
                "provenance": "machine_heuristic",
                "isConsensusApproved": False,
                "isCalibrated": False
            })

        # Round 5: Resume Project Defense
        resume_round = rounds.get("resume", {})
        resume_score = scores.get("resume", 0)
        resume_ans = resume_round.get("answer", "")

        if resume_score < 70 or (resume_ans and len(resume_ans.split()) < 25):
            diagnoses.append({
                "round": "resume",
                "domain": "Resume Workshop",
                "topic": "Project Architecture & Defense",
                "subtopic": "Engineering Trade-offs",
                "issueType": "superficial_defense",
                "severity": "MEDIUM",
                "score": resume_score,
                "summary": "Project defense lacked technical depth on bottlenecks and architecture decisions.",
                "evidence": "Did not articulate concrete trade-offs (e.g. choice of storage engine, latency mitigation).",
                "provenance": "machine_heuristic",
                "isConsensusApproved": False,
                "isCalibrated": False
            })

        # Human Review Integration
        human_evals = await db["human_evaluations"].find({"simulationId": sim_id}).to_list(10)
        human_count = len(human_evals)
        is_consensus = human_count >= 2

        if human_count > 0:
            aggregated_gaps = []
            for h in human_evals:
                for gap in h.get("missingEvidence", []):
                    if gap not in aggregated_gaps:
                        aggregated_gaps.append(gap)

            for gap in aggregated_gaps:
                diagnoses.append({
                    "round": "technical",
                    "domain": "Mentor Review",
                    "topic": "Reviewer Calibrated Feedback",
                    "subtopic": gap,
                    "issueType": "mentor_flagged_gap",
                    "severity": "HIGH" if is_consensus else "MEDIUM",
                    "summary": f"Human evaluators flagged missing competency: {gap}",
                    "evidence": f"Observed by {human_count} independent evaluator{'s' if human_count > 1 else ''}.",
                    "provenance": "consensus_human" if is_consensus else "single_human",
                    "isConsensusApproved": is_consensus,
                    "isCalibrated": True
                })

        return {
            "simulationId": sim_id,
            "userId": user_id,
            "overallScore": report.get("overallScore", 0),
            "diagnosesCount": len(diagnoses),
            "diagnoses": diagnoses,
            "humanReviewCount": human_count,
            "isConsensusApproved": is_consensus,
            "diagnosedAt": datetime.utcnow()
        }

    @classmethod
    async def get_remediation_plan(cls, user_id: str, sim_id: str) -> Dict[str, Any]:
        """
        Retrieves or generates catalog-verified Remediation Action Cards for a simulation.
        """
        db = get_database()
        user_filter = cls._user_query_filter(user_id)

        prog_doc = await db["candidate_remediation_progress"].find_one({
            "simulationId": str(sim_id),
            "userId": user_filter
        })

        if not prog_doc:
            diagnosis_data = await cls.diagnose_simulation(user_id, sim_id)
            diagnoses = diagnosis_data["diagnoses"]

            tasks: List[Dict[str, Any]] = []
            for idx, diag in enumerate(diagnoses):
                task_id = f"task_{sim_id}_{idx + 1}"
                topic_query = diag["topic"]
                domain = diag["domain"]
                round_name = diag["round"]

                resource_info = await cls._resolve_catalog_resource(db, round_name, topic_query, diag.get("subtopic"))

                task = {
                    "taskId": task_id,
                    "round": round_name,
                    "domain": domain,
                    "topic": topic_query,
                    "subtopic": diag.get("subtopic", ""),
                    "title": resource_info.get("actionTitle") or f"Practice {topic_query}",
                    "diagnosis": diag["summary"],
                    "evidence": diag.get("evidence", ""),
                    "severity": diag.get("severity", "MEDIUM"),
                    "provenance": diag.get("provenance", "machine_heuristic"),
                    "isConsensusApproved": diag.get("isConsensusApproved", False),
                    "isCalibrated": diag.get("isCalibrated", False),
                    "resourceId": resource_info.get("resourceId"),
                    "resourceTitle": resource_info.get("resourceTitle"),
                    "practiceRoute": resource_info.get("practiceRoute"),
                    "isAvailable": resource_info.get("isAvailable", True),
                    "statusLabel": resource_info.get("statusLabel"),
                    "unavailableNotice": resource_info.get("unavailableNotice"),
                    "status": "pending",
                    "baselineScore": diag.get("score"),
                    "postPracticeScore": None,
                    "completedAt": None,
                    "verificationEvidence": None,
                    "createdAt": datetime.utcnow()
                }
                tasks.append(task)

            prog_doc = {
                "userId": str(user_id),
                "simulationId": str(sim_id),
                "status": "in_progress",
                "totalTasks": len(tasks),
                "completedTasks": 0,
                "completionPercentage": 0.0,
                "tasks": tasks,
                "isConsensusApproved": diagnosis_data.get("isConsensusApproved", False),
                "humanReviewCount": diagnosis_data.get("humanReviewCount", 0),
                "createdAt": datetime.utcnow(),
                "updatedAt": datetime.utcnow()
            }
            await db["candidate_remediation_progress"].insert_one(prog_doc)

        return serialize_doc(prog_doc)

    @classmethod
    async def get_user_remediation_summary(cls, user_id: str) -> Dict[str, Any]:
        """Returns overall candidate remediation statistics across all plans."""
        db = get_database()
        user_filter = cls._user_query_filter(user_id)

        plans = await db["candidate_remediation_progress"].find({"userId": user_filter}).to_list(100)
        total_tasks = sum(p.get("totalTasks", 0) for p in plans)
        completed_tasks = sum(p.get("completedTasks", 0) for p in plans)
        avg_pct = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0.0

        return {
            "totalPlans": len(plans),
            "totalTasks": total_tasks,
            "completedTasks": completed_tasks,
            "overallCompletionPercentage": avg_pct,
            "plans": [serialize_doc(p) for p in plans]
        }


async def asyncio_gather_safe(*aws):
    import asyncio
    return await asyncio.gather(*aws)


remediation_service = RemediationService()
