import sys
from pathlib import Path
sys.path.insert(0, r"d:\Interview-Pilot-AI\backend")

import asyncio
import json
import hashlib
from datetime import datetime, timezone
from core.database import get_database, to_object_id, serialize_doc

TARGET_17_IDS = [
    "6a5b538ca8910d300a01a3a1", "6a5b538ca8910d300a01a3a2", "6a5b538ca8910d300a01a3a3",
    "6a5b538ca8910d300a01a3a4", "6a5b538ca8910d300a01a3a5", "6a5b538ca8910d300a01a3a6",
    "6a5b538ca8910d300a01a3a7", "6a5b538ca8910d300a01a3a8", "6a5b538ca8910d300a01a3a9",
    "6a5b538ca8910d300a01a3aa", "6a5b538ca8910d300a01a3ab", "6a5b538ca8910d300a01a3ac",
    "6a5b538ca8910d300a01a3ad", "6a5b538ca8910d300a01a3ae", "6a5b538ca8910d300a01a3af",
    "6a5b538ca8910d300a01a3b0", "6a5b538ca8910d300a01a3b1"
]

async def create_backup():
    db = get_database()
    oids = [to_object_id(qid) for qid in TARGET_17_IDS]
    docs = await db["questions"].find({"_id": {"$in": oids}}).to_list(100)
    
    assert len(docs) == 17, f"Expected 17 documents in DB, found {len(docs)}"
    
    # Sort docs by ID for deterministic hashing
    docs_sorted = sorted(docs, key=lambda x: str(x["_id"]))
    serialized = serialize_doc(docs_sorted)
    
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = Path(r"d:\Interview-Pilot-AI\backend\backups")
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"stage6_backup_17_placeholders_{ts}.json"
    
    content = json.dumps(serialized, indent=2, default=str)
    with open(backup_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    
    print("=== BACKUP VALIDATION ===")
    print(f"Backup Path: {backup_path}")
    print(f"Records Present: {len(serialized)}")
    print(f"SHA256 Checksum: {sha256}")
    print("=========================")
    
    return str(backup_path), sha256

if __name__ == "__main__":
    asyncio.run(create_backup())
