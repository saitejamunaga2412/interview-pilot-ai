"""
Fail-closed, idempotent static catalogue seeding CLI (Phase 6 guardrail).

Safety invariants:
- Default mode is --dry-run (non-mutating).
- --db <name> is mandatory (no implicit default).
- Writes require explicit --apply.
- Hard-rejects protected databases: 'interview_ai', 'interview_ai_uat', and 'interview_ai_test'.
- Strict allowlist: ONLY 'interviewpilot_staging' is permitted.
- Verifies the effective MongoDB URI database path matches --db <name> before opening a client.
- Reads ONLY from reviewed static JSON files under backend/scripts/data/.
- Never reads from, copies from, or connects to 'interview_ai'.
- Never imports or invokes backend/scripts/build_synthetic_catalog.py.
- Never prints MONGO_URI, passwords, or connection-string secrets.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"

FORBIDDEN_DATABASES = frozenset({"interview_ai", "interview_ai_uat", "interview_ai_test"})
ALLOWED_SEED_DATABASES = frozenset({"interviewpilot_staging"})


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


def validate_seed_target(target_db: Optional[str], mongo_uri: str) -> str:
    """Fail-closed validation allowing ONLY 'interviewpilot_staging'."""
    if not target_db or not unquote(target_db).strip():
        raise ValueError("Explicit --db <name> is required (no implicit default database).")
    db_name = unquote(target_db).strip()
    if db_name.lower() in FORBIDDEN_DATABASES:
        raise ValueError(
            f"Refusing to seed protected database '{db_name}'. "
            "interview_ai, interview_ai_uat, and interview_ai_test are strictly forbidden."
        )
    if db_name.lower() not in ALLOWED_SEED_DATABASES or db_name not in ALLOWED_SEED_DATABASES:
        raise ValueError(
            f"Refusing to seed non-allowlisted database '{db_name}'. "
            f"Only {sorted(ALLOWED_SEED_DATABASES)} is permitted."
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


def _load_json_list(filename: str, data_dir: Path = DATA_DIR) -> List[Dict[str, Any]]:
    path = (data_dir / filename).resolve()
    if not path.is_relative_to(data_dir.resolve()):
        raise ValueError(f"Unsafe catalogue data path: '{filename}'.")
    if not path.exists():
        raise FileNotFoundError(f"Static catalogue file not found: '{filename}'.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Expected JSON array in '{filename}'.")
    return [item for item in raw if isinstance(item, dict)]


def build_seed_operations(data_dir: Path = DATA_DIR) -> List[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    """Build deterministic idempotent (collection, filter, document) upsert tuples."""
    ops: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []

    for doc in _load_json_list("company.json", data_dir):
        name = str(doc.get("name", "")).strip()
        if not name:
            continue
        payload = dict(doc)
        payload["name"] = name
        ops.append(("companyprofiles", {"name": name}, payload))

    for doc in _load_json_list("coding.json", data_dir):
        slug = str(doc.get("slug", "")).strip()
        if not slug:
            continue
        companies = list(doc.get("companies") or [])
        company_tags = list(doc.get("companyTags") or companies)
        q_doc = dict(doc)
        q_doc["slug"] = slug
        q_doc["type"] = q_doc.get("type") or "coding"
        q_doc["companies"] = companies
        q_doc["companyTags"] = company_tags
        ops.append(("questions", {"slug": slug}, q_doc))

        p_doc = {
            "slug": slug,
            "title": doc.get("title", slug),
            "difficulty": doc.get("difficulty", "Medium"),
            "topics": list(doc.get("topics") or []),
            "tags": list(doc.get("tags") or []),
            "companies": companies,
            "companyTags": company_tags,
        }
        ops.append(("problems", {"slug": slug}, p_doc))

    for doc in _load_json_list("aptitude.json", data_dir):
        title = str(doc.get("title", "")).strip()
        category = str(doc.get("category", "aptitude")).strip()
        if not title:
            continue
        q_doc = dict(doc)
        q_doc["type"] = q_doc.get("type") or "aptitude"
        ops.append(("questions", {"title": title, "category": category, "type": q_doc["type"]}, q_doc))

    for doc in _load_json_list("hr.json", data_dir):
        title = str(doc.get("title", "")).strip()
        category = str(doc.get("category", "hr")).strip()
        if not title:
            continue
        q_doc = dict(doc)
        q_doc["type"] = q_doc.get("type") or "hr"
        ops.append(("questions", {"title": title, "category": category, "type": q_doc["type"]}, q_doc))

    for doc in _load_json_list("roadmaps.json", data_dir):
        topic_id = str(doc.get("topicId", "")).strip()
        if not topic_id:
            continue
        ops.append(("knowledgetopics", {"topicId": topic_id}, dict(doc)))

    return ops


def run_seed(
    db: Any,
    target_db: str,
    apply: bool = False,
    data_dir: Path = DATA_DIR,
) -> Dict[str, Any]:
    """Preview (default) or insert missing reviewed static catalogue documents only ($setOnInsert)."""
    clean_db = unquote(str(target_db)).strip()
    if clean_db.lower() in FORBIDDEN_DATABASES or clean_db not in ALLOWED_SEED_DATABASES:
        raise ValueError(f"Refusing to seed database '{target_db}'.")

    ops = build_seed_operations(data_dir=data_dir)
    counts_by_collection: Dict[str, int] = {}
    inserted = 0
    already_existed = 0

    for col_name, filt, doc in ops:
        counts_by_collection[col_name] = counts_by_collection.get(col_name, 0) + 1
        if apply:
            res = db[col_name].update_one(filt, {"$setOnInsert": doc}, upsert=True)
            if getattr(res, "upserted_id", None) is not None:
                inserted += 1
            elif getattr(res, "matched_count", 0):
                already_existed += 1

    return {
        "database": clean_db,
        "mode": "apply" if apply else "dry-run",
        "total_operations": len(ops),
        "collections": counts_by_collection,
        "inserted": inserted,
        "already_existed": already_existed,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Idempotently seed reviewed static catalogue data into interviewpilot_staging only."
    )
    parser.add_argument(
        "--db",
        required=True,
        help="Mandatory target database name (ONLY 'interviewpilot_staging' is allowed).",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--dry-run",
        action="store_true",
        help="Non-mutating preview of planned upserts (default).",
    )
    group.add_argument(
        "--apply",
        action="store_true",
        help="Apply idempotent upserts to the allowlisted staging database.",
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
    mongo_uri = os.environ.get(args.uri_env, "")

    try:
        target_db = validate_seed_target(args.db, mongo_uri)
    except ValueError as err:
        print(f"[ERROR] {err}", file=sys.stderr)
        return 2

    if not args.apply:
        result = run_seed(db=None, target_db=target_db, apply=False)
        print(
            f"[Seed] db={result['database']} mode=dry-run "
            f"total_operations={result['total_operations']} collections={result['collections']}"
        )
        return 0

    from pymongo import MongoClient

    client = None
    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
        result = run_seed(client[target_db], target_db=target_db, apply=True)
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
        f"[Seed] db={result['database']} mode=apply "
        f"total_operations={result['total_operations']} "
        f"inserted={result['inserted']} already_existed={result['already_existed']} "
        f"collections={result['collections']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
