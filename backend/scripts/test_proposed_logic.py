import asyncio
import re
import sys
sys.path.insert(0, ".")

from core.database import get_database, serialize_doc
from services_py.aptitude_service import AptitudeService, is_valid_mcq, is_hr_or_behavioral

async def test_retrieval(topic_id: str, options: dict):
    db = get_database()
    limit = int(options.get("limit", 10))
    difficulty = options.get("difficulty", "Easy")
    source_type = options.get("sourceType")
    exam_name = options.get("examName")
    company_name = options.get("companyName")
    domain = options.get("domain", "Aptitude")
    allow_fallback = options.get("allowAiFallback", False)

    canonical_title, resolved_domain = await AptitudeService.resolve_topic(topic_id, domain)
    effective_domain = resolved_domain or domain
    topic_regex = AptitudeService.generate_topic_regex(topic_id, canonical_title)

    clean_id = topic_id.lower().strip().replace("%20", "-")
    is_domain_umbrella = clean_id in [
        "quantitative-aptitude", "speed-math", "quantitative-aptitude-speed-math",
        "logical-reasoning", "reasoning", "deductive-logic"
    ] or canonical_title.lower() in [
        "quantitative aptitude & speed math", "quantitative aptitude",
        "logical reasoning & deductive logic", "logical reasoning"
    ]

    base_query = {
        "category": re.compile(f"^{re.escape(effective_domain)}$", re.I),
        "type": {"$in": ["MCQ", "mcq"]},
        "$nor": [
            {"category": re.compile("^HR$", re.I)},
            {"topic": re.compile("behavioral|hr interview", re.I)},
            {"subCategory": {"$in": [
                "Behavioral", "Motivation", "Teamwork", "Leadership", "Conflict",
                "Projects", "Internship", "Goals", "Company specific",
                "Self Introduction", "Strengths", "Weakness"
            ]}}
        ]
    }

    if is_domain_umbrella:
        topic_condition = {}
    else:
        topic_condition = {
            "$or": [
                {"topicId": topic_id},
                {"topicId": clean_id},
                {"topic": topic_regex},
                {"subCategory": topic_regex}
            ]
        }

    diff_condition = {}
    if difficulty and difficulty.lower() != "all":
        diff_condition = {"difficulty": re.compile(f"^{re.escape(difficulty)}$", re.I)}

    # Map target examName containing TCS to companyName TCS if not specified
    if exam_name and not company_name and "tcs" in exam_name.lower():
        company_name = "TCS"
        exam_name = None

    target_filters = []
    if source_type and source_type.lower() != "all":
        target_filters.append({
            "$or": [
                {"questionSource": source_type},
                {"provenance.sourceType": source_type}
            ]
        })
    if exam_name:
        target_filters.append({"examName": re.compile(f"^{re.escape(exam_name)}$", re.I)})
    if company_name:
        target_filters.append({
            "$or": [
                {"companyName": re.compile(f"^{re.escape(company_name)}$", re.I)},
                {"companies": {"$in": [company_name, "All"]}}
            ]
        })

    async def run_query(conditions: list, max_fetch: int):
        all_parts = [base_query] + [c for c in conditions if c]
        full_query = {"$and": all_parts} if len(all_parts) > 1 else (all_parts[0] if all_parts else {})
        raw = await db["questions"].find(full_query).limit(max_fetch).to_list(max_fetch)
        valid = []
        for q in raw:
            if is_valid_mcq(q) and not is_hr_or_behavioral(q):
                valid.append(q)
        return valid

    questions = []

    if target_filters:
        res = await run_query([topic_condition, diff_condition] + target_filters, limit)
        questions.extend(res)

        if not questions and diff_condition and not (source_type == "previous_year" and not allow_fallback):
            target_more = await run_query([topic_condition] + target_filters, limit)
            questions.extend(target_more)

        if len(questions) < limit and not (source_type == "previous_year" and not allow_fallback):
            needed = limit - len(questions)
            existing_ids = [q["_id"] for q in questions]
            exclude_cond = {"_id": {"$nin": existing_ids}} if existing_ids else {}
            more = await run_query([topic_condition, diff_condition, exclude_cond], needed)
            questions.extend(more)
    else:
        res = await run_query([topic_condition, diff_condition], limit)
        questions.extend(res)

    if len(questions) < limit and not (source_type == "previous_year" and not allow_fallback):
        needed = limit - len(questions)
        existing_ids = [q["_id"] for q in questions]
        exclude_cond = {"_id": {"$nin": existing_ids}} if existing_ids else {}
        more = await run_query([topic_condition, exclude_cond], needed)
        questions.extend(more)

    return questions

async def main():
    test_cases = [
        ("quantitative-aptitude", {"difficulty": "Easy", "companyName": "TCS"}, "Screenshot with TCS companyName"),
        ("quantitative-aptitude", {"difficulty": "Easy", "examName": "TCS NQT 2026"}, "Screenshot with TCS NQT examName"),
        ("quantitative-aptitude", {"difficulty": "Easy"}, "Screenshot without target"),
        ("percentages", {"difficulty": "Easy"}, "Specific topic Percentages Easy"),
        ("percentages", {"difficulty": "all"}, "Specific topic Percentages all"),
        ("nonexistent-topic-xyz", {"difficulty": "Easy"}, "Nonexistent topic"),
    ]

    for tid, opts, desc in test_cases:
        qs = await test_retrieval(tid, opts)
        diffs = [q.get("difficulty") for q in qs]
        cats = {q.get("category") for q in qs}
        print(f"[{desc}] tid={tid} count={len(qs)} cats={cats} diffs={diffs[:5]}...")

if __name__ == "__main__":
    asyncio.run(main())
