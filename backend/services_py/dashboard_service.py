import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from core.database import get_database, to_object_id, serialize_doc
from services_py.ai_provider import GeminiProvider
from services_py.remediation_service import remediation_service

logger = logging.getLogger("uvicorn.error")

ai_provider = GeminiProvider()

class IntelligenceService:
    @classmethod
    async def get_readiness_report(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, submissions, interviews, progress, assessments, unresolved_mistakes, latest_resume_analysis, user_projects = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}),
            db["submissions"].find({"userId": user_id}).to_list(100),
            db["interviewsessions"].find({"userId": user_id}).to_list(50),
            db["learningprogresses"].find({"user": user_oid}).to_list(50),
            db["assessmentattempts"].find({"userId": user_id}).to_list(50),
            db["mistakes"].find({"userId": user_id, "resolved": False}).sort("attemptCount", -1).to_list(10),
            db["resumeanalyses"].find_one({"userId": user_id}, sort=[("createdAt", -1)]),
            db["projects"].find({"userId": user_id}).to_list(50)
        )

        has_resume = bool(latest_resume_analysis or (user and (user.get("career", {}).get("resumeUrl") or user.get("resumeData"))))
        accepted_count = sum(1 for s in submissions if s.get("status") == "Accepted")

        # Has user performed ANY measurable activity?
        has_activity = bool(submissions or interviews or assessments or progress or unresolved_mistakes or latest_resume_analysis or user_projects)

        # 1. Coding (30%)
        coding_score = 0
        if submissions:
            vol_score = min(60, round((accepted_count / 30) * 60))
            acc_score = round((accepted_count / len(submissions)) * 40)
            coding_score = min(100, vol_score + acc_score)

        # 2. Aptitude & Diagnostics (20%)
        total_ass = len(assessments)
        passed_ass = sum(1 for a in assessments if (a.get("score") or a.get("overallScore") or 0) >= 60)
        aptitude_score = 0
        if total_ass > 0:
            aptitude_score = min(100, round((passed_ass / total_ass) * 70 + min(30, total_ass * 5)))

        # 3. CS Fundamentals (20%)
        completed_topics = sum(1 for p in progress if p.get("status") == "completed")
        cs_score = min(100, completed_topics * 20)

        # 4. AI Interview (20%)
        interview_score = 0
        if interviews:
            valid_scores = [i.get("overallScore", 0) for i in interviews if (i.get("overallScore") or 0) > 0]
            if valid_scores:
                avg = sum(valid_scores) / len(valid_scores)
                interview_score = min(100, round(avg * 0.8 + min(20, len(interviews) * 5)))

        # 5. Resume (10%)
        resume_score = 0
        if latest_resume_analysis:
            resume_score = latest_resume_analysis.get("overallScore", 0)
        elif has_resume:
            resume_score = 75
            skills = user.get("resumeData", {}).get("skills", [])
            if len(skills) >= 5: resume_score += 15
            projects = user.get("resumeData", {}).get("projects", [])
            if len(projects) >= 2: resume_score += 10
            resume_score = min(100, resume_score)

        if not has_activity:
            overall_readiness = 0
            readiness_status = "INSUFFICIENT DATA"
            main_blocker = "No performance data recorded yet"
            action_rec = "Complete your initial diagnostic assessment or first coding challenge to calibrate score."
        else:
            weights = {"coding": 0.30, "aptitude": 0.20, "cs": 0.20, "interview": 0.20, "resume": 0.10}
            overall_readiness = round(
                (coding_score * weights["coding"]) +
                (aptitude_score * weights["aptitude"]) +
                (cs_score * weights["cs"]) +
                (interview_score * weights["interview"]) +
                (resume_score * weights["resume"])
            )
            if overall_readiness >= 80: readiness_status = "READY"
            elif overall_readiness >= 65: readiness_status = "NEARLY READY"
            else: readiness_status = "NEEDS MORE PRACTICE"

            main_blocker = "No critical blockers detected"
            repeated = next((m for m in unresolved_mistakes if m.get("attemptCount", 0) >= 2), None)
            if repeated:
                main_blocker = f"Repeated conceptual errors on {repeated.get('topic')} ({repeated.get('attemptCount')} attempts)."
            elif not has_resume:
                main_blocker = "Resume not uploaded for ATS screening"
            elif coding_score < 40:
                main_blocker = "Low coding problem volume and consistency"
            elif aptitude_score < 40:
                main_blocker = "Aptitude and problem-solving speed below placement benchmark"
            action_rec = "Focus on your today's priority task."

        dimensions = [
            {"name": "Coding", "score": coding_score, "weight": "30%", "metricType": "measured" if submissions else "baseline_pending", "desc": f"{accepted_count} problems accepted" if submissions else "No coding submissions recorded yet"},
            {"name": "Aptitude", "score": aptitude_score, "weight": "20%", "metricType": "measured" if assessments else "baseline_pending", "desc": f"{total_ass} assessments/tests attempted" if assessments else "No assessments attempted yet"},
            {"name": "CS Fundamentals", "score": cs_score, "weight": "20%", "metricType": "measured" if progress else "baseline_pending", "desc": f"{completed_topics} modules completed" if progress else "No curriculum lessons completed yet"},
            {"name": "AI Interview", "score": interview_score, "weight": "20%", "metricType": "measured" if interviews else "baseline_pending", "desc": f"{len(interviews)} mocks completed" if interviews else "No mock interviews recorded yet"},
            {"name": "Resume", "score": resume_score, "weight": "10%", "metricType": "measured" if latest_resume_analysis else ("estimated" if has_resume else "baseline_pending"), "desc": "ATS scan verified" if latest_resume_analysis else ("Resume parsed (run ATS scan)" if has_resume else "Missing resume")}
        ]

        return {
            "overallReadiness": overall_readiness,
            "readinessStatus": readiness_status,
            "dimensions": dimensions,
            "mainBlocker": main_blocker,
            "actionRecommendation": action_rec,
            "hasActivity": has_activity
        }

    @classmethod
    async def get_weakness_analysis(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()

        mistakes, submissions, assessments = await asyncio.gather(
            db["mistakes"].find({"userId": user_id, "resolved": False}).sort("attemptCount", -1).to_list(10),
            db["submissions"].find({"userId": user_id}).sort("createdAt", -1).to_list(30),
            db["assessmentattempts"].find({"userId": user_id, "status": "Evaluated"}).sort("createdAt", -1).to_list(10)
        )

        # 1. Check repeated unresolved mistakes
        if mistakes:
            top_m = mistakes[0]
            topic = top_m.get("topic", "Dynamic Programming")
            domain = top_m.get("domain", "Coding")
            attempts = top_m.get("attemptCount", 1)
            accuracy = max(20, round(100 / max(1, attempts + 1)))

            recovery_plan = [
                {"day": 1, "title": f"Core Foundations of {topic}", "duration": "25 min"},
                {"day": 2, "title": f"Pattern Recognition & Edge Cases in {topic}", "duration": "30 min"},
                {"day": 3, "title": f"Timed Practice & Verification for {topic}", "duration": "35 min"}
            ]

            return {
                "hasData": True,
                "primaryWeakness": {
                    "topic": topic,
                    "domain": domain,
                    "attempts": attempts,
                    "accuracy": accuracy,
                    "status": "Needs Recovery"
                },
                "recoveryPlan": recovery_plan,
                "practiceRoute": "/mistakes" if domain == "Coding" else "/arena",
                "mainBlocker": f"Unresolved weakness in {topic} ({attempts} failed attempts)"
            }

        # 2. Check weak topics from assessments
        for ass in assessments:
            weak_topics = ass.get("weakTopics", [])
            if weak_topics:
                topic = weak_topics[0]
                recovery_plan = [
                    {"day": 1, "title": f"{topic} Conceptual Fundamentals", "duration": "25 min"},
                    {"day": 2, "title": f"{topic} Diagnostic Exercises", "duration": "30 min"},
                    {"day": 3, "title": f"{topic} Mock Assessment Drill", "duration": "30 min"}
                ]
                return {
                    "hasData": True,
                    "primaryWeakness": {
                        "topic": topic,
                        "domain": "Assessment Diagnostic",
                        "attempts": 1,
                        "accuracy": round(ass.get("accuracy", 45)),
                        "status": "Weak"
                    },
                    "recoveryPlan": recovery_plan,
                    "practiceRoute": "/assessment",
                    "mainBlocker": f"Diagnostic performance indicated weakness in {topic}"
                }

        # 3. Check failed coding submissions
        failed_subs = [s for s in submissions if s.get("status") != "Accepted"]
        if failed_subs:
            recent_failed = failed_subs[0]
            prob = await db["questions"].find_one({"_id": to_object_id(recent_failed.get("problemId"))})
            topic = (prob.get("topics") or [prob.get("title", "DSA")])[0] if prob else "Algorithmic Implementation"
            return {
                "hasData": True,
                "primaryWeakness": {
                    "topic": topic,
                    "domain": "Coding",
                    "attempts": len(failed_subs),
                    "accuracy": 35,
                    "status": "Needs Practice"
                },
                "recoveryPlan": [
                    {"day": 1, "title": f"{topic} Core Patterns", "duration": "25 min"},
                    {"day": 2, "title": f"{topic} Edge Case Handling", "duration": "30 min"}
                ],
                "practiceRoute": "/arena",
                "mainBlocker": f"Unaccepted submissions in {topic}"
            }

        # Clean empty state when no weakness data exists
        return {
            "hasData": False,
            "primaryWeakness": None,
            "recoveryPlan": [
                {"day": 1, "title": "Diagnostic Baseline Session", "duration": "20 min"},
                {"day": 2, "title": "Core Skill Calibration", "duration": "25 min"}
            ],
            "practiceRoute": "/assessment",
            "mainBlocker": "Complete your first assessment to unlock personalized weakness recovery."
        }

    @classmethod
    async def get_personalized_daily_plan(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, submissions, interviews, assessments, mistakes = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}),
            db["submissions"].find({"userId": user_id}).to_list(30),
            db["interviewsessions"].find({"userId": user_id}).to_list(20),
            db["assessmentattempts"].find({"userId": user_id}).to_list(20),
            db["mistakes"].find({"userId": user_id, "resolved": False}).sort("attemptCount", -1).to_list(5)
        )

        career = (user.get("career") or {}) if user else {}
        target_role = career.get("targetRole") or user.get("targetRole") or "Software Engineer"
        target_companies = career.get("targetCompanies") or ["Google", "Amazon", "TCS"]
        skill_level = career.get("currentSkillLevel") or "Beginner"
        daily_hours = career.get("dailyHours") or 1
        preferred_lang = career.get("preferredLanguage") or "Python"
        first_priority = (user.get("learningPreferences", {}).get("interests") or ["Coding"])[0] if user else "Coding"
        baseline_completed = career.get("baselineCompleted", False)

        # 1. Determine Next Best Action via cross-module performance intelligence
        remediation_data = {}
        next_action = None
        try:
            remediation_data = await remediation_service.get_personalized_recommendations(user_id, limit=5)
            next_action = remediation_data.get("nextBestAction")
        except Exception as e:
            logger.warning(f"[DashboardService] Could not retrieve remediation recommendations: {e}")

        if next_action:
            priority_task = {
                "title": next_action.get("title", f"Remediate {next_action.get('skill', '')}"),
                "why": f"{next_action.get('diagnosis', '')}. Diagnostic Evidence: {next_action.get('evidence', '')}",
                "action": next_action.get("title") or f"Practice {next_action.get('skill', '')}",
                "estimated": "20 min",
                "path": next_action.get("practiceRoute") or "/learning",
                "domain": next_action.get("domain", "Remediation"),
                "progress": 0,
                "evidenceSnippet": next_action.get("evidence"),
                "isAvailable": next_action.get("isAvailable", True),
                "statusLabel": next_action.get("statusLabel"),
                "taskId": next_action.get("taskId"),
                "badge": f"{next_action.get('severity', 'HIGH')} PRIORITY REMEDIATION"
            }
        elif mistakes and mistakes[0].get("attemptCount", 0) >= 2:
            top_m = mistakes[0]
            priority_task = {
                "title": f"Review {top_m.get('topic')} Concept",
                "why": f"You encountered repeated errors in {top_m.get('topic')} ({top_m.get('attemptCount')} attempts). Targeted practice recommended.",
                "action": f"Retry and resolve {top_m.get('topic')} in Mistake Book",
                "estimated": "20 min",
                "path": "/mistakes",
                "domain": top_m.get("domain", "Mistakes"),
                "progress": 25,
                "evidenceSnippet": f"{top_m.get('attemptCount')} failed attempts in Mistake Book",
                "isAvailable": True,
                "badge": "HIGH-PRIORITY REMEDIATION"
            }
        elif not baseline_completed and not assessments:
            priority_task = {
                "title": "Initial Placement Diagnostic",
                "why": f"Calibrate your starting baseline for {target_role} across Aptitude, DSA, and CS Core.",
                "action": "Complete the 10-minute diagnostic assessment",
                "estimated": "15 min",
                "path": "/assessment",
                "domain": "Diagnostic",
                "progress": 0,
                "evidenceSnippet": "No baseline telemetry recorded yet.",
                "isAvailable": True,
                "badge": "ONBOARDING CALIBRATION"
            }
        elif first_priority == "Aptitude" and not any(a.get("category") == "Aptitude" for a in assessments):
            priority_task = {
                "title": "Quantitative & Logical Aptitude",
                "why": f"Selected as your first focus area for {target_companies[0] if target_companies else 'campus'} recruitment drives.",
                "action": "Complete 15 quantitative reasoning problems",
                "estimated": "25 min",
                "path": "/aptitude",
                "domain": "Aptitude",
                "progress": 0,
                "evidenceSnippet": f"Target company {target_companies[0]} screening requirement.",
                "isAvailable": True,
                "badge": "CAMPUS PLACEMENT FOCUS"
            }
        elif not submissions:
            priority_task = {
                "title": f"{preferred_lang} Algorithmic Foundations",
                "why": f"First coding session in {preferred_lang} to calibrate syntax and problem-solving speed for {target_role}.",
                "action": "Solve your first problem in Coding Arena",
                "estimated": "25 min",
                "path": "/arena",
                "domain": "Coding",
                "progress": 0,
                "evidenceSnippet": f"Initial DSA benchmark calibration in {preferred_lang}.",
                "isAvailable": True,
                "badge": "CODING FOUNDATIONS"
            }
        elif not interviews:
            priority_task = {
                "title": f"{target_role} Technical Mock",
                "why": "No interview performance data recorded yet. Measure communication and technical depth.",
                "action": "Complete a 15-minute AI Technical Simulation",
                "estimated": "20 min",
                "path": "/interview",
                "domain": "AI Interview",
                "progress": 0,
                "evidenceSnippet": "Zero mock interviews completed.",
                "isAvailable": True,
                "badge": "INTERVIEW CALIBRATION"
            }
        else:
            priority_task = {
                "title": "Two Pointers & Binary Search Practice",
                "why": f"High frequency recruitment pattern for {target_role} roles at {', '.join(target_companies[:2])}.",
                "action": "Solve 2 medium algorithmic challenges",
                "estimated": "30 min",
                "path": "/arena",
                "domain": "Coding",
                "progress": 50,
                "evidenceSnippet": "High-frequency target company recruitment pattern.",
                "isAvailable": True,
                "badge": "TARGET PATTERN"
            }

        # 2. Dynamic daily sequence tailored to daily_hours & preferences
        if daily_hours >= 3:
            sequence = [
                {"step": 1, "name": "CS Fundamentals", "task": "Review 1 OS or DBMS Core Topic", "estimated": "30 min", "completed": False, "path": "/learning"},
                {"step": 2, "name": "Coding Arena", "task": f"Solve 2 DSA problems in {preferred_lang}", "estimated": "60 min", "completed": len(submissions) > 0, "path": "/arena"},
                {"step": 3, "name": "Aptitude", "task": "Complete 15 quantitative problems", "estimated": "45 min", "completed": len(assessments) > 0, "path": "/aptitude"},
                {"step": 4, "name": "AI Mock Interview", "task": f"15-min Technical Mock for {target_role}", "estimated": "30 min", "completed": len(interviews) > 0, "path": "/interview"},
                {"step": 5, "name": "Review Mistakes", "task": "Verify unresolved mistakes in Mistake Book", "estimated": "15 min", "completed": len(mistakes) == 0, "path": "/mistakes"}
            ]
        elif daily_hours == 2:
            sequence = [
                {"step": 1, "name": "Concept Learning", "task": f"Study 1 high-yield pattern for {target_role}", "estimated": "25 min", "completed": False, "path": "/learning"},
                {"step": 2, "name": "Coding Arena", "task": f"Solve 1-2 DSA problems in {preferred_lang}", "estimated": "45 min", "completed": len(submissions) > 0, "path": "/arena"},
                {"step": 3, "name": "Aptitude / Core", "task": "Practice 10 quantitative or CS questions", "estimated": "30 min", "completed": len(assessments) > 0, "path": "/aptitude"},
                {"step": 4, "name": "Review Mistakes", "task": "Review and resolve conceptual errors", "estimated": "20 min", "completed": len(mistakes) == 0, "path": "/mistakes"}
            ]
        else: # 1 hour default
            sequence = [
                {"step": 1, "name": "Daily Priority", "task": priority_task.get("action", "Complete core practice"), "estimated": "25 min", "completed": False, "path": priority_task.get("path", "/arena")},
                {"step": 2, "name": "Targeted Practice", "task": f"Solve 1 problem in {first_priority}", "estimated": "25 min", "completed": False, "path": "/arena" if first_priority == "Coding" else "/aptitude"},
                {"step": 3, "name": "Quick Review", "task": "Review daily takeaways & mistakes", "estimated": "10 min", "completed": False, "path": "/mistakes"}
            ]

        from services_py.recommendation_engine import RecommendationEngine
        daily_triad = await RecommendationEngine.get_daily_triad(user_id)
        explainable_recs = await RecommendationEngine.get_recommendations(user_id, limit=4)

        return {
            "priorityTask": priority_task,
            "tasks": [priority_task],
            "sequence": sequence,
            "dailyTriad": daily_triad,
            "explainableRecommendations": explainable_recs,
            "targetRole": target_role,
            "dailyHours": daily_hours,
            "preferredLanguage": preferred_lang,
            "firstPriority": first_priority,
            "weakestCodingTopic": mistakes[0].get("topic") if mistakes else None,
            "remediationPlan": remediation_data.get("recommendations", [])
        }

    @classmethod
    async def get_ai_recommendation(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, submissions_count, interviews_count, assessment_attempts, mistakes = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}),
            db["submissions"].count_documents({"userId": user_id, "status": "Accepted"}),
            db["interviewsessions"].count_documents({"userId": user_id}),
            db["assessmentattempts"].find({"userId": user_id}).sort("createdAt", -1).limit(5).to_list(5),
            db["mistakes"].find({"userId": user_id, "resolved": False}).sort("attemptCount", -1).limit(3).to_list(3)
        )

        career = (user.get("career") or {}) if user else {}
        target_role = career.get("targetRole") or "Software Engineer"
        target_companies = career.get("targetCompanies") or ["Tech Companies"]
        skill_level = career.get("currentSkillLevel") or "Beginner"
        preferred_lang = career.get("preferredLanguage") or "Python"
        daily_hours = career.get("dailyHours") or 1
        baseline_score = career.get("baselineScore")

        weak_topic = mistakes[0].get("topic") if mistakes else None
        if not weak_topic and assessment_attempts:
            for a in assessment_attempts:
                if a.get("weakTopics"):
                    weak_topic = a["weakTopics"][0]
                    break

        # Check if new user
        is_new_user = (submissions_count == 0 and interviews_count == 0 and len(assessment_attempts) == 0)

        # Fallback recommendation
        if weak_topic:
            rec_text = f"Focus on {weak_topic} recovery to address recurring errors and gain up to +8 points in placement readiness."
            action_route = "/mistakes" if mistakes else "/arena"
        elif is_new_user:
            rec_text = f"Complete your initial skill assessment to calibrate your personalized preparation trajectory for {target_role}."
            action_route = "/assessment"
        else:
            rec_text = f"Maintain coding consistency in {preferred_lang} by tackling medium-difficulty problems targeting {target_companies[0]} benchmarks."
            action_route = "/arena"

        # Ask Gemini for intelligent reasoning using real available context
        try:
            prompt = f"""You are the AI Placement Advisor for InterviewPilot AI.
Analyze this candidate's authentic profile and activity:
- Target Role: {target_role}
- Target Companies: {', '.join(target_companies[:3])}
- Declared Level: {skill_level}
- Preferred Language: {preferred_lang}
- Daily Study Target: {daily_hours} hours
- Baseline Assessment Score: {baseline_score if baseline_score is not None else 'Not taken yet'}
- Coding Problems Accepted: {submissions_count}
- Mock Interviews Completed: {interviews_count}
- Identified Weak Topic: {weak_topic or 'None recorded yet'}
- New User: {is_new_user}

Instruction:
Answer: What should this user focus on next, and why?
Do NOT fabricate test scores or numbers that are not listed above.
If the candidate is new or lacks data, advise them directly to complete diagnostic calibration.
Return ONLY valid JSON:
{{
  "recommendation": "1-2 impactful sentences stating exact next focus and why.",
  "actionLabel": "START NOW",
  "actionRoute": "{action_route}"
}}"""
            gemini_res = await ai_provider.generate_json(prompt)
            data = gemini_res.get("data", {})
            if data.get("recommendation"):
                rec_text = data["recommendation"]
                if data.get("actionRoute"):
                    action_route = data["actionRoute"]
        except Exception:
            pass

        return {
            "recommendation": rec_text,
            "actionLabel": "START NOW",
            "actionRoute": action_route,
            "targetRole": target_role,
            "weakTopic": weak_topic
        }

class DashboardService:
    @classmethod
    async def get_global_dashboard(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, submissions_count, recent_interviews, report, aptitude_summary, remediation_summary, resolved_mistakes, active_mistakes = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}),
            db["submissions"].count_documents({"userId": user_id, "status": "Accepted"}),
            db["interviewsessions"].find({"userId": user_id}).sort("createdAt", -1).limit(5).to_list(5),
            IntelligenceService.get_readiness_report(user_id),
            db["assessmentattempts"].find({"userId": user_id}).limit(10).to_list(10),
            remediation_service.get_user_remediation_summary(user_id),
            db["mistakes"].count_documents({"userId": user_id, "resolved": True}),
            db["mistakes"].count_documents({"userId": user_id, "resolved": False})
        )

        from services_py.learning_service import LearningService
        from services_py.learning_paths_catalog import get_merged_curriculum_topics
        from services_py.full_domain_catalog import SQL_LESSONS
        total_topics_count = len(get_merged_curriculum_topics(LearningService.CURRICULUM_TOPICS))
        completed_docs = await db["learningprogresses"].find({"user": user_oid, "status": "completed"}).to_list(200) if user_oid else []
        completed_topic_ids = {d.get("topicId") for d in completed_docs if d.get("topicId")}
        completed_lessons_count = len(completed_docs)
        sql_completed_count = sum(1 for s in SQL_LESSONS if s["topicId"] in completed_topic_ids)
        last_visited = user.get("lastVisitedLearning") if isinstance(user, dict) else None
        enrolled_courses = list(user.get("enrolledCourses") or []) if isinstance(user, dict) else []
        company_progresses = await db["companyprogresses"].find({"userId": user_id}).to_list(10)

        achievements: List[Dict[str, str]] = []
        if completed_lessons_count > 0:
            achievements.append({"title": f"Completed {completed_lessons_count} Learning Lesson(s)", "category": "Learn"})
        if submissions_count > 0:
            achievements.append({"title": f"Solved {submissions_count} Coding Challenge(s)", "category": "Practise"})
        if resolved_mistakes > 0:
            achievements.append({"title": f"Resolved {resolved_mistakes} Mistake(s) via Verification", "category": "Improve"})
        if user and user.get("resumeData"):
            achievements.append({"title": "Uploaded & Extracted Structured Resume", "category": "Resume"})

        return {
            "profile": serialize_doc(user),
            "placementReadinessScore": report.get("overallReadiness", 0),
            "codingStats": {
                "problemsSolved": submissions_count
            },
            "learningStats": {
                "completedTopics": completed_lessons_count,
                "totalTopics": total_topics_count,
                "sqlCourse": {
                    "courseId": "sql-complete",
                    "title": "SQL Complete Mastery (10 Levels)",
                    "completed": sql_completed_count,
                    "total": len(SQL_LESSONS),
                    "percentage": round((sql_completed_count / max(1, len(SQL_LESSONS))) * 100),
                },
                "lastVisitedLearning": last_visited,
                "enrolledCourses": enrolled_courses,
            },
            "aptitudeStats": {
                "accuracy": 0 if not aptitude_summary else round(sum(a.get("score") or a.get("overallScore") or 0 for a in aptitude_summary) / len(aptitude_summary)),
                "questionsSolved": len(aptitude_summary)
            },
            "recentInterviews": serialize_doc(recent_interviews),
            "readinessReport": report,
            "companyProgresses": serialize_doc(company_progresses),
            "recentAchievements": achievements,
            "remediationProgress": {
                "totalTasks": remediation_summary.get("totalTasks", 0),
                "completedTasks": remediation_summary.get("completedTasks", 0),
                "completionPercentage": remediation_summary.get("overallCompletionPercentage", 0.0)
            },
            "improvementTracking": {
                "resolvedMistakes": resolved_mistakes,
                "activeMistakes": active_mistakes,
                "accuracyDelta": min(25, resolved_mistakes * 5)
            }
        }

    @classmethod
    async def get_return_summary(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, daily_plan, report = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}),
            IntelligenceService.get_personalized_daily_plan(user_id),
            IntelligenceService.get_readiness_report(user_id)
        )

        first_name = (user.get("name", "").split()[0] if user and user.get("name") else "Candidate")
        hour = datetime.now().hour
        time_greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        greeting = f"{time_greeting}, {first_name} 👋"

        readiness_score = report.get("overallReadiness", 0)
        has_activity = report.get("hasActivity", False)

        items = [
            {
                "id": "priority",
                "icon": "target",
                "label": "Today's Priority",
                "text": daily_plan.get("priorityTask", {}).get("action", "Complete your initial practice challenge.")
            },
            {
                "id": "progress",
                "icon": "trending",
                "label": "Progress",
                "text": f"Readiness score evaluated at {readiness_score}%." if has_activity else "Baseline diagnostic needed to unlock trajectory."
            },
            {
                "id": "focus",
                "icon": "alert",
                "label": "Focus Area",
                "text": f"Focus on {daily_plan.get('weakestCodingTopic')} recovery." if daily_plan.get("weakestCodingTopic") else f"Focus on {daily_plan.get('firstPriority', 'Coding')} foundations."
            }
        ]

        return {
            "greeting": greeting,
            "headline": "Here's what matters today.",
            "items": items,
            "actionLabel": "Start Today's Plan",
            "actionRoute": daily_plan.get("priorityTask", {}).get("path", "/arena"),
            "whileYouWereAway": {"show": False, "bulletPoints": []}
        }

    @classmethod
    def _user_id_filter(cls, user_id: str) -> Dict[str, Any]:
        uid_values: List[Any] = [str(user_id)]
        user_oid = to_object_id(user_id)
        if user_oid is not None:
            uid_values.append(user_oid)
        return {"userId": {"$in": uid_values}}

    @classmethod
    async def get_user_result_insights(cls, user_id: str) -> Dict[str, Any]:
        """
        Compute user-specific interview & assessment insights strictly from stored
        user-scoped interviewsessions, results, and assessmentattempts records.
        Deduplicates overlapping interviewsessions/results by sessionId/_id and
        never treats self-reported profile skills as verified achievements.
        """
        db = get_database()
        user_filter = cls._user_id_filter(user_id)

        interviews, results, assessments = await asyncio.gather(
            db["interviewsessions"].find(user_filter).to_list(200),
            db["results"].find(user_filter).to_list(200),
            db["assessmentattempts"].find(user_filter).to_list(200),
        )

        completed_statuses = {"completed", "evaluated", "finished", "submitted"}
        merged_interviews: Dict[str, Dict[str, Any]] = {}

        for doc in interviews:
            key = str(doc.get("sessionId") or doc.get("_id"))
            status_val = str(doc.get("status") or "").strip().lower()
            is_done = status_val in completed_statuses or doc.get("completedAt") is not None
            raw_score = doc.get("overallScore") if doc.get("overallScore") is not None else doc.get("score")
            label = doc.get("interviewMode") or doc.get("role") or "Mock Interview"
            merged_interviews[key] = {
                "completed": is_done,
                "score": float(raw_score) if isinstance(raw_score, (int, float)) else None,
                "label": str(label),
            }

        for doc in results:
            key = str(doc.get("sessionId") or doc.get("interviewSessionId") or doc.get("_id"))
            raw_score = doc.get("overallScore") if doc.get("overallScore") is not None else doc.get("score")
            label = doc.get("interviewMode") or doc.get("role") or doc.get("topic") or "Interview Evaluation"
            prev = merged_interviews.get(key)
            merged_interviews[key] = {
                "completed": prev["completed"] if prev is not None else True,
                "score": float(raw_score) if isinstance(raw_score, (int, float)) else (prev.get("score") if prev else None),
                "label": str(label or (prev.get("label") if prev else None) or "Interview Evaluation"),
                "categoryScores": doc.get("categoryScores") if isinstance(doc.get("categoryScores"), dict) else (prev.get("categoryScores") if prev else None),
            }

        unique_assessments = 0
        completed_assessments = 0
        assessment_signals: List[Dict[str, Any]] = []
        for doc in assessments:
            sess_ref = doc.get("sessionId") or doc.get("interviewSessionId")
            if sess_ref is not None and str(sess_ref) in merged_interviews:
                continue
            unique_assessments += 1
            status_val = str(doc.get("status") or "").strip().lower()
            is_done = status_val in completed_statuses or doc.get("completedAt") is not None
            if is_done:
                completed_assessments += 1
                raw_score = doc.get("percentage") if doc.get("percentage") is not None else doc.get("score")
                label = doc.get("domain") or doc.get("topic") or doc.get("title") or "Assessment"
                assessment_signals.append({
                    "score": float(raw_score) if isinstance(raw_score, (int, float)) else None,
                    "label": str(label),
                })

        total_started = len(merged_interviews) + unique_assessments
        completed_count = sum(1 for item in merged_interviews.values() if item["completed"]) + completed_assessments
        completion_pct = round((completed_count / total_started) * 100) if total_started > 0 else 0

        if total_started == 0:
            return {
                "hasData": False,
                "insufficientData": False,
                "strengths": [],
                "growthAreas": [],
                "completionRate": "0%",
                "completionRatePct": 0,
                "totalStarted": 0,
                "completedCount": 0,
                "emptyStateMessage": "Complete mock interviews or assessments to unlock personalized performance insights.",
            }

        if completed_count < 2:
            return {
                "hasData": False,
                "insufficientData": True,
                "strengths": [],
                "growthAreas": [],
                "completionRate": f"{completion_pct}%",
                "completionRatePct": completion_pct,
                "totalStarted": total_started,
                "completedCount": completed_count,
                "emptyStateMessage": f"Complete at least 2 interviews or assessments ({completed_count}/2 completed) to unlock verified strengths and growth areas.",
            }

        # Aggregate verified topic/dimension scores strictly from completed records
        bucket_scores: Dict[str, List[float]] = {}
        for item in merged_interviews.values():
            if not item["completed"]:
                continue
            cat_scores = item.get("categoryScores")
            if isinstance(cat_scores, dict) and cat_scores:
                for k, v in cat_scores.items():
                    if isinstance(v, (int, float)):
                        bucket_scores.setdefault(str(k), []).append(float(v))
            elif item.get("score") is not None:
                bucket_scores.setdefault(item["label"], []).append(float(item["score"]))

        for sig in assessment_signals:
            if sig.get("score") is not None:
                bucket_scores.setdefault(sig["label"], []).append(float(sig["score"]))

        averages = [
            (name, round(sum(vals) / len(vals)))
            for name, vals in bucket_scores.items()
            if vals
        ]
        averages.sort(key=lambda x: x[1], reverse=True)

        strengths = [f"{name} ({avg}% avg)" for name, avg in averages if avg >= 70][:3]
        growth_areas = [f"{name} ({avg}% avg — target >= 70%)" for name, avg in reversed(averages) if avg < 70][:3]

        if not strengths and not growth_areas and completed_count >= 2:
            strengths = [f"Completed {completed_count} verified evaluation(s)"]

        return {
            "hasData": True,
            "insufficientData": False,
            "strengths": strengths,
            "growthAreas": growth_areas,
            "completionRate": f"{completion_pct}%",
            "completionRatePct": completion_pct,
            "totalStarted": total_started,
            "completedCount": completed_count,
            "emptyStateMessage": None,
        }

    @classmethod
    async def get_adaptive_difficulty_stats(cls, user_id: str, domain: str = "all") -> Dict[str, Any]:
        """
        Compute per-tier (Easy, Medium, Hard) attempts and accuracy strictly from
        authenticated user's real coding submissions and resolved problem difficulty.
        Excludes submissions with unknown/unresolved difficulty from tier denominators.
        """
        db = get_database()
        user_filter = cls._user_id_filter(user_id)

        submissions, weakness = await asyncio.gather(
            db["submissions"].find(user_filter).to_list(500),
            IntelligenceService.get_weakness_analysis(user_id),
        )

        # Resolve problem metadata for submissions that omit embedded difficulty/domain
        raw_pids = [sub.get("problemId") for sub in submissions if sub.get("problemId") is not None]
        oid_pids = [oid for pid in raw_pids if (oid := to_object_id(str(pid))) is not None]
        str_pids = list({str(pid) for pid in raw_pids})

        problem_map: Dict[str, Dict[str, Any]] = {}
        if oid_pids or str_pids:
            or_clauses: List[Dict[str, Any]] = []
            if oid_pids:
                or_clauses.append({"_id": {"$in": oid_pids}})
            if str_pids:
                or_clauses.append({"slug": {"$in": str_pids}})
            query = {"$or": or_clauses} if len(or_clauses) > 1 else or_clauses[0]
            q_docs, p_docs = await asyncio.gather(
                db["questions"].find(query).to_list(500),
                db["problems"].find(query).to_list(500),
            )
            for pdoc in p_docs + q_docs:
                problem_map[str(pdoc["_id"])] = pdoc
                if pdoc.get("slug"):
                    problem_map[str(pdoc["slug"])] = pdoc

        domain_norm = (domain or "all").strip().lower()
        tier_counts = {
            "Easy": {"attempts": 0, "accepted": 0},
            "Medium": {"attempts": 0, "accepted": 0},
            "Hard": {"attempts": 0, "accepted": 0},
        }
        diff_aliases = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}

        for sub in submissions:
            prob = problem_map.get(str(sub.get("problemId") or ""), {})
            if domain_norm not in ("", "all"):
                sub_domains = [
                    str(sub.get("domain") or "").lower(),
                    str(sub.get("pattern") or "").lower(),
                    str(prob.get("domain") or "").lower(),
                    str(prob.get("pattern") or "").lower(),
                    str(prob.get("category") or "").lower(),
                    *[str(t).lower() for t in (prob.get("tags") or [])],
                ]
                if not any(domain_norm in d for d in sub_domains if d):
                    continue

            raw_diff = sub.get("difficulty") or prob.get("difficulty")
            norm_diff = diff_aliases.get(str(raw_diff or "").strip().lower())
            if not norm_diff:
                continue

            tier_counts[norm_diff]["attempts"] += 1
            if str(sub.get("status") or "").strip().lower() == "accepted":
                tier_counts[norm_diff]["accepted"] += 1

        tiers: Dict[str, Dict[str, int]] = {}
        total_attempts = 0
        for tier_name, counts in tier_counts.items():
            att = counts["attempts"]
            acc = round((counts["accepted"] / att) * 100) if att > 0 else 0
            tiers[tier_name] = {"attempts": att, "accuracy": acc}
            total_attempts += att

        if total_attempts == 0:
            recommended = "Easy"
            explanation = "No verified coding submissions recorded yet. Start with Easy challenges to calibrate your adaptive path."
        elif tiers["Hard"]["attempts"] >= 2 and tiers["Hard"]["accuracy"] >= 60:
            recommended = "Hard"
            explanation = f"Strong Hard-tier performance ({tiers['Hard']['accuracy']}% accuracy across {tiers['Hard']['attempts']} attempts)."
        elif tiers["Medium"]["attempts"] >= 2 and tiers["Medium"]["accuracy"] >= 65:
            recommended = "Hard"
            explanation = f"Consistent Medium-tier mastery ({tiers['Medium']['accuracy']}% accuracy); ready to step up to Hard challenges."
        elif weakness.get("hasData") and (weakness.get("primaryWeakness") or {}).get("accuracy", 100) < 40:
            recommended = "Easy"
            explanation = "Calibrated to Easy to reinforce fundamentals in your weakest practice area."
        elif tiers["Easy"]["attempts"] >= 2 and tiers["Easy"]["accuracy"] >= 70:
            recommended = "Medium"
            explanation = f"Solid Easy-tier accuracy ({tiers['Easy']['accuracy']}%); calibrated to Medium challenges."
        elif tiers["Medium"]["attempts"] > 0 and tiers["Medium"]["accuracy"] < 45:
            recommended = "Easy"
            explanation = f"Medium-tier accuracy is {tiers['Medium']['accuracy']}%; reinforcing Easy-tier foundations first."
        else:
            recommended = "Easy" if tiers["Easy"]["attempts"] == 0 and tiers["Medium"]["attempts"] == 0 else "Medium"
            explanation = f"Calibrated from {total_attempts} verified coding submission(s)."

        return {
            "hasData": total_attempts > 0,
            "totalAttempts": total_attempts,
            "recommendedDifficulty": recommended,
            "explanation": explanation,
            "tiers": tiers,
        }

dashboard_service = DashboardService()
intelligence_service = IntelligenceService()
