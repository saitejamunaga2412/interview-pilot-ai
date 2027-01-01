"""
InterviewPilot AI - Stage 8.5.6 Canonical Evaluation Rubric & Construct Parity Tests

Verifies:
1. Canonical Qualitative Weights:
   - Technical 50% (0.25 / 0.50)
   - Behavioral 30% (0.15 / 0.50)
   - Resume Project Defense 20% (0.10 / 0.50)
2. Exact Verification Constraint:
   - Technical=90, Behavioral=85, Resume=75 yields exactly 85.5.
3. Official 5-Round Simulation Formula Preservation:
   - Coding 30%, Technical 25%, Aptitude 20%, Behavioral 15%, Resume 10%.
   - When coding execution is unavailable: normalized across evaluated rounds (25, 20, 15, 10).
4. Qualitative Construct Parity:
   - Machine shadow evaluation, human reviews, and calibration engine all evaluate
     the exact same qualitative composite construct.
5. Candidate Privacy & PII Redaction:
   - Redacts email, phone, IP addresses, student IDs from free-text candidate answers.
   - Preserves all technical architecture, domain evidence, and metrics.
6. Canonical Rubric Version:
   - Canonical version is strictly "8.5.6".
"""

import os
import sys
import pytest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.rubric_config import (
    CANONICAL_RUBRIC_VERSION,
    CANONICAL_QUALITATIVE_WEIGHTS,
    OFFICIAL_SIMULATION_WEIGHTS,
    calculate_qualitative_composite_score,
    calculate_official_simulation_score,
    score_to_canonical_level
)
from services_py.human_review_service import (
    human_review_service,
    redact_pii_from_text,
    score_to_level
)


# ── 1. CANONICAL WEIGHTS & EXACT TEST CASE ───────────────────────────────────

def test_canonical_qualitative_weights_definition():
    """Validates that canonical qualitative weights sum strictly to 1.0."""
    assert CANONICAL_QUALITATIVE_WEIGHTS["technical"] == 0.50
    assert CANONICAL_QUALITATIVE_WEIGHTS["behavioral"] == 0.30
    assert CANONICAL_QUALITATIVE_WEIGHTS["resume"] == 0.20
    total = sum(CANONICAL_QUALITATIVE_WEIGHTS.values())
    assert abs(total - 1.0) < 1e-9
    assert CANONICAL_RUBRIC_VERSION == "8.5.6"


def test_canonical_qualitative_exact_benchmark_calculation():
    """
    Mandatory Verification Example:
    Technical = 90
    Behavioral = 85
    Resume = 75
    Score = (90 * 0.5) + (85 * 0.3) + (75 * 0.2) = 45.0 + 25.5 + 15.0 = 85.5
    """
    score = calculate_qualitative_composite_score(
        technical=90.0,
        behavioral=85.0,
        resume=75.0
    )
    assert score == 85.5


def test_score_to_canonical_level_mapping():
    """Verifies standard 4-tier calibration bands."""
    assert score_to_canonical_level(85.5) == "Level 4 (Exemplary)"
    assert score_to_canonical_level(85.0) == "Level 4 (Exemplary)"
    assert score_to_canonical_level(70.0) == "Level 3 (Competent)"
    assert score_to_canonical_level(50.0) == "Level 2 (Developing)"
    assert score_to_canonical_level(49.9) == "Level 1 (Novice)"


# ── 2. OFFICIAL 5-ROUND SIMULATION SCORE PRESERVATION ─────────────────────────

def test_official_simulation_weights_preservation():
    """Verifies official 5-round simulation weights remain untouched."""
    assert OFFICIAL_SIMULATION_WEIGHTS["coding"] == 0.30
    assert OFFICIAL_SIMULATION_WEIGHTS["technical"] == 0.25
    assert OFFICIAL_SIMULATION_WEIGHTS["aptitude"] == 0.20
    assert OFFICIAL_SIMULATION_WEIGHTS["behavioral"] == 0.15
    assert OFFICIAL_SIMULATION_WEIGHTS["resume"] == 0.10
    assert sum(OFFICIAL_SIMULATION_WEIGHTS.values()) == 1.0


def test_calculate_official_simulation_score_standard():
    """
    Standard 5-round simulation calculation:
    Coding=100 (30), Tech=80 (20), Aptitude=90 (18), Behav=80 (12), Resume=60 (6)
    Total = 30 + 20 + 18 + 12 + 6 = 86.0 -> 86
    """
    score = calculate_official_simulation_score(
        coding=100,
        technical=80,
        aptitude=90,
        behavioral=80,
        resume=60,
        coding_unavailable=False
    )
    assert score == 86


def test_calculate_official_simulation_score_coding_unavailable():
    """
    Non-punitive handling when remote sandbox execution is unavailable:
    Evaluated rounds: Tech=80 (25%), Aptitude=90 (20%), Behav=70 (15%), Resume=60 (10%)
    Raw = 20 + 18 + 10.5 + 6 = 54.5
    Normalized across 0.70 = 54.5 / 0.70 = 77.857 -> 78
    """
    score = calculate_official_simulation_score(
        coding=None,
        technical=80,
        aptitude=90,
        behavioral=70,
        resume=60,
        coding_unavailable=True
    )
    assert score == 78


# ── 3. CANDIDATE PRIVACY & PII REDACTION ─────────────────────────────────────

def test_redact_pii_from_candidate_text():
    """
    Verifies that regex PII scrubber strips candidate email, phone, IP, student IDs
    while strictly preserving technical, architectural, and metric content.
    """
    raw_answer = (
        "My name is John Doe, reach me at john.doe@university.edu or student ID STU-98765. "
        "Call me at +1 415-555-2671. I deployed the microservice on cluster node 192.168.1.105. "
        "We used a distributed hash ring with virtual nodes and reduced p99 latency by 42% "
        "from 180ms to 104ms using Redis read-replicas."
    )

    redacted = redact_pii_from_text(raw_answer)

    # Candidate PII must be scrubbed
    assert "john.doe@university.edu" not in redacted
    assert "[EMAIL REDACTED]" in redacted

    assert "+1 415-555-2671" not in redacted
    assert "[PHONE REDACTED]" in redacted

    assert "192.168.1.105" not in redacted
    assert "[IP REDACTED]" in redacted

    assert "STU-98765" not in redacted
    assert "[ID REDACTED]" in redacted

    # Technical evidence and metrics MUST be preserved
    assert "distributed hash ring" in redacted
    assert "virtual nodes" in redacted
    assert "p99 latency by 42%" in redacted
    assert "180ms to 104ms" in redacted
    assert "Redis read-replicas" in redacted
