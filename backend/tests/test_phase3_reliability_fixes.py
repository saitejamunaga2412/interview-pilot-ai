"""
Phase 3 Reliability & Execution Fixes Tests (FIX-01).
Strictly targets 127.0.0.1:27017/interview_ai_test and mocks Judge0 (zero host subprocess execution).
"""
import json
import os
import subprocess
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest

from core.database import validate_database_safety
from services_py.assessment_service import (
    evaluate_simulation_code,
    evaluate_technical_rubric,
    simulation_service,
)
from services_py.execution_sandbox import ExecutionSandbox
from services_py.judge0_service import judge0_service


@pytest.mark.asyncio
async def test_fix01_never_invokes_host_subprocess_and_routes_through_judge0():
    """Arbitrary student code must never run via local subprocess.Popen and routes through async Judge0."""
    code = "def max_product_subarray(nums): return 6"
    rows = [
        {"passed": True, "actual": 6},
        {"passed": False, "actual": 6},
        {"passed": False, "actual": 6},
    ]

    with patch.object(subprocess, "Popen", side_effect=AssertionError("Host subprocess.Popen must NEVER be called!")), \
         patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(
             judge0_service,
             "execute",
             new_callable=AsyncMock,
             return_value={
                 "status": "Accepted",
                 "statusId": 3,
                 "stdout": f"__IP_SIM_JSON__:{json.dumps(rows)}\n",
                 "stderr": None,
             },
         ) as mock_exec:
        res = await ExecutionSandbox.execute_simulation_code(code, language_id=71, include_hidden=False)

    assert mock_exec.await_count == 1
    assert res["status"] == "Partially Correct"
    assert res["passedCount"] == 1
    assert res["totalTests"] == 3
    assert res["score"] == 33


@pytest.mark.asyncio
async def test_fix01_returns_execution_unavailable_when_judge0_unconfigured_or_errors():
    """When Judge0 is unconfigured, errors, or unavailable (including production), never fake success."""
    code = "def max_product_subarray(nums): return 6"

    # 1. Unconfigured Judge0 in dev/test
    with patch.object(subprocess, "Popen", side_effect=AssertionError("Host subprocess.Popen must NEVER be called!")), \
         patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=False):
        res_unconf = await ExecutionSandbox.execute_simulation_code(code, language_id=71)
    assert res_unconf["status"] == "Execution Unavailable"
    assert res_unconf["isUnavailable"] is True
    assert res_unconf["score"] == 0
    assert res_unconf["passedCount"] == 0

    # 2. Production mode with Judge0 raising exception
    prev_env = os.environ.get("ENVIRONMENT")
    try:
        os.environ["ENVIRONMENT"] = "production"
        with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
             patch.object(judge0_service, "execute", new_callable=AsyncMock, side_effect=RuntimeError("Judge0 unreachable")):
            res_err = await evaluate_simulation_code(code, language_id=71, include_hidden=True)
        assert res_err["status"] == "Execution Unavailable"
        assert res_err["isUnavailable"] is True
        assert res_err["score"] == 0
        assert res_err["passedCount"] == 0
    finally:
        if prev_env is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = prev_env


@pytest.mark.asyncio
async def test_fix01_simulation_submit_and_complete_await_async_judge0_and_preserve_rubrics():
    """submit_round & complete_simulation await async evaluate_simulation_code under interview_ai_test."""
    validate_database_safety(target_db_name="interview_ai_test", mongo_uri="mongodb://127.0.0.1:27017/interview_ai_test")

    sim = await simulation_service.start_simulation("fix01-test-user", "Backend Engineer")
    sim_id = sim["_id"]

    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=False):
        updated = await simulation_service.submit_round(
            "fix01-test-user",
            sim_id,
            "coding",
            {"code": "def max_product_subarray(nums): return 6", "languageId": 71},
        )
    assert updated is not None
    coding_round = updated["rounds"]["coding"]
    assert coding_round["status"] == "Execution Unavailable"
    assert coding_round["isUnavailable"] is True
    assert coding_round["score"] is None

    # Deterministic educational rubric simulation (no arbitrary code) remains preserved
    rubric_res = evaluate_technical_rubric(
        "Use Redis caching, idempotency keys, and horizontal sharding for concurrency and consistency.",
        "Trade-off between eventual consistency and strong quorum reads.",
    )
    assert rubric_res["score"] > 0


@pytest.mark.asyncio
async def test_fix02_aggregates_snake_case_token_usage_and_persists_cost():
    """FIX-02: SimulationService aggregates snake_case token_usage keys and estimated_cost_usd accurately."""
    from types import SimpleNamespace
    from services_py.llm_judge_service import llm_judge_service

    def _make_mock_eval(p_tok: int, c_tok: int, t_tok: int, cost: float):
        return SimpleNamespace(
            model_dump=lambda **kwargs: {"overall_score": 82, "confidence": 0.9},
            overall_score=82,
            confidence=0.9,
            token_usage={
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "total_tokens": t_tok,
            },
            estimated_cost_usd=cost,
            evaluation_status="success",
            needs_human_review=False,
        )

    mock_evals = [
        _make_mock_eval(120, 45, 165, 0.0025),
        _make_mock_eval(80, 30, 110, 0.0015),
        _make_mock_eval(100, 40, 140, 0.0020),
    ]

    with patch.object(llm_judge_service, "evaluate_round", new_callable=AsyncMock, side_effect=mock_evals):
        shadow = await simulation_service._execute_shadow_evaluation(
            tech_ans="Use Redis caching and idempotency keys.",
            tech_followup="Consistent hashing.",
            behav_ans="Led incident triage and added tests.",
            resume_ans="Built FastAPI service reducing latency.",
            aptitude_score=85,
            coding_score=90,
            coding_is_unavailable=False,
            authoritative_overall_score=83,
        )

    assert shadow["token_usage"]["promptTokens"] == 300
    assert shadow["token_usage"]["completionTokens"] == 115
    assert shadow["token_usage"]["totalTokens"] == 415
    assert shadow["totalTokens"] == 415
    assert shadow["totalCostUsd"] == pytest.approx(0.006, rel=1e-5)


@pytest.mark.asyncio
async def test_fix02_retains_camelcase_fallback_and_handles_zero_tokens():
    """FIX-02: Supports legacy camelCase token_usage and never fabricates zero/empty usage."""
    from types import SimpleNamespace
    from services_py.llm_judge_service import llm_judge_service

    mock_evals = [
        SimpleNamespace(
            model_dump=lambda **kwargs: {"overall_score": 70, "confidence": 0.8},
            overall_score=70,
            confidence=0.8,
            token_usage={"promptTokens": 10, "completionTokens": 5, "totalTokens": 15},
            estimated_cost_usd=0.0005,
            evaluation_status="success",
            needs_human_review=False,
        ),
        SimpleNamespace(
            model_dump=lambda **kwargs: {"overall_score": 70, "confidence": 0.8},
            overall_score=70,
            confidence=0.8,
            token_usage={},
            estimated_cost_usd=0.0,
            evaluation_status="fallback",
            needs_human_review=True,
        ),
        SimpleNamespace(
            model_dump=lambda **kwargs: {"overall_score": 70, "confidence": 0.8},
            overall_score=70,
            confidence=0.8,
            token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            estimated_cost_usd=0.0,
            evaluation_status="prefilter",
            needs_human_review=False,
        ),
    ]

    with patch.object(llm_judge_service, "evaluate_round", new_callable=AsyncMock, side_effect=mock_evals):
        shadow = await simulation_service._execute_shadow_evaluation(
            tech_ans="",
            tech_followup="",
            behav_ans="",
            resume_ans="",
            aptitude_score=70,
            coding_score=70,
            coding_is_unavailable=False,
            authoritative_overall_score=70,
        )

    assert shadow["token_usage"]["promptTokens"] == 10
    assert shadow["token_usage"]["completionTokens"] == 5
    assert shadow["token_usage"]["totalTokens"] == 15
    assert shadow["totalTokens"] == 15
    assert shadow["totalCostUsd"] == pytest.approx(0.0005, rel=1e-5)


@pytest.mark.asyncio
async def test_fix03_send_email_async_runs_off_event_loop_and_preserves_semantics():
    """FIX-03: EmailService.send_email_async executes send_email on a worker thread via asyncio.to_thread."""
    import asyncio
    import threading
    from services_py.email_service import email_service

    loop_thread_id = threading.get_ident()
    observed = {}

    def fake_send_email(**kwargs):
        observed["worker_thread_id"] = threading.get_ident()
        observed["to_email"] = kwargs.get("to_email")
        return {"success": True, "status": "sent", "mode": "mock_test"}

    tick_done = False

    async def concurrent_heartbeat():
        nonlocal tick_done
        await asyncio.sleep(0)
        tick_done = True

    with patch.object(email_service, "send_email", side_effect=fake_send_email):
        task = asyncio.create_task(concurrent_heartbeat())
        res = await email_service.send_email_async(
            to_email="candidate@example.com",
            subject="Test",
            html_content="<p>Hello</p>",
        )
        await task

    assert tick_done is True
    assert observed["worker_thread_id"] != loop_thread_id
    assert observed["to_email"] == "candidate@example.com"
    assert res == {"success": True, "status": "sent", "mode": "mock_test"}


def test_fix03_send_test_email_route_has_no_importlib_reload_and_uses_mocked_smtp():
    """FIX-03: POST /api/misc/send-test-email removes importlib.reload and dispatches via send_email_async."""
    from pathlib import Path
    from fastapi.testclient import TestClient
    from main import app
    from core.security import get_current_user
    from services_py.email_service import email_service

    misc_src = (Path(__file__).resolve().parent.parent / "routers" / "misc.py").read_text(encoding="utf-8")
    assert "importlib.reload" not in misc_src

    app.dependency_overrides[get_current_user] = lambda: {
        "id": "fix03-user-1",
        "email": "fix03@example.com",
        "name": "Fix03 User",
    }
    try:
        with patch.object(
            email_service,
            "send_email",
            return_value={"success": True, "status": "sent", "mode": "mock_test"},
        ) as mock_send:
            with TestClient(app) as client:
                resp = client.post("/api/misc/send-test-email")
        assert resp.status_code == 200
        assert resp.json()["success"] is True
        assert mock_send.called
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_fix03_frontend_url_consolidation_allowlist_and_no_env_disk_reads():
    """FIX-03: Settings.get_frontend_url & get_frontend_base_url enforce allowlists without .env disk reads."""
    from types import SimpleNamespace
    from core.config import settings
    from routers.auth import get_frontend_base_url

    orig_env = settings.ENV
    orig_environment = settings.ENVIRONMENT
    orig_frontend = settings.FRONTEND_URL
    try:
        settings.ENV = "development"
        settings.ENVIRONMENT = ""
        settings.FRONTEND_URL = "http://localhost:5173"

        with patch("dotenv.dotenv_values", side_effect=AssertionError("Must not read .env from disk per request")):
            assert settings.get_frontend_url() == "http://localhost:5173"
            assert get_frontend_base_url() == "http://localhost:5173"

            evil_req = SimpleNamespace(headers={"origin": "https://evil.example.com", "referer": "http://localhost:5000/docs"})
            assert settings.get_frontend_url(evil_req) == "http://localhost:5173"
            assert get_frontend_base_url(evil_req) == "http://localhost:5173"

            settings.ENV = "production"
            settings.FRONTEND_URL = "https://app.interviewpilot.ai"
            assert settings.get_frontend_url(evil_req) == "https://app.interviewpilot.ai"
            assert get_frontend_base_url(evil_req) == "https://app.interviewpilot.ai"

            good_prod_req = SimpleNamespace(headers={"origin": "https://app.interviewpilot.ai"})
            assert settings.get_frontend_url(good_prod_req) == "https://app.interviewpilot.ai"
    finally:
        settings.ENV = orig_env
        settings.ENVIRONMENT = orig_environment
        settings.FRONTEND_URL = orig_frontend
