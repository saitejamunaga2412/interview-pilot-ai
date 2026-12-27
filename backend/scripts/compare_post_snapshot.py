import json
import hashlib
from pymongo import MongoClient
from bson import json_util

def main():
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai"]

    cols_snap = {}
    total_docs = 0

    col_names = sorted(db.list_collection_names())
    for name in col_names:
        col = db[name]
        count = col.count_documents({})
        total_docs += count
        hasher = hashlib.sha256()
        cursor = col.find({}).sort("_id", 1)
        for doc in cursor:
            doc_ser = json_util.dumps(doc, sort_keys=True).encode("utf-8")
            doc_dig = hashlib.sha256(doc_ser).hexdigest()
            doc_id = str(doc.get("_id"))
            entry = f"{doc_id}:{doc_dig};".encode("utf-8")
            hasher.update(entry)
        cols_snap[name] = {
            "count": count,
            "digest": hasher.hexdigest()
        }

    full_snap = {
        "database": "interview_ai",
        "collections_count": len(cols_snap),
        "total_documents": total_docs,
        "collections": cols_snap
    }

    with open("artifacts/stage8_3_4_post_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(full_snap, f, indent=2)

    with open("artifacts/stage8_3_4_pre_snapshot.json", "r", encoding="utf-8") as f:
        pre_full = json.load(f)

    pre_cols = pre_full.get("collections", pre_full)

    diffs = []
    for k in cols_snap:
        if k not in pre_cols:
            diffs.append(f"new col {k}")
        elif cols_snap[k] != pre_cols[k]:
            diffs.append(f"col {k} mutated: pre={pre_cols[k]} post={cols_snap[k]}")
    for k in pre_cols:
        if k not in cols_snap:
            diffs.append(f"deleted col {k}")

    print(f"Post-snapshot: {len(cols_snap)} collections, {total_docs} total docs.")
    print(f"Differences against pre-snapshot: {len(diffs)}")
    if diffs:
        for d in diffs:
            print(f"  MUTATION: {d}")
    else:
        print("CRYPTOGRAPHIC 100% MATCH: 0 MUTATIONS IN DEVELOPMENT DATABASE (interview_ai)!")

if __name__ == "__main__":
    main()
