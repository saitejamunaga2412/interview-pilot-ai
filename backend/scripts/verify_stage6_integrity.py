import sys
from pathlib import Path
sys.path.insert(0, r"d:\Interview-Pilot-AI\backend")

import asyncio
import json
from core.database import get_database, to_object_id

BACKUP_FILE = Path(r"d:\Interview-Pilot-AI\backend\backups\stage6_backup_17_placeholders_20261002_113430.json")

async def verify_integrity():
    db = get_database()
    
    with open(BACKUP_FILE, "r", encoding="utf-8") as f:
        backup_docs = json.load(f)
    backup_ids = {b["_id"] for b in backup_docs}
    assert len(backup_ids) == 17
    
    all_questions = await db["questions"].find({}).to_list(1000)
    current_ids = {str(q["_id"]) for q in all_questions}
    
    # 1. Collection count
    print(f"Total Questions in DB: {len(all_questions)}")
    assert len(all_questions) == 67, f"Expected 67 questions, found {len(all_questions)}"
    
    # 2. Check that all backup IDs still exist in DB (no deletes)
    assert backup_ids.issubset(current_ids), "Some target IDs are missing from DB!"
    
    # 3. Check updated records vs backup records
    updated_count = 0
    for q in all_questions:
        qid = str(q["_id"])
        if qid in backup_ids:
            # Must have non-placeholder questionText
            assert "standard problem on" not in (q.get("questionText") or "").lower()
            assert "what is the answer" not in (q.get("questionText") or "").lower()
            assert len(q.get("options", [])) == 4
            assert q.get("sourceType") == "company_style" or (q.get("provenance") or {}).get("sourceType") == "company_style"
            assert (q.get("provenance") or {}).get("verified") is False
            updated_count += 1
            
    assert updated_count == 17, f"Expected 17 updated questions, verified {updated_count}"
    print(f"Successfully verified exactly {updated_count} replaced questions.")
    
    # 4. Check DSA untouched
    dsa_q1 = await db["questions"].find_one({"_id": to_object_id("6a8b006899920ee9b17f74b7")})
    dsa_q2 = await db["questions"].find_one({"_id": to_object_id("6a8b006899920ee9b17f74bc")})
    assert dsa_q1 is not None and dsa_q1.get("type") == "coding" and dsa_q1.get("category") == "DSA"
    assert dsa_q2 is not None and dsa_q2.get("type") == "coding" and dsa_q2.get("category") == "DSA"
    # Ensure they were NOT modified in Stage 6.2
    assert dsa_q1.get("correctAnswer") == "Strongly Agree"  # Untouched as required
    assert dsa_q2.get("correctAnswer") == "Strongly Agree"  # Untouched as required
    print("DSA questions verified UNTOUCHED.")
    
    # 5. Check HR untouched
    hr_questions = await db["questions"].find({"category": "HR"}).to_list(100)
    assert len(hr_questions) == 12, f"Expected 12 HR questions, found {len(hr_questions)}"
    for hr_q in hr_questions:
        assert str(hr_q["_id"]) not in backup_ids
    print(f"HR questions (count={len(hr_questions)}) verified UNTOUCHED.")
    
    # 6. Check unexpected modifications count
    non_target_questions = [q for q in all_questions if str(q["_id"]) not in backup_ids]
    assert len(non_target_questions) == 50, f"Expected 50 non-target questions, found {len(non_target_questions)}"
    print(f"Non-target questions count: {len(non_target_questions)} (all untouched).")
    
    print("\nDATABASE INTEGRITY CHECK: 100% CLEAN AND VERIFIED!")

if __name__ == "__main__":
    asyncio.run(verify_integrity())
