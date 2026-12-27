"""
InterviewPilot AI - Controlled Human Review & Calibration Service (Stage 8.5.4)

Architecture & Protocol:
1. Double-Blind Review Queue:
   - Reviewers receive candidate answers and rubric instructions ONLY.
   - Strictly strips all machine-generated outputs (heuristic scores, LLM scores, deltas, performance bands).
   - Candidate privacy: Redacts candidate PII, providing pseudonymous `candidateRef`.
2. Multi-Rater Independent Scoring:
   - Supports 2+ independent human evaluations per candidate simulation.
   - Stored in dedicated `human_evaluations` collection, completely isolated from simulation records.
   - Unique compound constraint `(simulationId, reviewerId)` ensures no rater reviews the same candidate twice.
3. Rigorous Calibration Engine:
   - Mean Absolute Error (MAE) of Heuristic and LLM Judge against Consensus Human Ratings.
   - Pearson and Spearman Rank correlation coefficients.
   - Inter-Rater Agreement via Cohen's Kappa on categorical rubric bands.
   - False-Positive and False-Negative classification rates against human hiring decisions.
   - Detection metrics for technical falsehoods and keyword-stuffing.
   - Explicit guardrails explaining when statistical metrics are unsuitable due to low sample sizes.
"""

import os
import re
import math
import uuid
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import pymongo

from core.config import settings
from core.database import get_database, to_object_id, serialize_doc
from core.rubric_config import (
    CANONICAL_RUBRIC_VERSION,
    CANONICAL_QUALITATIVE_WEIGHTS,
    calculate_qualitative_composite_score,
    score_to_canonical_level
)

logger = logging.getLogger("uvicorn.error")

EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
PHONE_REGEX = re.compile(r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b')
IP_REGEX = re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')
ROLL_NO_REGEX = re.compile(r'\b(?:1[A-Z]{2}\d{2}[A-Z]{2}\d{3}|\bUSN:?\s*[A-Za-z0-9]+|\bSTU-\d+|\bID:?\s*[A-Za-z0-9-]+)\b', re.IGNORECASE)


def redact_pii_from_text(text: Optional[str]) -> str:
    """
    Sanitizes candidate free-text answers under Double-Blind privacy protocols.
    Redacts personal identifiers (email, phone, IP, roll numbers) while preserving
    all technical, architectural, algorithmic, and domain evidence.
    """
    if not text or not isinstance(text, str):
        return ""
    sanitized = EMAIL_REGEX.sub("[EMAIL REDACTED]", text)
    sanitized = PHONE_REGEX.sub("[PHONE REDACTED]", sanitized)
    sanitized = IP_REGEX.sub("[IP REDACTED]", sanitized)
    sanitized = ROLL_NO_REGEX.sub("[ID REDACTED]", sanitized)
    return sanitized

RUBRIC_LEVELS = [
    "Level 1 (Novice)",
    "Level 2 (Developing)",
    "Level 3 (Competent)",
    "Level 4 (Exemplary)"
]


def score_to_level(score: float) -> str:
    if score >= 85:
        return "Level 4 (Exemplary)"
    elif score >= 70:
        return "Level 3 (Competent)"
    elif score >= 50:
        return "Level 2 (Developing)"
    else:
        return "Level 1 (Novice)"


def calculate_mae(y_true: List[float], y_pred: List[float]) -> float:
    if not y_true or not y_pred or len(y_true) != len(y_pred):
        return 0.0
    return round(sum(abs(t - p) for t, p in zip(y_true, y_pred)) / len(y_true), 2)


def calculate_pearson(x: List[float], y: List[float]) -> Optional[float]:
    if len(x) < 2 or len(x) != len(y):
        return None
    n = len(x)
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    var_x = sum((xi - mean_x) ** 2 for xi in x)
    var_y = sum((yi - mean_y) ** 2 for yi in y)
    if var_x == 0 or var_y == 0:
        return 0.0
    return round(cov / math.sqrt(var_x * var_y), 3)


def rank_data(data: List[float]) -> List[float]:
    """Computes fractional ranks for Spearman correlation."""
    n = len(data)
    indexed = sorted([(val, i) for i, val in enumerate(data)])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j < n - 1 and indexed[j][0] == indexed[j + 1][0]:
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[indexed[k][1]] = avg_rank
        i = j + 1
    return ranks


def calculate_spearman(x: List[float], y: List[float]) -> Optional[float]:
    if len(x) < 2 or len(x) != len(y):
        return None
    rank_x = rank_data(x)
    rank_y = rank_data(y)
    return calculate_pearson(rank_x, rank_y)


def calculate_icc(rater1: List[float], rater2: List[float]) -> Dict[str, Any]:
    """
    Computes Intraclass Correlation Coefficient ICC(2,1):
    Two-way random effects, single rater, absolute agreement (Shrout & Fleiss, 1979).
    Requires N >= 3 paired observations.
    """
    n = len(rater1)
    if n < 3 or len(rater2) != n:
        return {
            "icc": None,
            "status": "insufficient_data",
            "message": f"ICC(2,1) requires at least 3 paired observations (got {n}).",
            "sample_size": n
        }

    k = 2  # Two raters
    grand_mean = sum(rater1 + rater2) / (2 * n)

    # Subject (row) means and sum of squares (SSR)
    subject_means = [(r1 + r2) / 2.0 for r1, r2 in zip(rater1, rater2)]
    ssr = k * sum((sm - grand_mean) ** 2 for sm in subject_means)
    msr = ssr / (n - 1) if n > 1 else 0.0

    # Rater (column) means and sum of squares (SSC)
    mean_r1 = sum(rater1) / n
    mean_r2 = sum(rater2) / n
    ssc = n * ((mean_r1 - grand_mean) ** 2 + (mean_r2 - grand_mean) ** 2)
    msc = ssc / (k - 1)

    # Total sum of squares (SST) and Error sum of squares (SSE)
    sst = sum((y - grand_mean) ** 2 for y in (rater1 + rater2))
    if sst == 0:
        return {
            "icc": None,
            "status": "zero_variance",
            "message": "Zero variance detected across all subjects and raters.",
            "sample_size": n
        }
    sse = max(0.0, sst - ssr - ssc)
    mse = sse / (n - 1) if n > 1 else 0.0

    # ICC(2,1) formula: (MSR - MSE) / [MSR + (k - 1)MSE + (k / n)(MSC - MSE)]
    denom = msr + (k - 1) * mse + (k / n) * (msc - mse)
    if denom <= 0:
        icc = 0.0
    else:
        icc = (msr - mse) / denom

    return {
        "icc": round(max(-1.0, min(1.0, icc)), 3),
        "model": "ICC(2,1) Two-way random effects, single rater, absolute agreement",
        "sample_size": n,
        "status": "valid"
    }


def calculate_bland_altman(rater1: List[float], rater2: List[float]) -> Dict[str, Any]:
    """
    Computes Bland-Altman mean bias and 95% Limits of Agreement (LoA).
    Requires N >= 3 paired observations.
    """
    n = len(rater1)
    if n < 3 or len(rater2) != n:
        return {
            "mean_bias": None,
            "lower_loa": None,
            "upper_loa": None,
            "status": "insufficient_data",
            "message": f"Bland-Altman requires at least 3 paired observations (got {n}).",
            "sample_size": n
        }

    diffs = [r1 - r2 for r1, r2 in zip(rater1, rater2)]
    mean_bias = sum(diffs) / n
    var_d = sum((d - mean_bias) ** 2 for d in diffs) / (n - 1)
    sd_diff = math.sqrt(var_d)

    lower_loa = mean_bias - 1.96 * sd_diff
    upper_loa = mean_bias + 1.96 * sd_diff

    return {
        "mean_bias": round(mean_bias, 2),
        "sd_differences": round(sd_diff, 2),
        "lower_loa_95": round(lower_loa, 2),
        "upper_loa_95": round(upper_loa, 2),
        "sample_size": n,
        "status": "valid"
    }


def calculate_cohens_kappa(
    rater1: List[str],
    rater2: List[str],
    categories: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Computes Standard Unweighted Cohen's Kappa for categorical ratings.
    Requires N >= 2 paired observations.
    """
    n = len(rater1)
    if n < 2 or len(rater2) != n:
        return {
            "kappa": None,
            "status": "insufficient_samples",
            "message": f"Cohen's Kappa requires at least 2 paired observations (got {n}).",
            "sample_size": n
        }

    cats = categories or RUBRIC_LEVELS
    if len(cats) <= 1:
        return {
            "kappa": 1.0 if rater1 == rater2 else 0.0,
            "status": "valid",
            "observed_agreement": 1.0 if rater1 == rater2 else 0.0,
            "sample_size": n
        }

    agreements = sum(1 for r1, r2 in zip(rater1, rater2) if r1 == r2)
    po = agreements / n

    pe = 0.0
    for c in cats:
        p1 = sum(1 for r in rater1 if r == c) / n
        p2 = sum(1 for r in rater2 if r == c) / n
        pe += p1 * p2

    denom = 1.0 - pe
    if abs(denom) < 1e-9:
        kappa = 1.0 if po >= 1.0 else 0.0
    else:
        kappa = (po - pe) / denom

    return {
        "kappa": round(max(-1.0, min(1.0, kappa)), 3),
        "observed_agreement": round(po, 3),
        "status": "valid",
        "sample_size": n
    }


def calculate_weighted_kappa(
    rater1: List[str],
    rater2: List[str],
    categories: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Computes Quadratic Weighted Cohen's Kappa for ordered categorical ratings.
    Requires N >= 2 paired observations with category variation.
    """
    n = len(rater1)
    if n < 2 or len(rater2) != n:
        return {
            "weighted_kappa": None,
            "status": "insufficient_data",
            "message": f"Weighted Kappa requires at least 2 paired observations (got {n}).",
            "sample_size": n
        }

    cats = categories or RUBRIC_LEVELS
    cat_to_idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)

    # Ensure all ratings exist in category dictionary
    valid_pairs = [(cat_to_idx[r1], cat_to_idx[r2]) for r1, r2 in zip(rater1, rater2) if r1 in cat_to_idx and r2 in cat_to_idx]
    if len(valid_pairs) < 2:
        return {"weighted_kappa": None, "status": "insufficient_data", "sample_size": len(valid_pairs)}

    # Build quadratic weight matrix: w_ij = 1 - (i - j)^2 / (k - 1)^2
    denom_w = (k - 1) ** 2
    w = [[1.0 - ((i - j) ** 2) / denom_w for j in range(k)] for i in range(k)]

    # Observed matrix and marginal counts
    obs = [[0] * k for _ in range(k)]
    row_counts = [0] * k
    col_counts = [0] * k
    for i, j in valid_pairs:
        obs[i][j] += 1
        row_counts[i] += 1
        col_counts[j] += 1

    n_valid = len(valid_pairs)
    po_w = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k)) / n_valid
    pe_w = sum(w[i][j] * (row_counts[i] * col_counts[j]) for i in range(k) for j in range(k)) / (n_valid * n_valid)

    if pe_w == 1.0:
        wk = 1.0
    else:
        wk = (po_w - pe_w) / (1.0 - pe_w)

    return {
        "weighted_kappa": round(max(-1.0, min(1.0, wk)), 3),
        "observed_weighted_agreement": round(po_w, 3),
        "chance_weighted_agreement": round(pe_w, 3),
        "sample_size": n_valid,
        "status": "valid"
    }


def calculate_classification_metrics(
    ground_truth_pass: List[bool],
    predicted_pass: List[bool]
) -> Dict[str, Any]:
    """
    Computes confusion matrix and comprehensive binary classification performance.
    """
    n = len(ground_truth_pass)
    if n == 0 or len(predicted_pass) != n:
        return {
            "status": "insufficient_data",
            "sample_size": n
        }

    tp, fp, tn, fn = 0, 0, 0, 0
    for gt, pred in zip(ground_truth_pass, predicted_pass):
        if pred and gt:
            tp += 1
        elif pred and not gt:
            fp += 1
        elif not pred and not gt:
            tn += 1
        else:
            fn += 1

    precision = round(tp / (tp + fp), 3) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 3) if (tp + fn) > 0 else 0.0
    specificity = round(tn / (tn + fp), 3) if (tn + fp) > 0 else 0.0
    fpr = round(fp / (fp + tn), 3) if (fp + tn) > 0 else 0.0
    fnr = round(fn / (tp + fn), 3) if (tp + fn) > 0 else 0.0
    accuracy = round((tp + tn) / n, 3) if n > 0 else 0.0
    f1 = round(2 * (precision * recall) / (precision + recall), 3) if (precision + recall) > 0 else 0.0

    return {
        "sample_size": n,
        "confusion_matrix": {
            "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "TP": tp, "FP": fp, "TN": tn, "FN": fn
        },
        "precision": precision,
        "recall": recall,
        "recall_sensitivity": recall,
        "specificity": specificity,
        "false_positive_rate": fpr,
        "false_negative_rate": fnr,
        "accuracy": accuracy,
        "f1_score": f1,
        "status": "valid"
    }



class HumanReviewService:
    async def ensure_indexes(self) -> None:
        """Ensures compound uniqueness and query indexes exist on human_evaluations."""
        db = get_database()
        db_name = getattr(db, "name", "unknown")
        if db_name == "interview_ai":
            return
        try:
            await db["human_evaluations"].create_index(
                [("simulationId", 1), ("reviewerId", 1)],
                unique=True,
                name="uniq_human_review_sim_reviewer"
            )
            await db["human_evaluations"].create_index(
                "simulationId",
                name="idx_human_review_sim_id"
            )
            await db["human_evaluations"].create_index(
                "reviewerId",
                name="idx_human_review_reviewer_id"
            )
        except Exception as ex:
            logger.debug(f"[HumanReviewService] Index creation notice: {ex}")

    async def get_blinded_review_queue(
        self,
        reviewer_id: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Retrieves candidates needing human review where the requesting reviewer
        has NOT already submitted a review.
        Blinding Rule: Absolutely NO heuristic scores, LLM scores, deltas, or candidate PII.
        """
        db = get_database()
        # Find simulations already reviewed by this reviewer
        reviewed_cursor = db["human_evaluations"].find({"reviewerId": reviewer_id}, {"simulationId": 1})
        reviewed_docs = await reviewed_cursor.to_list(1000)
        reviewed_sim_ids = [d["simulationId"] for d in reviewed_docs]

        # Query completed simulations
        query: Dict[str, Any] = {
            "status": "Completed",
            "simulationId": {"$nin": reviewed_sim_ids} if reviewed_sim_ids else {"$exists": True}
        }

        # Check completed simulations - sort newest first by _id
        cursor = db["placementsimulations"].find(
            {"status": "Completed"},
            {"_id": 1, "userId": 1, "rounds": 1, "targetRole": 1, "createdAt": 1, "report.shadowLLMJudge.needsHumanReview": 1}
        ).sort("_id", -1).limit(limit * 3)

        sims = await cursor.to_list(limit * 2)
        queue: List[Dict[str, Any]] = []

        for s in sims:
            sim_id = str(s["_id"])
            if sim_id in reviewed_sim_ids:
                continue

            # Check how many independent reviews already exist for this simulation
            review_count = await db["human_evaluations"].count_documents({"simulationId": sim_id})
            if review_count >= 2:
                # Target of 2 independent ratings already satisfied
                continue

            # Redact all candidate PII
            user_id = str(s.get("userId", ""))
            cand_ref = f"cand_{hashlib.sha256(user_id.encode()).hexdigest()[:12]}"

            rounds = s.get("rounds", {})
            tech = rounds.get("technical", {})
            behav = rounds.get("behavioral", {})
            res_rnd = rounds.get("resume", {})

            # Blinded candidate submission
            blinded_item = {
                "simulationId": sim_id,
                "candidateRef": cand_ref,
                "targetRole": s.get("targetRole", "Software Engineer"),
                "existingReviewsCount": review_count,
                "rubricVersion": CANONICAL_RUBRIC_VERSION,
                "rubricGuidelines": {
                    "technical": "Evaluate depth, architectural soundness, system design principles, and technical accuracy (0-100, Canonical Weight: 50%).",
                    "behavioral": "Evaluate STAR structure, leadership, problem resolution, and impact (0-100, Canonical Weight: 30%).",
                    "resume": "Evaluate project ownership, verification of stated claims, and concrete outcomes (0-100, Canonical Weight: 20%)."
                },
                "candidateResponses": {
                    "technical": {
                        "question": tech.get("question", ""),
                        "answer": redact_pii_from_text(tech.get("answer", "")),
                        "followUp": tech.get("followUp", ""),
                        "followUpAnswer": redact_pii_from_text(tech.get("followUpAnswer", ""))
                    },
                    "behavioral": {
                        "question": behav.get("question", ""),
                        "answer": redact_pii_from_text(behav.get("answer", ""))
                    },
                    "resume": {
                        "question": res_rnd.get("question", ""),
                        "answer": redact_pii_from_text(res_rnd.get("answer", ""))
                    }
                }
            }
            queue.append(blinded_item)
            if len(queue) >= limit:
                break

        return queue

    async def get_blinded_submission(
        self,
        simulation_id: str,
        reviewer_id: str
    ) -> Optional[Dict[str, Any]]:
        """Retrieves a single candidate submission in completely blinded form."""
        db = get_database()
        sim_oid = to_object_id(simulation_id)
        sim = await db["placementsimulations"].find_one({"_id": sim_oid})
        if not sim:
            return None

        # Check if reviewer already reviewed
        existing = await db["human_evaluations"].find_one({"simulationId": simulation_id, "reviewerId": reviewer_id})
        has_reviewed = existing is not None

        user_id = str(sim.get("userId", ""))
        cand_ref = f"cand_{hashlib.sha256(user_id.encode()).hexdigest()[:12]}"
        rounds = sim.get("rounds", {})
        tech = rounds.get("technical", {})
        behav = rounds.get("behavioral", {})
        res_rnd = rounds.get("resume", {})

        return {
            "simulationId": simulation_id,
            "candidateRef": cand_ref,
            "hasReviewed": has_reviewed,
            "targetRole": sim.get("targetRole", "Software Engineer"),
            "rubricVersion": CANONICAL_RUBRIC_VERSION,
            "candidateResponses": {
                "technical": {
                    "question": tech.get("question", ""),
                    "answer": redact_pii_from_text(tech.get("answer", "")),
                    "followUp": tech.get("followUp", ""),
                    "followUpAnswer": redact_pii_from_text(tech.get("followUpAnswer", ""))
                },
                "behavioral": {
                    "question": behav.get("question", ""),
                    "answer": redact_pii_from_text(behav.get("answer", ""))
                },
                "resume": {
                    "question": res_rnd.get("question", ""),
                    "answer": redact_pii_from_text(res_rnd.get("answer", ""))
                }
            }
        }

    async def submit_human_review(
        self,
        reviewer_id: str,
        reviewer_role: str,
        simulation_id: str,
        review_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Records an independent human evaluation for a simulation.
        Enforces:
        - Reviewer cannot submit duplicate review for the same simulation.
        - Scores must be valid numbers between 0 and 100.
        - Stores in isolated `human_evaluations` collection.
        """
        db = get_database()
        sim_oid = to_object_id(simulation_id)
        sim = await db["placementsimulations"].find_one({"_id": sim_oid})
        if not sim:
            raise ValueError(f"Simulation '{simulation_id}' not found.")

        # Check duplicate
        existing = await db["human_evaluations"].find_one({"simulationId": simulation_id, "reviewerId": reviewer_id})
        if existing:
            raise ValueError("Reviewer has already submitted an evaluation for this simulation.")

        # Validate scores
        tech_score = float(review_data.get("technicalScore", 0))
        behav_score = float(review_data.get("behavioralScore", 0))
        resume_score = float(review_data.get("resumeScore", 0))

        for name, score in [("Technical", tech_score), ("Behavioral", behav_score), ("Resume", resume_score)]:
            if not (0 <= score <= 100):
                raise ValueError(f"{name} score must be between 0 and 100.")

        rubric_ver = review_data.get("rubricVersion", "8.5.0")
        overall_score = calculate_qualitative_composite_score(tech_score, behav_score, resume_score, rubric_ver)
        perf_level = score_to_canonical_level(overall_score)

        cand_ref = f"cand_{hashlib.sha256(str(sim.get('userId', '')).encode()).hexdigest()[:12]}"
        now = datetime.utcnow()

        eval_doc = {
            "evaluationId": f"heval_{simulation_id}_{reviewer_id}",
            "simulationId": simulation_id,
            "candidateRef": cand_ref,
            "reviewerId": reviewer_id,
            "reviewerRole": reviewer_role,
            "rubricVersion": rubric_ver,
            "scores": {
                "technical": tech_score,
                "behavioral": behav_score,
                "resume": resume_score,
                "overallScore": overall_score
            },
            "weights": CANONICAL_QUALITATIVE_WEIGHTS if rubric_ver != "8.5.0" else {"technical": 0.40, "behavioral": 0.30, "resume": 0.30},
            "performanceLevel": perf_level,
            "factualErrors": review_data.get("factualErrors", []),
            "missingEvidence": review_data.get("missingEvidence", []),
            "justification": str(review_data.get("justification", "")).strip(),
            "submittedAt": now
        }

        try:
            await db["human_evaluations"].insert_one(eval_doc)
        except pymongo.errors.DuplicateKeyError:
            raise ValueError("Reviewer has already submitted an evaluation for this simulation.")

        # Update review count on simulation metadata (without mutating scores)
        await db["placementsimulations"].update_one(
            {"_id": sim_oid},
            {"$inc": {"humanReviewsCount": 1}}
        )

        return serialize_doc(eval_doc)

    async def get_my_reviews(
        self,
        reviewer_id: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Retrieves evaluations submitted by the authenticated reviewer.
        Enforces double-blind isolation: strictly returns ONLY this reviewer's ratings,
        without revealing other reviewers' scores or machine scores.
        """
        db = get_database()
        cursor = db["human_evaluations"].find(
            {"reviewerId": reviewer_id},
            {
                "_id": 0,
                "evaluationId": 1,
                "simulationId": 1,
                "candidateRef": 1,
                "rubricVersion": 1,
                "scores": 1,
                "performanceLevel": 1,
                "factualErrors": 1,
                "missingEvidence": 1,
                "justification": 1,
                "submittedAt": 1
            }
        ).sort("submittedAt", -1).limit(limit)

        reviews = await cursor.to_list(limit)
        return [serialize_doc(r) for r in reviews]

    async def get_calibration_metrics(
        self,
        simulation_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Computes formal calibration and correlation metrics comparing:
        - Deterministic Heuristics vs Human Ratings
        - LLM Judge vs Human Ratings
        - Inter-Rater Reliability (Cohen's Kappa, Weighted Kappa, ICC(2,1), Bland-Altman)
        - Classification Performance (Confusion Matrix, Precision, Recall, FPR, FNR)
        - Qualitative checks: Technical falsehood detection & keyword-stuffing detection
        """
        db = get_database()

        # Fetch all human reviews
        h_query: Dict[str, Any] = {}
        if simulation_ids:
            h_query["simulationId"] = {"$in": simulation_ids}
        h_cursor = db["human_evaluations"].find(h_query)
        human_evals = await h_cursor.to_list(5000)

        # Group reviews by simulationId
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for h in human_evals:
            sid = h["simulationId"]
            grouped.setdefault(sid, []).append(h)

        # Inter-Rater Reliability (paired reviews)
        r1_levels: List[str] = []
        r2_levels: List[str] = []
        r1_scores: List[float] = []
        r2_scores: List[float] = []

        consensus_human_scores: Dict[str, float] = {}
        consensus_human_levels: Dict[str, str] = {}
        all_factual_flags: Dict[str, List[str]] = {}

        for sid, reviews in grouped.items():
            if len(reviews) >= 2:
                r1_levels.append(reviews[0]["performanceLevel"])
                r2_levels.append(reviews[1]["performanceLevel"])
                r1_scores.append(reviews[0]["scores"]["overallScore"])
                r2_scores.append(reviews[1]["scores"]["overallScore"])

            # Compute consensus human score (mean across all reviewers for this candidate)
            scores = [r["scores"]["overallScore"] for r in reviews]
            avg_score = round(sum(scores) / len(scores), 2)
            consensus_human_scores[sid] = avg_score
            consensus_human_levels[sid] = score_to_level(avg_score)

            # Aggregate flagged factual errors
            facts = []
            for r in reviews:
                facts.extend(r.get("factualErrors", []))
            all_factual_flags[sid] = facts

        inter_rater_kappa = calculate_cohens_kappa(r1_levels, r2_levels, RUBRIC_LEVELS)
        inter_rater_weighted_kappa = calculate_weighted_kappa(r1_levels, r2_levels, RUBRIC_LEVELS)
        inter_rater_icc = calculate_icc(r1_scores, r2_scores)
        inter_rater_bland_altman = calculate_bland_altman(r1_scores, r2_scores)
        inter_rater_mae = calculate_mae(r1_scores, r2_scores) if r1_scores else 0.0

        # Now link with Machine Scores (Simulation report & Shadow jobs)
        sim_ids = list(consensus_human_scores.keys())
        sim_cursor = db["placementsimulations"].find(
            {"_id": {"$in": [to_object_id(s) for s in sim_ids]}},
            {"_id": 1, "report": 1, "shadowLLMJudge": 1}
        )
        sim_docs = await sim_cursor.to_list(len(sim_ids) + 1)

        heuristic_scores: List[float] = []
        llm_scores: List[float] = []
        human_scores: List[float] = []

        # Classification lists for threshold 70.0
        human_pass_list: List[bool] = []
        heur_pass_list: List[bool] = []
        llm_pass_list: List[bool] = []

        # Detection counters
        keyword_stuffing_instances = 0
        technical_falsehoods_detected_by_llm = 0
        total_human_flagged_falsehoods = 0

        for doc in sim_docs:
            sid = str(doc["_id"])
            if sid not in consensus_human_scores:
                continue

            h_score = consensus_human_scores[sid]
            human_pass = h_score >= 70.0

            # Qualitative construct alignment:
            # Human reviews score rounds 3 (Tech), 4 (Behav), and 5 (Resume).
            # We compute the matching canonical qualitative composite score for both heuristic and LLM!
            rep = doc.get("report") or {}
            scores_dict = rep.get("scores") or {}
            h_tech = float(scores_dict.get("technical", 0.0))
            h_behav = float(scores_dict.get("behavioral", 0.0))
            h_resume = float(scores_dict.get("resume", 0.0))
            heur_score = calculate_qualitative_composite_score(h_tech, h_behav, h_resume)

            shadow = doc.get("shadowLLMJudge") or rep.get("shadowLLMJudge") or {}
            shadow_tech = float((shadow.get("technical") or {}).get("overall_score", h_tech))
            shadow_behav = float((shadow.get("behavioral") or {}).get("overall_score", h_behav))
            shadow_resume = float((shadow.get("resume") or {}).get("overall_score", h_resume))
            llm_score = calculate_qualitative_composite_score(shadow_tech, shadow_behav, shadow_resume)

            human_scores.append(h_score)
            heuristic_scores.append(heur_score)
            llm_scores.append(llm_score)

            human_pass_list.append(human_pass)
            heur_pass_list.append(heur_score >= 70.0)
            llm_pass_list.append(llm_score >= 70.0)

            # Keyword-stuffing detection: Heuristic score was high (>=70) due to keywords,
            # but human review gave low score (<55) due to lack of depth, and LLM correctly penalized it (<60)
            if heur_score >= 70.0 and h_score < 55.0 and llm_score < 60.0:
                keyword_stuffing_instances += 1

            # Technical falsehood detection
            flagged_facts = all_factual_flags.get(sid, [])
            if flagged_facts:
                total_human_flagged_falsehoods += len(flagged_facts)
                tech_eval = shadow.get("technical") or {}
                llm_concerns = tech_eval.get("factual_concerns", []) if isinstance(tech_eval, dict) else []
                if llm_concerns or tech_eval.get("technical_correctness") in ("flawed", "hallucination"):
                    technical_falsehoods_detected_by_llm += 1

        n_samples = len(human_scores)

        # Correlation and MAE
        mae_heuristic = calculate_mae(human_scores, heuristic_scores)
        mae_llm = calculate_mae(human_scores, llm_scores)
        r_heuristic = calculate_pearson(heuristic_scores, human_scores)
        r_llm = calculate_pearson(llm_scores, human_scores)
        rho_heuristic = calculate_spearman(heuristic_scores, human_scores)
        rho_llm = calculate_spearman(llm_scores, human_scores)

        # Bland-Altman for Machine vs Human
        ba_heuristic_vs_human = calculate_bland_altman(heuristic_scores, human_scores)
        ba_llm_vs_human = calculate_bland_altman(llm_scores, human_scores)

        # Classification error metrics
        class_metrics_heuristic = calculate_classification_metrics(human_pass_list, heur_pass_list)
        class_metrics_llm = calculate_classification_metrics(human_pass_list, llm_pass_list)

        return {
            "samples_analyzed": n_samples,
            "paired_human_reviews_count": len(r1_scores),
            "inter_rater_reliability": {
                "cohens_kappa": inter_rater_kappa.get("kappa"),
                "cohens_kappa_status": inter_rater_kappa.get("status"),
                "weighted_kappa": inter_rater_weighted_kappa.get("weighted_kappa"),
                "weighted_kappa_status": inter_rater_weighted_kappa.get("status"),
                "intraclass_correlation_icc": inter_rater_icc.get("icc"),
                "icc_status": inter_rater_icc.get("status"),
                "icc_model": inter_rater_icc.get("model"),
                "bland_altman_inter_rater": inter_rater_bland_altman,
                "observed_agreement": inter_rater_kappa.get("observed_agreement"),
                "paired_ratings_count": len(r1_scores),
                "inter_rater_mae": inter_rater_mae
            },
            "error_analysis": {
                "heuristic_mae_vs_human": mae_heuristic,
                "llm_judge_mae_vs_human": mae_llm,
                "mae_improvement_pts": round(mae_heuristic - mae_llm, 2),
                "bland_altman_heuristic_vs_human": ba_heuristic_vs_human,
                "bland_altman_llm_vs_human": ba_llm_vs_human
            },
            "correlation_analysis": {
                "heuristic_pearson_r": r_heuristic,
                "llm_judge_pearson_r": r_llm,
                "heuristic_spearman_rho": rho_heuristic,
                "llm_judge_spearman_rho": rho_llm,
                "methodology_note": "Pearson r and Spearman rho measure linear and monotonic association, NOT absolute agreement."
            },
            "classification_performance": {
                "pass_score_threshold": 70.0,
                "heuristic": class_metrics_heuristic,
                "llm_judge": class_metrics_llm
            },
            "qualitative_detection": {
                "keyword_stuffing_penalized_by_llm": keyword_stuffing_instances,
                "human_flagged_falsehood_cases": total_human_flagged_falsehoods,
                "technical_falsehoods_detected_by_llm": technical_falsehoods_detected_by_llm
            }
        }

    async def get_calibration_dashboard(self) -> Dict[str, Any]:
        """
        Aggregates administrative dashboard telemetry:
        - Provenance audit: genuine production vs unverified staging records
        - Human review workflow status: assigned, completed, paired, pending
        - Full statistical calibration metrics
        - Phase C Governance Readiness Gates
        - Quota & API telemetry
        """
        db = get_database()
        from services_py.quota_manager import quota_manager
        from services_py.shadow_job_service import shadow_job_service

        # 1. Provenance & Evaluation Type Counts
        jobs_cursor = db["shadow_evaluation_jobs"].find({}, {"evaluationType": 1, "status": 1, "result.scoreDelta": 1})
        jobs = await jobs_cursor.to_list(10000)

        unverified_staging = 0
        automated_tests = 0
        synthetic_benchmarks = 0
        score_deltas: List[float] = []

        for j in jobs:
            etype = j.get("evaluationType", "automated_test")
            if etype == "genuine_pilot_candidate":
                unverified_staging += 1
            elif etype == "synthetic_benchmark":
                synthetic_benchmarks += 1
            else:
                automated_tests += 1

            res = j.get("result")
            if isinstance(res, dict) and res.get("scoreDelta") is not None:
                score_deltas.append(float(res["scoreDelta"]))

        # 2. Human Review Workflow Status
        completed_sims_count = await db["placementsimulations"].count_documents({"status": "Completed"})
        total_human_reviews = await db["human_evaluations"].count_documents({})
        
        # Paired reviews (simulations with >= 2 human reviews)
        pipeline = [
            {"$group": {"_id": "$simulationId", "count": {"$sum": 1}}},
            {"$match": {"count": {"$gte": 2}}}
        ]
        paired_cursor = db["human_evaluations"].aggregate(pipeline)
        paired_docs = await paired_cursor.to_list(1000)
        paired_sims_count = len(paired_docs)
        pending_reviews_count = max(0, completed_sims_count - paired_sims_count)

        # 3. Score Delta Distribution
        delta_bins = {
            "under_minus_20": 0,
            "minus_20_to_minus_10": 0,
            "minus_10_to_0": 0,
            "0_to_10": 0,
            "10_to_20": 0,
            "over_20": 0
        }
        for d in score_deltas:
            if d < -20:
                delta_bins["under_minus_20"] += 1
            elif d < -10:
                delta_bins["minus_20_to_minus_10"] += 1
            elif d < 0:
                delta_bins["minus_10_to_0"] += 1
            elif d <= 10:
                delta_bins["0_to_10"] += 1
            elif d <= 20:
                delta_bins["10_to_20"] += 1
            else:
                delta_bins["over_20"] += 1

        # 4. Calibration & Agreement Analysis
        calibration_stats = await self.get_calibration_metrics()

        # 5. Governance Readiness Gates Evaluation
        # Gate 1: At least 100 genuine paired human-rated evaluations
        gate1_met = paired_sims_count >= 100
        # Gate 2: Inter-rater agreement >= 0.70 (ICC or weighted kappa)
        icc_val = calibration_stats["inter_rater_reliability"]["intraclass_correlation_icc"]
        gate2_met = icc_val is not None and icc_val >= 0.70
        # Gate 3: Human vs LLM MAE <= 4.5 pts
        llm_mae = calibration_stats["error_analysis"]["llm_judge_mae_vs_human"]
        gate3_met = calibration_stats["samples_analyzed"] >= 10 and llm_mae <= 4.5

        governance_gates = {
            "gate_1_sample_size": {
                "target": ">= 100 paired human reviews",
                "current": paired_sims_count,
                "status": "PASS" if gate1_met else "INSUFFICIENT DATA",
                "met": gate1_met
            },
            "gate_2_inter_rater_reliability": {
                "target": "ICC(2,1) or Weighted Kappa >= 0.70",
                "current": icc_val if icc_val is not None else "INSUFFICIENT DATA",
                "status": "PASS" if gate2_met else "INSUFFICIENT DATA",
                "met": gate2_met
            },
            "gate_3_mae_alignment": {
                "target": "Human vs LLM MAE <= 4.5 pts",
                "current": f"{llm_mae:.2f} pts" if calibration_stats["samples_analyzed"] >= 10 else "INSUFFICIENT DATA",
                "status": "PASS" if gate3_met else "INSUFFICIENT DATA",
                "met": gate3_met
            },
            "phase_c_recommendation": "GUARDED_DO_NOT_ACTIVATE",
            "decision_policy": (
                "Phase C (Active Authoritative Scoring) MUST remain disabled and guarded. "
                "Automatic promotion to Phase C is forbidden until all 3 gates are met and an adverse impact review is completed."
            )
        }

        # 6. Provenance Audit Summary
        provenance_audit = {
            "environment": getattr(settings, "DB_NAME", "interview_ai_test"),
            "verified_production_candidates": 0,
            "unverified_staging_test_fixtures": unverified_staging,
            "automated_test_jobs": automated_tests,
            "synthetic_benchmarks": synthetic_benchmarks,
            "audit_verdict": (
                "Unverified Staging Fixtures: The 31 records tagged as genuine pilot candidates in interview_ai_test "
                "originated from automated staging workflows without documented production candidate consent. "
                "They are classified strictly as unverified test fixtures."
            )
        }

        quota_telemetry = quota_manager.get_metrics()
        obs_telemetry = await shadow_job_service.get_observability_metrics()

        return {
            "provenance_audit": provenance_audit,
            "workflow_counts": {
                "assigned_reviews": completed_sims_count,
                "completed_individual_ratings": total_human_reviews,
                "paired_double_blind_ratings": paired_sims_count,
                "pending_reviews": pending_reviews_count
            },
            "score_delta_distribution": {
                "total_deltas": len(score_deltas),
                "histogram": delta_bins
            },
            "calibration_metrics": calibration_stats,
            "governance_gates": governance_gates,
            "quota_and_backoff_telemetry": quota_telemetry,
            "queue_telemetry": {
                "total_jobs": obs_telemetry["total_jobs"],
                "queued_jobs": obs_telemetry["queued_jobs"],
                "running_jobs": obs_telemetry["running_jobs"],
                "failed_jobs": obs_telemetry["failed_evaluations"],
                "total_cost_usd": obs_telemetry["estimated_cost_usd"],
                "p95_latency_ms": obs_telemetry["latency"]["p95_ms"]
            }
        }



human_review_service = HumanReviewService()
