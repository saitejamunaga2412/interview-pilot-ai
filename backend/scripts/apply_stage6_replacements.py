import sys
from pathlib import Path
sys.path.insert(0, r"d:\Interview-Pilot-AI\backend")

import asyncio
import json
from datetime import datetime, timezone
from core.database import get_database, to_object_id, serialize_doc
from scripts.migrate_question_metadata import MIGRATION_MAPPINGS

REPLACEMENTS_FILE = Path(r"C:\Users\shanm\.gemini\antigravity-ide\brain\9f791500-fb55-4a11-8249-9388fcb2a25b\scratch\proposed_stage6_replacements.json")
BACKUP_FILE = Path(r"d:\Interview-Pilot-AI\backend\backups\stage6_backup_17_placeholders_20261002_113430.json")

async def apply_replacements():
    db = get_database()
    
    with open(REPLACEMENTS_FILE, "r", encoding="utf-8") as f:
        replacements = json.load(f)
    assert len(replacements) == 17, f"Expected 17 replacements, got {len(replacements)}"
    
    with open(BACKUP_FILE, "r", encoding="utf-8") as f:
        backup_docs = json.load(f)
    assert len(backup_docs) == 17, f"Expected 17 backup documents, got {len(backup_docs)}"
    backup_map = {b["_id"]: b for b in backup_docs}

    # Pre-check database state
    initial_count = await db["questions"].count_documents({})
    assert initial_count == 67, f"Expected initial count 67, got {initial_count}"
    
    initial_placeholders = await db["questions"].count_documents({
        "$or": [
            {"questionText": {"$regex": "standard problem on", "$options": "i"}},
            {"questionText": {"$regex": "what is the answer", "$options": "i"}}
        ]
    })
    print(f"Pre-update Questions Count: {initial_count}")
    print(f"Pre-update Placeholders Count: {initial_placeholders}")
    
    successful_updates = []
    
    try:
        for rep in replacements:
            qid_str = rep["_id"]
            oid = to_object_id(qid_str)
            assert oid is not None, f"Invalid ObjectId {qid_str}"
            
            existing = await db["questions"].find_one({"_id": oid})
            if not existing:
                raise RuntimeError(f"Target question {qid_str} not found in database!")
                
            # Match migration mapping topic name
            map_info = MIGRATION_MAPPINGS.get(qid_str, {})
            canonical_topic_name = map_info.get("topic", rep.get("topic", "Aptitude"))
            canonical_sub_cat = map_info.get("subCategory", rep.get("subCategory", ""))
            
            update_payload = {
                "title": rep["title"],
                "questionText": rep["questionText"],
                "options": rep["options"],
                "correctAnswer": rep["correctAnswer"],
                "explanation": rep["explanation"],
                "category": "Aptitude",
                "type": "MCQ",
                "topicId": rep["topicId"],
                "topic": canonical_topic_name,
                "subCategory": canonical_sub_cat,
                "difficulty": rep.get("difficulty", "Medium"),
                "questionSource": "company_style",
                "companyName": rep.get("companyName", ""),
                "companies": rep.get("companies", []),
                "examName": "",
                "verified": False,
                "provenance": {
                    "sourceType": "company_style",
                    "verified": False,
                    "references": [],
                    "verificationStatus": "UNVERIFIED"
                },
                "updatedAt": datetime.now(timezone.utc)
            }
            
            res = await db["questions"].update_one({"_id": oid}, {"$set": update_payload})
            if res.matched_count != 1:
                raise RuntimeError(f"Update failed for {qid_str}: matched {res.matched_count}")
                
            successful_updates.append(qid_str)
            print(f"Successfully updated [{len(successful_updates)}/17]: {qid_str} ({rep['topicId']})")
            
    except Exception as e:
        print(f"\n[ERROR OCCURRED]: {e}")
        print("Initiating automatic rollback of modified documents...")
        for roll_id in successful_updates:
            roll_doc = backup_map[roll_id]
            roll_oid = to_object_id(roll_id)
            # Remove string _id from payload before update
            doc_to_restore = {k: v for k, v in roll_doc.items() if k != "_id"}
            await db["questions"].replace_one({"_id": roll_oid}, doc_to_restore)
            print(f"Rolled back {roll_id}")
        raise
        
    # Post-update verification
    final_count = await db["questions"].count_documents({})
    final_placeholders = await db["questions"].count_documents({
        "$or": [
            {"questionText": {"$regex": "standard problem on", "$options": "i"}},
            {"questionText": {"$regex": "what is the answer", "$options": "i"}}
        ]
    })
    
    print("\n=== POST-UPDATE SUMMARY ===")
    print(f"Total Questions in DB: {final_count} (Expected: 67)")
    print(f"Updated Target IDs: {len(successful_updates)} (Expected: 17)")
    print(f"Remaining Placeholders: {final_placeholders} (Expected: 0)")
    
    assert final_count == 67, f"Expected 67 questions, found {final_count}"
    assert len(successful_updates) == 17, f"Expected 17 updates, found {len(successful_updates)}"
    assert final_placeholders == 0, f"Expected 0 placeholders, found {final_placeholders}"
    
    print("ALL POST-UPDATE ASSERTIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(apply_replacements())
