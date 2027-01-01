#!/usr/bin/env python3
"""
repair_hr_test_metadata.py

Applies targeted HR and Behavioral question metadata repair to the TEST database `interview_ai_test`.
SAFETY ENFORCEMENT:
- Dry-run by default.
- Requires explicit --apply flag.
- Rejects ANY database other than 'interview_ai_test'.
- NEVER touches 'interview_ai'.
"""

import sys
import argparse
from datetime import datetime, timezone
from pymongo import MongoClient
from bson import ObjectId

PROPOSED_HR_REPAIRS = {
    # =========================================================================
    # GROUP A: OPEN-ENDED QUESTIONS (Response format: open_ended)
    # Categorized by specific purpose with question-specific evaluation rubrics
    # =========================================================================

    # 1. Professional Introduction
    ObjectId("6a5b538ca8910d300a01a3b2"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "introduction",
        "category": "HR",
        "subCategory": "Self Introduction",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Professional Communication & Elevator Pitch",
        "title": "Professional Self-Introduction",
        "questionText": (
            "Walk me through your resume and technical journey. Highlight your foundational programming strengths, "
            "the core software projects you have designed, and what drives you as an engineer."
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Evaluates candidate's ability to synthesize technical background into a concise, engaging narrative. "
            "Should follow a Chronological/Thematic arc: academic foundation -> key tech stack mastery -> "
            "impactful projects -> current focus and enthusiasm for production engineering."
        ),
        "rubric": {
            "clarity_and_structure": "Presents a logical, concise narrative arc from education to current projects without rambling.",
            "education_and_skills": "Accurately articulates core computer science fundamentals, programming languages, and toolsets.",
            "relevant_projects": "Highlights 1-2 meaningful software projects, stating specific technical roles and problems solved.",
            "role_alignment": "Concludes with clear alignment and enthusiasm for full-time engineering responsibilities."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Easy"
    },

    # 2. Technical Strengths & Self-Assessment
    ObjectId("6a5b538ca8910d300a01a3b3"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "self_assessment",
        "category": "HR",
        "subCategory": "Strengths",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Self-Awareness & Technical Depth",
        "title": "Core Technical Strengths",
        "questionText": (
            "What do you consider your greatest technical strength, and how have you applied it "
            "to solve a complex engineering or algorithmic problem in a project?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Tests self-awareness and ability to back assertions with concrete proof. "
            "Strong answers identify a specific skill (e.g., backend concurrency, database indexing, API resilience) "
            "and detail a project where this strength produced measurable improvements in performance or code quality."
        ),
        "rubric": {
            "strength_identification": "Names a distinct, substantive technical competency rather than a generic soft-skill buzzword.",
            "concrete_evidence": "Provides concrete proof through an authentic project problem requiring this specific strength.",
            "technical_depth": "Explains underlying technical mechanisms, data structures, or architectural trade-offs.",
            "measurable_impact": "Quantifies positive outcomes (e.g., latency reduction, memory efficiency, test coverage, throughput)."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Medium"
    },

    # 3. Areas of Growth & Learning Agility
    ObjectId("6a5b538ca8910d300a01a3b4"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "growth",
        "category": "HR",
        "subCategory": "Weakness",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Continuous Learning & Self-Improvement",
        "title": "Areas of Growth and Learning Agility",
        "questionText": (
            "What is an area of development or technical skill you previously struggled with, "
            "and what concrete, proactive steps have you taken over the past six months to improve it?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Evaluates humility, growth mindset, and self-directed learning. Avoids humble-brag clichés. "
            "Strong answers identify a genuine gap (e.g., distributed tracing, Docker orchestration, testing discipline) "
            "and show disciplined remediation through projects, courses, or code reviews."
        ),
        "rubric": {
            "self_awareness": "Acknowledges a genuine, credible technical development area without resorting to cliché humble-brags.",
            "growth_mindset": "Demonstrates constructive attitude and openness to identifying personal knowledge gaps.",
            "action_plan": "Outlines proactive, disciplined steps taken to remediate the gap (courses, deep documentation, side builds).",
            "demonstrated_progress": "Provides concrete evidence of recent improvement and practical application in actual codebase."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Medium"
    },

    # 4. Experience-Based Behavioral: Overcoming Failure (STAR)
    ObjectId("6a5a8e28a8910d300a01a38e"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "behavioral",
        "category": "HR",
        "subCategory": "Behavioral",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Resilience & Accountability",
        "title": "Overcoming Failure or Technical Mistakes",
        "questionText": (
            "Describe a significant technical mistake or project setback you experienced. "
            "What was the situation, what immediate action did you take to mitigate the impact, "
            "and what long-term safeguard or lesson did you implement?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Candidates should structure their response using STAR (Situation, Task, Action, Result). "
            "Key evaluation signals include taking direct ownership without blaming others, "
            "immediate transparent communication with stakeholders, and establishing automated tests, "
            "monitoring, or documentation to prevent recurrence."
        ),
        "rubric": {
            "situation": "Clearly defines the project context, technical scope, and what went wrong.",
            "task": "Identifies personal responsibility and immediate containment objective.",
            "action": "Details proactive steps taken to debug, rollback, or patch the issue transparently.",
            "result": "Shares measurable outcome, root cause analysis, and preventive safeguards implemented."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Medium"
    },

    # 5. Experience-Based Behavioral: Collaboration / Internship (STAR)
    ObjectId("6a5b538ca8910d300a01a3b9"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "behavioral",
        "category": "HR",
        "subCategory": "Internship",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Workplace Adaptability & Practical Impact",
        "title": "Internship or Collaborative Engineering Experience",
        "questionText": (
            "During an internship, open-source contribution, or collaborative capstone, describe a situation "
            "where you had to work with an unfamiliar codebase or ambiguous requirements under a deadline. "
            "How did you break down the problem and deliver?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Assesses ramp-up speed, technical resourcefulness, and ability to navigate ambiguous engineering specs. "
            "Strong candidates show self-sufficiency by reading docs and debugging before asking focused questions, "
            "and delivering small, testable increments."
        ),
        "rubric": {
            "situation": "Context of the codebase, tech stack, and ambiguity or tight timeline.",
            "task": "Target feature, deliverable, or bug fix assigned.",
            "action": "Ramp-up methodology (reading tests, instrumentation, pairing, consulting seniors).",
            "result": "Successful on-time delivery, PR merged, and feedback received from team."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Medium"
    },

    # 6. Technical Project Deep Dive
    ObjectId("6a5b538ca8910d300a01a3b8"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "project_based",
        "category": "HR",
        "subCategory": "Projects",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Engineering Ownership & Architecture",
        "title": "Technical Project Deep Dive",
        "questionText": (
            "Tell me about the most technically challenging software project you have engineered. "
            "Explain the architectural choices and trade-offs you made, the hardest technical roadblock you encountered, "
            "and how you verified the final system's correctness and performance."
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Evaluates deep engineering ownership and architectural decision-making. "
            "Interviewers assess whether the candidate truly built the system versus copying a tutorial. "
            "Key signals: reasoning behind database choices, API protocols, caching layers, and testing strategies."
        ),
        "rubric": {
            "problem_understanding": "Articulates system requirements, user needs, scale requirements, and core constraints.",
            "architecture_and_tradeoffs": "Justifies tech stack, data modeling, API contracts, and alternative designs considered.",
            "individual_contribution": "Explicitly distinguishes personal technical deliverables from team contributions or libraries.",
            "technical_challenges": "Details the most difficult technical hurdle (e.g. concurrency, caching, data consistency) and resolution.",
            "testing_and_verification": "Explains unit/integration test coverage, benchmarking, and empirical validation of performance."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Medium"
    },

    # 7. Career Motivation & Long-Term Goals
    ObjectId("6a5b538ca8910d300a01a3ba"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "career_motivation",
        "category": "HR",
        "subCategory": "Goals",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Career Vision & Professional Development",
        "title": "Long-Term Career Goals and Vision",
        "questionText": (
            "Where do you envision yourself as a software engineer in three to five years, "
            "and what technical domains, system design challenges, or engineering responsibilities "
            "do you aspire to master along the way?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Assesses ambition, realistic career planning, and commitment to the engineering craft. "
            "High-caliber candidates talk about transitioning from mastering individual modules to leading "
            "system designs, mentoring juniors, and owning high-reliability production services."
        ),
        "rubric": {
            "clarity_of_direction": "Articulates a clear, focused engineering trajectory rather than generic or non-technical aspirations.",
            "realistic_milestones": "Frames progressive, attainable technical milestones (e.g., from module ownership to system design).",
            "preparation_evidence": "Demonstrates active steps already underway to build expertise (certifications, open-source, reading).",
            "relevance_to_role": "Connects personal career growth with creating lasting technical value for engineering teams."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Easy"
    },

    # 8. Company and Role Motivation
    ObjectId("6a5a8e28a8910d300a01a38f"): {
        "type": "Behavioral",
        "responseFormat": "open_ended",
        "questionPurpose": "company_motivation",
        "category": "HR",
        "subCategory": "Motivation",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Role & Company Alignment",
        "title": "Company and Role Motivation",
        "questionText": (
            "Why are you interested in joining our engineering team, and how does this specific role "
            "align with your technical skills, engineering values, and career trajectory?"
        ),
        "options": [],
        "unset_correctAnswer": True,
        "explanation": (
            "Assesses candidate's genuine understanding of the company's product, tech stack, and engineering culture. "
            "High-scoring answers cite specific technical challenges, open-source work, or platform scale, "
            "and connect them with the candidate's demonstrated project experience."
        ),
        "rubric": {
            "company_knowledge": "Demonstrates genuine research into company's specific product architecture, tech stack, or engineering blog.",
            "skill_alignment": "Draws explicit connections between candidate's technical proficiencies and team requirements.",
            "value_proposition": "Explains how the candidate will contribute to upcoming team deliverables in the first 6-12 months.",
            "cultural_resonance": "Reflects enthusiasm for engineering rigor, collaborative problem-solving, and continuous learning."
        },
        "estimatedTimeSeconds": 180,
        "difficulty": "Easy"
    },

    # =========================================================================
    # GROUP B: SITUATIONAL JUDGEMENT TESTS (Response format: single_choice)
    # Realistic workplace scenarios with defensibly best answers & plausible distractors
    # =========================================================================

    # 9. SJT: Collaborative Accountability
    ObjectId("6a5b538ca8910d300a01a3b5"): {
        "type": "SJT",
        "responseFormat": "single_choice",
        "questionPurpose": "sjt",
        "category": "HR",
        "subCategory": "Teamwork",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Teamwork & Collaborative Accountability",
        "title": "SJT: Collaborative Accountability on Sprint Commitments",
        "questionText": (
            "You and a teammate are pairing on a critical service module scheduled for deployment in two days. "
            "Your teammate has fallen behind on their dependent sub-tasks due to unforeseen blockers and has stopped "
            "providing updates during standups. The team lead has not noticed yet. What is the most effective immediate action?"
        ),
        "options": [
            "Privately reach out to your teammate to understand the blockers, offer specific assistance on decoupling the tasks, and agree on a joint status update for the team lead.",
            "Take over their code branch without notifying them and work late into the night to finish it so the sprint deliverable does not miss the deadline.",
            "Immediately inform the engineering manager during daily standup that your teammate is non-responsive and the deliverable is at serious risk.",
            "Focus exclusively on completing your own assigned module to ensure your personal sprint metrics and velocity remain unaffected."
        ],
        "correctAnswer": (
            "Privately reach out to your teammate to understand the blockers, offer specific assistance on decoupling the tasks, and agree on a joint status update for the team lead."
        ),
        "explanation": (
            "Effective engineering collaboration prioritizes direct peer communication and technical unblocking before escalating. "
            "Privately understanding blockers preserves psychological safety while enabling a realistic, transparent update to leadership. "
            "Taking over work silently causes team friction, while ignoring it damages collective team accountability."
        ),
        "estimatedTimeSeconds": 120,
        "difficulty": "Medium"
    },

    # 10. SJT: Production Incident Leadership & Triage (Grounded Telemetry Correlation)
    ObjectId("6a5b538ca8910d300a01a3b6"): {
        "type": "SJT",
        "responseFormat": "single_choice",
        "questionPurpose": "sjt",
        "category": "HR",
        "subCategory": "Leadership",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Crisis Leadership & Incident Triage",
        "title": "SJT: Production Incident Leadership & Triage",
        "questionText": (
            "During your on-call shift, an automated alert indicates that customer payment API response latency has spiked "
            "from 120ms to 14 seconds. Real-time telemetry dashboards confirm the degradation began immediately following a minor release "
            "deployed 10 minutes ago. The primary senior on-call engineer is temporarily unreachable. Following your team's documented incident runbook, "
            "what is the most appropriate immediate sequence of actions?"
        ),
        "options": [
            "Acknowledge the alert, declare an incident in the designated channel, confirm the telemetry correlating the latency spike with the recent release, and execute the verified rollback procedure outlined in the runbook while monitoring service recovery.",
            "Leave the failing deployment live and attempt to hot-patch code and run ad-hoc diagnostic queries directly on the production database.",
            "Wait passively for 30 minutes until the senior engineer becomes available before taking action, allowing payment requests to continue failing.",
            "Immediately shut down the entire payment gateway service for all users and post an unverified public notice of scheduled maintenance."
        ],
        "correctAnswer": (
            "Acknowledge the alert, declare an incident in the designated channel, confirm the telemetry correlating the latency spike with the recent release, and execute the verified rollback procedure outlined in the runbook while monitoring service recovery."
        ),
        "explanation": (
            "When telemetry explicitly correlates a production outage with a recent release, following verified runbook rollback procedures "
            "is the safest, highest-priority action to restore user service. Ad-hoc live debugging prolongs customer outage, passive waiting is "
            "unacceptable in on-call triage, and shutting down the service entirely causes unnecessary collateral downtime."
        ),
        "estimatedTimeSeconds": 120,
        "difficulty": "Medium"
    },

    # 11. SJT: Constructive Technical Disagreement
    ObjectId("6a5b538ca8910d300a01a3b7"): {
        "type": "SJT",
        "responseFormat": "single_choice",
        "questionPurpose": "sjt",
        "category": "HR",
        "subCategory": "Conflict",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Constructive Technical Disagreement",
        "title": "SJT: Technical Disagreement with Senior Colleague",
        "questionText": (
            "You identify a severe concurrency and data-race bottleneck in an internal caching architecture proposed by a senior engineer. "
            "When you briefly raise it, the senior engineer dismisses your concern as theoretical and unnecessary overhead. "
            "What is your most constructive course of action?"
        ),
        "options": [
            "Construct a small, reproducible benchmark or load test script demonstrating the race condition under peak concurrency, and schedule a focused 15-minute review to evaluate the empirical data together.",
            "Accept the senior engineer's opinion without further question, assuming their seniority guarantees the design will work under load.",
            "Directly email the VP of Engineering to report that senior team members are rejecting valid code quality feedback from junior developers.",
            "Silently implement your own alternative synchronization mechanism in your private branch without architectural consensus."
        ],
        "correctAnswer": (
            "Construct a small, reproducible benchmark or load test script demonstrating the race condition under peak concurrency, and schedule a focused 15-minute review to evaluate the empirical data together."
        ),
        "explanation": (
            "Engineering disagreements should always be resolved through empirical evidence, reproduction scripts, and objective benchmarks rather than "
            "authority or emotional debate. Providing reproducible data respects the senior engineer's time and enables rational technical evaluation."
        ),
        "estimatedTimeSeconds": 120,
        "difficulty": "Medium"
    },

    # 12. SJT: Deadline Pressure vs. Code Quality and Security
    ObjectId("6a5b538ca8910d300a01a3bb"): {
        "type": "SJT",
        "responseFormat": "single_choice",
        "questionPurpose": "sjt",
        "category": "HR",
        "subCategory": "Company specific",
        "topic": "Behavioral Interview",
        "topicId": "hr-interview",
        "competency": "Engineering Ethics & Quality Governance",
        "title": "SJT: Deadline Pressure vs. Code Quality and Security",
        "questionText": (
            "Your product manager asks you to disable the mandatory automated security scanning pipeline and skip writing integration tests "
            "for a new user data export feature so it can ship before a marketing deadline today. What should you do?"
        ),
        "options": [
            "Explain the specific compliance, security, and data leak risks to the product manager, propose shipping a scoped version with core security checks intact, and ticket remaining non-essential features for a fast follow-up.",
            "Bypass the security scanning pipeline as requested to meet the marketing milestone, adding a mental note to write tests in a future sprint.",
            "Immediately refuse to perform any further work on the feature and file a formal ethics complaint against the product manager.",
            "Deploy the code silently with security disabled, but spend your personal weekend writing the tests on a local branch."
        ],
        "correctAnswer": (
            "Explain the specific compliance, security, and data leak risks to the product manager, propose shipping a scoped version with core security checks intact, and ticket remaining non-essential features for a fast follow-up."
        ),
        "explanation": (
            "Professional software engineers uphold security and compliance standards while actively collaborating with business stakeholders. "
            "The ethical and effective response is to clearly articulate risk and negotiate scope (reducing features rather than compromising security)."
        ),
        "estimatedTimeSeconds": 120,
        "difficulty": "Medium"
    }
}

def repair_hr_metadata(apply: bool = False, db_name: str = "interview_ai_test"):
    # STRICT SAFETY CHECK
    if db_name != "interview_ai_test":
        raise RuntimeError(
            f"SAFETY VIOLATION: Refusing to run HR repair on '{db_name}'. "
            "This script is strictly restricted to 'interview_ai_test'."
        )

    client = MongoClient(f"mongodb://127.0.0.1:27017/{db_name}")
    db = client[db_name]
    coll = db["questions"]

    print(f"=== HR METADATA REPAIR (Database: {db_name}, Apply: {apply}) ===")
    print(f"Target count: {len(PROPOSED_HR_REPAIRS)} questions (8 Open-Ended, 4 SJT)\n")

    for qid, changes in PROPOSED_HR_REPAIRS.items():
        doc = coll.find_one({"_id": qid})
        if not doc:
            print(f"[MISSING] Question {qid} not found in {db_name}")
            continue

        update_set = {}
        unset_fields = {}

        for k, v in changes.items():
            if k == "unset_correctAnswer":
                if "correctAnswer" in doc:
                    unset_fields["correctAnswer"] = ""
            elif doc.get(k) != v:
                update_set[k] = v

        if update_set or unset_fields:
            fmt = changes.get("responseFormat", "unknown")
            purpose = changes.get("questionPurpose", "unknown")
            print(f"[UPDATE NEEDED] {qid} ({changes.get('title')[:35]}...) [{fmt} | {purpose}]")
            if update_set:
                print(f"   Set fields: {list(update_set.keys())}")
            if unset_fields:
                print(f"   Unset fields: {list(unset_fields.keys())}")

            if apply:
                op = {}
                if update_set:
                    op["$set"] = update_set
                if unset_fields:
                    op["$unset"] = unset_fields
                coll.update_one({"_id": qid}, op)
                print("   -> APPLIED")
        else:
            print(f"[OK] {qid} already up-to-date.")

    print("\nHR repair finished.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Repair HR metadata in test database.")
    parser.add_argument("--apply", action="store_true", help="Apply updates to interview_ai_test")
    parser.add_argument("--db", type=str, default="interview_ai_test", help="Database name (must be interview_ai_test)")
    args = parser.parse_args()

    repair_hr_metadata(apply=args.apply, db_name=args.db)
