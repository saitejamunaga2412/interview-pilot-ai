# -*- coding: utf-8 -*-
import hashlib
import json
import sys
from pathlib import Path
from bson import json_util
from pymongo import MongoClient

def compute_full_snapshot(output_path: str):
    c = MongoClient("mongodb://127.0.0.1:27017")
    db = c["interview_ai"]
    snapshot = {}
    total_docs = 0

    cols = sorted(db.list_collection_names())
    for col_name in cols:
        col = db[col_name]
        count = col.count_documents({})
        total_docs += count
        hasher = hashlib.sha256()
        cursor = col.find({}).sort("_id", 1)
        for doc in cursor:
            doc_serialized = json_util.dumps(doc, sort_keys=True).encode("utf-8")
            doc_digest = hashlib.sha256(doc_serialized).hexdigest()
            doc_id = str(doc.get("_id"))
            entry = f"{doc_id}:{doc_digest};".encode("utf-8")
            hasher.update(entry)
        snapshot[col_name] = {
            "count": count,
            "digest": hasher.hexdigest()
        }

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "database": "interview_ai",
            "collections_count": len(snapshot),
            "total_documents": total_docs,
            "collections": snapshot
        }, f, indent=2)

    print(f"SNAPSHOT SAVED: {out_file} ({len(snapshot)} collections, {total_docs:,} documents)")
    c.close()

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "artifacts/stage8_3_1_4_pre_snapshot.json"
    compute_full_snapshot(out)

