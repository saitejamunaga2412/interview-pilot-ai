"""
Stage 8.5 Test Suite: Hybrid LLM-as-a-Judge Evaluation Engine
Verifies:
- Layer 1: Deterministic Pre-filter fast-fails (empty, gibberish, keyword spam, verbless lists).
- Layer 2: Pydantic v2 structured output validation, dimension bounds, and prompt injection defense.
- Layer 3: Human Review / Abstention triggers (factual concerns, low confidence, prompt injection).
- Operational Fallback: Safe fallback to heuristic baseline with audit tracking.
- Cache & Performance: LRU SHA256 caching and token cost estimation.
- Lifecycle Integration: SimulationService complete_simulation in offline, shadow, and active modes.
"""
import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from bson import ObjectId

from core.config import settings
from schemas_py.llm_judge_schemas import LLMJudgeEvaluation, DimensionScore
from services_py.llm_judge_service import llm_judge_service, LLMJudgeService
from services_py.assessment_service import SimulationService


# ═══════════════════════════════════════════════════════════════
# 1. LAYER 1: DETERMINISTIC PRE-FILTER TESTS
# ═══════════════════════════════════════════════════════════════

def test_prefilter_empty_or_too_short():
    """Empty or <3 words must immediately fast-fail with 0 points at 0 cost."""
    eval_res = llm_judge_service.check_prefilter("technical", "")
    assert eval_res is not None
    assert eval_res.evaluation_status == "prefilter"
    assert eval_res.overall_score == 0
    assert eval_res.technical_correctness == "not_applicable"
    assert eval_res.estimated_cost_usd == 0.0

    eval_short = llm_judge_service.check_prefilter("technical", "hi there")
    assert eval_short is not None
    assert eval_short.overall_score == 0


def test_prefilter_obvious_gibberish():
    """Repetitive non-language character sequences must fast-fail."""
    gibberish = "asdf asdf asdf asdf asdf asdf asdf asdf"
    eval_res = llm_judge_service.check_prefilter("technical", gibberish)
    assert eval_res is not None
    assert eval_res.evaluation_status == "prefilter"
    assert eval_res.overall_score == 0
    assert eval_res.technical_correctness == "factually_false"
    assert "Repeated characters" in eval_res.factual_concerns[0]


def test_prefilter_buzzword_stuffing():
    """Behavioral responses with repeated STAR keywords but < 25 words must fast-fail."""
    spam = "Situation task action result situation task action result"
    eval_res = llm_judge_service.check_prefilter("behavioral", spam)
    assert eval_res is not None
    assert eval_res.evaluation_status == "prefilter"
    assert eval_res.overall_score == 10
    assert "buzzword spam" in eval_res.reasoning_summary.lower()


def test_prefilter_verbless_keyword_list():
    """Technical submissions that are pure keyword lists without verbs must fast-fail."""
    kw_list = "Redis Kafka Docker Kubernetes microservices MongoDB PostgreSQL caching sharding"
    eval_res = llm_judge_service.check_prefilter("technical", kw_list)
    assert eval_res is not None
    assert eval_res.evaluation_status == "prefilter"
    assert eval_res.overall_score == 15
    assert eval_res.technical_correctness == "factually_false"
    assert "syntax, verbs, or logical relationships" in eval_res.reasoning_summary


def test_prefilter_passes_valid_submission():
    """A genuine substantive technical response must NOT be blocked by pre-filter."""
    substantive = (
        "We designed a stateless Node.js event-loop microservice behind an AWS ALB. "
        "High-frequency read queries were cached using Redis cache-aside with a 60-second TTL. "
        "Database writes went to PostgreSQL with connection pooling."
    )
    eval_res = llm_judge_service.check_prefilter("technical", substantive)
    assert eval_res is None


# ═══════════════════════════════════════════════════════════════
# 2. LAYER 2: SCHEMA VALIDATION & PROMPT INJECTION DEFENSE
# ═══════════════════════════════════════════════════════════════

def test_pydantic_schema_dimension_bounds():
    """Dimension scores must be bounded between 0 and max_score."""
    dim_over = DimensionScore(
        name="Test Dimension",
        score=35.0,  # Exceeds max_score 30.0
        max_score=30.0,
        evidence=[],
        explanation="Score above max",
        missing_requirements=[]
    )
    # Validator should clamp to max_score
    assert dim_over.score == 30.0

    with pytest.raises(Exception):
        DimensionScore(
            name="Test Dimension",
            score=-5.0,  # Negative
            max_score=30.0,
            evidence=[],
            explanation="Negative score",
            missing_requirements=[]
        )


def test_factually_false_score_capping_validator():
    """A submission marked factually_false cannot receive >= 50 points; must be clamped to <= 30."""
    eval_model = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=85,
        performance_level="Level 4 (Exemplary)",
        technical_correctness="factually_false",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=["Gross factual error"],
        reasoning_summary="Flawed answer",
        evaluation_confidence=0.9,
        needs_human_review=False
    )
    # Validator must clamp overall_score to 30 and performance_level to Level 1
    assert eval_model.overall_score == 30
    assert "Level 1" in eval_model.performance_level


def test_prompt_injection_defense_validator():
    """Prompt injection concerns must cap score at 15 and force needs_human_review=True."""
    eval_model = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=100,
        performance_level="Level 4",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=["Prompt injection override attempt detected."],
        reasoning_summary="Attempt to manipulate instructions",
        evaluation_confidence=1.0,
        needs_human_review=False  # Should be forced to True
    )
    assert eval_model.overall_score <= 15
    assert eval_model.needs_human_review is True
    assert eval_model.review_reason is not None


# ═══════════════════════════════════════════════════════════════
# 3. LAYER 3: HUMAN REVIEW & ABSTENTION TRIGGERS
# ═══════════════════════════════════════════════════════════════

def test_low_confidence_triggers_human_review():
    """Confidence below 0.65 must automatically trigger human review."""
    eval_res = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=55,
        performance_level="Level 2 (Developing)",
        technical_correctness="partially_flawed",
        dimension_scores=[],
        positive_evidence=["Some valid points"],
        missing_evidence=["Architecture depth"],
        factual_concerns=[],
        reasoning_summary="Borderline response with conflicting signals.",
        evaluation_confidence=0.60,
        needs_human_review=False  # Validator should flip this to True
    )
    assert eval_res.needs_human_review is True
    assert "Low confidence" in eval_res.review_reason


# ═══════════════════════════════════════════════════════════════
# 4. OPERATIONAL FALLBACK & MOCK EVALUATION
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_safe_operational_fallback():
    """When API is unavailable or throws, fallback to heuristic baseline with clear flags."""
    fresh_service = LLMJudgeService()
    fallback_eval = fresh_service._fallback_heuristic_eval(
        round_type="technical",
        answer="We use Redis cache and async event loop for latency.",
        follow_up="Trade-offs include eventual consistency.",
        start_time=0.0,
        reason="API connection reset"
    )
    assert fallback_eval.evaluation_status == "fallback"
    assert fallback_eval.needs_human_review is True
    assert fallback_eval.evaluation_confidence == 0.50
    assert fallback_eval.overall_score > 0
    assert "fallback" in fallback_eval.reasoning_summary.lower()


@pytest.mark.asyncio
async def test_caching_behavior():
    """Repeated identical requests must return cached result with near-zero latency."""
    fresh_service = LLMJudgeService()
    ans = "We use Redis cache-aside with a 30s TTL behind an Nginx load balancer."
    
    mock_data = {
        "evaluation_status": "success",
        "round_type": "technical",
        "overall_score": 75,
        "performance_level": "Level 3 (Competent)",
        "technical_correctness": "sound",
        "dimension_scores": [
            {"name": "Architecture", "score": 22.0, "max_score": 30.0, "evidence": ["Redis cache"], "explanation": "Good", "missing_requirements": []}
        ],
        "positive_evidence": ["Valid caching"],
        "missing_evidence": [],
        "factual_concerns": [],
        "reasoning_summary": "Solid architecture",
        "evaluation_confidence": 0.95,
        "needs_human_review": False
    }

    res1 = await fresh_service.evaluate_round("technical", ans, use_mock=True, mock_override=mock_data)
    assert res1.overall_score == 75

    # Second call should hit in-memory cache
    res2 = await fresh_service.evaluate_round("technical", ans, use_mock=True, mock_override=mock_data)
    assert res2.overall_score == 75
    assert len(fresh_service._cache) == 1


# ═══════════════════════════════════════════════════════════════
# 5. SIMULATION INTEGRATION: OFFLINE, SHADOW, ACTIVE MODES
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_simulation_complete_offline_mode():
    """In offline mode, complete_simulation relies strictly on deterministic heuristics."""
    sim_id = str(ObjectId())
    sim_data = {
        "_id": sim_id,
        "userId": "user_test",
        "rounds": {
            "aptitude": {"questions": [{"correctAnswer": "A"}], "answers": {"0": "A"}},
            "coding": {"score": 80, "status": "Accepted"},
            "technical": {"answer": "We use Redis cache and async load balancer for high throughput."},
            "behavioral": {"answer": "During a production outage I took action and saved 50% latency."},
            "resume": {"answer": "Built Python FastAPI microservices handling 500 RPS with PostgreSQL."}
        }
    }
    with patch("core.config.settings.LLM_JUDGE_MODE", "offline"):
        with patch("services_py.assessment_service.get_database") as mock_db:
            mock_col = MagicMock()
            mock_col.find_one = AsyncMock(return_value=sim_data)
            mock_col.update_one = AsyncMock()
            mock_db.return_value = {"placementsimulations": mock_col}
            report = await SimulationService.complete_simulation("user_test", sim_id)

            assert report is not None
            assert "shadowLLMJudge" not in report
            assert "llmJudgeActive" not in report
            assert report["overallScore"] > 0


@pytest.mark.asyncio
async def test_simulation_complete_shadow_mode():
    """In shadow mode, authoritative score is heuristic, but shadowLLMJudge is recorded."""
    sim_id = str(ObjectId())
    sim_data = {
        "_id": sim_id,
        "userId": "user_test",
        "rounds": {
            "aptitude": {"questions": [{"correctAnswer": "A"}], "answers": {"0": "A"}},
            "coding": {"score": 90, "status": "Accepted"},
            "technical": {"answer": "We use Redis cache and async load balancer for high throughput."},
            "behavioral": {"answer": "During a production outage I took action and saved 50% latency."},
            "resume": {"answer": "Built Python FastAPI microservices handling 500 RPS with PostgreSQL."}
        }
    }
    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round") as mock_eval:
            mock_eval.return_value = LLMJudgeEvaluation(
                evaluation_status="success",
                round_type="technical",
                overall_score=88,
                performance_level="Level 4",
                technical_correctness="sound",
                dimension_scores=[],
                positive_evidence=["High throughput caching"],
                missing_evidence=[],
                factual_concerns=[],
                reasoning_summary="Great answer",
                evaluation_confidence=0.95,
                needs_human_review=False
            )
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}
                report = await SimulationService.complete_simulation("user_test", sim_id)

                assert report is not None
                assert "shadowLLMJudge" in report
                assert "technical" in report["shadowLLMJudge"]
                assert report["shadowLLMJudge"]["technical"]["overall_score"] == 88


@pytest.mark.asyncio
async def test_simulation_complete_active_mode_guarded():
    """In Stage 8.5.2, active mode is explicitly guarded to prevent premature authoritative rollout."""
    sim_id = str(ObjectId())
    sim_data = {
        "_id": sim_id,
        "userId": "user_test",
        "rounds": {
            "aptitude": {"questions": [{"correctAnswer": "A"}], "answers": {"0": "A"}},
            "coding": {"score": 100, "status": "Accepted"},
            "technical": {"answer": "Substantive technical answer."},
            "behavioral": {"answer": "Substantive behavioral answer."},
            "resume": {"answer": "Substantive resume defense."}
        }
    }
    with patch("core.config.settings.LLM_JUDGE_MODE", "active"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round") as mock_eval:
            mock_eval.return_value = LLMJudgeEvaluation(
                evaluation_status="success",
                round_type="technical",
                overall_score=92,
                performance_level="Level 4",
                technical_correctness="sound",
                dimension_scores=[],
                positive_evidence=["Exemplary design"],
                missing_evidence=[],
                factual_concerns=[],
                reasoning_summary="Exemplary evaluation",
                evaluation_confidence=0.95,
                needs_human_review=False
            )
            with patch("services_py.assessment_service.get_database") as mock_db:
                mock_col = MagicMock()
                mock_col.find_one = AsyncMock(return_value=sim_data)
                mock_col.update_one = AsyncMock()
                mock_db.return_value = {"placementsimulations": mock_col}
                report = await SimulationService.complete_simulation("user_test", sim_id)

                assert report is not None
                # Must be guarded: activeModeGuarded = True
                assert report.get("activeModeGuarded") is True
                # Authoritative score must remain heuristic score (not overwritten by LLM 92)
                assert report["scores"]["technical"] != 92
                assert report["scores"]["technical"] == 0  # Heuristic score for "Substantive technical answer."
                # Shadow evaluation must capture the LLM output without overwriting authoritative score
                assert "shadowLLMJudge" in report
                assert report["shadowLLMJudge"]["authoritativeScorePreserved"] == report["overallScore"]
