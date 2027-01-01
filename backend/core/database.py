import asyncio
import os
import sys
import logging
from urllib.parse import urlparse
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from datetime import datetime
from typing import Any, Dict, List, Union
from .config import settings

logger = logging.getLogger("uvicorn.error")

client: AsyncIOMotorClient = None
db = None
_TEST_EXECUTION_LOCKED: bool = False

def mark_test_execution_locked() -> None:
    """Permanently locks test execution mode for the lifetime of this Python process."""
    global _TEST_EXECUTION_LOCKED
    _TEST_EXECUTION_LOCKED = True

def is_test_execution() -> bool:
    """
    Detects whether automated test execution is currently running.
    Latches permanently to True once test execution is detected, preventing
    subsequent in-memory settings mutations (e.g. settings.ENV = 'production')
    from bypassing database safety validation.
    """
    global _TEST_EXECUTION_LOCKED
    if _TEST_EXECUTION_LOCKED:
        return True
    if "pytest" in sys.modules or "PYTEST_CURRENT_TEST" in os.environ:
        _TEST_EXECUTION_LOCKED = True
        return True
    if os.environ.get("TESTING", "").lower() in ("true", "1", "yes"):
        _TEST_EXECUTION_LOCKED = True
        return True
    if getattr(settings, "ENV", "").lower() == "test":
        _TEST_EXECUTION_LOCKED = True
        return True
    return False

def validate_database_safety(target_db_name: str = None, mongo_uri: str = None) -> None:
    """
    Fail-closed safety guard ensuring automated test execution strictly and exclusively
    connects to target database 'interview_ai_test' on host '127.0.0.1', port 27017.
    Validates:
      1. Scheme is direct 'mongodb'.
      2. Host is strictly '127.0.0.1' (rejects localhost, ::1, remote/LAN hosts).
      3. Port is strictly 27017.
      4. URI database path is strictly 'interview_ai_test'.
      5. Configured settings.DB_NAME is strictly 'interview_ai_test'.
      6. ENV is strictly 'test'.
      7. TESTING is enabled ('true') and cannot silently default to false.
      8. Multiple-host or replica-set configurations are strictly rejected.
      9. Validation happens before any client is constructed or operation attempted.
      10. URI credentials and query options are parsed safely without leaking secrets.
    """
    # 1. ENV check: must be strictly 'test'
    env = getattr(settings, "ENV", None)
    if not env or str(env).lower() != "test":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: ENV is '{env}', expected 'test'. "
            f"Automated test execution strictly requires ENV=test."
        )

    # 2. TESTING check: must be enabled ('true') and cannot silently default to false
    testing = os.environ.get("TESTING", "")
    if testing.lower() not in ("true", "1"):
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: TESTING environment variable is '{testing}', expected 'true'. "
            f"Automated test execution strictly requires TESTING=true."
        )

    # 3. Configured DB_NAME check: must be strictly 'interview_ai_test'
    configured_db = getattr(settings, "DB_NAME", None)
    if not configured_db or configured_db != "interview_ai_test":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Configured settings.DB_NAME is '{configured_db}', expected 'interview_ai_test'. "
            f"All automated tests must target 'interview_ai_test'."
        )

    # 4. Target database name check: if provided, must be strictly 'interview_ai_test'
    if target_db_name is not None and target_db_name != "interview_ai_test":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Target database name is '{target_db_name}', expected 'interview_ai_test'. "
            f"Access to development database 'interview_ai' or other databases is forbidden."
        )

    # 5. URI presence check
    uri = mongo_uri if mongo_uri is not None else getattr(settings, "MONGO_URI", None)
    if uri is None:
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: MongoDB URI is missing during test execution."
        )
    if not isinstance(uri, str) or not uri.strip():
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: MongoDB URI is empty during test execution."
        )

    uri_clean = uri.strip()

    # 6. Parse URI safely
    try:
        parsed = urlparse(uri_clean)
    except Exception as parse_err:
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Malformed MongoDB URI: {parse_err}"
        )

    # 7. Scheme check: must be strictly 'mongodb'
    scheme = (parsed.scheme or "").lower()
    if scheme != "mongodb":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Forbidden or invalid URI scheme '{scheme}'. "
            f"Tests strictly permit direct 'mongodb' connections only."
        )

    # 8. Authority / Netloc check: reject multiple-host configurations
    netloc = parsed.netloc
    if not netloc:
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: Missing host/authority in MongoDB URI."
        )

    # Safe credential handling: strip userinfo before processing hosts
    if "@" in netloc:
        hosts_part = netloc.split("@")[-1]
    else:
        hosts_part = netloc

    if not hosts_part or not hosts_part.strip():
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: Empty host section in MongoDB URI."
        )

    # Reject multiple-host URI configurations
    if "," in hosts_part:
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: Multiple-host URI configurations are forbidden for isolated test execution. "
            "Only single host '127.0.0.1' is permitted."
        )

    # 9. Query options check: reject replica-set configurations
    if parsed.query:
        from urllib.parse import parse_qs
        query_params = {k.lower(): v for k, v in parse_qs(parsed.query).items()}
        if "replicaset" in query_params:
            raise RuntimeError(
                "CRITICAL DATABASE SAFETY VIOLATION: Replica-set URI configuration is forbidden for isolated test execution."
            )

    # 10. Host and Port parsing & exact validation
    host_str = None
    port_str = None
    if hosts_part.startswith("["):
        closing = hosts_part.find("]")
        if closing == -1:
            raise RuntimeError(
                "CRITICAL DATABASE SAFETY VIOLATION: Malformed IPv6 host entry in MongoDB URI."
            )
        host_str = hosts_part[1:closing].lower()
        port_part = hosts_part[closing + 1:]
        if port_part.startswith(":"):
            port_str = port_part[1:]
        elif port_part:
            raise RuntimeError("CRITICAL DATABASE SAFETY VIOLATION: Malformed IPv6 port entry in MongoDB URI.")
    else:
        if ":" in hosts_part:
            parts = hosts_part.split(":")
            if len(parts) != 2:
                raise RuntimeError("CRITICAL DATABASE SAFETY VIOLATION: Malformed host:port entry in MongoDB URI.")
            host_str = parts[0].lower()
            port_str = parts[1]
        else:
            host_str = hosts_part.lower()
            port_str = None

    # Host must be strictly '127.0.0.1'
    if not host_str or host_str != "127.0.0.1":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Host '{host_str}' in MongoDB URI is not permitted. "
            f"All automated tests must strictly connect to host '127.0.0.1'. Host '{host_str}' is forbidden."
        )

    # Port must be explicitly present and strictly 27017
    if not port_str or not port_str.strip():
        raise RuntimeError(
            "CRITICAL DATABASE SAFETY VIOLATION: Missing port in MongoDB URI. "
            "Tests must strictly specify standard port 27017."
        )

    p_str = port_str.strip().split("?")[0].split("/")[0]
    if not p_str.isdigit():
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Invalid port '{port_str}' in MongoDB URI."
        )
    if int(p_str) != 27017:
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Forbidden MongoDB port '{p_str}'. "
            f"Tests must strictly target standard port 27017."
        )

    # 11. URI database path check: must be strictly 'interview_ai_test'
    path_db = (parsed.path or "").strip("/").split("?")[0]
    if not path_db or path_db != "interview_ai_test":
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: URI path database '{path_db}' does not match expected test database 'interview_ai_test'."
        )

    # 12. Cross-check target_db_name with URI path database
    if target_db_name is not None and target_db_name != path_db:
        raise RuntimeError(
            f"CRITICAL DATABASE SAFETY VIOLATION: Target database '{target_db_name}' does not match URI path database '{path_db}'."
        )

def get_database():
    global client, db
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    needs_reconnect = False
    if db is None or client is None:
        needs_reconnect = True
    elif current_loop is not None:
        # Check if underlying client io_loop is closed or bound to a different running event loop.
        # Note: getattr(client, "io_loop") calls asyncio.get_event_loop() in Motor, which can raise
        # RuntimeError if called in a thread without a running event loop. We only inspect it when
        # an active event loop is running.
        try:
            client_loop = getattr(client, "io_loop", None)
            if client_loop is not None and (client_loop.is_closed() or client_loop != current_loop):
                needs_reconnect = True
        except (RuntimeError, AttributeError):
            needs_reconnect = True

    if needs_reconnect:
        try:
            db_name = settings.MONGO_URI.split("/")[-1].split("?")[0] or settings.DB_NAME
        except Exception:
            db_name = settings.DB_NAME

        if is_test_execution():
            validate_database_safety(db_name, settings.MONGO_URI)

        client = AsyncIOMotorClient(settings.MONGO_URI)
        db = client[db_name]
    else:
        current_name = getattr(db, "name", None) or settings.DB_NAME
        if is_test_execution():
            validate_database_safety(current_name, settings.MONGO_URI)

    return db

def serialize_doc(doc: Union[Dict, List, Any]) -> Any:
    """Recursively converts MongoDB ObjectIds and datetimes to JSON-serializable types."""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        res = {}
        for k, v in doc.items():
            if k == "_id":
                res["_id"] = str(v)
                if "id" not in doc:
                    res["id"] = str(v)
            elif isinstance(v, ObjectId):
                res[k] = str(v)
            elif isinstance(v, datetime):
                res[k] = v.isoformat()
            elif isinstance(v, (dict, list)):
                res[k] = serialize_doc(v)
            else:
                res[k] = v
        return res
    if isinstance(doc, ObjectId):
        return str(doc)
    if isinstance(doc, datetime):
        return doc.isoformat()
    return doc

def to_object_id(id_str: Union[str, ObjectId]) -> ObjectId:
    if isinstance(id_str, ObjectId):
        return id_str
    try:
        return ObjectId(str(id_str).strip())
    except Exception:
        return None

def is_local_loopback_uri(uri: str) -> bool:
    """
    Validates whether the MongoDB URI strictly resolves to a local loopback interface.
    Rejects remote hosts, DNS seed lists (mongodb+srv://), and external IPs.
    """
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

async def check_results_duplicates(db) -> List[Dict[str, Any]]:
    """
    Detects existing duplicate result records on (userId, sessionId, questionIndex) without deleting data.
    Returns a list of duplicate groups containing conflict details and document IDs.
    """
    try:
        pipeline = [
            {"$match": {
                "userId": {"$ne": None},
                "sessionId": {"$type": "string"},
                "questionIndex": {"$type": "number"}
            }},
            {"$group": {
                "_id": {"userId": "$userId", "sessionId": "$sessionId", "questionIndex": "$questionIndex"},
                "count": {"$sum": 1},
                "docIds": {"$push": "$_id"}
            }},
            {"$match": {"count": {"$gt": 1}}}
        ]
        cursor = db["results"].aggregate(pipeline)
        return await cursor.to_list(100)
    except Exception as ex:
        logger.warning(f"[MongoDB] Could not check duplicate results: {ex}")
        return []

# Database-scoped index verification state registry to prevent cross-database state leakage
DB_INDEX_STATES: Dict[str, Dict[str, Any]] = {}

INDEX_STATE = {
    "uniq_results_user_session_qidx": False,
    "valid": False,
    "status": "unverified",
    "details": None
}

async def verify_or_create_results_unique_index(db, mongo_uri: str = None) -> Dict[str, Any]:
    """
    Centralized registration and verification of the SJT one-attempt unique index:
    uniq_results_user_session_qidx on (userId, sessionId, questionIndex).

    Strict Environment Policy (Stage 5.5.1):
    - Only the local 'interview_ai_test' database on loopback may receive automatic index creation.
    - If index already exists with exact matching definition on any database: verified read-only and marked valid.
    - If index exists with incompatible definition: marked incompatible and blocked (no deletion/replacement).
    - If index is missing on 'interview_ai' or any non-test database: marked unavailable (read-only, no index creation).
    - If index is missing on remote host: marked unavailable (read-only, no index creation).
    - If allowed ('interview_ai_test' on loopback): duplicate preflight must pass before creating index.
    - Tracks index status on a per-database basis in DB_INDEX_STATES to prevent cross-db leakage.
    """
    global INDEX_STATE, DB_INDEX_STATES
    expected_name = "uniq_results_user_session_qidx"
    expected_keys = [("userId", 1), ("sessionId", 1), ("questionIndex", 1)]
    expected_filter = {
        "sessionId": {"$type": "string"},
        "questionIndex": {"$type": "number"}
    }

    db_name = getattr(db, "name", "unknown")
    uri_to_check = mongo_uri or getattr(settings, "MONGO_URI", "")

    try:
        # Step 1: Inspect existing indexes (read-only check)
        indexes = await db["results"].list_indexes().to_list(50)
        existing = next((idx for idx in indexes if idx.get("name") == expected_name), None)

        if existing:
            is_unique = existing.get("unique") is True
            raw_key = existing.get("key", {})
            if isinstance(raw_key, dict):
                keys = list(raw_key.items())
            elif isinstance(raw_key, list):
                keys = list(raw_key)
            else:
                keys = []
            filter_expr = existing.get("partialFilterExpression", {})

            if is_unique and keys == expected_keys and filter_expr == expected_filter:
                state = {
                    "database": db_name,
                    "uniq_results_user_session_qidx": True,
                    "valid": True,
                    "status": "active_and_verified",
                    "details": dict(existing)
                }
                DB_INDEX_STATES[db_name] = state
                INDEX_STATE = state
                logger.info(f"[MongoDB] Results unique index '{expected_name}' verified and active on '{db_name}'.")
                return state
            else:
                state = {
                    "database": db_name,
                    "uniq_results_user_session_qidx": False,
                    "valid": False,
                    "status": "incompatible_definition",
                    "details": dict(existing)
                }
                DB_INDEX_STATES[db_name] = state
                INDEX_STATE = state
                logger.error(
                    f"[MongoDB CRITICAL] Index '{expected_name}' on '{db_name}' exists but has INCOMPATIBLE definition: {existing}. "
                    f"Expected keys: {expected_keys}, unique: True, partialFilterExpression: {expected_filter}"
                )
                return state

        # Step 2: Index is missing. Check strict environment guards for automatic creation:
        # ONLY local 'interview_ai_test' on loopback may receive automatic creation.

        # Guard A: Development database protection
        if db_name == "interview_ai":
            state = {
                "database": db_name,
                "uniq_results_user_session_qidx": False,
                "valid": False,
                "status": "missing_protected_dev_db",
                "details": "Index creation strictly forbidden on 'interview_ai'."
            }
            DB_INDEX_STATES[db_name] = state
            INDEX_STATE = state
            logger.info(f"[MongoDB Guard] Index creation forbidden on development database '{db_name}'.")
            return state

        # Guard B: Remote host check
        if not is_local_loopback_uri(uri_to_check):
            state = {
                "database": db_name,
                "uniq_results_user_session_qidx": False,
                "valid": False,
                "status": "missing_refused_remote_host",
                "details": f"Index creation refused: MongoDB URI is not local loopback."
            }
            DB_INDEX_STATES[db_name] = state
            INDEX_STATE = state
            logger.warning(f"[MongoDB Guard] Refused automatic index creation on remote MongoDB host for '{db_name}'.")
            return state

        # Guard C: Any other non-test database name
        if db_name != "interview_ai_test":
            state = {
                "database": db_name,
                "uniq_results_user_session_qidx": False,
                "valid": False,
                "status": "missing_refused_non_test_db",
                "details": f"Index creation refused: only 'interview_ai_test' is permitted, got '{db_name}'."
            }
            DB_INDEX_STATES[db_name] = state
            INDEX_STATE = state
            logger.warning(f"[MongoDB Guard] Refused automatic index creation on non-test database '{db_name}'.")
            return state

        # Guard D: Duplicate Preflight on interview_ai_test
        duplicates = await check_results_duplicates(db)
        if duplicates:
            state = {
                "database": db_name,
                "uniq_results_user_session_qidx": False,
                "valid": False,
                "status": "blocked_by_duplicates",
                "details": f"{len(duplicates)} duplicate groups detected"
            }
            DB_INDEX_STATES[db_name] = state
            INDEX_STATE = state
            logger.error(
                f"[MongoDB CRITICAL] Preflight detected {len(duplicates)} duplicate groups in {db_name}['results']. "
                f"Unique index '{expected_name}' creation BLOCKED safely to prevent data alteration."
            )
            return state

        # Creation permitted: exactly 'interview_ai_test', local loopback, 0 duplicates
        await db["results"].create_index(
            expected_keys,
            unique=True,
            partialFilterExpression=expected_filter,
            name=expected_name
        )
        state = {
            "database": db_name,
            "uniq_results_user_session_qidx": True,
            "valid": True,
            "status": "created_and_active",
            "details": {"name": expected_name, "unique": True}
        }
        DB_INDEX_STATES[db_name] = state
        INDEX_STATE = state
        logger.info(f"[MongoDB] Successfully registered and verified '{expected_name}' on {db_name}['results'].")
        return state

    except Exception as ex:
        state = {
            "database": db_name,
            "uniq_results_user_session_qidx": False,
            "valid": False,
            "status": "error",
            "details": str(ex)
        }
        DB_INDEX_STATES[db_name] = state
        INDEX_STATE = state
        logger.warning(f"[MongoDB] Failed verifying/creating results unique index on '{db_name}': {ex}")
        return state

DB_OAUTH_INDEX_STATES: Dict[str, Dict[str, Any]] = {}

OAUTH_INDEX_STATE = {
    "valid": False,
    "status": "unverified",
    "details": None
}

async def verify_or_create_oauth_indexes(db, mongo_uri: str = None) -> Dict[str, Any]:
    """
    Centralized registration and verification of Google OAuth 2.0 database indexes:
    - oauth_identities: (provider, providerUserId) [unique]
    - oauth_transactions: (state) [unique], (expiresAt) [TTL]
    - oauth_tickets: (ticketHash) [unique], (expiresAt) [TTL]

    Strict Environment Policy (Stage 6.1):
    - Only the local 'interview_ai_test' database on loopback may receive automatic index creation.
    - If indexes already exist with matching unique definition on any database: verified read-only and marked valid.
    - If an index exists with incompatible definition: marked incompatible and blocked (no deletion/replacement).
    - If index is missing on 'interview_ai' or any non-test database: marked unavailable (read-only, no index creation).
    - If index is missing on remote host: marked unavailable (read-only, no index creation).
    - If allowed ('interview_ai_test' on loopback): duplicate preflight must pass before creating index.
    - Tracks index status on a per-database basis in DB_OAUTH_INDEX_STATES.
    """
    global OAUTH_INDEX_STATE, DB_OAUTH_INDEX_STATES
    db_name = getattr(db, "name", "unknown")
    uri_to_check = mongo_uri or getattr(settings, "MONGO_URI", "")

    expected_identities_keys = [("provider", 1), ("providerUserId", 1)]
    expected_tx_keys = [("state", 1)]

    try:
        existing_cols = await db.list_collection_names()
        identities_indexes = await db["oauth_identities"].list_indexes().to_list(50) if "oauth_identities" in existing_cols else []
        tx_indexes = await db["oauth_transactions"].list_indexes().to_list(50) if "oauth_transactions" in existing_cols else []
        tickets_indexes = await db["oauth_tickets"].list_indexes().to_list(50) if "oauth_tickets" in existing_cols else []

        def find_index(indexes, expected_keys_list):
            for idx in indexes:
                raw_key = idx.get("key", {})
                keys = list(raw_key.items()) if isinstance(raw_key, dict) else list(raw_key)
                if keys == expected_keys_list:
                    return idx
            return None

        idx_identities = find_index(identities_indexes, expected_identities_keys)
        idx_tx = find_index(tx_indexes, expected_tx_keys)
        idx_tickets = find_index(tickets_indexes, [("ticketHash", 1)]) or find_index(tickets_indexes, [("ticket", 1)])

        # Step 1: Incompatible definition check
        for idx in [idx_identities, idx_tx, idx_tickets]:
            if idx and idx.get("unique") is not True:
                state = {
                    "database": db_name,
                    "valid": False,
                    "status": "incompatible_definition",
                    "details": f"Index '{idx.get('name')}' exists but lacks unique=True constraint."
                }
                DB_OAUTH_INDEX_STATES[db_name] = state
                OAUTH_INDEX_STATE = state
                logger.error(f"[MongoDB CRITICAL] OAuth index '{idx.get('name')}' on '{db_name}' exists but is not unique!")
                return state

        # If all required unique indexes are already present and verified:
        if idx_identities and idx_identities.get("unique") is True and idx_tx and idx_tx.get("unique") is True and idx_tickets and idx_tickets.get("unique") is True:
            state = {
                "database": db_name,
                "valid": True,
                "status": "active_and_verified",
                "details": "All required OAuth unique indexes verified active."
            }
            DB_OAUTH_INDEX_STATES[db_name] = state
            OAUTH_INDEX_STATE = state
            logger.info(f"[MongoDB] OAuth unique indexes verified active on '{db_name}'.")
            return state

        # Step 2: Index is missing. Check strict environment guards for automatic creation:
        # Guard A: Development database protection
        if db_name == "interview_ai":
            state = {
                "database": db_name,
                "valid": False,
                "status": "missing_protected_dev_db",
                "details": "OAuth index creation strictly forbidden on 'interview_ai'."
            }
            DB_OAUTH_INDEX_STATES[db_name] = state
            OAUTH_INDEX_STATE = state
            logger.info(f"[MongoDB Guard] OAuth index creation forbidden on development database '{db_name}'.")
            return state

        # Guard B: Remote host check
        if not is_local_loopback_uri(uri_to_check):
            state = {
                "database": db_name,
                "valid": False,
                "status": "missing_refused_remote_host",
                "details": "OAuth index creation refused: MongoDB URI is not local loopback."
            }
            DB_OAUTH_INDEX_STATES[db_name] = state
            OAUTH_INDEX_STATE = state
            logger.warning(f"[MongoDB Guard] Refused automatic OAuth index creation on remote host for '{db_name}'.")
            return state

        # Guard C: Non-test database check
        if db_name != "interview_ai_test":
            state = {
                "database": db_name,
                "valid": False,
                "status": "missing_refused_non_test_db",
                "details": f"OAuth index creation refused: only 'interview_ai_test' is permitted, got '{db_name}'."
            }
            DB_OAUTH_INDEX_STATES[db_name] = state
            OAUTH_INDEX_STATE = state
            logger.warning(f"[MongoDB Guard] Refused automatic OAuth index creation on non-test database '{db_name}'.")
            return state

        # Guard D: Duplicate preflight on interview_ai_test
        if "oauth_identities" in existing_cols:
            pipeline = [
                {"$group": {"_id": {"provider": "$provider", "providerUserId": "$providerUserId"}, "count": {"$sum": 1}}},
                {"$match": {"count": {"$gt": 1}}}
            ]
            duplicates = await db["oauth_identities"].aggregate(pipeline).to_list(10)
            if duplicates:
                state = {
                    "database": db_name,
                    "valid": False,
                    "status": "blocked_by_duplicates",
                    "details": f"{len(duplicates)} duplicate groups detected in oauth_identities"
                }
                DB_OAUTH_INDEX_STATES[db_name] = state
                OAUTH_INDEX_STATE = state
                logger.error(f"[MongoDB CRITICAL] Preflight detected {len(duplicates)} duplicate groups in {db_name}['oauth_identities']. Index creation BLOCKED safely.")
                return state

        # Creation permitted: strictly 'interview_ai_test', local loopback, 0 duplicates
        await db["oauth_identities"].create_index(
            expected_identities_keys,
            unique=True,
            name="uniq_oauth_provider_user"
        )
        await db["oauth_identities"].create_index("userId", name="idx_oauth_identities_userId")
        await db["oauth_identities"].create_index("email", name="idx_oauth_identities_email")
        await db["oauth_transactions"].create_index("state", unique=True, name="uniq_oauth_transactions_state")
        await db["oauth_transactions"].create_index("expiresAt", expireAfterSeconds=0, name="ttl_oauth_transactions_expires")
        await db["oauth_tickets"].create_index("ticketHash", unique=True, name="uniq_oauth_tickets_hash")
        await db["oauth_tickets"].create_index("expiresAt", expireAfterSeconds=0, name="ttl_oauth_tickets_expires")

        state = {
            "database": db_name,
            "valid": True,
            "status": "created_and_active",
            "details": "Created and verified required OAuth indexes."
        }
        DB_OAUTH_INDEX_STATES[db_name] = state
        OAUTH_INDEX_STATE = state
        logger.info(f"[MongoDB] Successfully registered and verified OAuth indexes on {db_name}.")
        return state

    except Exception as ex:
        state = {
            "database": db_name,
            "valid": False,
            "status": "error",
            "details": str(ex)
        }
        DB_OAUTH_INDEX_STATES[db_name] = state
        OAUTH_INDEX_STATE = state
        logger.warning(f"[MongoDB] Failed verifying/creating OAuth indexes on '{db_name}': {ex}")
        return state

async def is_oauth_indexes_valid(db=None, force_refresh: bool = False, mongo_uri: str = None) -> bool:
    """
    Checks if required Google OAuth database indexes are verified and active on the given database.
    If unverified or force_refresh is True, executes verification.
    Returns True only if the indexes are strictly active and verified.
    """
    if db is None:
        db = get_database()
    db_name = getattr(db, "name", "unknown")
    state = DB_OAUTH_INDEX_STATES.get(db_name)
    if state is None or force_refresh:
        state = await verify_or_create_oauth_indexes(db, mongo_uri=mongo_uri)
    return state.get("valid") is True

async def is_results_unique_index_valid(db=None, force_refresh: bool = False, mongo_uri: str = None) -> bool:
    """
    Checks if the required SJT results unique index is verified and active on the given database.
    If unverified or force_refresh is True, executes verification.
    Returns True only if the index is strictly active and verified.
    """
    if db is None:
        db = get_database()
    db_name = getattr(db, "name", "unknown")
    state = DB_INDEX_STATES.get(db_name)
    if state is None or force_refresh or not state.get("valid"):
        state = await verify_or_create_results_unique_index(db, mongo_uri=mongo_uri)
    return state.get("valid") is True

async def ensure_indexes():
    """Ensure essential indexes exist for user scoping and query performance."""
    db = get_database()
    db_name = getattr(db, "name", "unknown")

    async def safe_create_index(col_name: str, *args, **kwargs):
        if db_name == "interview_ai":
            return
        try:
            await db[col_name].create_index(*args, **kwargs)
        except Exception as ex:
            logger.debug(f"[MongoDB] Index notice on {col_name}: {ex}")

    try:
        await safe_create_index("users", "email", unique=True)
        await safe_create_index("interviewsessions", "userId")
        await safe_create_index("results", "userId")
        await safe_create_index("results", "sessionId")
        await safe_create_index("results", [("userId", 1), ("sessionId", 1), ("question", 1)])
        await safe_create_index("results", [("sessionId", 1), ("questionIndex", 1)], sparse=True)

        # Centralized index registration and runtime verification for results unique index
        await verify_or_create_results_unique_index(db)

        await safe_create_index("mistakes", "userId")
        await safe_create_index("notifications", "userId")
        await safe_create_index("notifications", [("userId", 1), ("dedupeKey", 1)])
        await safe_create_index("notification_deliveries", "dedupeKey", unique=True)
        await safe_create_index("notification_deliveries", "userId")
        await safe_create_index("progress", "userId")
        await safe_create_index("assessmentattempts", "userId")
        await safe_create_index("assessmentattempts", [("userId", 1), ("status", 1)])
        await safe_create_index("questions", [("topicId", 1), ("category", 1)])
        await safe_create_index("resumeanalyses", [("userId", 1), ("createdAt", -1)])
        await safe_create_index("projects", [("userId", 1), ("createdAt", -1)])
        await safe_create_index("submissions", [("userId", 1), ("status", 1)])
        await safe_create_index(
            "submissions",
            [("userId", 1), ("idempotencyKey", 1)],
            unique=True,
            sparse=True,
            name="uniq_submissions_user_idempotency"
        )
        await safe_create_index(
            "submission_claims",
            [("userId", 1), ("idempotencyKey", 1)],
            unique=True,
            name="uniq_submission_claims_user_key"
        )
        # Replace legacy createdAt TTL index on submission_claims with unified expiresAt TTL index
        if db_name != "interview_ai" and db_name == "interview_ai_test":
            try:
                sc_indexes = await db["submission_claims"].index_information()
                if "ttl_submission_claims" in sc_indexes:
                    await db["submission_claims"].drop_index("ttl_submission_claims")
            except Exception:
                pass

        await safe_create_index(
            "submission_claims",
            "expiresAt",
            expireAfterSeconds=0,
            name="ttl_submission_claims_expires"
        )
        await safe_create_index(
            "mistake_effects",
            [("userId", 1), ("topic", 1), ("submissionId", 1)],
            unique=True,
            partialFilterExpression={"submissionId": {"$type": "string"}},
            name="uniq_mistake_effects_user_topic_sub"
        )
        await safe_create_index(
            "mistake_effects",
            "effectKey",
            unique=True,
            name="uniq_mistake_effects_key"
        )
        await safe_create_index("knowledgetopics", "topicId")
        await safe_create_index(
            "companyprogresses",
            [("userId", 1), ("companyId", 1)],
            unique=True,
            name="uniq_companyprogresses_user_company"
        )

        # Stage 8.5.3: Durable Shadow Evaluation Job Queue Indexes
        await safe_create_index(
            "shadow_evaluation_jobs",
            "simulationId",
            unique=True,
            name="uniq_shadow_jobs_sim_id"
        )
        await safe_create_index(
            "shadow_evaluation_jobs",
            [("status", 1), ("createdAt", 1)],
            name="idx_shadow_jobs_status_created"
        )
        await safe_create_index(
            "shadow_evaluation_jobs",
            [("status", 1), ("lockedAt", 1)],
            name="idx_shadow_jobs_status_locked"
        )
        await safe_create_index(
            "shadow_evaluation_jobs",
            [("userId", 1), ("createdAt", -1)],
            name="idx_shadow_jobs_user_created"
        )

        # OAuth 2.0 & OpenID Connect Indexes (Environment-Guarded)
        await verify_or_create_oauth_indexes(db)

        logger.info("[MongoDB] Production indexes verified.")
    except Exception as ex:
        logger.warning(f"[MongoDB] Index creation notice: {ex}")

async def close_database():
    """Gracefully closes MongoDB client connection pool on server shutdown."""
    global client, db
    if client:
        client.close()
        client = None
        db = None
        logger.info("[MongoDB] Database connection pool closed.")
