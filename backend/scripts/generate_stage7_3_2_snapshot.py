"""
Stage 7.3.2 Persisted Snapshot Generator and Integrity Auditor
Captures and persists full-document canonical BSON SHA-256 snapshot
for all 42 collections in 'interview_ai' to a structured JSON file.
"""

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient
from bson import json_util

DEV_DB_NAME = "interview_ai"
MONGO_URI = "mongodb://127.0.0.1:27017/"
OUTPUT_REPO_PATH = Path("D:/Interview-Pilot-AI/artifacts/stage7_3_2_database_snapshot.json")
OUTPUT_ARTIFACT_PATH = Path(r"C:\Users\shanm\.gemini\antigravity\brain\3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada\stage7_3_2_database_snapshot.json")

def generate_and_save_snapshot():
    client = MongoClient(MONGO_URI)
    db = client[DEV_DB_NAME]
    
    col_names = sorted(db.list_collection_names())
    snapshot = {}
    total_docs = 0
    
    for col_name in col_names:
        col = db[col_name]
        count = col.count_documents({})
        total_docs += count
        
        hasher = hashlib.sha256()
        cursor = col.find({}).sort("_id", 1)
        for doc in cursor:
            doc_serialized = json_util.dumps(doc, sort_keys=True).encode("utf-8")
            doc_digest = hashlib.sha256(doc_serialized).hexdigest()
            hasher.update(f"{doc.get('_id')}:{doc_digest};".encode("utf-8"))
            
        snapshot[col_name] = {
            "count": count,
            "digest": hasher.hexdigest()
        }
        
    audit_data = {
        "database": DEV_DB_NAME,
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "total_collections": len(col_names),
        "total_documents": total_docs,
        "collections": snapshot,
        "reconciliation": {
            "users_count": snapshot.get("users", {}).get("count", 0),
            "questions_count": snapshot.get("questions", {}).get("count", 0),
            "sum_users_and_questions": snapshot.get("users", {}).get("count", 0) + snapshot.get("questions", {}).get("count", 0),
            "stage7_3_1_reported_figure": 1644,
            "explanation": "Stage 7.3.1 erroneously reported the sum of users (1,577) + questions (67) = 1,644 as total documents across the database instead of the actual sum of all 42 collections (15,948)."
        }
    }
    
    with open(OUTPUT_REPO_PATH, "w", encoding="utf-8") as f:
        json.dump(audit_data, f, indent=2)
        
    if OUTPUT_ARTIFACT_PATH.parent.exists():
        with open(OUTPUT_ARTIFACT_PATH, "w", encoding="utf-8") as f:
            json.dump(audit_data, f, indent=2)
            
    print(f"Snapshot written successfully:")
    print(f"  Repo: {OUTPUT_REPO_PATH}")
    print(f"  Artifact: {OUTPUT_ARTIFACT_PATH}")
    print(f"  Total collections: {len(col_names)}")
    print(f"  Total documents: {total_docs:,}")
    
    client.close()

if __name__ == "__main__":
    generate_and_save_snapshot()

