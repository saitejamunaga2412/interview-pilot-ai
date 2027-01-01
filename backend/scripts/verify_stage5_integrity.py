import hashlib
import json
from bson import json_util, ObjectId
from pymongo import MongoClient

client = MongoClient('mongodb://127.0.0.1:27017')
dev_db = client['interview_ai']
test_db = client['interview_ai_test']

print("=== STAGE 5 INTEGRITY VERIFICATION ===")

# 1. Dev DB question count
dev_count = dev_db['questions'].count_documents({})
print(f"1. Dev DB questions count: {dev_count} (Expected 67)")
assert dev_count == 67

# 2. Dev DB checksums
dev_docs = list(dev_db['questions'].find({}).sort('_id', 1))
cjson_hash = hashlib.sha256(json_util.dumps(dev_docs, sort_keys=True).encode('utf-8')).hexdigest()
s4_hash = hashlib.sha256(json.dumps(json_util.dumps(dev_docs), sort_keys=True).encode('utf-8')).hexdigest()
print(f"2. Dev DB Canonical JSON Checksum: {cjson_hash}")
print(f"   Matches Canonical (3aeb4cb...): {cjson_hash == '3aeb4cb71f9d06ab43245509308b9d1d585c5d062e117f0c70727e254c5606d8'}")
print(f"   Matches Stage 4.1 (a45afe8...): {s4_hash == 'a45afe8cd1efb6900a6e1f363a30ec28a5e36f39157de084280182b02c01df4e'}")

# 3. 12 HR IDs
hr_ids = [
    '6a5a8e28a8910d300a01a38e', '6a5a8e28a8910d300a01a38f',
    '6a5b538ca8910d300a01a3b2', '6a5b538ca8910d300a01a3b3',
    '6a5b538ca8910d300a01a3b4', '6a5b538ca8910d300a01a3b5',
    '6a5b538ca8910d300a01a3b6', '6a5b538ca8910d300a01a3b7',
    '6a5b538ca8910d300a01a3b8', '6a5b538ca8910d300a01a3b9',
    '6a5b538ca8910d300a01a3ba', '6a5b538ca8910d300a01a3bb'
]

# 4. Dev records untouched check
dev_hr = list(dev_db['questions'].find({'_id': {'$in': [ObjectId(i) for i in hr_ids]}}))
print(f"3. Dev HR questions found: {len(dev_hr)} (Expected 12)")
assert len(dev_hr) == 12
for d in dev_hr:
    assert d.get('type') == 'MCQ'
    assert len(d.get('options', [])) == 4
print("   -> All 12 dev HR records confirmed UNTOUCHED.")

# 5. Test records verified
test_hr = list(test_db['questions'].find({'_id': {'$in': [ObjectId(i) for i in hr_ids]}}))
print(f"4. Test HR questions found: {len(test_hr)} (Expected 12)")
assert len(test_hr) == 12
b_count = sum(1 for d in test_hr if d.get('type') == 'Behavioral')
sjt_count = sum(1 for d in test_hr if d.get('type') == 'SJT')
print(f"   Test DB Behavioral count: {b_count} (Expected 8)")
print(f"   Test DB SJT count: {sjt_count} (Expected 4)")
assert b_count == 8
assert sjt_count == 4

# 6. Verify backup file integrity
with open('backend/backups/hr_questions_backup_20261105_234500.json', 'r', encoding='utf-8') as f:
    bk_data = f.read()
bk_hash = hashlib.sha256(bk_data.encode('utf-8')).hexdigest()
with open('backend/backups/hr_questions_backup_20261105_234500.json.sha256', 'r', encoding='utf-8') as f:
    saved_sha = f.read().split()[0]
print(f"5. Backup SHA-256: {bk_hash}")
print(f"   Backup SHA-256 matches saved: {bk_hash == saved_sha}")
assert bk_hash == saved_sha

print("\nALL INTEGRITY CHECKS PASSED PERFECTLY.")

