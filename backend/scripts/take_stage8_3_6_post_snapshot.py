# -*- coding: utf-8 -*-
"""
backend/scripts/take_stage8_3_6_post_snapshot.py

Captures post-verification snapshot of documents and index manifests on protected DB interview_ai.
Performs full cryptographic SHA-256 and index comparison against pre-verification snapshots.
"""

import hashlib
import json
import sys
from pathlib import Path
from bson import json_util
from pymongo import MongoClient

def capture_post_and_compare():
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai"]

    # 1. Document Snapshot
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

    post_snap_path = Path("artifacts/stage8_3_6_post_snapshot.json")
    with open(post_snap_path, "w", encoding="utf-8") as f:
        json.dump({
            "database": "interview_ai",
            "collections_count": len(snapshot),
            "total_documents": total_docs,
            "collections": snapshot
        }, f, indent=2)
    print(f"POST-SNAPSHOT SAVED: {post_snap_path} ({len(snapshot)} collections, {total_docs:,} documents)")

    # 2. Index Manifest
    index_manifest = {}
    for col_name in cols:
        col = db[col_name]
        indexes = []
        for idx in col.list_indexes():
            indexes.append({
                "key": dict(idx.get("key", {})),
                "name": idx.get("name"),
                "sparse": bool(idx.get("sparse", False)),
                "unique": bool(idx.get("unique", False))
            })
        indexes.sort(key=lambda x: x["name"])
        index_manifest[col_name] = {
            "collection": col_name,
            "indexCount": len(indexes),
            "indexes": indexes
        }

    post_idx_path = Path("artifacts/stage8_3_6_post_indexes.json")
    with open(post_idx_path, "w", encoding="utf-8") as f:
        json.dump(index_manifest, f, indent=2)
    print(f"POST-INDEX MANIFEST SAVED: {post_idx_path} ({len(index_manifest)} collections)")

    client.close()

    # 3. Compare with Pre-Snapshot
    pre_snap = json.load(open("artifacts/stage8_3_6_pre_snapshot.json", encoding="utf-8"))
    post_snap = json.load(open(post_snap_path, encoding="utf-8"))

    pre_idx = json.load(open("artifacts/stage8_3_6_pre_indexes.json", encoding="utf-8"))
    post_idx = json.load(open(post_idx_path, encoding="utf-8"))

    print("\n" + "=" * 60)
    print("STAGE 8.3.6 DATABASE ISOLATION VERIFICATION (interview_ai)")
    print("=" * 60)
    print(f"Pre collections:  {pre_snap['collections_count']}, Total docs: {pre_snap['total_documents']:,}")
    print(f"Post collections: {post_snap['collections_count']}, Total docs: {post_snap['total_documents']:,}")

    assert pre_snap['collections_count'] == post_snap['collections_count'], "Collection count changed!"
    assert pre_snap['total_documents'] == post_snap['total_documents'], "Total document count changed!"

    diff_collections = []
    for col, data in pre_snap['collections'].items():
        pdata = post_snap['collections'].get(col)
        if not pdata or data['count'] != pdata['count'] or data['digest'] != pdata['digest']:
            diff_collections.append(col)

    if diff_collections:
        print(f"FAILED: Document mutations detected in {diff_collections}")
        sys.exit(1)
    else:
        print("✓ 100% CRYPTOGRAPHIC DOCUMENT SNAPSHOT MATCH (0 MUTATIONS)")

    diff_indexes = []
    for col, idxs in pre_idx.items():
        pidxs = post_idx.get(col)
        if idxs != pidxs:
            diff_indexes.append(col)

    if diff_indexes:
        print(f"FAILED: Index mutations detected in {diff_indexes}")
        sys.exit(1)
    else:
        print("✓ 100% INDEX MANIFEST MATCH (0 INDEX MUTATIONS)")
    print("=" * 60)

if __name__ == "__main__":
    capture_post_and_compare()
