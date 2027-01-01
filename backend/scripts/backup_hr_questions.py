import sys
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient

backend_dir = Path(__file__).resolve().parent.parent
backup_dir = backend_dir / "backups"
backup_dir.mkdir(parents=True, exist_ok=True)

timestamp_str = "20261105_234500"
backup_file = backup_dir / f"hr_questions_backup_{timestamp_str}.json"
sha_file = backup_dir / f"hr_questions_backup_{timestamp_str}.json.sha256"

client = MongoClient("mongodb://127.0.0.1:27017")
db = client["interview_ai"]

# Fetch all 12 original HR questions from development database (READ-ONLY)
hr_docs = list(db["questions"].find({"category": "HR"}).sort("_id", 1))

# Convert to JSON serializable
from bson import json_util
json_data = json_util.dumps(hr_docs, indent=2)

with open(backup_file, "w", encoding="utf-8") as f:
    f.write(json_data)

sha256_hash = hashlib.sha256(json_data.encode("utf-8")).hexdigest()

with open(sha_file, "w", encoding="utf-8") as f:
    f.write(f"{sha256_hash}  {backup_file.name}\n")

print(f"Exported {len(hr_docs)} HR question records to: {backup_file}")
print(f"SHA-256 Checksum: {sha256_hash}")

