# -*- coding: utf-8 -*-
"""Read-only audit of historical mistake and submission data in interview_ai."""
import json
from pymongo import MongoClient
from bson import json_util

def audit_historical_data():
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai"]

    total_mistakes = db["mistakes"].count_documents({})
    total_submissions = db["submissions"].count_documents({})
    effects_count = db["mistake_effects"].count_documents({}) if "mistake_effects" in db.list_collection_names() else 0

    print(f"Total mistakes in interview_ai: {total_mistakes}")
    print(f"Total submissions in interview_ai: {total_submissions}")
    print(f"Total mistake_effects in interview_ai: {effects_count}")

    # Inspect sample mistakes
    mistake_samples = list(db["mistakes"].find({}).limit(10))
    print("\n--- SAMPLE MISTAKES ---")
    for m in mistake_samples:
        print(f"ID: {m.get('_id')}, userId: {m.get('userId')}, topic: {m.get('topic')}, domain: {m.get('domain')}, "
              f"attemptCount: {m.get('attemptCount')}, resolved: {m.get('resolved')}, problemId: {m.get('problemId')}, "
              f"keys: {list(m.keys())}")

    # Inspect domains represented in mistakes
    domains = db["mistakes"].distinct("domain")
    print(f"\nDomains in mistakes collection: {domains}")

    # Inspect attemptCount distribution
    attempt_counts = db["mistakes"].distinct("attemptCount")
    print(f"Distinct attemptCounts in mistakes: {attempt_counts}")

    # Inspect sample submissions
    submission_samples = list(db["submissions"].find({}).limit(10))
    print("\n--- SAMPLE SUBMISSIONS ---")
    for s in submission_samples:
        print(f"ID: {s.get('_id')}, userId: {s.get('userId')}, problemId: {s.get('problemId')}, status: {s.get('status')}, "
              f"createdAt: {s.get('createdAt')}, keys: {list(s.keys())}")

    # Check if questions collection maps problemId to topic
    if total_submissions > 0 and "questions" in db.list_collection_names():
        sample_sub = db["submissions"].find_one({"problemId": {"$exists": True}})
        if sample_sub and sample_sub.get("problemId"):
            from bson import ObjectId
            pid = sample_sub.get("problemId")
            q = None
            try:
                q = db["questions"].find_one({"_id": ObjectId(pid) if isinstance(pid, str) else pid})
            except Exception:
                pass
            print(f"\nSample problem lookup: pid={pid}, found={q is not None}, topics={q.get('topics') if q else None}")

    client.close()

if __name__ == "__main__":
    audit_historical_data()

