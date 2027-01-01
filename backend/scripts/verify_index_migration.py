"""
Database Index Safety and Preflight Verification Utility for InterviewPilot AI.

Safety Constraints:
- Dry-run by default.
- Explicit --apply required for any index creation.
- Strictly restricted to local loopback (127.0.0.1 / localhost).
- Refuses to apply index creation on 'interview_ai' or any production database during Stage 5.5.
- Performs read-only duplicate preflight before any index operations.
- Never alters or deletes documents.
"""

import sys
import argparse
from pathlib import Path
from urllib.parse import urlparse

# Ensure backend directory is in python path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from pymongo import MongoClient
from core.config import settings

EXPECTED_INDEX_NAME = "uniq_results_user_session_qidx"
EXPECTED_KEYS = [("userId", 1), ("sessionId", 1), ("questionIndex", 1)]
EXPECTED_PARTIAL_FILTER = {
    "sessionId": {"$type": "string"},
    "questionIndex": {"$type": "number"}
}

def is_loopback(uri: str) -> bool:
    if not uri or not isinstance(uri, str):
        return False
    clean = uri.strip()
    if clean.startswith("mongodb+srv://"):
        return False
    if "://" in clean:
        clean = clean.split("://", 1)[1]
    if "@" in clean:
        clean = clean.split("@", 1)[1]
    host_part = clean.split("/")[0].split("?")[0]
    if not host_part:
        return False
    hosts = [h.strip().split(":")[0].lower() for h in host_part.split(",") if h.strip()]
    if not hosts:
        return False
    return all(h in ("127.0.0.1", "localhost", "::1", "0.0.0.0") for h in hosts)

def check_duplicates(db):
    pipeline = [
        {
            "$match": {
                "userId": {"$ne": None},
                "sessionId": {"$type": "string"},
                "questionIndex": {"$type": "number"}
            }
        },
        {
            "$group": {
                "_id": {
                    "userId": "$userId",
                    "sessionId": "$sessionId",
                    "questionIndex": "$questionIndex"
                },
                "count": {"$sum": 1},
                "docIds": {"$push": "$_id"}
            }
        },
        {
            "$match": {
                "count": {"$gt": 1}
            }
        }
    ]
    return list(db["results"].aggregate(pipeline))

def inspect_index(db):
    indexes = list(db["results"].list_indexes())
    for idx in indexes:
        if idx.get("name") == EXPECTED_INDEX_NAME:
            return idx
    return None

def verify_index_definition(idx_info):
    if not idx_info:
        return False, "Index does not exist"
    
    if not idx_info.get("unique"):
        return False, "Index exists but is not marked unique: True"
    
    keys = list(idx_info.get("key", {}).items())
    if keys != EXPECTED_KEYS:
        return False, f"Index key mismatch: found {keys}, expected {EXPECTED_KEYS}"
    
    filter_expr = idx_info.get("partialFilterExpression", {})
    if filter_expr != EXPECTED_PARTIAL_FILTER:
        return False, f"Partial filter expression mismatch: found {filter_expr}, expected {EXPECTED_PARTIAL_FILTER}"
    
    return True, "Index definition is exact and fully compatible"

def main():
    parser = argparse.ArgumentParser(description="InterviewPilot AI Index Safety and Preflight Verification")
    parser.add_argument("--db", default="interview_ai_test", help="Target database name (default: interview_ai_test)")
    parser.add_argument("--apply", action="store_true", help="Apply index creation if safe (refuses 'interview_ai')")
    parser.add_argument("--preflight-all", action="store_true", help="Run read-only preflight on both dev and test DBs")
    args = parser.parse_args()

    # Safety Check: Loopback restriction
    if not is_loopback(settings.MONGO_URI):
        print(f"[SECURITY BLOCKED] MongoDB URI is not local loopback: {settings.MONGO_URI}")
        sys.exit(1)

    client = MongoClient(settings.MONGO_URI)

    if args.preflight_all:
        print("=== READ-ONLY RESULTS DUPLICATE & INDEX PREFLIGHT ===")
        for target in ["interview_ai", "interview_ai_test"]:
            print(f"\n--- Database: {target} ---")
            db = client[target]
            total_docs = db["results"].count_documents({})
            print(f"Total results records: {total_docs}")
            
            dups = check_duplicates(db)
            if dups:
                print(f"[PREFLIGHT BLOCKED] Found {len(dups)} duplicate groups on (userId, sessionId, questionIndex)!")
                for d in dups[:5]:
                    print(f"  Conflict key: {d['_id']} (Count: {d['count']}, IDs: {[str(x) for x in d['docIds']]})")
            else:
                print("[PREFLIGHT PASS] 0 duplicate groups detected.")

            idx = inspect_index(db)
            if idx:
                valid, msg = verify_index_definition(idx)
                print(f"Index '{EXPECTED_INDEX_NAME}': {'VALID' if valid else 'INVALID'} - {msg}")
                print(f"Exact Definition: {dict(idx)}")
            else:
                print(f"Index '{EXPECTED_INDEX_NAME}': NOT FOUND")
        return

    # Single DB mode
    target_db = args.db
    print(f"=== DATABASE INDEX INSPECTION: {target_db} ===")

    # Enforce stage safety: Refuse --apply on interview_ai or non-test database
    if args.apply:
        if not is_loopback(settings.MONGO_URI):
            print(f"[SECURITY REFUSAL] Refused index creation: MongoDB URI is not local loopback.")
            sys.exit(1)
        if target_db != "interview_ai_test":
            print(f"[SECURITY REFUSAL] Index creation is strictly forbidden on '{target_db}'.")
            print("Automatic index creation is restricted solely to 'interview_ai_test' on local loopback.")
            sys.exit(1)

    db = client[target_db]
    total_docs = db["results"].count_documents({})
    print(f"Total results documents: {total_docs}")

    # Step 1: Duplicate Preflight
    duplicates = check_duplicates(db)
    if duplicates:
        print(f"[PREFLIGHT BLOCKED] Found {len(duplicates)} duplicate groups. Cannot apply unique index.")
        for d in duplicates[:5]:
            print(f"  Conflict: {d['_id']} (Count: {d['count']})")
        sys.exit(1)
    else:
        print("[PREFLIGHT PASS] Zero duplicate records found.")

    # Step 2: Index Verification
    existing_idx = inspect_index(db)
    if existing_idx:
        valid, msg = verify_index_definition(existing_idx)
        print(f"Existing Index Status: {'COMPATIBLE' if valid else 'INCOMPATIBLE'}")
        print(f"Details: {msg}")
        print(f"Index definition: {dict(existing_idx)}")
        if not valid:
            print("[ERROR] Index exists but has conflicting options. Manual reconciliation required.")
            sys.exit(1)
        else:
            print("[INFO] Index already exists with exact compatible definition. No modification required.")
            return
    else:
        print(f"Index '{EXPECTED_INDEX_NAME}' does not exist.")
        if args.apply:
            print(f"Applying unique index '{EXPECTED_INDEX_NAME}' to '{target_db}'...")
            db["results"].create_index(
                EXPECTED_KEYS,
                unique=True,
                partialFilterExpression=EXPECTED_PARTIAL_FILTER,
                name=EXPECTED_INDEX_NAME
            )
            print("[SUCCESS] Unique index successfully created and active.")
        else:
            print("[DRY RUN] Use --apply to create this index (only permitted on 'interview_ai_test').")

if __name__ == "__main__":
    main()

