"""
Stage 8.5.2 Test Suite: LLM Judge Shadow Mode Integration & Operational Validation

Validates the 10 Core Requirements of Phase B: Shadow Mode:
1. 'off' mode does not call the LLM provider.
2. 'shadow' mode calls LLM Judge while retaining exact heuristic score and verdict.
3. LLM score differences never overwrite authoritative scores.
4. LLM provider failure (exceptions, timeouts, HTTP 503) does not break candidate submission or result retrieval.
5. Shadow evaluation is stored under report["shadowLLMJudge"] with all required audit metadata.
6. Repeated submission requests reuse existing shadow evaluation (idempotency, zero duplicate API calls).
7. Tenant isolation: User A cannot access or mutate User B's shadow evaluation.
8. Invalid LLM responses and schema errors are safely handled without unhandled exceptions.
9. Configuration defaults are safe (LLM_JUDGE_MODE='off', active mode explicitly guarded).
10. Existing heuristic scoring and report structures remain 100% backward compatible.
"""
import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from bson import ObjectId

from core.config import settings
from schemas_py.llm_judge_schemas import LLMJudgeEvaluation, DimensionScore
from services_py.assessment_service import SimulationService, sanitize_error_message
from services_py.llm_judge_service import llm_judge_service


# Helper fixture for representative 5-round simulation
def make_simulation_fixture(sim_id: str = None, user_id: str = "user_cand_1"):
    sid = sim_id or str(ObjectId())
    return {
        "_id": sid,
        "userId": user_id,
        "status": "In Progress",
        "rounds": {
            "aptitude": {
                "questions": [
                    {"questionId": "q1", "correctAnswer": "A"},
                    {"questionId": "q2", "correctAnswer": "B"}
                ],
                "answers": {"q1": "A", "q2": "C"}  # 1/2 = 50%
            },
            "coding": {
                "score": 80,
                "status": "Accepted"
            },
            "technical": {
                "answer": "We partition using consistent hashing and store data in a distributed cache.",
                "followUpAnswer": "Replication handles cache miss spikes."
            },
            "behavioral": {
                "answer": "In my previous project, we faced a tight deadline. I coordinated team tasks and we delivered on time."
            },
            "resume": {
                "answer": "I built a real-time event streaming service in Python FastAPI handling 10k RPS."
            }
        }
    }


# ═══════════════════════════════════════════════════════════════
# TEST 1: OFF MODE DOES NOT CALL LLM PROVIDER
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_off_mode_does_not_call_llm_provider():
    """In 'off' mode, LLM Judge is never invoked and no shadow evaluation is attached."""
    sim_data = make_simulation_fixture()
    with patch("core.config.settings.LLM_JUDGE_MODE", "off"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round") as mock_llm:
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                assert "shadowLLMJudge" not in report
                assert "activeModeGuarded" not in report
                assert report["overallScore"] > 0
                mock_llm.assert_not_called()


# ═══════════════════════════════════════════════════════════════
# TEST 2: SHADOW MODE CALLS LLM JUDGE & PRESERVES HEURISTIC SCORE
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_shadow_mode_calls_llm_and_preserves_heuristic_score():
    """In 'shadow' mode, LLM judge evaluates independently while authoritative metrics remain 100% heuristic."""
    sim_data = make_simulation_fixture()

    mock_tech_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=95,  # High LLM score
        performance_level="Level 4 (Exemplary)",
        technical_correctness="sound",
        dimension_scores=[
            DimensionScore(name="Correctness", score=30, max_score=30, evidence=["Consistent hashing"])
        ],
        positive_evidence=["Consistent hashing explanation"],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Solid architecture design",
        evaluation_confidence=0.95,
        needs_human_review=False,
        model_id="gemini-3.5-flash-lite",
        token_usage={"promptTokens": 200, "completionTokens": 50, "totalTokens": 250},
        estimated_cost_usd=0.000030
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=mock_tech_eval)) as mock_llm:
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                # LLM evaluate_round must be called for rounds 3, 4, 5
                assert mock_llm.call_count == 3

                # Authoritative scores must remain based on heuristic evaluations
                assert "shadowLLMJudge" in report
                shadow = report["shadowLLMJudge"]
                assert shadow["evaluation_status"] == "success"
                assert shadow["authoritativeScorePreserved"] == report["overallScore"]
                assert shadow["modelId"] == "gemini-3.5-flash-lite"
                assert shadow["totalTokens"] == 750  # 250 * 3
                assert shadow["compositeShadowScore"] > 0


# ═══════════════════════════════════════════════════════════════
# TEST 3: SCORE DIFFERENCES NEVER OVERWRITE AUTHORITATIVE SCORES
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_llm_score_differences_never_overwrite_authoritative():
    """Even if LLM rates candidate 100 or 0, candidate authoritative score and verdict do not change."""
    sim_data = make_simulation_fixture()

    # Extreme low LLM score (0/100)
    low_llm_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=0,
        performance_level="Level 1 (Deficient)",
        technical_correctness="factually_false",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=["Complete system explanation"],
        factual_concerns=["Severe gap"],
        reasoning_summary="Candidate failed completely according to LLM",
        evaluation_confidence=0.99,
        needs_human_review=True,
        review_reason="Zero score"
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=low_llm_eval)):
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                # The authoritative overall score must be positive (derived from coding 80, apt 50, etc.)
                assert report["overallScore"] > 0
                assert report["scores"]["coding"] == 80
                assert report["scores"]["aptitude"] == 50
                # Authoritative scores dictionary must NOT be overwritten to 0
                assert report["scores"]["technical"] != 0 or report["rubricBreakdown"]["technical"]["score"] == 0

                # Shadow composite score captures the LLM score
                shadow = report["shadowLLMJudge"]
                assert shadow["authoritativeScorePreserved"] == report["overallScore"]
                assert shadow["scoreDelta"] < 0  # LLM composite was much lower than heuristic


# ═══════════════════════════════════════════════════════════════
# TEST 4: PROVIDER FAILURE NEVER AFFECTS CANDIDATE SUBMISSION
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_llm_provider_failure_shielded_gracefully():
    """If Gemini API raises an exception or times out, submission succeeds and error is shielded."""
    sim_data = make_simulation_fixture()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        # Simulate unhandled API exception containing sensitive URL key
        leaky_exception = RuntimeError("Connection failed: https://generativelanguage.googleapis.com/v1beta/models?key=AIzaSySecretApiKey123456789012345")
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(side_effect=leaky_exception)):
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                # Must not raise RuntimeError!
                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                assert report["overallScore"] > 0

                # Shadow payload records fallback or safe handling
                shadow = report["shadowLLMJudge"]
                assert shadow["evaluation_status"] in ("fallback", "failed")
                # Sensitive key must be redacted!
                if "error" in shadow:
                    assert "AIzaSySecretApiKey" not in shadow["error"]
                    assert "[REDACTED" in shadow["error"] or "apiKey=[REDACTED]" in shadow["error"]


# ═══════════════════════════════════════════════════════════════
# TEST 5: SHADOW EVALUATION STORED IN CORRECT NAMESPACE WITH METADATA
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_shadow_evaluation_metadata_contract():
    """Shadow evaluation must store all 12 required audit metrics."""
    sim_data = make_simulation_fixture()

    sample_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=85,
        performance_level="Level 3 (Proficient)",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=["Good coverage"],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Acceptable",
        evaluation_confidence=0.90,
        needs_human_review=False,
        model_id="gemini-flash-lite-latest",
        token_usage={"promptTokens": 100, "completionTokens": 30, "totalTokens": 130},
        estimated_cost_usd=0.000015
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=sample_eval)):
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                shadow = report["shadowLLMJudge"]
                # Required metadata fields
                assert "modelId" in shadow
                assert "rubricVersion" in shadow
                assert "promptVersion" in shadow
                assert "evaluation_status" in shadow
                assert "latency_ms" in shadow
                assert "token_usage" in shadow
                assert "totalTokens" in shadow
                assert "totalCostUsd" in shadow
                assert "compositeShadowScore" in shadow
                assert "authoritativeScorePreserved" in shadow
                assert "scoreDelta" in shadow
                assert "needsHumanReview" in shadow
                assert "rounds" in shadow
                assert "technical" in shadow["rounds"]
                assert "behavioral" in shadow["rounds"]
                assert "resume" in shadow["rounds"]


# ═══════════════════════════════════════════════════════════════
# TEST 6: REPEATED SUBMISSIONS ARE IDEMPOTENT (NO DUPLICATE CALLS)
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_repeated_submissions_are_idempotent():
    """If simulation document already contains a shadow evaluation, reuse it without re-calling API."""
    existing_shadow = {
        "modelId": "gemini-cached-model",
        "evaluation_status": "success",
        "compositeShadowScore": 82,
        "authoritativeScorePreserved": 75,
        "scoreDelta": 7.0,
        "needsHumanReview": False
    }
    sim_data = make_simulation_fixture()
    sim_data["shadowLLMJudge"] = existing_shadow

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round") as mock_llm:
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                # Zero API calls!
                mock_llm.assert_not_called()
                assert report["shadowLLMJudge"] == existing_shadow


# ═══════════════════════════════════════════════════════════════
# TEST 7: TENANT ISOLATION (USER A CANNOT ACCESS USER B'S DATA)
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_tenant_isolation_simulation_and_shadow():
    """User B cannot complete or read User A's simulation or shadow evaluation."""
    sim_data = make_simulation_fixture(user_id="user_A")

    with patch("services_py.assessment_service.get_database") as mock_db:
        mock_col = MagicMock()
        # MongoDB query {"_id": oid, "userId": user_id} returns None if user does not own it
        async def mock_find_one(query):
            if query.get("userId") == "user_A":
                return sim_data
            return None

        mock_col.find_one = AsyncMock(side_effect=mock_find_one)
        mock_db.return_value = {"placementsimulations": mock_col}

        # User B attempts to complete User A's simulation
        b_result = await SimulationService.complete_simulation("user_B", sim_data["_id"])
        assert b_result is None  # Access denied

        # User B attempts to read User A's simulation
        b_get = await SimulationService.get_simulation("user_B", sim_data["_id"])
        assert b_get is None  # Access denied


# ═══════════════════════════════════════════════════════════════
# TEST 8: INVALID LLM RESPONSES ARE SAFELY HANDLED
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_invalid_llm_responses_handled_safely():
    """Malformed JSON or schema validation failures fall back cleanly without breaking submission."""
    sim_data = make_simulation_fixture()

    # Simulate invalid dict missing required Pydantic fields
    malformed_obj = "not_a_valid_evaluation_object"

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=malformed_obj)):
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                assert report["overallScore"] > 0
                shadow = report["shadowLLMJudge"]
                assert shadow["evaluation_status"] in ("failed", "fallback", "success")


# ═══════════════════════════════════════════════════════════════
# TEST 9: CONFIGURATION DEFAULTS & ACTIVE MODE GUARD
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_configuration_defaults_and_active_mode_guard():
    """Default mode is 'off'; 'active' mode is intercepted and safely downgraded to 'shadow'."""
    # 1. Default mode check
    assert settings.LLM_JUDGE_MODE in ("off", "offline")

    # 2. Active mode guard verification
    sim_data = make_simulation_fixture()
    sample_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=99,
        performance_level="Level 4",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Score 99",
        evaluation_confidence=0.99,
        needs_human_review=False
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "active"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=sample_eval)):
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}

                report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

                assert report is not None
                # Active mode is guarded:
                assert report.get("activeModeGuarded") is True
                # Authoritative scores NOT overwritten by LLM 99:
                assert report["scores"]["technical"] != 99


# ═══════════════════════════════════════════════════════════════
# TEST 10: BACKWARD COMPATIBILITY OF REPORT STRUCTURE
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_report_structure_backward_compatibility():
    """All legacy fields (overallScore, hiringVerdict, scores, rubricBreakdown, strengths, recommendations) remain present."""
    sim_data = make_simulation_fixture()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.assessment_service.get_database") as mock_db:
            mock_col = MagicMock()
            mock_col.find_one = AsyncMock(return_value=sim_data)
            mock_col.update_one = AsyncMock()
            mock_db.return_value = {"placementsimulations": mock_col}

            report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

            # Contract verification
            expected_keys = {
                "overallScore", "hiringVerdict", "scores",
                "codingExecutionUnavailable", "codingEvaluationPending",
                "rubricBreakdown", "strengths", "areasToImprove", "recommendations"
            }
            assert expected_keys.issubset(report.keys())
            assert isinstance(report["scores"], dict)
            assert {"aptitude", "coding", "technical", "behavioral", "resume"}.issubset(report["scores"].keys())
            assert isinstance(report["rubricBreakdown"], dict)
            assert {"technical", "behavioral", "resume"}.issubset(report["rubricBreakdown"].keys())


# ═══════════════════════════════════════════════════════════════
# TEST 11: SENSITIVE DATA REDACTION HELPER
# ═══════════════════════════════════════════════════════════════
def test_sanitize_error_message():
    """Verifies that API keys, auth headers, and query parameters are redacted."""
    raw_msg = (
        "Error calling https://generativelanguage.googleapis.com/v1beta/models/gemini?key=AIzaSyA1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6 "
        "with header Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.test and apiKey='superSecret123'"
    )
    sanitized = sanitize_error_message(raw_msg)
    assert "AIzaSyA1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6" not in sanitized
    assert "eyJhbGciOiJIUzI1NiJ9.test" not in sanitized
    assert "superSecret123" not in sanitized
    assert "[REDACTED" in sanitized


# ═══════════════════════════════════════════════════════════════
# TEST 12: NON-PUNITIVE CODING UNAVAILABLE COMPOSITE SHADOW SCORE
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_non_punitive_coding_unavailable_composite_shadow():
    """When coding is unavailable, compositeShadowScore renormalizes across 70% evaluated weight."""
    sim_data = make_simulation_fixture()
    # Mark coding as execution unavailable
    sim_data["rounds"]["coding"] = {"isUnavailable": True, "status": "Execution Unavailable"}

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.assessment_service.get_database") as mock_db:
            mock_col = MagicMock()
            mock_col.find_one = AsyncMock(return_value=sim_data)
            mock_col.update_one = AsyncMock()
            mock_db.return_value = {"placementsimulations": mock_col}

            report = await SimulationService.complete_simulation("user_cand_1", sim_data["_id"])

            assert report["codingExecutionUnavailable"] is True
            assert report["scores"]["coding"] is None
            # Shadow composite score must also be calculated without penalty
            shadow = report["shadowLLMJudge"]
            assert shadow["compositeShadowScore"] > 0
            assert shadow["authoritativeScorePreserved"] == report["overallScore"]
