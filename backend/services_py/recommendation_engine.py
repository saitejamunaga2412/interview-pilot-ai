"""
Centralized Explainable Recommendation Engine for InterviewPilot AI.

Unifies candidate signals across:
- Target role, confirmed skills & target companies (users.career)
- Learning history (learningprogresses) — excludes already completed lessons
- Assessment diagnostics & weak topics (assessmentattempts)
- Coding submissions (submissions)
- Mistake Book unresolved ledger (mistakes)
- Resume extraction & ATS gaps / inferred skills (users.resumeData, resumeanalyses)

Outputs explainable, prioritized recommendations with zero fabricated metrics.
"""
import asyncio
from typing import Any, Dict, List, Optional
from core.database import get_database, to_object_id
from services_py.learning_service import LearningService
from services_py.learning_paths_catalog import resolve_topic_slug, match_topics_for_keywords


class RecommendationEngine:
    @classmethod
    async def gather_student_signals(cls, user_id: str) -> Dict[str, Any]:
        db = get_database()
        user_oid = to_object_id(user_id)

        user, submissions, assessments, progress, mistakes, ats_latest, interviews = await asyncio.gather(
            db["users"].find_one({"_id": user_oid}) if user_oid else asyncio.sleep(0, result=None),
            db["submissions"].find({"userId": user_id}).sort("createdAt", -1).to_list(30),
            db["assessmentattempts"].find({"userId": user_id}).sort("createdAt", -1).to_list(20),
            db["learningprogresses"].find({"user": user_oid}).to_list(50) if user_oid else asyncio.sleep(0, result=[]),
            db["mistakes"].find({"userId": user_id, "resolved": False}).sort("attemptCount", -1).to_list(20),
            db["resumeanalyses"].find_one({"userId": user_id}, sort=[("createdAt", -1)]),
            db["interviewsessions"].find({"userId": user_id}).sort("createdAt", -1).to_list(10),
        )

        career = (user.get("career") or {}) if isinstance(user, dict) else {}
        resume_data = (user.get("resumeData") or {}) if isinstance(user, dict) else {}

        completed_topics = {
            p.get("topicId") for p in (progress or [])
            if p.get("status") == "completed" and p.get("topicId")
        }

        profile_skills = [
            s.get("name") if isinstance(s, dict) else str(s)
            for s in (career.get("skills") or [])
            if (isinstance(s, dict) and s.get("name")) or isinstance(s, str)
        ]

        return {
            "user": user or {},
            "career": career,
            "targetRole": career.get("targetRole") or resume_data.get("targetRole") or "Software Engineer",
            "targetCompanies": career.get("targetCompanies") or [],
            "confirmedSkills": list(dict.fromkeys((resume_data.get("skills") or []) + profile_skills)),
            "inferredSkills": resume_data.get("inferredSkills") or [],
            "resumeData": resume_data,
            "atsLatest": ats_latest or {},
            "submissions": submissions or [],
            "assessments": assessments or [],
            "completedTopics": completed_topics,
            "mistakes": mistakes or [],
            "interviews": interviews or [],
        }

    @classmethod
    def _build_recommendations_from_signals(
        cls,
        signals: Dict[str, Any],
        context: Optional[str] = None,
        topic: Optional[str] = None,
        company_skills: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        recs: List[Dict[str, Any]] = []
        completed = signals["completedTopics"]
        mistakes = signals["mistakes"]
        assessments = signals["assessments"]
        submissions = signals["submissions"]
        resume_data = signals["resumeData"]
        ats = signals["atsLatest"]
        interviews = signals["interviews"]
        target_role = signals["targetRole"]
        target_companies = signals["targetCompanies"]
        inferred = signals["inferredSkills"]

        # 1. Mistake Book unresolved concepts -> Revise Lesson + Retry Practice
        for idx, m in enumerate(mistakes[:3]):
            m_topic = m.get("topic") or "DSA Fundamentals"
            slug = resolve_topic_slug(m_topic)
            attempts = m.get("attemptCount", 1)
            domain = m.get("domain", "Coding")
            recs.append({
                "id": f"rec-mistake-{idx}",
                "type": "revise",
                "domain": domain,
                "title": f"Revise {m_topic} to resolve {attempts} mistake(s)",
                "why": f"You recorded {attempts} unresolved error(s) in {m_topic} ({domain}).",
                "addresses": f"Weakness: {m_topic}",
                "expectedOutcome": "Understand the root concept and verify resolution via reassessment.",
                "actionLabel": "Study Related Lesson",
                "route": f"/learning/{slug}?fromMistake={m.get('_id', '')}",
                "secondaryRoute": "/mistakes",
                "secondaryLabel": "Open Mistake Book",
                "priority": 100 - idx * 5,
                "estimatedMinutes": 20,
                "sourceModule": "mistake_book",
                "isFallback": False,
            })

        # 2. Assessment Weak Topics -> Targeted Learning Path Topic + Re-Assessment
        weak_ass_topics: List[str] = []
        for ass in assessments[:5]:
            for wt in (ass.get("weakTopics") or []):
                if wt and wt not in weak_ass_topics:
                    weak_ass_topics.append(wt)
        for idx, wt in enumerate(weak_ass_topics[:2]):
            slug = resolve_topic_slug(wt)
            if slug not in completed:
                recs.append({
                    "id": f"rec-assess-weak-{idx}",
                    "type": "learn",
                    "domain": "Assessment Gap",
                    "title": f"Strengthen {wt} from recent diagnostic",
                    "why": f"Your recent assessment flagged {wt} as a weak topic for {target_role}.",
                    "addresses": f"Assessment gap: {wt}",
                    "expectedOutcome": "Close conceptual gaps and raise follow-up test accuracy.",
                    "actionLabel": "Open Lesson",
                    "route": f"/learning/{slug}",
                    "priority": 92 - idx * 4,
                    "estimatedMinutes": 25,
                    "sourceModule": "assessments",
                    "isFallback": False,
                })

        # 3. Coding Submission Failures / Low Volume
        failed_subs = [s for s in submissions if s.get("status") != "Accepted"]
        accepted_subs = [s for s in submissions if s.get("status") == "Accepted"]
        if failed_subs:
            recs.append({
                "id": "rec-coding-retry",
                "type": "solve_coding",
                "domain": "Coding",
                "title": "Resolve recent unaccepted coding submission",
                "why": f"You have {len(failed_subs)} unaccepted submission(s) in Coding Arena.",
                "addresses": "Coding accuracy & edge cases",
                "expectedOutcome": "Turn failed test cases into accepted solutions.",
                "actionLabel": "Open Coding Arena",
                "route": "/arena",
                "priority": 88,
                "estimatedMinutes": 25,
                "sourceModule": "coding_arena",
                "isFallback": False,
            })
        elif len(accepted_subs) < 3:
            recs.append({
                "id": "rec-coding-volume",
                "type": "solve_coding",
                "domain": "Coding",
                "title": f"Solve DSA practice challenges for {target_role}",
                "why": f"Only {len(accepted_subs)} accepted problem(s) logged so far.",
                "addresses": "DSA coding readiness",
                "expectedOutcome": "Build problem-solving speed and test-case reliability.",
                "actionLabel": "Practise in Arena",
                "route": "/arena",
                "priority": 74,
                "estimatedMinutes": 30,
                "sourceModule": "coding_arena",
                "isFallback": False,
            })

        # 4. Resume Gaps & Unverified Skills -> Learning Hub + Guided Improvement
        if not resume_data:
            recs.append({
                "id": "rec-resume-upload",
                "type": "improve_resume",
                "domain": "Resume Intelligence",
                "title": "Upload and verify your resume",
                "why": "No parsed resume exists yet to compute skill evidence or ATS alignment.",
                "addresses": "Missing resume readiness data",
                "expectedOutcome": "Extract categorized skills and identify role-specific gaps.",
                "actionLabel": "Upload Resume",
                "route": "/resume",
                "priority": 84,
                "estimatedMinutes": 10,
                "sourceModule": "resume",
                "isFallback": False,
            })
        else:
            missing_kws = (
                ats.get("missingKeywords")
                or (ats.get("keywordAnalysis") or {}).get("missing")
                or []
            )
            skill_gaps = [item.get("skill") for item in inferred if item.get("skill")] + list(missing_kws)
            matched_lessons = match_topics_for_keywords(skill_gaps, LearningService.CURRICULUM_TOPICS, completed, limit=2)
            for idx, ml in enumerate(matched_lessons):
                recs.append({
                    "id": f"rec-resume-learn-{idx}",
                    "type": "learn",
                    "domain": "Resume Skill Gap",
                    "title": f"Learn {ml['title']} ({ml['matchedKeyword']})",
                    "why": f"'{ml['matchedKeyword']}' appeared as an ATS gap or unverified skill for {target_role}.",
                    "addresses": f"Resume gap: {ml['matchedKeyword']}",
                    "expectedOutcome": "Build verified competence before adding or confirming skills on your resume.",
                    "actionLabel": "Study Topic",
                    "route": ml["route"],
                    "priority": 82 - idx * 3,
                    "estimatedMinutes": 30,
                    "sourceModule": "resume",
                    "isFallback": False,
                })
            recs.append({
                "id": "rec-resume-improve",
                "type": "improve_resume",
                "domain": "Resume Intelligence",
                "title": "Review guided resume improvements",
                "why": "Keep your original resume v1 safe while refining project bullets and profile skills.",
                "addresses": "Resume clarity & ATS alignment",
                "expectedOutcome": "Versioned, evidence-backed resume ready for PDF/DOCX export.",
                "actionLabel": "Improve Resume",
                "route": "/resume",
                "priority": 68,
                "estimatedMinutes": 15,
                "sourceModule": "resume",
                "isFallback": False,
            })

        # 5. Company Preparation Alignment
        comp_keywords = list(company_skills or [])
        if comp_keywords:
            comp_lessons = match_topics_for_keywords(comp_keywords, LearningService.CURRICULUM_TOPICS, completed, limit=2)
            for idx, cl in enumerate(comp_lessons):
                recs.append({
                    "id": f"rec-company-{idx}",
                    "type": "company_prep",
                    "domain": "Company Prep",
                    "title": f"Prepare {cl['title']} for target hiring rounds",
                    "why": f"Matches required company skill '{cl['matchedKeyword']}' not yet completed in Learning Hub.",
                    "addresses": f"Company requirement: {cl['matchedKeyword']}",
                    "expectedOutcome": "Complete concept lesson before taking the company mock pattern.",
                    "actionLabel": "Open Lesson",
                    "route": cl["route"],
                    "priority": 85 - idx * 3,
                    "estimatedMinutes": 30,
                    "sourceModule": "company",
                    "isFallback": False,
                })
        elif target_companies:
            comp_name = target_companies[0]
            recs.append({
                "id": "rec-company-roadmap",
                "type": "company_prep",
                "domain": "Company Prep",
                "title": f"Follow {comp_name} preparation roadmap",
                "why": f"{comp_name} is listed in your placement target profile.",
                "addresses": f"Target company readiness ({comp_name})",
                "expectedOutcome": "Align DSA, aptitude, and interview drills with company exam patterns.",
                "actionLabel": "Open Company Prep",
                "route": f"/company/{comp_name}",
                "priority": 65,
                "estimatedMinutes": 20,
                "sourceModule": "company",
                "isFallback": False,
            })

        # 6. Topic / Context Specific Request (e.g. from TopicDetails or PracticeHub)
        if topic:
            slug = resolve_topic_slug(topic)
            if slug not in completed:
                recs.append({
                    "id": "rec-context-topic",
                    "type": "learn",
                    "domain": "Learning Hub",
                    "title": f"Complete lesson on {topic}",
                    "why": "Directly strengthens your active study topic before attempting timed tests.",
                    "addresses": f"Topic mastery: {topic}",
                    "expectedOutcome": "Pass the topic quiz and unlock the next lesson.",
                    "actionLabel": "Open Lesson",
                    "route": f"/learning/{slug}",
                    "priority": 90,
                    "estimatedMinutes": 30,
                    "sourceModule": "learning",
                    "isFallback": False,
                })

        # 6b. Resume Last Visited Lesson or Incomplete SQL Course
        last_visited = (signals.get("user") or {}).get("lastVisitedLearning")
        if isinstance(last_visited, dict) and last_visited.get("topicId"):
            lv_id = last_visited["topicId"]
            if lv_id not in completed:
                lv_title = last_visited.get("title") or lv_id
                recs.append({
                    "id": "rec-resume-lesson",
                    "type": "learn",
                    "domain": "Full-Domain Learning",
                    "title": f"Continue lesson: {lv_title}",
                    "why": "You started this lesson recently and have not yet completed its mastery check.",
                    "addresses": f"Course continuity: {lv_title}",
                    "expectedOutcome": "Complete the remaining examples, interactive check, and quiz.",
                    "actionLabel": "Continue Lesson",
                    "route": f"/learning/{lv_id}",
                    "priority": 92,
                    "estimatedMinutes": 20,
                    "sourceModule": "learning",
                    "isFallback": False,
                })

        # 7. Mock Interview & Assessment Baseline
        if not assessments:
            recs.append({
                "id": "rec-assessment-baseline",
                "type": "assessment",
                "domain": "Assessments",
                "title": "Complete Initial Placement Diagnostic",
                "why": "No assessment attempts recorded yet to calibrate your strengths and weak topics.",
                "addresses": "Diagnostic baseline",
                "expectedOutcome": "Identify top 3 strengths and weak areas accurately.",
                "actionLabel": "Take Assessment",
                "route": "/assessment",
                "priority": 78,
                "estimatedMinutes": 15,
                "sourceModule": "assessments",
                "isFallback": True,
            })
        if not interviews:
            recs.append({
                "id": "rec-interview-baseline",
                "type": "interview",
                "domain": "Mock Interview",
                "title": f"Try an AI Mock Interview for {target_role}",
                "why": "No mock interviews logged yet; verbalizing tradeoffs helps catch communication gaps.",
                "addresses": "Interview readiness",
                "expectedOutcome": "Receive structured technical and STAR behavioral feedback.",
                "actionLabel": "Start Mock Interview",
                "route": "/interview",
                "priority": 60,
                "estimatedMinutes": 20,
                "sourceModule": "interview",
                "isFallback": True,
            })

        # Context filtering
        if context == "practice":
            recs.sort(key=lambda r: (r["type"] in ("solve_coding", "aptitude", "revise"), r["priority"]), reverse=True)
        elif context == "resume":
            recs.sort(key=lambda r: (r["sourceModule"] == "resume" or r["domain"] == "Resume Skill Gap", r["priority"]), reverse=True)
        elif context == "company":
            recs.sort(key=lambda r: (r["sourceModule"] == "company", r["priority"]), reverse=True)
        else:
            recs.sort(key=lambda r: r["priority"], reverse=True)

        # Deduplicate by route+title
        seen = set()
        unique_recs: List[Dict[str, Any]] = []
        for r in recs:
            key = (r["route"], r["title"])
            if key in seen:
                continue
            seen.add(key)
            unique_recs.append(r)

        # Guarantee clean fallback if user finished everything
        if not unique_recs:
            unique_recs.append({
                "id": "rec-fallback-aptitude",
                "type": "aptitude",
                "domain": "Aptitude & Reasoning",
                "title": "Practice Timed Aptitude & Reasoning Drills",
                "why": f"Keep quantitative speed sharp for {target_role} screening rounds.",
                "addresses": "Screening round speed",
                "expectedOutcome": "Maintain accuracy under exam time pressure.",
                "actionLabel": "Start Practice",
                "route": "/aptitude",
                "priority": 50,
                "estimatedMinutes": 20,
                "sourceModule": "aptitude",
                "isFallback": True,
            })
        return unique_recs

    @classmethod
    async def get_recommendations(
        cls,
        user_id: str,
        context: Optional[str] = None,
        topic: Optional[str] = None,
        company_skills: Optional[List[str]] = None,
        limit: int = 6,
    ) -> List[Dict[str, Any]]:
        signals = await cls.gather_student_signals(user_id)
        items = cls._build_recommendations_from_signals(signals, context=context, topic=topic, company_skills=company_skills)
        return items[:limit]

    @classmethod
    async def get_daily_triad(cls, user_id: str) -> Dict[str, Any]:
        """Return strictly 1 Learn task, 1 Practise task, and 1 Improve task grounded in student data."""
        signals = await cls.gather_student_signals(user_id)
        all_recs = cls._build_recommendations_from_signals(signals)
        completed = signals["completedTopics"]

        learn_task = next((r for r in all_recs if r["type"] in ("learn", "company_prep")), None)
        if not learn_task:
            # Find first uncompleted curriculum topic
            next_topic = next((t for t in LearningService.CURRICULUM_TOPICS if t["topicId"] not in completed), LearningService.CURRICULUM_TOPICS[0])
            learn_task = {
                "id": "triad-learn-default",
                "type": "learn",
                "domain": "Learning Hub",
                "title": f"Learn {next_topic['title']}",
                "why": f"Recommended next uncompleted core topic for {signals['targetRole']}.",
                "addresses": next_topic["category"],
                "expectedOutcome": "Complete concept explanation, examples, and knowledge quiz.",
                "actionLabel": "Open Lesson",
                "route": f"/learning/{next_topic['topicId']}",
                "estimatedMinutes": 30,
                "sourceModule": "learning",
                "isFallback": True,
            }

        practise_task = next((r for r in all_recs if r["type"] in ("solve_coding", "aptitude", "assessment", "interview")), None)
        if not practise_task:
            practise_task = {
                "id": "triad-practise-default",
                "type": "solve_coding",
                "domain": "Practice Hub",
                "title": "Solve 1 Problem in Practice Hub",
                "why": "Daily active coding or aptitude practice reinforces retention.",
                "addresses": "Applied problem solving",
                "expectedOutcome": "Log verified submission accuracy on your dashboard.",
                "actionLabel": "Open Practice Hub",
                "route": "/practice",
                "estimatedMinutes": 25,
                "sourceModule": "practice_hub",
                "isFallback": True,
            }

        improve_task = next((r for r in all_recs if r["type"] in ("revise", "improve_resume")), None)
        if not improve_task:
            improve_task = {
                "id": "triad-improve-default",
                "type": "improve_resume",
                "domain": "Resume & Mistakes",
                "title": "Review Mistakes & Resume Alignment",
                "why": "Verify your portfolio projects, skills, and mistake ledger stay current.",
                "addresses": "Continuous improvement",
                "expectedOutcome": "Keep resume and conceptual error logs clean.",
                "actionLabel": "Open Resume Hub",
                "route": "/resume",
                "estimatedMinutes": 15,
                "sourceModule": "resume",
                "isFallback": True,
            }

        return {"learn": learn_task, "practise": practise_task, "improve": improve_task}
