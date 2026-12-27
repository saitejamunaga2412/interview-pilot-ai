"""
Stage 7.3.2 Strictly Read-Only Database Audit Script
Audits development database 'interview_ai' across all collections.
Computes:
1. Exact document count per collection.
2. Canonical full-document SHA-256 digest per collection.
3. Total sum of documents across all collections.
4. Explains the origin of the 1,644 figure.
Strictly read-only: zero mutations.
"""

import sys
import hashlib
from pymongo import MongoClient
from bson import json_util

DEV_DB_NAME = "interview_ai"
MONGO_URI = "mongodb://127.0.0.1:27017/"

def run_audit():
    client = MongoClient(MONGO_URI)
    db = client[DEV_DB_NAME]
    
    col_names = sorted(db.list_collection_names())
    print(f"Total Collections Found: {len(col_names)}")
    
    results = []
    total_docs = 0
    
    for col_name in col_names:
        col = db[col_name]
        count = col.count_documents({})
        total_docs += count
        
        hasher = hashlib.sha256()
        cursor = col.find({}).sort("_id", 1)
        for doc in cursor:
            # Deterministic canonical serialization
            doc_serialized = json_util.dumps(doc, sort_keys=True).encode("utf-8")
            doc_digest = hashlib.sha256(doc_serialized).hexdigest()
            hasher.update(f"{doc.get('_id')}:{doc_digest};".encode("utf-8"))
            
        digest = hasher.hexdigest()
        results.append({
            "collection": col_name,
            "count": count,
            "digest": digest
        })
        
    print(f"\n--- AUDIT SUMMARY FOR '{DEV_DB_NAME}' ---")
    print(f"Total Collections: {len(results)}")
    print(f"Total Documents: {total_docs:,}")
    print("\n| # | Collection Name | Count | SHA-256 Digest Prefix |")
    print("|---|---|---|---|")
    for idx, r in enumerate(results, 1):
        print(f"| {idx} | `{r['collection']}` | {r['count']} | `{r['digest'][:16]}...` |")
        
    users_count = db["users"].count_documents({})
    questions_count = db["questions"].count_documents({})
    print("\n--- RECONCILIATION OF 1,644 FIGURE ---")
    print(f"users count: {users_count}")
    print(f"questions count: {questions_count}")
    print(f"users + questions sum: {users_count + questions_count}")
    print(f"Difference between 1644 and (users + questions): {1644 - (users_count + questions_count)}")
    
    client.close()

if __name__ == "__main__":
    run_audit()

