"""
InterviewPilot AI - Canonical Evaluation Rubric (Stage 8.5.6)
Single Source of Truth for Simulation and Qualitative Scoring Weights.

Architectural Guarantees:
1. Official 5-Round Simulation Formula:
   Coding: 30%, Technical: 25%, Aptitude: 20%, Behavioral: 15%, Resume: 10%.
   Sum = 100%. (Completely preserved and unchanged).
2. Canonical Qualitative Round Scoring Formula (Rounds 3, 4, 5):
   Normalized directly from the official 5-round distribution:
   - Technical:  0.25 / (0.25 + 0.15 + 0.10) = 0.50 (50%)
   - Behavioral: 0.15 / (0.25 + 0.15 + 0.10) = 0.30 (30%)
   - Resume:     0.10 / (0.25 + 0.15 + 0.10) = 0.20 (20%)
   Sum = 100%.
   Guarantees that Human Reviewers and LLM Judge measure the exact same constructs
   and proportions as the qualitative slice of the authoritative candidate simulation.
3. Backward Compatibility:
   Historical evaluations tagged with rubricVersion='8.5.0' retain their legacy
   calculation (0.40, 0.30, 0.30), while all Stage 8.5.6+ evaluations use version '8.5.6'.
"""

from typing import Dict, Any, Optional

CANONICAL_RUBRIC_VERSION = "8.5.6"
LEGACY_RUBRIC_VERSION = "8.5.0"

# 1. Official 5-Round Simulation Weights (Authoritative)
OFFICIAL_SIMULATION_WEIGHTS: Dict[str, float] = {
    "coding": 0.30,
    "technical": 0.25,
    "aptitude": 0.20,
    "behavioral": 0.15,
    "resume": 0.10,
}

# 2. Canonical Qualitative Weights (Normalized for Rounds 3, 4, 5)
CANONICAL_QUALITATIVE_WEIGHTS: Dict[str, float] = {
    "technical": 0.50,
    "behavioral": 0.30,
    "resume": 0.20,
}

# Legacy weights for historical evaluation preservation
LEGACY_QUALITATIVE_WEIGHTS: Dict[str, float] = {
    "technical": 0.40,
    "behavioral": 0.30,
    "resume": 0.30,
}


def calculate_qualitative_composite_score(
    technical: float,
    behavioral: float,
    resume: float,
    rubric_version: str = CANONICAL_RUBRIC_VERSION
) -> float:
    """
    Computes the qualitative composite score across technical, behavioral, and resume rounds.
    
    Canonical Formula (v8.5.6):
      Score = (0.50 * Technical) + (0.30 * Behavioral) + (0.20 * Resume)
      
    Example Validation:
      Technical = 90.0, Behavioral = 85.0, Resume = 75.0:
      (90.0 * 0.50) + (85.0 * 0.30) + (75.0 * 0.20)
      = 45.0 + 25.5 + 15.0 = 85.5
      
    Legacy Formula (v8.5.0):
      Score = (0.40 * Technical) + (0.30 * Behavioral) + (0.30 * Resume)
      = 36.0 + 25.5 + 22.5 = 84.0
    """
    t = float(max(0.0, min(100.0, technical)))
    b = float(max(0.0, min(100.0, behavioral)))
    r = float(max(0.0, min(100.0, resume)))

    if rubric_version == LEGACY_RUBRIC_VERSION:
        weights = LEGACY_QUALITATIVE_WEIGHTS
    else:
        weights = CANONICAL_QUALITATIVE_WEIGHTS

    raw = (t * weights["technical"]) + (b * weights["behavioral"]) + (r * weights["resume"])
    return round(raw, 2)


def calculate_official_simulation_score(
    coding: Optional[float],
    technical: float,
    aptitude: float,
    behavioral: float,
    resume: float,
    coding_unavailable: bool = False
) -> int:
    """
    Computes the authoritative 5-round placement simulation score.
    Preserves exact production scoring logic without modification.
    """
    t = float(max(0.0, min(100.0, technical)))
    a = float(max(0.0, min(100.0, aptitude)))
    b = float(max(0.0, min(100.0, behavioral)))
    r = float(max(0.0, min(100.0, resume)))

    if coding_unavailable or coding is None:
        # Non-punitive normalization across remaining 4 rounds (sum = 0.70)
        norm_sum = 0.25 + 0.20 + 0.15 + 0.10
        raw = (t * 0.25) + (a * 0.20) + (b * 0.15) + (r * 0.10)
        return int(round(raw / norm_sum))
    else:
        c = float(max(0.0, min(100.0, coding)))
        raw = (c * 0.30) + (t * 0.25) + (a * 0.20) + (b * 0.15) + (r * 0.10)
        return int(round(raw))


def score_to_canonical_level(overall_score: float) -> str:
    """Standardized performance band mapping across all qualitative evaluations."""
    if overall_score >= 85.0:
        return "Level 4 (Exemplary)"
    elif overall_score >= 70.0:
        return "Level 3 (Competent)"
    elif overall_score >= 50.0:
        return "Level 2 (Developing)"
    else:
        return "Level 1 (Novice)"
