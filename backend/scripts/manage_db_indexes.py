"""
Explicit-target MongoDB index verification and safe creation CLI (DEP-02).

Safety invariants:
- Default mode is --dry-run (non-mutating).
- --verify is strictly read-only and exits non-zero if any required index is missing or incompatible.
- --apply requires BOTH explicit --apply and explicit --db <name> (no implicit default).
- Hard-rejects protected databases: 'interview_ai' and 'interview_ai_uat' (in ALL modes).
- Verifies the effective MongoDB URI database path matches --db <name> before opening a client.
- Never drops or replaces existing indexes automatically.
- Never prints MONGO_URI, passwords, or connection-string secrets.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

FORBIDDEN_DATABASES = frozenset({"interview_ai", "interview_ai_uat"})

# Canonical index specifications matching backend/core/database.py
INDEX_SPECS: List[Dict[str, Any]] = [
    {"collection": "users", "keys": [("email", 1)], "name": "email_1", "unique": True},
    {"collection": "interviewsessions", "keys": [("userId", 1)], "name": "userId_1"},
    {"collection": "results", "keys": [("userId", 1)], "name": "userId_1"},
    {"collection": "results", "keys": [("sessionId", 1)], "name": "sessionId_1"},
    {
        "collection": "results",
        "keys": [("userId", 1), ("sessionId", 1), ("question", 1)],
        "name": "userId_1_sessionId_1_question_1",
    },
    {
        "collection": "results",
        "keys": [("sessionId", 1), ("questionIndex", 1)],
        "name": "sessionId_1_questionIndex_1",
        "sparse": True,
    },
    {
        "collection": "results",
        "keys": [("userId", 1), ("sessionId", 1), ("questionIndex", 1)],
        "name": "uniq_results_user_session_qidx",
        "unique": True,
        "partialFilterExpression": {
            "sessionId": {"$type": "string"},
            "questionIndex": {"$type": "number"},
        },
    },
    {"collection": "mistakes", "keys": [("userId", 1)], "name": "userId_1"},
    {"collection": "notifications", "keys": [("userId", 1)], "name": "userId_1"},
    {
        "collection": "notifications",
        "keys": [("userId", 1), ("dedupeKey", 1)],
        "name": "userId_1_dedupeKey_1",
    },
    {
        "collection": "notification_deliveries",
        "keys": [("dedupeKey", 1)],
        "name": "dedupeKey_1",
        "unique": True,
    },
    {"collection": "notification_deliveries", "keys": [("userId", 1)], "name": "userId_1"},
    {"collection": "progress", "keys": [("userId", 1)], "name": "userId_1"},
    {"collection": "assessmentattempts", "keys": [("userId", 1)], "name": "userId_1"},
    {
        "collection": "assessmentattempts",
        "keys": [("userId", 1), ("status", 1)],
        "name": "userId_1_status_1",
    },
    {
        "collection": "questions",
        "keys": [("topicId", 1), ("category", 1)],
        "name": "topicId_1_category_1",
    },
    {
        "collection": "resumeanalyses",
        "keys": [("userId", 1), ("createdAt", -1)],
        "name": "userId_1_createdAt_-1",
    },
    {
        "collection": "projects",
        "keys": [("userId", 1), ("createdAt", -1)],
        "name": "userId_1_createdAt_-1",
    },
    {
        "collection": "submissions",
        "keys": [("userId", 1), ("status", 1)],
        "name": "userId_1_status_1",
    },
    {
        "collection": "submissions",
        "keys": [("userId", 1), ("idempotencyKey", 1)],
        "name": "uniq_submissions_user_idempotency",
        "unique": True,
        "sparse": True,
    },
    {
        "collection": "submission_claims",
        "keys": [("userId", 1), ("idempotencyKey", 1)],
        "name": "uniq_submission_claims_user_key",
        "unique": True,
    },
    {
        "collection": "submission_claims",
        "keys": [("expiresAt", 1)],
        "name": "ttl_submission_claims_expires",
        "expireAfterSeconds": 0,
    },
    {
        "collection": "mistake_effects",
        "keys": [("userId", 1), ("topic", 1), ("submissionId", 1)],
        "name": "uniq_mistake_effects_user_topic_sub",
        "unique": True,
        "partialFilterExpression": {"submissionId": {"$type": "string"}},
    },
    {
        "collection": "mistake_effects",
        "keys": [("effectKey", 1)],
        "name": "uniq_mistake_effects_key",
        "unique": True,
    },
    {"collection": "knowledgetopics", "keys": [("topicId", 1)], "name": "topicId_1"},
    {
        "collection": "companyprogresses",
        "keys": [("userId", 1), ("companyId", 1)],
        "name": "uniq_companyprogresses_user_company",
        "unique": True,
    },
    {
        "collection": "shadow_evaluation_jobs",
        "keys": [("simulationId", 1)],
        "name": "uniq_shadow_jobs_sim_id",
        "unique": True,
    },
    {
        "collection": "shadow_evaluation_jobs",
        "keys": [("status", 1), ("createdAt", 1)],
        "name": "idx_shadow_jobs_status_created",
    },
    {
        "collection": "shadow_evaluation_jobs",
        "keys": [("status", 1), ("lockedAt", 1)],
        "name": "idx_shadow_jobs_status_locked",
    },
    {
        "collection": "shadow_evaluation_jobs",
        "keys": [("userId", 1), ("createdAt", -1)],
        "name": "idx_shadow_jobs_user_created",
    },
    {
        "collection": "oauth_identities",
        "keys": [("provider", 1), ("providerUserId", 1)],
        "name": "uniq_oauth_provider_user",
        "unique": True,
    },
    {
        "collection": "oauth_identities",
        "keys": [("userId", 1)],
        "name": "idx_oauth_identities_userId",
    },
    {
        "collection": "oauth_identities",
        "keys": [("email", 1)],
        "name": "idx_oauth_identities_email",
    },
    {
        "collection": "oauth_transactions",
        "keys": [("state", 1)],
        "name": "uniq_oauth_transactions_state",
        "unique": True,
    },
    {
        "collection": "oauth_transactions",
        "keys": [("expiresAt", 1)],
        "name": "ttl_oauth_transactions_expires",
        "expireAfterSeconds": 0,
    },
    {
        "collection": "oauth_tickets",
        "keys": [("ticketHash", 1)],
        "name": "uniq_oauth_tickets_hash",
        "unique": True,
    },
    {
        "collection": "oauth_tickets",
        "keys": [("expiresAt", 1)],
        "name": "ttl_oauth_tickets_expires",
        "expireAfterSeconds": 0,
    },
]


def extract_uri_db_name(mongo_uri: str) -> str:
    """Safely parse and URL-decode the database name path from a MongoDB URI without exposing the URI."""
    if not isinstance(mongo_uri, str) or not mongo_uri.strip():
        raise ValueError("MONGO_URI is required and cannot be empty.")
    parsed = urlparse(mongo_uri.strip())
    if parsed.scheme not in ("mongodb", "mongodb+srv"):
        raise ValueError("MONGO_URI must use mongodb:// or mongodb+srv:// scheme.")
    raw_db = (parsed.path or "").strip("/").split("?")[0]
    db_name = unquote(raw_db).strip()
    if not db_name:
        raise ValueError("MONGO_URI must include an explicit target database name in its path.")
    return db_name


def validate_target_database(target_db: Optional[str], mongo_uri: str) -> str:
    """Fail-closed target database validation for manage_db_indexes.py."""
    if not target_db or not unquote(target_db).strip():
        raise ValueError("Explicit --db <name> is required (no implicit default database).")
    db_name = unquote(target_db).strip()
    if db_name.lower() in FORBIDDEN_DATABASES:
        raise ValueError(
            f"Refusing to access protected database '{db_name}'. "
            "Protected databases are strictly forbidden."
        )
    uri_db = extract_uri_db_name(mongo_uri)
    if uri_db.lower() in FORBIDDEN_DATABASES:
        raise ValueError(
            f"Refusing connection whose URI targets protected database '{uri_db}'."
        )
    if uri_db != db_name:
        raise ValueError(
            f"Target mismatch: --db '{db_name}' does not match URI database path '{uri_db}'."
        )
    return db_name


def _normalize_keys(raw_key: Any) -> List[Tuple[str, int]]:
    if isinstance(raw_key, dict):
        return [(str(k), int(v)) for k, v in raw_key.items()]
    if isinstance(raw_key, list):
        return [(str(k), int(v)) for k, v in raw_key]
    return []


def _compare_index(existing_indexes: Sequence[Dict[str, Any]], spec: Dict[str, Any]) -> str:
    """Return 'ok', 'missing', or 'incompatible' for a single index spec."""
    spec_keys = [(str(k), int(v)) for k, v in spec["keys"]]
    match_by_name = next((idx for idx in existing_indexes if idx.get("name") == spec["name"]), None)
    match_by_keys = next((idx for idx in existing_indexes if _normalize_keys(idx.get("key")) == spec_keys), None)
    existing = match_by_name or match_by_keys
    if not existing:
        return "missing"

    if _normalize_keys(existing.get("key")) != spec_keys:
        return "incompatible"
    if bool(spec.get("unique")) and existing.get("unique") is not True:
        return "incompatible"
    if "partialFilterExpression" in spec and existing.get("partialFilterExpression") != spec["partialFilterExpression"]:
        return "incompatible"
    if "expireAfterSeconds" in spec and existing.get("expireAfterSeconds") != spec["expireAfterSeconds"]:
        return "incompatible"
    if bool(spec.get("sparse")) and existing.get("sparse") is not True:
        return "incompatible"
    return "ok"


def _check_duplicate_preflight(db: Any) -> Dict[str, int]:
    """Read-only duplicate checks before creating unique indexes on results and oauth_identities."""
    existing_cols = set(db.list_collection_names())
    duplicates: Dict[str, int] = {}

    if "results" in existing_cols:
        res_dups = list(
            db["results"].aggregate([
                {
                    "$match": {
                        "userId": {"$ne": None},
                        "sessionId": {"$type": "string"},
                        "questionIndex": {"$type": "number"},
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "userId": "$userId",
                            "sessionId": "$sessionId",
                            "questionIndex": "$questionIndex",
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$match": {"count": {"$gt": 1}}},
            ])
        )
        if res_dups:
            duplicates["uniq_results_user_session_qidx"] = len(res_dups)

    if "oauth_identities" in existing_cols:
        oauth_dups = list(
            db["oauth_identities"].aggregate([
                {
                    "$group": {
                        "_id": {
                            "provider": "$provider",
                            "providerUserId": "$providerUserId",
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$match": {"count": {"$gt": 1}}},
            ])
        )
        if oauth_dups:
            duplicates["uniq_oauth_provider_user"] = len(oauth_dups)

    return duplicates


def run_index_management(
    db: Any,
    target_db: str,
    mode: str,
    specs: Sequence[Dict[str, Any]] = INDEX_SPECS,
) -> Dict[str, Any]:
    """Inspect (and in apply mode safely create missing) indexes without ever dropping indexes."""
    if unquote(str(target_db)).strip().lower() in FORBIDDEN_DATABASES:
        raise ValueError(f"Refusing to access protected database '{target_db}'.")

    existing_cols = set(db.list_collection_names())
    index_cache: Dict[str, List[Dict[str, Any]]] = {}

    summary: Dict[str, Any] = {
        "database": target_db,
        "mode": mode,
        "ok": [],
        "missing": [],
        "incompatible": [],
        "created": [],
        "blocked_by_duplicates": {},
    }

    for spec in specs:
        col = spec["collection"]
        if col not in index_cache:
            index_cache[col] = list(db[col].list_indexes()) if col in existing_cols else []
        status = _compare_index(index_cache[col], spec)
        label = f"{col}.{spec['name']}"
        if status == "ok":
            summary["ok"].append(label)
        elif status == "missing":
            summary["missing"].append(label)
        else:
            summary["incompatible"].append(label)

    summary["blocked_by_duplicates"] = _check_duplicate_preflight(db)

    if mode == "apply":
        for spec in specs:
            col = spec["collection"]
            label = f"{col}.{spec['name']}"
            if label not in summary["missing"]:
                continue
            if spec["name"] in summary["blocked_by_duplicates"]:
                continue
            kwargs: Dict[str, Any] = {"name": spec["name"]}
            for opt in ("unique", "sparse", "partialFilterExpression", "expireAfterSeconds"):
                if opt in spec:
                    kwargs[opt] = spec[opt]
            db[col].create_index(spec["keys"], **kwargs)
            summary["created"].append(label)

    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify or safely create MongoDB indexes for an explicit target database."
    )
    parser.add_argument(
        "--db",
        required=True,
        help="Explicit target database name (no default; interview_ai and interview_ai_uat are forbidden).",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--verify",
        action="store_true",
        help="Strictly read-only verification of all required indexes.",
    )
    group.add_argument(
        "--dry-run",
        action="store_true",
        help="Non-mutating preview of missing/incompatible indexes (default).",
    )
    group.add_argument(
        "--apply",
        action="store_true",
        help="Create missing compatible indexes (never drops or replaces existing indexes).",
    )
    parser.add_argument(
        "--uri-env",
        default="MONGO_URI",
        help="Environment variable name holding the MongoDB URI (default: MONGO_URI).",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    mode = "apply" if args.apply else ("verify" if args.verify else "dry-run")

    mongo_uri = os.environ.get(args.uri_env, "")
    try:
        target_db = validate_target_database(args.db, mongo_uri)
    except ValueError as err:
        print(f"[ERROR] {err}", file=sys.stderr)
        return 2

    from pymongo import MongoClient

    client = None
    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
        result = run_index_management(client[target_db], target_db=target_db, mode=mode)
    except Exception as exc:
        print(
            f"[ERROR] Database operation failed ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1
    finally:
        if client is not None:
            client.close()

    print(
        f"[Indexes] db={result['database']} mode={result['mode']} "
        f"ok={len(result['ok'])} missing={len(result['missing'])} "
        f"incompatible={len(result['incompatible'])} created={len(result['created'])} "
        f"duplicate_blocks={len(result['blocked_by_duplicates'])}"
    )
    for item in result["missing"]:
        print(f"  [MISSING] {item}")
    for item in result["incompatible"]:
        print(f"  [INCOMPATIBLE] {item} (never dropped automatically)")
    for item in result["created"]:
        print(f"  [CREATED] {item}")
    for name, count in result["blocked_by_duplicates"].items():
        print(f"  [DUPLICATES] {name}: {count} duplicate group(s) detected")

    if result["incompatible"] or result["blocked_by_duplicates"]:
        return 1
    if mode == "verify" and result["missing"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
