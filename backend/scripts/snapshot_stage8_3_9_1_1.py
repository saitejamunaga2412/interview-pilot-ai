"""
Deterministic snapshot script for Stage 8.3.9.1.1 baseline.
Strictly read-only; connects directly to MongoDB for snapshot verification.
"""

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient
from bson import json_util

DEV_DB_NAME = "interview_ai"
MONGO_URI = "mongodb://127.0.0.1:27017/"

def take_snapshots(prefix: str):
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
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
        "collections": snapshot
    }

    doc_out = Path(f"artifacts/{prefix}_snapshot.json")
    with open(doc_out, "w", encoding="utf-8") as f:
        json.dump(audit_data, f, indent=2)

    # Index snapshot
    manifest = {}
    for c_name in col_names:
        col = db[c_name]
        indexes = list(col.list_indexes())
        cleaned_indexes = []
        for idx in indexes:
            cleaned = {
                "name": idx.get("name"),
                "key": dict(idx.get("key", {})),
                "unique": idx.get("unique", False),
                "sparse": idx.get("sparse", False)
            }
            if "expireAfterSeconds" in idx:
                cleaned["expireAfterSeconds"] = idx.get("expireAfterSeconds")
            if "partialFilterExpression" in idx:
                cleaned["partialFilterExpression"] = dict(idx.get("partialFilterExpression", {}))
            cleaned_indexes.append(cleaned)
        cleaned_indexes.sort(key=lambda x: x["name"])
        manifest[c_name] = {
            "collection": c_name,
            "indexCount": len(cleaned_indexes),
            "indexes": cleaned_indexes
        }

    idx_out = Path(f"artifacts/{prefix}_indexes.json")
    with open(idx_out, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)

    client.close()
    print(f"[{prefix}] Collections: {len(col_names)}, Total Docs: {total_docs}")
    print(f"Saved: {doc_out} and {idx_out}")

if __name__ == "__main__":
    import sys
    prefix = sys.argv[1] if len(sys.argv) > 1 else "stage8_3_9_1_1_pre"
    take_snapshots(prefix)

