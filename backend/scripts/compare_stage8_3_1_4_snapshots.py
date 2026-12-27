# -*- coding: utf-8 -*-
import json

def compare_snapshots(pre_path, post_path):
    with open(pre_path, "r", encoding="utf-8") as f:
        pre = json.load(f)
    with open(post_path, "r", encoding="utf-8") as f:
        post = json.load(f)

    diffs = []
    cols = sorted(set(list(pre["collections"].keys()) + list(post["collections"].keys())))
    for c in cols:
        c_pre = pre["collections"].get(c)
        c_post = post["collections"].get(c)
        if not c_pre:
            diffs.append(f"New collection '{c}' created")
        elif not c_post:
            diffs.append(f"Collection '{c}' missing in post")
        elif c_pre["count"] != c_post["count"]:
            diffs.append(f"Collection '{c}' count changed: {c_pre['count']} -> {c_post['count']}")
        elif c_pre["digest"] != c_post["digest"]:
            diffs.append(f"Collection '{c}' digest mutated despite same count ({c_pre['count']})")

    if diffs:
        print(f"MUTATIONS DETECTED ({len(diffs)}):")
        for d in diffs:
            print(f"  - {d}")
        return False
    else:
        print(f"✓ 100% CRYPTOGRAPHIC MATCH: All {len(cols)} collections and {pre['total_documents']:,} documents in 'interview_ai' remain completely untouched.")
        return True

if __name__ == "__main__":
    compare_snapshots("artifacts/stage8_3_1_4_pre_snapshot.json", "artifacts/stage8_3_1_4_post_snapshot.json")

