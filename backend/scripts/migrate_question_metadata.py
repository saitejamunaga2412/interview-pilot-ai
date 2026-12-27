import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import argparse
import asyncio
import json
from datetime import datetime, timezone
from core.database import get_database, to_object_id

MIGRATION_MAPPINGS = {
    # 1. HR questions
    "6a5a8e28a8910d300a01a38e": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Behavioral", "topicId": "hr-interview"
    },
    "6a5a8e28a8910d300a01a38f": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Motivation", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b2": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Self Introduction", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b3": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Strengths", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b4": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Weakness", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b5": {
        "category": "HR", "type": "SJT", "topic": "Behavioral Interview",
        "subCategory": "Teamwork", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b6": {
        "category": "HR", "type": "SJT", "topic": "Behavioral Interview",
        "subCategory": "Leadership", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b7": {
        "category": "HR", "type": "SJT", "topic": "Behavioral Interview",
        "subCategory": "Conflict", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b8": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Projects", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3b9": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Internship", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3ba": {
        "category": "HR", "type": "Behavioral", "topic": "Behavioral Interview",
        "subCategory": "Goals", "topicId": "hr-interview"
    },
    "6a5b538ca8910d300a01a3bb": {
        "category": "HR", "type": "SJT", "topic": "Behavioral Interview",
        "subCategory": "Company specific", "topicId": "hr-interview"
    },

    # 2. Coding questions
    "6a8b006899920ee9b17f74b7": {
        "category": "DSA", "type": "coding", "topic": "Sliding Window",
        "subCategory": "Sliding Window", "topicId": "sliding-window", "options": []
    },
    "6a8b006899920ee9b17f74bc": {
        "category": "DSA", "type": "coding", "topic": "Two Pointers",
        "subCategory": "Two Pointers", "topicId": "two-pointers", "options": []
    },

    # 3. Aptitude - Time & Work
    "6a5b538ca8910d300a01a3a8": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b248a35b19070e8167bb4": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b248a35b19070e8167bb5": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b29a935b19070e8167bc5": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b2d7cac7a45d0bb0602fa": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b2d7cac7a45d0bb060301": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },
    "6a8b305e612992e3dae40e6c": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time & Work",
        "subCategory": "Time & Work", "topicId": "time-and-work"
    },

    # 4. Aptitude - Profit & Loss
    "6a5b538ca8910d300a01a3a6": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },
    "6a8b248a35b19070e8167bb2": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },
    "6a8b248a35b19070e8167bb3": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },
    "6a8b29a935b19070e8167bc4": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },
    "6a8b305e612992e3dae40e6a": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },
    "6a8b305e612992e3dae40e6b": {
        "category": "Aptitude", "type": "MCQ", "topic": "Profit & Loss",
        "subCategory": "Profit & Loss", "topicId": "profit-and-loss"
    },

    # 5. Aptitude - Percentages
    "6a5b538ca8910d300a01a3a3": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b246935b19070e8167bae": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b246935b19070e8167baf": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b246935b19070e8167bb0": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b246935b19070e8167bb1": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b29a935b19070e8167bc3": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b305e612992e3dae40e67": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b305e612992e3dae40e68": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },
    "6a8b305e612992e3dae40e69": {
        "category": "Aptitude", "type": "MCQ", "topic": "Percentages",
        "subCategory": "Percentages", "topicId": "percentages"
    },

    # 6. Aptitude - Ratio & Proportion
    "6a5b538ca8910d300a01a3a4": {
        "category": "Aptitude", "type": "MCQ", "topic": "Ratio & Proportion",
        "subCategory": "Ratio & Proportion", "topicId": "ratio-and-proportion"
    },
    "6a5b538ca8910d300a01a3ad": {
        "category": "Aptitude", "type": "MCQ", "topic": "Ratio & Proportion",
        "subCategory": "Ages", "topicId": "ratio-and-proportion"
    },
    "6a8b2d7cac7a45d0bb0602fc": {
        "category": "Aptitude", "type": "MCQ", "topic": "Ratio & Proportion",
        "subCategory": "Ratio & Proportion", "topicId": "ratio-and-proportion"
    },
    "6a8b305e612992e3dae40e6d": {
        "category": "Aptitude", "type": "MCQ", "topic": "Ratio & Proportion",
        "subCategory": "Ratio & Proportion", "topicId": "ratio-and-proportion"
    },

    # 7. Aptitude - Time, Speed & Distance / Trains / Boats
    "6a5a8e28a8910d300a01a390": {
        "category": "Aptitude", "type": "MCQ", "topic": "Problems on Trains",
        "subCategory": "Trains", "topicId": "problems-on-trains"
    },
    "6a5b538ca8910d300a01a3aa": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time, Speed & Distance",
        "subCategory": "Time Speed Distance", "topicId": "time-speed-distance"
    },
    "6a5b538ca8910d300a01a3ab": {
        "category": "Aptitude", "type": "MCQ", "topic": "Problems on Trains",
        "subCategory": "Trains", "topicId": "problems-on-trains"
    },
    "6a5b538ca8910d300a01a3ac": {
        "category": "Aptitude", "type": "MCQ", "topic": "Time, Speed & Distance",
        "subCategory": "Boats", "topicId": "time-speed-distance"
    },
    "6a8b2d7cac7a45d0bb0602fd": {
        "category": "Aptitude", "type": "MCQ", "topic": "Problems on Trains",
        "subCategory": "Trains", "topicId": "problems-on-trains"
    },

    # 8. Aptitude - Number System / Simplification
    "6a5b538ca8910d300a01a3a1": {
        "category": "Aptitude", "type": "MCQ", "topic": "Number System",
        "subCategory": "Number System", "topicId": "number-system"
    },
    "6a5b538ca8910d300a01a3a2": {
        "category": "Aptitude", "type": "MCQ", "topic": "Number System",
        "subCategory": "Simplification", "topicId": "number-system"
    },
    "6a8b2d7cac7a45d0bb0602fe": {
        "category": "Aptitude", "type": "MCQ", "topic": "Number System",
        "subCategory": "Number System", "topicId": "number-system"
    },

    # 9. Aptitude - Averages
    "6a5b538ca8910d300a01a3a5": {
        "category": "Aptitude", "type": "MCQ", "topic": "Averages",
        "subCategory": "Averages", "topicId": "averages"
    },

    # 10. Aptitude - Pipes & Cisterns
    "6a5b538ca8910d300a01a3a9": {
        "category": "Aptitude", "type": "MCQ", "topic": "Pipes & Cisterns",
        "subCategory": "Pipes & Cisterns", "topicId": "pipes-and-cisterns"
    },

    # 11. Aptitude - Interest (Simple & Compound)
    "6a5b538ca8910d300a01a3a7": {
        "category": "Aptitude", "type": "MCQ", "topic": "Simple Interest",
        "subCategory": "SI & CI", "topicId": "simple-interest"
    },
    "6a8b2d7cac7a45d0bb060302": {
        "category": "Aptitude", "type": "MCQ", "topic": "Simple Interest",
        "subCategory": "SI & CI", "topicId": "simple-interest"
    },

    # 12. Aptitude - Permutations & Combinations
    "6a5b538ca8910d300a01a3ae": {
        "category": "Aptitude", "type": "MCQ", "topic": "Permutation & Combination",
        "subCategory": "Permutation", "topicId": "permutation-and-combination"
    },
    "6a5b538ca8910d300a01a3af": {
        "category": "Aptitude", "type": "MCQ", "topic": "Permutation & Combination",
        "subCategory": "Combination", "topicId": "permutation-and-combination"
    },
    "6a8b2d7cac7a45d0bb060303": {
        "category": "Aptitude", "type": "MCQ", "topic": "Permutation & Combination",
        "subCategory": "Permutation & Combination", "topicId": "permutation-and-combination"
    },

    # 13. Aptitude - Probability
    "6a5b538ca8910d300a01a3b0": {
        "category": "Aptitude", "type": "MCQ", "topic": "Probability",
        "subCategory": "Probability", "topicId": "probability"
    },
    "6a8b29a935b19070e8167bc6": {
        "category": "Aptitude", "type": "MCQ", "topic": "Probability",
        "subCategory": "Probability", "topicId": "probability"
    },

    # 14. Aptitude - Data Interpretation
    "6a5b538ca8910d300a01a3b1": {
        "category": "Aptitude", "type": "MCQ", "topic": "Data Interpretation",
        "subCategory": "Data Interpretation", "topicId": "data-interpretation"
    },

    # 15. Reasoning - Number Series
    "6a8b248a35b19070e8167bb6": {
        "category": "Reasoning", "type": "MCQ", "topic": "Number Series",
        "subCategory": "Number Series", "topicId": "number-series"
    },
    "6a8b248a35b19070e8167bb7": {
        "category": "Reasoning", "type": "MCQ", "topic": "Number Series",
        "subCategory": "Number Series", "topicId": "number-series"
    },
    "6a8b2d7cac7a45d0bb0602ff": {
        "category": "Reasoning", "type": "MCQ", "topic": "Number Series",
        "subCategory": "Number Series", "topicId": "number-series"
    },

    # 16. Reasoning - Blood Relations
    "6a8b248a35b19070e8167bb9": {
        "category": "Reasoning", "type": "MCQ", "topic": "Blood Relations",
        "subCategory": "Blood Relations", "topicId": "blood-relations"
    },
    "6a8b29a935b19070e8167bc7": {
        "category": "Reasoning", "type": "MCQ", "topic": "Blood Relations",
        "subCategory": "Blood Relations", "topicId": "blood-relations"
    },

    # 17. Reasoning - Syllogisms
    "6a8b248a35b19070e8167bb8": {
        "category": "Reasoning", "type": "MCQ", "topic": "Syllogisms",
        "subCategory": "Syllogisms", "topicId": "syllogisms"
    },
    "6a8b2d7cac7a45d0bb0602fb": {
        "category": "Reasoning", "type": "MCQ", "topic": "Syllogisms",
        "subCategory": "Syllogisms", "topicId": "syllogisms"
    },
    "6a8b305e612992e3dae40e6e": {
        "category": "Reasoning", "type": "MCQ", "topic": "Syllogisms",
        "subCategory": "Syllogisms", "topicId": "syllogisms"
    },

    # 18. Reasoning - Coding-Decoding
    "6a8b2d7cac7a45d0bb060300": {
        "category": "Reasoning", "type": "MCQ", "topic": "Coding-Decoding",
        "subCategory": "Coding-Decoding", "topicId": "coding-decoding"
    }
}

async def run_migration(apply: bool = False):
    db = get_database()
    
    # 1. Verify backup exists before applying
    if apply:
        backup_dir = Path(__file__).resolve().parent.parent / "backups"
        backups = list(backup_dir.glob("questions_backup_*.json"))
        if not backups:
            raise RuntimeError("ABORTING: No backup found in backend/backups! Run backup_questions.py first.")
        print(f"Verified backup: {backups[-1].name}")

    total_in_db = await db["questions"].count_documents({})
    print(f"Total questions in database: {total_in_db}")
    print(f"Total mappings configured: {len(MIGRATION_MAPPINGS)}")
    
    updated_count = 0
    skipped_count = 0
    
    for qid_str, target_meta in MIGRATION_MAPPINGS.items():
        oid = to_object_id(qid_str)
        existing = await db["questions"].find_one({"_id": oid})
        if not existing:
            print(f"WARNING: Question {qid_str} not found in DB!")
            continue

        # Check if update is needed (idempotency check)
        needs_update = False
        update_fields = {}
        for field, new_val in target_meta.items():
            if existing.get(field) != new_val:
                needs_update = True
                update_fields[field] = new_val
                
        if needs_update:
            if apply:
                update_fields["updatedAt"] = datetime.now(timezone.utc)
                await db["questions"].update_one(
                    {"_id": oid},
                    {"$set": update_fields}
                )
            updated_count += 1
        else:
            skipped_count += 1

    mode_str = "APPLIED" if apply else "DRY-RUN (No changes written)"
    print(json.dumps({
        "mode": mode_str,
        "total_evaluated": len(MIGRATION_MAPPINGS),
        "needs_update": updated_count,
        "already_normalized": skipped_count
    }, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate questions metadata")
    parser.add_argument("--apply", action="store_true", help="Apply changes to MongoDB")
    args = parser.parse_args()
    asyncio.run(run_migration(apply=args.apply))
