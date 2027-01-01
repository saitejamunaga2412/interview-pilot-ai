import json
import hashlib
from datetime import datetime, timezone
from pymongo import MongoClient
from bson import ObjectId

def run_backup():
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai"]

    id1 = ObjectId("6a8b006899920ee9b17f74b7")
    id2 = ObjectId("6a8b006899920ee9b17f74bc")

    docs = list(db["questions"].find({"_id": {"$in": [id1, id2]}}).sort("_id", 1))

    def json_serial(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, ObjectId):
            return str(obj)
        raise TypeError(f"Type {type(obj)} not serializable")

    backup_filename = "backend/backups/dsa_questions_backup_20261105_230500.json"
    json_content = json.dumps(docs, default=json_serial, indent=2, sort_keys=True)

    with open(backup_filename, "w", encoding="utf-8") as f:
        f.write(json_content)

    sha256 = hashlib.sha256(json_content.encode("utf-8")).hexdigest()
    sha256_filename = backup_filename + ".sha256"
    with open(sha256_filename, "w", encoding="utf-8") as f:
        f.write(sha256)

    print(f"Backup saved to {backup_filename} ({len(docs)} documents)")
    print(f"Backup SHA-256: {sha256}")

if __name__ == "__main__":
    run_backup()

