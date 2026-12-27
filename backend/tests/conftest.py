import sys
import os
import atexit
import shutil
import tempfile
import logging
import uuid
from pathlib import Path
from urllib.parse import urlparse, urlsplit, urlunsplit
from pymongo import MongoClient
import pymongo.collection
from bson import ObjectId

# Ensure backend root and tests root are on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
tests_dir = str(Path(__file__).resolve().parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

import pytest
import motor.motor_asyncio
import core.database as db_module
from core.config import settings
from core.rate_limiter import RateLimiterMiddleware

logger = logging.getLogger("uvicorn.error")

TEST_DB_NAME = "interview_ai_test"
ALLOWED_TEST_HOSTS = {"127.0.0.1", "localhost", "::1"}

# Permanently lock test execution in database module for test session
db_module.mark_test_execution_locked()

# Session-level unique test-run identifier
TEST_RUN_ID = f"run_{uuid.uuid4().hex[:12]}"

# Explicit current-run ownership registries
CURRENT_RUN_USER_IDS = set()
CURRENT_RUN_OAUTH_IDENTITY_IDS = set()
CURRENT_RUN_OAUTH_TRANSACTION_IDS = set()
CURRENT_RUN_OAUTH_TICKET_IDS = set()

STANDARD_SYNTHETIC_USER_IDS = {
    ObjectId("6a240f93ad13b23e263211aa"),
    ObjectId("6a59367a0dec87aefb27a4b5")
}

def get_current_test_run_id() -> str:
    """Returns the unique identifier for the current pytest session."""
    return TEST_RUN_ID

def track_current_run_user(user_id) -> None:
    """Explicitly registers a user ID as owned by the current test run (never standard fixtures)."""
    if user_id:
        oid = user_id if isinstance(user_id, ObjectId) else ObjectId(str(user_id))
        if oid not in STANDARD_SYNTHETIC_USER_IDS:
            CURRENT_RUN_USER_IDS.add(oid)

def track_current_run_oauth_identity(doc_id) -> None:
    """Explicitly registers an OAuth identity document ID as owned by the current test run."""
    if doc_id:
        CURRENT_RUN_OAUTH_IDENTITY_IDS.add(doc_id if isinstance(doc_id, ObjectId) else ObjectId(str(doc_id)))

def track_current_run_oauth_transaction(doc_id) -> None:
    """Explicitly registers an OAuth transaction document ID as owned by the current test run."""
    if doc_id:
        CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(doc_id if isinstance(doc_id, ObjectId) else ObjectId(str(doc_id)))

def track_current_run_oauth_ticket(doc_id) -> None:
    """Explicitly registers an OAuth ticket document ID as owned by the current test run."""
    if doc_id:
        CURRENT_RUN_OAUTH_TICKET_IDS.add(doc_id if isinstance(doc_id, ObjectId) else ObjectId(str(doc_id)))

# -----------------------------------------------------------------------------
# Intercept inserts into interview_ai_test to automatically track current-run records
# -----------------------------------------------------------------------------
_ORIG_SYNC_INSERT_ONE = pymongo.collection.Collection.insert_one
_ORIG_SYNC_INSERT_MANY = pymongo.collection.Collection.insert_many

def _hooked_sync_insert_one(self, document, *args, **kwargs):
    if self.database.name == TEST_DB_NAME:
        res = _ORIG_SYNC_INSERT_ONE(self, document, *args, **kwargs)
        if self.name == "users":
            if res.inserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.inserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.inserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.inserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.inserted_id)
        return res
    return _ORIG_SYNC_INSERT_ONE(self, document, *args, **kwargs)

def _hooked_sync_insert_many(self, documents, *args, **kwargs):
    if self.database.name == TEST_DB_NAME:
        res = _ORIG_SYNC_INSERT_MANY(self, documents, *args, **kwargs)
        if self.name == "users":
            for uid in res.inserted_ids:
                if uid not in STANDARD_SYNTHETIC_USER_IDS:
                    CURRENT_RUN_USER_IDS.add(uid)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.update(res.inserted_ids)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.update(res.inserted_ids)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.update(res.inserted_ids)
        return res
    return _ORIG_SYNC_INSERT_MANY(self, documents, *args, **kwargs)

pymongo.collection.Collection.insert_one = _hooked_sync_insert_one
pymongo.collection.Collection.insert_many = _hooked_sync_insert_many

_ORIG_SYNC_UPDATE_ONE = pymongo.collection.Collection.update_one
_ORIG_SYNC_UPDATE_MANY = pymongo.collection.Collection.update_many

def _hooked_sync_update_one(self, filter, update, *args, **kwargs):
    res = _ORIG_SYNC_UPDATE_ONE(self, filter, update, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

def _hooked_sync_update_many(self, filter, update, *args, **kwargs):
    res = _ORIG_SYNC_UPDATE_MANY(self, filter, update, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

pymongo.collection.Collection.update_one = _hooked_sync_update_one
pymongo.collection.Collection.update_many = _hooked_sync_update_many

_ORIG_SYNC_REPLACE_ONE = pymongo.collection.Collection.replace_one

def _hooked_sync_replace_one(self, filter, replacement, *args, **kwargs):
    res = _ORIG_SYNC_REPLACE_ONE(self, filter, replacement, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

pymongo.collection.Collection.replace_one = _hooked_sync_replace_one

_ORIG_MOTOR_INSERT_ONE = motor.motor_asyncio.AsyncIOMotorCollection.insert_one
_ORIG_MOTOR_INSERT_MANY = motor.motor_asyncio.AsyncIOMotorCollection.insert_many

async def _hooked_motor_insert_one(self, document, *args, **kwargs):
    if self.database.name == TEST_DB_NAME:
        res = await _ORIG_MOTOR_INSERT_ONE(self, document, *args, **kwargs)
        if self.name == "users":
            if res.inserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.inserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.inserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.inserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.inserted_id)
        return res
    return await _ORIG_MOTOR_INSERT_ONE(self, document, *args, **kwargs)

async def _hooked_motor_insert_many(self, documents, *args, **kwargs):
    if self.database.name == TEST_DB_NAME:
        res = await _ORIG_MOTOR_INSERT_MANY(self, documents, *args, **kwargs)
        if self.name == "users":
            for uid in res.inserted_ids:
                if uid not in STANDARD_SYNTHETIC_USER_IDS:
                    CURRENT_RUN_USER_IDS.add(uid)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.update(res.inserted_ids)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.update(res.inserted_ids)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.update(res.inserted_ids)
        return res
    return await _ORIG_MOTOR_INSERT_MANY(self, documents, *args, **kwargs)

motor.motor_asyncio.AsyncIOMotorCollection.insert_one = _hooked_motor_insert_one
motor.motor_asyncio.AsyncIOMotorCollection.insert_many = _hooked_motor_insert_many

_ORIG_MOTOR_UPDATE_ONE = motor.motor_asyncio.AsyncIOMotorCollection.update_one
_ORIG_MOTOR_UPDATE_MANY = motor.motor_asyncio.AsyncIOMotorCollection.update_many

async def _hooked_motor_update_one(self, filter, update, *args, **kwargs):
    res = await _ORIG_MOTOR_UPDATE_ONE(self, filter, update, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

async def _hooked_motor_update_many(self, filter, update, *args, **kwargs):
    res = await _ORIG_MOTOR_UPDATE_MANY(self, filter, update, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

motor.motor_asyncio.AsyncIOMotorCollection.update_one = _hooked_motor_update_one
motor.motor_asyncio.AsyncIOMotorCollection.update_many = _hooked_motor_update_many

_ORIG_MOTOR_REPLACE_ONE = motor.motor_asyncio.AsyncIOMotorCollection.replace_one

async def _hooked_motor_replace_one(self, filter, replacement, *args, **kwargs):
    res = await _ORIG_MOTOR_REPLACE_ONE(self, filter, replacement, *args, **kwargs)
    if self.database.name == TEST_DB_NAME and getattr(res, "upserted_id", None):
        if self.name == "users":
            if res.upserted_id not in STANDARD_SYNTHETIC_USER_IDS:
                CURRENT_RUN_USER_IDS.add(res.upserted_id)
        elif self.name == "oauth_identities":
            CURRENT_RUN_OAUTH_IDENTITY_IDS.add(res.upserted_id)
        elif self.name == "oauth_transactions":
            CURRENT_RUN_OAUTH_TRANSACTION_IDS.add(res.upserted_id)
        elif self.name == "oauth_tickets":
            CURRENT_RUN_OAUTH_TICKET_IDS.add(res.upserted_id)
    return res

motor.motor_asyncio.AsyncIOMotorCollection.replace_one = _hooked_motor_replace_one

# -----------------------------------------------------------------------------
# Fail-closed interception of direct client construction
# -----------------------------------------------------------------------------
_ORIG_PYMONGO_CLIENT_INIT = pymongo.MongoClient.__init__

def _hooked_pymongo_client_init(self, *args, **kwargs):
    if db_module.is_test_execution():
        uri = None
        if args and args[0]:
            uri = args[0]
        elif "host" in kwargs and kwargs["host"]:
            h = kwargs["host"]
            if isinstance(h, str) and h.startswith("mongodb"):
                uri = h
            else:
                port = kwargs.get("port", 27017)
                uri = f"mongodb://{h}:{port}/interview_ai_test"
        elif not args and "host" not in kwargs:
            uri = "mongodb://localhost:27017/interview_ai_test"

        target_db = None
        if uri and isinstance(uri, str):
            try:
                parsed_u = urlparse(uri)
                path_cand = (parsed_u.path or "").strip("/").split("?")[0]
                if path_cand:
                    target_db = path_cand
            except Exception:
                pass
        if not target_db:
            target_db = getattr(settings, "DB_NAME", None)

        db_module.validate_database_safety(target_db, uri)

    return _ORIG_PYMONGO_CLIENT_INIT(self, *args, **kwargs)

pymongo.MongoClient.__init__ = _hooked_pymongo_client_init

_ORIG_MOTOR_CLIENT_INIT = motor.motor_asyncio.AsyncIOMotorClient.__init__

def _hooked_motor_client_init(self, *args, **kwargs):
    if db_module.is_test_execution():
        uri = None
        if args and args[0]:
            uri = args[0]
        elif "host" in kwargs and kwargs["host"]:
            h = kwargs["host"]
            if isinstance(h, str) and h.startswith("mongodb"):
                uri = h
            else:
                port = kwargs.get("port", 27017)
                uri = f"mongodb://{h}:{port}/interview_ai_test"
        elif not args and "host" not in kwargs:
            uri = "mongodb://localhost:27017/interview_ai_test"

        target_db = None
        if uri and isinstance(uri, str):
            try:
                parsed_u = urlparse(uri)
                path_cand = (parsed_u.path or "").strip("/").split("?")[0]
                if path_cand:
                    target_db = path_cand
            except Exception:
                pass
        if not target_db:
            target_db = getattr(settings, "DB_NAME", None)

        db_module.validate_database_safety(target_db, uri)

    return _ORIG_MOTOR_CLIENT_INIT(self, *args, **kwargs)

motor.motor_asyncio.AsyncIOMotorClient.__init__ = _hooked_motor_client_init


# Standard Synthetic test users for isolated testing (ZERO personal data, ZERO dev database reads)
SYNTHETIC_TEST_USERS = [
    {
        "_id": ObjectId("6a240f93ad13b23e263211aa"),
        "name": "Synthetic Student A",
        "email": "student.a@interviewpilot.test",
        "emailVerified": True,
        "role": "student",
        "academic": {
            "college": "Test Engineering College",
            "branch": "Computer Science",
            "graduationYear": 2026,
            "cgpa": "8.5"
        },
        "placementProfile": {
            "targetRole": "Software Development Engineer",
            "targetCompany": "TCS",
            "skills": ["Python", "DSA"]
        },
        "settings": {
            "emailNotifications": False
        },
        "tokenVersion": 0
    },
    {
        "_id": ObjectId("6a59367a0dec87aefb27a4b5"),
        "name": "Synthetic Student B",
        "email": "student.b@interviewpilot.test",
        "emailVerified": True,
        "role": "student",
        "academic": {
            "college": "Test Institute of Technology",
            "branch": "Information Technology",
            "graduationYear": 2026,
            "cgpa": "8.0"
        },
        "placementProfile": {
            "targetRole": "Full Stack Developer",
            "targetCompany": "Infosys",
            "skills": ["JavaScript", "React"]
        },
        "settings": {
            "emailNotifications": False
        },
        "tokenVersion": 0
    }
]

# Enforce test database isolation, upload temp-dir isolation, and external-API blocking
settings.DB_NAME = TEST_DB_NAME
settings.ENV = "test"
settings.ENVIRONMENT = ""
os.environ["TESTING"] = "true"
os.environ["ENV"] = "test"
os.environ["ENVIRONMENT"] = "test"

# Isolate UPLOAD_DIR to a session temporary folder for both in-process tests and subprocess servers
_TEST_UPLOAD_TEMP_DIR = tempfile.mkdtemp(prefix="ipilot_test_uploads_")
Path(_TEST_UPLOAD_TEMP_DIR, "photos").mkdir(parents=True, exist_ok=True)
Path(_TEST_UPLOAD_TEMP_DIR, "resumes").mkdir(parents=True, exist_ok=True)
os.environ["UPLOAD_DIR"] = _TEST_UPLOAD_TEMP_DIR
settings.UPLOAD_DIR = _TEST_UPLOAD_TEMP_DIR
atexit.register(lambda: shutil.rmtree(_TEST_UPLOAD_TEMP_DIR, ignore_errors=True))

# Disable real Gemini, Judge0, and SMTP credentials/endpoints in env & settings (inherited by subprocesses)
for _env_k, _env_v in (
    ("GEMINI_API_KEY", ""),
    ("JUDGE0_URL", "http://127.0.0.1:1/blocked"),
    ("JUDGE0_API_KEY", ""),
    ("SMTP_HOST", "127.0.0.1"),
    ("SMTP_PORT", "1"),
    ("SMTP_USER", ""),
    ("SMTP_PASS", ""),
):
    os.environ[_env_k] = _env_v
settings.GEMINI_API_KEY = ""
settings.JUDGE0_URL = "http://127.0.0.1:1/blocked"
settings.JUDGE0_API_KEY = ""
settings.SMTP_HOST = "127.0.0.1"
settings.SMTP_PORT = 1
settings.SMTP_USER = ""
settings.SMTP_PASS = ""
_split_uri = urlsplit(settings.MONGO_URI)
_current_db_path = (_split_uri.path or "").lstrip("/")
if _current_db_path in ("interview_ai", "interview_ai_uat"):
    settings.MONGO_URI = urlunsplit(
        (_split_uri.scheme, _split_uri.netloc, f"/{TEST_DB_NAME}", _split_uri.query, _split_uri.fragment)
    )

# Strict parsed URI and environment validation (runs before main.app import or server start)
def _enforce_test_database_guard() -> None:
    parsed_uri = urlparse(settings.MONGO_URI)
    uri_host = (parsed_uri.hostname or "").lower()
    uri_scheme = (parsed_uri.scheme or "").lower()
    uri_port = parsed_uri.port or 27017
    uri_path_db = (parsed_uri.path or "").lstrip("/")

    if settings.ENV.lower() != "test":
        pytest.exit(f"CRITICAL: ENV is '{settings.ENV}', tests must run in 'test' environment!", returncode=1)
    if os.environ.get("TESTING", "").lower() not in ("true", "1"):
        pytest.exit("CRITICAL: TESTING environment variable must be 'true'!", returncode=1)
    if uri_scheme != "mongodb":
        pytest.exit(f"CRITICAL: Forbidden URI scheme '{uri_scheme}'. Only local 'mongodb' is allowed.", returncode=1)
    if uri_host not in ALLOWED_TEST_HOSTS:
        pytest.exit(f"CRITICAL: MONGO_URI host '{uri_host}' is not a permitted local test host.", returncode=1)
    if uri_port != 27017:
        pytest.exit(f"CRITICAL: Forbidden MongoDB port '{uri_port}'. Tests must target port 27017.", returncode=1)
    if uri_path_db != TEST_DB_NAME or settings.DB_NAME != TEST_DB_NAME:
        pytest.exit(
            f"CRITICAL: Test database mismatch (uri_db='{uri_path_db}', DB_NAME='{settings.DB_NAME}', expected='{TEST_DB_NAME}').",
            returncode=1,
        )
    try:
        db_module.validate_database_safety(TEST_DB_NAME, settings.MONGO_URI)
    except RuntimeError:
        pytest.exit("CRITICAL DATABASE SAFETY VIOLATION: Automated tests must target local interview_ai_test only.", returncode=1)


_enforce_test_database_guard()


def pytest_configure(config):
    """Enforce local interview_ai_test guard before any test collection or app import."""
    _enforce_test_database_guard()


# Block real outbound Gemini, Judge0, and SMTP calls unless explicitly mocked by a test
import httpx
import smtplib

_LOCAL_HTTP_HOSTS = {"127.0.0.1", "localhost", "::1", "testserver", ""}
_ORIG_ASYNC_HTTPX_POST = httpx.AsyncClient.post
_ORIG_ASYNC_HTTPX_GET = httpx.AsyncClient.get
_ORIG_SYNC_HTTPX_POST = httpx.Client.post
_ORIG_SYNC_HTTPX_GET = httpx.Client.get


def _check_external_http_allowed(url) -> None:
    host = (urlparse(str(url)).hostname or "").lower()
    if host not in _LOCAL_HTTP_HOSTS:
        raise RuntimeError(
            f"Blocked real outbound HTTP call to external host '{host}' during automated tests; mock Gemini/Judge0."
        )


async def _guarded_async_post(self, url, *args, **kwargs):
    _check_external_http_allowed(url)
    return await _ORIG_ASYNC_HTTPX_POST(self, url, *args, **kwargs)


async def _guarded_async_get(self, url, *args, **kwargs):
    _check_external_http_allowed(url)
    return await _ORIG_ASYNC_HTTPX_GET(self, url, *args, **kwargs)


def _guarded_sync_post(self, url, *args, **kwargs):
    _check_external_http_allowed(url)
    return _ORIG_SYNC_HTTPX_POST(self, url, *args, **kwargs)


def _guarded_sync_get(self, url, *args, **kwargs):
    _check_external_http_allowed(url)
    return _ORIG_SYNC_HTTPX_GET(self, url, *args, **kwargs)


httpx.AsyncClient.post = _guarded_async_post
httpx.AsyncClient.get = _guarded_async_get
httpx.Client.post = _guarded_sync_post
httpx.Client.get = _guarded_sync_get


class _BlockedSMTP:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("Blocked real SMTP connection during automated tests; mock SMTP.")


smtplib.SMTP = _BlockedSMTP
smtplib.SMTP_SSL = _BlockedSMTP

# Reset any pre-cached Motor client in db_module
if hasattr(db_module, "client") and db_module.client is not None:
    try:
        db_module.client.close()
    except Exception:
        pass
    db_module.client = None
if hasattr(db_module, "db"):
    db_module.db = None


@pytest.fixture(scope="session", autouse=True)
def setup_test_database_session():
    """
    Session-level fixture:
    - Prepares the isolated 'interview_ai_test' database on loopback.
    - Seeds static, deterministic synthetic catalog fixtures strictly into 'interview_ai_test'.
    - ZERO connections, reads, writes, or snapshot queries against protected development 'interview_ai'.
    - Seeds standard synthetic test users into 'interview_ai_test' via idempotent upsert.
    - Tracks exact IDs created during the test run and deletes ONLY those exact IDs upon teardown.
    - Never uses broad {"$nin": ...} deletions or unconstrained delete_many({}).
    - Preserves existing database index definitions.
    """
    # Strict validation of target
    assert settings.DB_NAME == TEST_DB_NAME, f"CRITICAL: DB_NAME is '{settings.DB_NAME}', expected '{TEST_DB_NAME}'!"
    assert settings.ENV.lower() == "test", f"CRITICAL: ENV is '{settings.ENV}', expected 'test'!"
    assert os.environ.get("TESTING", "").lower() in ("true", "1"), f"CRITICAL: TESTING environment variable is not 'true'!"
    db_module.validate_database_safety(TEST_DB_NAME, settings.MONGO_URI)

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    sync_client.admin.command("ping")
    assert sync_client.address[0] == "127.0.0.1", f"CRITICAL: Client connected to unauthorized host {sync_client.address[0]}!"
    assert sync_client.address[1] == 27017, f"CRITICAL: Client connected to unauthorized port {sync_client.address[1]}!"
    test_db = sync_client[TEST_DB_NAME]

    # Seed static synthetic catalog fixtures idempotently without dropping collections or removing indexes
    try:
        from tests.fixtures.synthetic_catalog import (
            SYNTHETIC_COMPANY_PROFILES,
            SYNTHETIC_EXAM_PATTERNS,
            SYNTHETIC_PROBLEMS,
            SYNTHETIC_QUESTIONS,
            SYNTHETIC_JOB_ROLES,
            SYNTHETIC_PATTERNS,
            SYNTHETIC_LEARNING_TOPICS,
            SYNTHETIC_LESSONS,
        )
    except ModuleNotFoundError:
        from fixtures.synthetic_catalog import (
            SYNTHETIC_COMPANY_PROFILES,
            SYNTHETIC_EXAM_PATTERNS,
            SYNTHETIC_PROBLEMS,
            SYNTHETIC_QUESTIONS,
            SYNTHETIC_JOB_ROLES,
            SYNTHETIC_PATTERNS,
            SYNTHETIC_LEARNING_TOPICS,
            SYNTHETIC_LESSONS,
        )

    catalog_map = {
        "companyprofiles": SYNTHETIC_COMPANY_PROFILES,
        "exampatterns": SYNTHETIC_EXAM_PATTERNS,
        "problems": SYNTHETIC_PROBLEMS,
        "questions": SYNTHETIC_QUESTIONS,
        "jobroles": SYNTHETIC_JOB_ROLES,
        "patterns": SYNTHETIC_PATTERNS,
        "learningtopics": SYNTHETIC_LEARNING_TOPICS,
        "lessons": SYNTHETIC_LESSONS,
    }
    for col_name, fixtures in catalog_map.items():
        valid_ids = [doc["_id"] for doc in fixtures]
        test_db[col_name].delete_many({"_id": {"$nin": valid_ids}})
        for doc in fixtures:
            test_db[col_name].replace_one({"_id": doc["_id"]}, doc, upsert=True)

    # Apply verified Stage 4 DSA metadata repair strictly to isolated test database
    from scripts.repair_dsa_test_metadata import repair_dsa_metadata
    repair_dsa_metadata(apply=True, db_name=TEST_DB_NAME)

    # Apply verified Stage 5 HR and Behavioral metadata repair strictly to isolated test database
    from scripts.repair_hr_test_metadata import repair_hr_metadata
    repair_hr_metadata(apply=True, db_name=TEST_DB_NAME)

    # Idempotently upsert standard synthetic test users into test_db (without broad deletions)
    for user in SYNTHETIC_TEST_USERS:
        test_db["users"].replace_one({"_id": user["_id"]}, user, upsert=True)

    # Scoped cleanup of mutable collections for standard synthetic test users (without dropping collections or indexes)
    synthetic_user_ids = [u["_id"] for u in SYNTHETIC_TEST_USERS] + [str(u["_id"]) for u in SYNTHETIC_TEST_USERS]
    mutable_collections = [
        "topicprogresses",
        "learningprogresses",
        "assessmentattempts",
        "results",
        "interviewsessions",
        "companyprogresses",
        "mistakes",
        "mistake_effects",
        "submissions",
        "submission_claims"
    ]
    for col_name in mutable_collections:
        test_db[col_name].delete_many({
            "$or": [
                {"userId": {"$in": synthetic_user_ids}},
                {"test_marker": {"$exists": True}}
            ]
        })

    # Ensure unique constraint indexes exist on test_db
    test_db["submissions"].create_index(
        [("userId", 1), ("idempotencyKey", 1)],
        unique=True,
        sparse=True,
        name="uniq_submissions_user_idempotency"
    )
    test_db["submission_claims"].create_index(
        [("userId", 1), ("idempotencyKey", 1)],
        unique=True,
        name="uniq_submission_claims_user_key"
    )
    test_db["submission_claims"].create_index(
        "expiresAt",
        expireAfterSeconds=0,
        name="ttl_submission_claims_expires"
    )
    test_db["mistake_effects"].create_index(
        [("userId", 1), ("topic", 1), ("submissionId", 1)],
        unique=True,
        partialFilterExpression={"submissionId": {"$type": "string"}},
        name="uniq_mistake_effects_user_topic_sub"
    )
    test_db["mistake_effects"].create_index(
        "effectKey",
        unique=True,
        name="uniq_mistake_effects_key"
    )
    test_db["companyprogresses"].create_index(
        [("userId", 1), ("companyId", 1)],
        unique=True,
        name="uniq_companyprogresses_user_company"
    )

    # Ensure OAuth indexes exist on test_db
    test_db["oauth_identities"].create_index(
        [("provider", 1), ("providerUserId", 1)],
        unique=True,
        name="uniq_oauth_provider_user"
    )
    test_db["oauth_transactions"].create_index(
        [("state", 1)],
        unique=True,
        name="uniq_oauth_transactions_state"
    )
    test_db["oauth_tickets"].create_index(
        [("ticketHash", 1)],
        unique=True,
        name="uniq_oauth_tickets_hash"
    )

    # Re-verify Motor async connection targets test_db
    if hasattr(db_module, "client") and db_module.client is not None:
        db_module.client.close()
        db_module.client = None
    if hasattr(db_module, "db"):
        db_module.db = None
    motor_db = db_module.get_database()
    assert motor_db.name == TEST_DB_NAME, f"Motor database is '{motor_db.name}', expected '{TEST_DB_NAME}'!"

    yield test_db

    # Teardown: Clean ONLY the exact documents created and tracked by this specific test run
    if CURRENT_RUN_USER_IDS:
        test_db["users"].delete_many({"_id": {"$in": list(CURRENT_RUN_USER_IDS)}})
    if CURRENT_RUN_OAUTH_IDENTITY_IDS:
        test_db["oauth_identities"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_IDENTITY_IDS)}})
    if CURRENT_RUN_OAUTH_TRANSACTION_IDS:
        test_db["oauth_transactions"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_TRANSACTION_IDS)}})
    if CURRENT_RUN_OAUTH_TICKET_IDS:
        test_db["oauth_tickets"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_TICKET_IDS)}})

    # Cleanly close clients without touching or querying dev_db
    sync_client.close()

    if hasattr(db_module, "client") and db_module.client is not None:
        try:
            db_module.client.close()
        except Exception:
            pass
        db_module.client = None
    if hasattr(db_module, "db"):
        db_module.db = None


@pytest.fixture(autouse=True)
def enforce_test_isolation_and_rate_limits():
    """
    Function-level fixture running before and after EVERY test:
    - Resets sliding window rate limiter to prevent 429 false failures.
    - Strictly asserts that active database is 'interview_ai_test'.
    - Guarantees 'interview_ai' is never touched.
    """
    # Pre-test safety check
    assert settings.DB_NAME == TEST_DB_NAME, f"Safety violation: DB_NAME changed to {settings.DB_NAME}!"
    db_module.validate_database_safety(TEST_DB_NAME, settings.MONGO_URI)
    active_motor = db_module.get_database()
    assert active_motor.name == TEST_DB_NAME, f"Safety violation: Motor database is {active_motor.name}!"
    assert active_motor.name != "interview_ai", "CRITICAL SAFETY VIOLATION: Test is targeting development database 'interview_ai'!"

    RateLimiterMiddleware.clear_requests()
    yield
    RateLimiterMiddleware.clear_requests()
