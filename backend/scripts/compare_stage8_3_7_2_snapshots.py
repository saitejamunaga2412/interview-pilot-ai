# -*- coding: utf-8 -*-
import json
import sys

def main():
    pre_snap = json.load(open("artifacts/stage8_3_7_2_pre_snapshot.json", encoding="utf-8"))
    post_snap = json.load(open("artifacts/stage8_3_7_2_post_snapshot.json", encoding="utf-8"))

    pre_idx = json.load(open("artifacts/stage8_3_7_2_pre_indexes.json", encoding="utf-8"))
    post_idx = json.load(open("artifacts/stage8_3_7_2_post_indexes.json", encoding="utf-8"))

    # Compare document snapshots
    print("=== Document Snapshot Comparison (interview_ai) ===")
    print(f"Pre collections:  {pre_snap['collections_count']}, Total docs: {pre_snap['total_documents']:,}")
    print(f"Post collections: {post_snap['collections_count']}, Total docs: {post_snap['total_documents']:,}")
    assert pre_snap['collections_count'] == post_snap['collections_count']
    assert pre_snap['total_documents'] == post_snap['total_documents']

    diff_collections = []
    for col, data in pre_snap['collections'].items():
        post_data = post_snap['collections'].get(col)
        if not post_data:
            diff_collections.append(f"Missing collection in post: {col}")
        elif data['count'] != post_data['count'] or data['digest'] != post_data['digest']:
            diff_collections.append(f"Digest/count mismatch in {col}: pre={data} vs post={post_data}")

    print(f"Collection mismatches: {len(diff_collections)}")
    if diff_collections:
        for d in diff_collections:
            print("  ", d)
        sys.exit(1)
    else:
        print(">>> 100% CRYPTOGRAPHIC DOCUMENT SNAPSHOT MATCH! 0 MUTATIONS! <<<")

    # Compare index manifests
    print("\n=== Index Manifest Comparison (interview_ai) ===")
    assert len(pre_idx) == len(post_idx)
    diff_indexes = []
    for col, data in pre_idx.items():
        post_data = post_idx.get(col)
        if data != post_data:
            diff_indexes.append(col)
    print(f"Index mismatches: {len(diff_indexes)}")
    if diff_indexes:
        for col in diff_indexes:
            print(f"  Index diff on {col}")
        sys.exit(1)
    else:
        print(">>> 100% INDEX MANIFEST MATCH! 0 INDEX MUTATIONS! <<<")

if __name__ == "__main__":
    main()

