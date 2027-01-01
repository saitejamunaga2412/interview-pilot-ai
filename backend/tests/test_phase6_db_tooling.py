"""
Unit and safety-guard tests for Phase 6 Plan 06-01 CLIs:
- backend/scripts/manage_db_indexes.py (DEP-02)
- backend/scripts/seed_catalog.py (catalogue seeding guardrail)

All tests use mocks or dry-run validation only; zero writes to any database outside interview_ai_test.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from scripts import manage_db_indexes, seed_catalog


class _FakeCollection:
    def __init__(self, indexes=None, duplicates=None, existing_match=False):
        self._indexes = list(indexes or [])
        self._duplicates = list(duplicates or [])
        self._existing_match = existing_match
        self.created = []
        self.dropped = []
        self.upserts = []

    def list_indexes(self):
        return list(self._indexes)

    def aggregate(self, pipeline):
        return list(self._duplicates)

    def create_index(self, keys, **kwargs):
        self.created.append((keys, kwargs))
        return kwargs.get("name", "idx")

    def drop_index(self, name):
        self.dropped.append(name)
        raise AssertionError("drop_index must never be called automatically")

    def update_one(self, filt, update, upsert=False):
        self.upserts.append((filt, update, upsert))
        res = MagicMock()
        if self._existing_match:
            res.upserted_id = None
            res.matched_count = 1
        else:
            res.upserted_id = "new-id"
            res.matched_count = 0
        return res


class _FakeDB:
    def __init__(self, collections=None, existing_match=False):
        self._cols = dict(collections or {})
        self._existing_match = existing_match

    def list_collection_names(self):
        return list(self._cols.keys())

    def __getitem__(self, name):
        if name not in self._cols:
            self._cols[name] = _FakeCollection(existing_match=self._existing_match)
        return self._cols[name]


# ---------------------------------------------------------------------------
# manage_db_indexes.py safety guards & modes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_db",
    [
        "interview_ai",
        "interview_ai_uat",
        "INTERVIEW_AI",
        "Interview_Ai_Uat",
        "  interview_ai  ",
        "%20interview_ai%20",
        "%20INTERVIEW_AI_UAT%20",
    ],
)
def test_index_cli_rejects_protected_databases_case_space_and_url_encoded(bad_db, monkeypatch):
    uri = f"mongodb://127.0.0.1:27017/{bad_db}"
    with pytest.raises(ValueError, match="protected database"):
        manage_db_indexes.validate_target_database(bad_db, uri)

    # Also ensure main() never constructs MongoClient on validation failure
    monkeypatch.setenv("MONGO_URI", uri)
    with patch("pymongo.MongoClient") as mock_client:
        rc = manage_db_indexes.main(["--db", bad_db, "--apply"])
    assert rc == 2
    mock_client.assert_not_called()


def test_index_cli_rejects_uri_without_db_and_mismatched_uri(monkeypatch):
    with pytest.raises(ValueError, match="Explicit --db"):
        manage_db_indexes.validate_target_database("", "mongodb://127.0.0.1:27017/interviewpilot_staging")

    with pytest.raises(ValueError, match="explicit target database"):
        manage_db_indexes.validate_target_database(
            "interviewpilot_staging",
            "mongodb+srv://user:secret_pw@cluster.example.net/",
        )

    with pytest.raises(ValueError, match="Target mismatch"):
        manage_db_indexes.validate_target_database(
            "interviewpilot_staging",
            "mongodb://127.0.0.1:27017/other_db",
        )

    # Verify MongoClient is never called when URI lacks a DB name
    monkeypatch.setenv("MONGO_URI", "mongodb+srv://user:secret_pw@cluster.example.net/")
    with patch("pymongo.MongoClient") as mock_client:
        rc = manage_db_indexes.main(["--db", "interviewpilot_staging", "--verify"])
    assert rc == 2
    mock_client.assert_not_called()

    assert (
        manage_db_indexes.validate_target_database(
            "interviewpilot_staging",
            "mongodb+srv://user:secret_pw@cluster.example.net/interviewpilot_staging?retryWrites=true",
        )
        == "interviewpilot_staging"
    )


def test_index_cli_requires_db_flag_and_never_prints_connection_error_text(monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc_info:
        manage_db_indexes.main([])
    assert exc_info.value.code == 2

    secret_uri = "mongodb+srv://admin:SUPER_SECRET_PASSWORD_123@cluster.example.net/interviewpilot_staging"
    monkeypatch.setenv("MONGO_URI", secret_uri)
    with patch("pymongo.MongoClient", side_effect=RuntimeError(f"Connection failed for {secret_uri}")):
        rc = manage_db_indexes.main(["--db", "interviewpilot_staging", "--verify"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "RuntimeError" in captured.err
    assert "SUPER_SECRET_PASSWORD_123" not in captured.err
    assert "SUPER_SECRET_PASSWORD_123" not in captured.out
    assert "Connection failed for" not in captured.err


def test_index_cli_dry_run_and_verify_do_not_write():
    db = _FakeDB({"users": _FakeCollection(indexes=[])})
    dry_res = manage_db_indexes.run_index_management(db, "interviewpilot_staging", mode="dry-run")
    verify_res = manage_db_indexes.run_index_management(db, "interviewpilot_staging", mode="verify")
    assert dry_res["created"] == []
    assert verify_res["created"] == []
    assert db["users"].created == []
    assert len(dry_res["missing"]) == len(manage_db_indexes.INDEX_SPECS)


def test_index_cli_flags_incompatible_index_and_never_drops():
    bad_results_col = _FakeCollection(
        indexes=[{"name": "uniq_results_user_session_qidx", "key": {"userId": 1}, "unique": False}]
    )
    db = _FakeDB({"results": bad_results_col})
    res = manage_db_indexes.run_index_management(db, "interviewpilot_staging", mode="apply")
    assert "results.uniq_results_user_session_qidx" in res["incompatible"]
    assert bad_results_col.dropped == []


def test_index_cli_blocks_unique_creation_when_duplicates_exist():
    dup_results = _FakeCollection(duplicates=[{"_id": "dup1", "count": 2}])
    dup_oauth = _FakeCollection(duplicates=[{"_id": "dup2", "count": 2}])
    db = _FakeDB({"results": dup_results, "oauth_identities": dup_oauth})
    res = manage_db_indexes.run_index_management(db, "interviewpilot_staging", mode="apply")
    assert "uniq_results_user_session_qidx" in res["blocked_by_duplicates"]
    assert "uniq_oauth_provider_user" in res["blocked_by_duplicates"]
    assert "results.uniq_results_user_session_qidx" not in res["created"]
    assert "oauth_identities.uniq_oauth_provider_user" not in res["created"]


# ---------------------------------------------------------------------------
# seed_catalog.py safety guards & insert-only ($setOnInsert) operations
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_db",
    [
        "interview_ai",
        "interview_ai_uat",
        "interview_ai_test",
        "INTERVIEW_AI",
        "Interview_Ai_Uat",
        "  interview_ai_test  ",
        "%20interview_ai%20",
    ],
)
def test_seed_cli_rejects_protected_and_test_databases_variants(bad_db, monkeypatch):
    uri = f"mongodb://127.0.0.1:27017/{bad_db}"
    with pytest.raises(ValueError, match="protected database"):
        seed_catalog.validate_seed_target(bad_db, uri)

    monkeypatch.setenv("MONGO_URI", uri)
    with patch("pymongo.MongoClient") as mock_client:
        rc = seed_catalog.main(["--db", bad_db, "--apply"])
    assert rc == 2
    mock_client.assert_not_called()


def test_seed_cli_rejects_non_allowlisted_and_case_mismatched_database(monkeypatch):
    for bad_db in ("some_other_staging", "INTERVIEWPILOT_STAGING"):
        with pytest.raises(ValueError, match="non-allowlisted"):
            seed_catalog.validate_seed_target(
                bad_db,
                f"mongodb://127.0.0.1:27017/{bad_db}",
            )

    # Env vars cannot widen the allowlist
    monkeypatch.setenv("ALLOWED_SEED_DATABASES", "some_other_staging")
    monkeypatch.setenv("MONGO_URI", "mongodb://127.0.0.1:27017/some_other_staging")
    with patch("pymongo.MongoClient") as mock_client:
        rc = seed_catalog.main(["--db", "some_other_staging", "--apply"])
    assert rc == 2
    mock_client.assert_not_called()


def test_seed_cli_rejects_uri_without_db_and_missing_db_flag(monkeypatch):
    with pytest.raises(SystemExit) as exc_info:
        seed_catalog.main([])
    assert exc_info.value.code == 2

    monkeypatch.setenv("MONGO_URI", "mongodb+srv://user:secret@cluster.example.net/")
    with patch("pymongo.MongoClient") as mock_client:
        rc = seed_catalog.main(["--db", "interviewpilot_staging", "--apply"])
    assert rc == 2
    mock_client.assert_not_called()


def test_seed_cli_error_never_prints_connection_error_text(monkeypatch, capsys):
    secret_uri = "mongodb+srv://admin:TOP_SECRET_SEED_PW@cluster.example.net/interviewpilot_staging"
    monkeypatch.setenv("MONGO_URI", secret_uri)
    with patch("pymongo.MongoClient", side_effect=RuntimeError(f"Auth error using {secret_uri}")):
        rc = seed_catalog.main(["--db", "interviewpilot_staging", "--apply"])
    captured = capsys.readouterr()
    assert rc == 1
    assert "RuntimeError" in captured.err
    assert "TOP_SECRET_SEED_PW" not in captured.err
    assert "TOP_SECRET_SEED_PW" not in captured.out
    assert "Auth error using" not in captured.err


def test_seed_cli_dry_run_default_and_never_calls_mongo_client(monkeypatch, capsys):
    src = (Path(__file__).resolve().parent.parent / "scripts" / "seed_catalog.py").read_text(encoding="utf-8")
    assert "import build_synthetic_catalog" not in src
    assert "from build_synthetic_catalog" not in src
    assert "MongoClient('mongodb://127.0.0.1:27017/')" not in src
    assert '"$set":' not in src

    monkeypatch.setenv("MONGO_URI", "mongodb://127.0.0.1:27017/interviewpilot_staging")
    with patch("pymongo.MongoClient") as mock_client:
        rc = seed_catalog.main(["--db", "interviewpilot_staging"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "mode=dry-run" in out
    assert "total_operations=" in out
    mock_client.assert_not_called()


def test_seed_cli_apply_uses_set_on_insert_and_reports_inserted_vs_existing():
    empty_db = _FakeDB(existing_match=False)
    res_new = seed_catalog.run_seed(empty_db, target_db="interviewpilot_staging", apply=True)
    assert res_new["mode"] == "apply"
    assert res_new["inserted"] == res_new["total_operations"]
    assert res_new["already_existed"] == 0
    # Verify every single write uses $setOnInsert only (never $set)
    for col in empty_db._cols.values():
        for _filt, update, upsert in col.upserts:
            assert upsert is True
            assert "$setOnInsert" in update
            assert "$set" not in update

    existing_db = _FakeDB(existing_match=True)
    res_existing = seed_catalog.run_seed(existing_db, target_db="interviewpilot_staging", apply=True)
    assert res_existing["inserted"] == 0
    assert res_existing["already_existed"] == res_existing["total_operations"]
