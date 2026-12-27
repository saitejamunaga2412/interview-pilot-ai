# -*- coding: utf-8 -*-
"""
Idempotent Legacy Mistake Baseline Migration Utility (Stage 8.3.1.7).

Safely preserves existing candidate mistake attempt history by initializing
'legacyAttemptCount' on existing 'mistakes' records without inventing missing
historical submissions or zeroing out past candidate effort.

Operating Rules:
- Defaults to read-only --dry-run mode. Requires explicit --apply to modify records.
- Fail-closed database safety guard: strictly rejects 'interview_ai' and non-loopback URIs.
- Operates only against 'interview_ai_test'.
- Safe to execute repeatedly (idempotent; already migrated records are skipped).
- Never deletes or drops existing mistake documents.
"""

import sys
import argparse
import logging
from typing import Dict, Any
from pymongo import MongoClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("migration")

ALLOWED_TEST_DB = "interview_ai_test"
ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

def validate_migration_safety(db_name: str, mongo_uri: str) -> None:
    """Strict fail-closed safety guard prohibiting execution on production/dev database."""
    if not db_name or db_name != ALLOWED_TEST_DB:
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: Migration utility is strictly prohibited from running against '{db_name}'. "
            f"Target database must be '{ALLOWED_TEST_DB}'."
        )

    if not mongo_uri or not isinstance(mongo_uri, str) or not mongo_uri.strip():
        raise RuntimeError("CRITICAL SAFETY VIOLATION: MongoDB URI is missing or empty.")

    from urllib.parse import urlparse
    parsed = urlparse(mongo_uri.strip())
    if (parsed.scheme or "").lower() != "mongodb":
        raise RuntimeError(f"CRITICAL SAFETY VIOLATION: Invalid URI scheme '{parsed.scheme}'. Direct mongodb required.")

    netloc = parsed.netloc
    hosts_part = netloc.split("@")[-1] if "@" in netloc else netloc
    host_entries = [h.strip() for h in hosts_part.split(",") if h.strip()]
    if not host_entries:
        raise RuntimeError("CRITICAL SAFETY VIOLATION: No hosts found in MongoDB URI.")

    for entry in host_entries:
        if entry.startswith("["):
            closing = entry.find("]")
            h_name = entry[1:closing].lower() if closing != -1 else ""
        else:
            h_name = entry.split(":")[0].lower()
        if h_name not in ALLOWED_LOOPBACK_HOSTS:
            raise RuntimeError(
                f"CRITICAL SAFETY VIOLATION: Non-loopback host '{h_name}' detected in URI. "
                f"Migration can only run against local loopback test instances."
            )

    path_db = (parsed.path or "").strip("/").split("?")[0]
    if path_db and path_db != ALLOWED_TEST_DB:
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: URI path database '{path_db}' does not match '{ALLOWED_TEST_DB}'."
        )

def run_mistake_legacy_migration(db_name: str, mongo_uri: str, apply_changes: bool = False) -> Dict[str, Any]:
    """
    Executes or simulates the legacy mistake baseline migration.
    """
    validate_migration_safety(db_name, mongo_uri)

    mode_str = "APPLY (WRITES ENABLED)" if apply_changes else "DRY-RUN (READ-ONLY)"
    logger.info(f"Starting Legacy Mistake Baseline Migration in {mode_str} on db '{db_name}'...")

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    db = client[db_name]

    cursor = db["mistakes"].find({})
    total_inspected = 0
    migrated_count = 0
    skipped_count = 0
    ambiguous_count = 0
    failed_count = 0

    for doc in cursor:
        total_inspected += 1
        m_id = doc.get("_id")
        user_id = str(doc.get("userId", ""))
        topic = doc.get("topic")

        # Validation: check required identity fields
        if not user_id or not topic:
            logger.warning(f"Record {m_id}: Ambiguous/corrupt record missing userId or topic. Preserved untouched.")
            ambiguous_count += 1
            continue

        # Check if already migrated
        if "legacyAttemptCount" in doc:
            skipped_count += 1
            continue

        raw_attempts = doc.get("attemptCount")
        if raw_attempts is None or not isinstance(raw_attempts, (int, float)):
            logger.warning(f"Record {m_id}: Ambiguous attemptCount value '{raw_attempts}'. Preserved untouched.")
            ambiguous_count += 1
            continue

        legacy_baseline = int(raw_attempts)
        if legacy_baseline < 0:
            logger.warning(f"Record {m_id}: Negative attemptCount '{legacy_baseline}'. Preserved untouched.")
            ambiguous_count += 1
            continue

        # Count any existing mistake_effects for this user and topic
        existing_effects = db["mistake_effects"].count_documents({"userId": user_id, "topic": topic})
        total_materialized = legacy_baseline + existing_effects

        if apply_changes:
            try:
                db["mistakes"].update_one(
                    {"_id": m_id},
                    {
                        "$set": {
                            "legacyAttemptCount": legacy_baseline,
                            "attemptCount": total_materialized
                        }
                    }
                )
                migrated_count += 1
            except Exception as ex:
                logger.error(f"Record {m_id}: Failed to update: {ex}")
                failed_count += 1
        else:
            migrated_count += 1

    client.close()

    summary = {
        "database": db_name,
        "mode": "apply" if apply_changes else "dry-run",
        "totalInspected": total_inspected,
        "migrated": migrated_count,
        "skipped": skipped_count,
        "ambiguous": ambiguous_count,
        "failed": failed_count,
        "status": "COMPLETED" if failed_count == 0 else "PARTIAL_FAILURE"
    }

    logger.info(
        f"Migration Finished [{summary['mode'].upper()}]: "
        f"Inspected={total_inspected}, Migrated={migrated_count}, Skipped={skipped_count}, "
        f"Ambiguous={ambiguous_count}, Failed={failed_count}"
    )
    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Legacy Mistake Baseline Migration Utility")
    parser.add_argument("--db-name", default=ALLOWED_TEST_DB, help=f"Target database (strictly '{ALLOWED_TEST_DB}')")
    parser.add_argument("--mongo-uri", default=f"mongodb://127.0.0.1:27017/{ALLOWED_TEST_DB}", help="MongoDB URI")
    parser.add_argument("--apply", action="store_true", help="Apply updates to database (default is dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Explicit read-only dry run")
    args = parser.parse_args()

    apply_flag = args.apply and not args.dry_run
    try:
        res = run_mistake_legacy_migration(args.db_name, args.mongo_uri, apply_changes=apply_flag)
        sys.exit(0 if res["status"] == "COMPLETED" else 1)
    except Exception as e:
        logger.error(f"Migration aborted by safety guard: {e}")
        sys.exit(2)

