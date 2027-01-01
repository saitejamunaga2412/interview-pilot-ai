import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import asyncio
import json
import hashlib
from datetime import datetime, timezone
from core.database import get_database, serialize_doc

async def create_backup():
    db = get_database()
    questions = await db["questions"].find({}).to_list(1000)
    count = len(questions)
    
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_dir = Path(__file__).resolve().parent.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    
    backup_path = backup_dir / f"questions_backup_{timestamp}.json"
    checksum_path = backup_dir / f"questions_backup_{timestamp}.json.sha256"
    
    serialized = serialize_doc(questions)
    content_bytes = json.dumps(serialized, indent=2).encode("utf-8")
    sha256_hash = hashlib.sha256(content_bytes).hexdigest()
    
    with open(backup_path, "wb") as f:
        f.write(content_bytes)
        
    with open(checksum_path, "w", encoding="utf-8") as f:
        f.write(f"{sha256_hash}  {backup_path.name}\n")
        
    # Verification
    if not backup_path.exists() or backup_path.stat().st_size == 0:
        raise RuntimeError("Backup failed: file does not exist or is empty")
        
    with open(backup_path, "rb") as f:
        verified_hash = hashlib.sha256(f.read()).hexdigest()
        
    if verified_hash != sha256_hash:
        raise RuntimeError("Backup integrity check failed: hash mismatch")
        
    print(json.dumps({
        "status": "SUCCESS",
        "backup_path": str(backup_path),
        "timestamp": timestamp,
        "record_count": count,
        "sha256": sha256_hash,
        "size_bytes": backup_path.stat().st_size
    }, indent=2))

if __name__ == "__main__":
    asyncio.run(create_backup())
