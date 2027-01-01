# -*- coding: utf-8 -*-
from pymongo import MongoClient

def main():
    client = MongoClient("mongodb://127.0.0.1:27017/")
    for db_name in ["interview_ai", "interview_ai_test"]:
        db = client[db_name]
        print(f"=== DB: {db_name} ===")
        print(f"  companyprofiles: {db.companyprofiles.count_documents({})}")
        print(f"  problems:        {db.problems.count_documents({})}")
        print(f"  exampatterns:    {db.exampatterns.count_documents({})}")
        print(f"  questions:       {db.questions.count_documents({})}")
    for c in db.companyprofiles.find({}):
        print(f"Name: {c.get('name')!r} | Tier: {c.get('tier')} | Difficulty: {c.get('difficultyLevel')} | Keys: {list(c.keys())}")

    print("\n=== SAMPLE COMPANY DOC (TCS) ===")
    tcs = db.companyprofiles.find_one({"name": "TCS"})
    if tcs:
        for k, v in tcs.items():
            print(f"  {k}: {repr(v)[:120]}")

    print("\n=== EXAMPATTERNS ===")
    for ep in db.exampatterns.find({}):
        print(f"ID: {ep.get('_id')} | Name: {ep.get('name')} | Company: {ep.get('company')} | Rounds: {len(ep.get('rounds', []))}")
        if ep.get("rounds"):
            for r in ep.get("rounds", []):
                print(f"    Round: {r.get('roundName')} | Type: {r.get('roundType')}")

    print("\n=== PROBLEMS ===")
    for p in db.problems.find({}):
        print(f"ID: {p.get('_id')} | Title: {p.get('title')} | Company: {p.get('company')} | Companies: {p.get('companies')}")
        for k, v in p.items():
            print(f"  {k}: {repr(v)[:120]}")

    print("\n=== QUESTIONS WITH COMPANIES ===")
    tagged = list(db.questions.find({"companies": {"$exists": True, "$ne": []}}))
    print("Total questions with companies tags:", len(tagged))
    comp_counts = {}
    for q in tagged:
        for c in q.get("companies", []):
            comp_counts[c] = comp_counts.get(c, 0) + 1
    print("Counts per company:", comp_counts)

    print("\n=== SAMPLE QUESTION WITH COMPANIES ===")
    if tagged:
        q = tagged[0]
        for k, v in q.items():
            print(f"  {k}: {repr(v)[:120]}")

    print("\n=== JOBROLES ===")
    for jr in db.jobroles.find({}):
        print(f"ID: {jr.get('_id')} | Title: {jr.get('title')} | Category: {jr.get('category')}")

if __name__ == "__main__":
    main()
