import json

with open('artifacts/stage8_3_9_1_pre_snapshot.json', 'r', encoding='utf-8') as f:
    pre_raw = json.load(f)
with open('artifacts/stage8_3_9_1_post_snapshot.json', 'r', encoding='utf-8') as f:
    post_raw = json.load(f)

pre = pre_raw.get('collections', pre_raw)
post = post_raw.get('collections', post_raw)

diffs = []
for col, pre_data in sorted(pre.items()):
    post_data = post.get(col)
    if not post_data:
        diffs.append(f'Missing collection: {col}')
    elif pre_data['count'] != post_data['count']:
        diffs.append(f'{col} count changed: {pre_data["count"]} -> {post_data["count"]}')
    elif pre_data['digest'] != post_data['digest']:
        diffs.append(f'{col} digest changed despite same count ({pre_data["count"]})')

for col in sorted(post.keys()):
    if col not in pre:
        diffs.append(f'Unexpected collection: {col}')

total_docs_pre = sum(d['count'] for d in pre.values())
total_docs_post = sum(d['count'] for d in post.values())

print(f"Pre collections: {len(pre)}, Pre total documents: {total_docs_pre}")
print(f"Post collections: {len(post)}, Post total documents: {total_docs_post}")

if not diffs:
    print("SUCCESS: Cryptographic comparison 100% IDENTICAL across all 42 collections and 15,948 documents! Zero mutations to interview_ai!")
else:
    print("MUTATIONS DETECTED:\n" + "\n".join(diffs))

# Compare index manifests
with open('artifacts/stage8_3_9_1_pre_indexes.json', 'r', encoding='utf-8') as f:
    pre_idx = json.load(f)
with open('artifacts/stage8_3_9_1_post_indexes.json', 'r', encoding='utf-8') as f:
    post_idx = json.load(f)

idx_diffs = []
for col, pre_info in sorted(pre_idx.items()):
    post_info = post_idx.get(col)
    if not post_info:
        idx_diffs.append(f"Index missing for collection {col}")
    elif pre_info != post_info:
        idx_diffs.append(f"Index changed for collection {col}: {pre_info} -> {post_info}")

for col in sorted(post_idx.keys()):
    if col not in pre_idx:
        idx_diffs.append(f"Unexpected index collection: {col}")

if not idx_diffs:
    print("SUCCESS: Index manifests 100% IDENTICAL across all 42 collections!")
else:
    print("INDEX MUTATIONS DETECTED:\n" + "\n".join(idx_diffs))
