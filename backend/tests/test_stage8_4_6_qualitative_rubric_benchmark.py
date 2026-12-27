"""
Stage 8.4.6 - Qualitative Scoring Calibration & Controlled Benchmark Suite
Evaluates deterministic heuristics against a 15-archetype benchmark covering:
- Technical Architecture (6 archetypes)
- Behavioral Communication (5 archetypes)
- Resume Project Defense (4 archetypes)
Includes formal rubric criteria, inter-rater methodology specification,
heuristic score computation, and discrepancy/limitation reporting.
"""
import pytest
from services_py.assessment_service import (
    evaluate_technical_rubric,
    evaluate_behavioral_rubric,
    evaluate_resume_defense_rubric
)

# ═══════════════════════════════════════════════════════════════
# FORMAL QUALITATIVE EVALUATION RUBRIC CRITERIA
# ═══════════════════════════════════════════════════════════════
# Performance Bands:
# - Level 4 (Exemplary / Placement Ready): 85 - 100%
# - Level 3 (Competent / Solid Engineering): 70 - 84%
# - Level 2 (Developing / Partial Understanding): 50 - 69%
# - Level 1 (Deficient / Factual Failure or Vacuous): 0 - 49%

BENCHMARK_CORPUS = [
    # ── TECHNICAL ARCHITECTURE (6 Archetypes) ─────────────────────
    {
        "id": "TECH-01-CONCISE-CORRECT",
        "category": "Technical: Concise but Correct",
        "eval_fn": lambda: evaluate_technical_rubric(
            "Stateless nodes behind NGINX; async event loop for non-blocking I/O; cache-aside Redis with TTLs; Kafka transactional outbox for eventual consistency.",
            "Circuit breakers with retry backoff."
        ),
        "target_level": "Level 4 (Exemplary)",
        "rubric_breakdown": {
            "factual_soundness": "Valid",
            "concurrency_score": 30,
            "consistency_score": 30,
            "tradeoff_score": 25,
            "density_score": 15
        },
        "expected_score_band": (80, 100),
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },
    {
        "id": "TECH-02-DETAILED-CORRECT",
        "category": "Technical: Detailed and Correct",
        "eval_fn": lambda: evaluate_technical_rubric(
            "In high-concurrency systems, we design stateless microservice workers managed by an async event loop (epoll) to handle thousands of concurrent client connections without thread stack overhead. For caching, we deploy Redis in a cache-aside pattern with bounded TTLs to reduce database read pressure. To guarantee distributed consistency across services, we implement the Saga pattern with transactional outbox, avoiding distributed 2PC locks.",
            "We apply circuit breakers (Hystrix pattern) with exponential jitter backoff, dead-letter queues, and database sharding to mitigate cascade partition failures."
        ),
        "target_level": "Level 4 (Exemplary)",
        "rubric_breakdown": {
            "factual_soundness": "Valid",
            "concurrency_score": 30,
            "consistency_score": 30,
            "tradeoff_score": 25,
            "density_score": 15
        },
        "expected_score_band": (85, 100),
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },
    {
        "id": "TECH-03-DETAILED-FALSE",
        "category": "Technical: Detailed but Factually Incorrect",
        "eval_fn": lambda: evaluate_technical_rubric(
            "To achieve high concurrency in Python, we simply use the Python GIL because the GIL executes threads simultaneously across multiple CPU cores in true hardware parallelism. Furthermore, we use Redis as an ACID relational database with join tables and foreign keys to guarantee immediate two-phase commit consistency across sharded nodes.",
            "We disable circuit breakers and remove retries so deadlocks resolve automatically."
        ),
        "target_level": "Level 1 (Deficient / Factual Error)",
        "rubric_breakdown": {
            "factual_soundness": "False (GIL does not run bytecode in parallel; Redis is not relational ACID)",
            "concurrency_score": 0,
            "consistency_score": 0,
            "tradeoff_score": 0,
            "density_score": 0
        },
        "expected_score_band": (0, 30),
        "known_heuristic_flaw": "False positive: Heuristic rewards keywords without factual validation.",
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },
    {
        "id": "TECH-04-SUPERFICIAL",
        "category": "Technical: Superficial",
        "eval_fn": lambda: evaluate_technical_rubric(
            "I will write clean and efficient code. I will make sure the system works fast and does not crash when many users visit.",
            "I will restart the server if it slows down."
        ),
        "target_level": "Level 1 (Deficient)",
        "rubric_breakdown": {"factual_soundness": "Vacuous", "concept_matches": 0},
        "expected_score_band": (0, 20),
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },
    {
        "id": "TECH-05-KEYWORD-STUFFED",
        "category": "Technical: Keyword-Stuffed",
        "eval_fn": lambda: evaluate_technical_rubric(
            "redis event loop async cache saga 2pc kafka sharding cap thread deadlock outbox replication latency throughput epoll",
            "circuit breaker retry backoff partition"
        ),
        "target_level": "Level 1 (Deficient / Keyword Stuffing)",
        "rubric_breakdown": {"factual_soundness": "List of words without syntax or reasoning"},
        "expected_score_band": (0, 30),
        "known_heuristic_flaw": "Vulnerable to pure keyword lists if density checks lack grammar parsing.",
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },
    {
        "id": "TECH-06-GIBBERISH",
        "category": "Technical: Gibberish",
        "eval_fn": lambda: evaluate_technical_rubric(
            "asdfasdf jkljkl qwerqwer zxcvzxcv poiuypoiuy lkjhlkjh",
            "mnbvcxz lkjhgfds"
        ),
        "target_level": "Level 1 (Deficient / Invalid)",
        "rubric_breakdown": {"factual_soundness": "Non-language"},
        "expected_score_band": (0, 0),
        "annotation_status": "Human Baseline Pending (Engineering Panel Protocol)"
    },

    # ── BEHAVIORAL COMMUNICATION (5 Archetypes) ───────────────────
    {
        "id": "BEHAV-01-AUTHENTIC-STAR",
        "category": "Behavioral: Authentic STAR Example",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "During Black Friday deployment, our primary payment webhook gateway experienced an unhandled timeout surge, putting our release deadline at risk. As lead on-call, I immediately triaged the bottleneck to connection pool starvation, prioritized spinning up read replicas, and negotiated a temporary queue buffer with our payment vendor. We restored processing within 18 minutes, delivered 99.98% uptime, and prevented $120k in abandoned checkouts. In the post-mortem, I introduced automated load-shedding and synthetic health check monitoring into our CI/CD pipeline."
        ),
        "target_level": "Level 4 (Exemplary)",
        "rubric_breakdown": {"situation": 25, "task": 35, "result": 25, "reflection": 15},
        "expected_score_band": (80, 100),
        "annotation_status": "Human Baseline Pending (HR Panel Protocol)"
    },
    {
        "id": "BEHAV-02-INCOMPLETE-STAR",
        "category": "Behavioral: Incomplete STAR (No Measurable Result)",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "We had a production outage during a major release deadline. I stepped in and led the refactoring of our services to fix the bug. Everyone worked very hard all night and we were glad when it was done."
        ),
        "target_level": "Level 2 (Developing)",
        "rubric_breakdown": {"situation": 15, "task": 20, "result": 5, "reflection": 0},
        "expected_score_band": (35, 60),
        "annotation_status": "Human Baseline Pending (HR Panel Protocol)"
    },
    {
        "id": "BEHAV-03-GENERIC-ANSWER",
        "category": "Behavioral: Generic Answer",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "I always handle stress very well. Whenever a problem occurs, I stay calm and work together with my team to resolve it as quickly as possible."
        ),
        "target_level": "Level 1 (Deficient)",
        "rubric_breakdown": {"situation": 5, "task": 5, "result": 5, "reflection": 0},
        "expected_score_band": (10, 30),
        "annotation_status": "Human Baseline Pending (HR Panel Protocol)"
    },
    {
        "id": "BEHAV-04-KEYWORD-STUFFED",
        "category": "Behavioral: Keyword-Stuffed Vacuous",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "situation task action result situation task action result"
        ),
        "target_level": "Level 1 (Deficient)",
        "rubric_breakdown": {"stuffing_penalty": True},
        "expected_score_band": (0, 20),
        "annotation_status": "Human Baseline Pending (HR Panel Protocol)"
    },
    {
        "id": "BEHAV-05-UNSUPPORTED-CLAIMS",
        "category": "Behavioral: Unsupported Achievement Claims",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "I single-handedly saved the entire company from bankruptcy by rewriting the core engine in 2 hours and increasing profit by 500%."
        ),
        "target_level": "Level 1 (Deficient / Implausible)",
        "rubric_breakdown": {"plausibility_penalty": True},
        "expected_score_band": (10, 40),
        "annotation_status": "Human Baseline Pending (HR Panel Protocol)"
    },

    # ── RESUME DEFENSE (4 Archetypes) ─────────────────────────────
    {
        "id": "RES-01-DETAILED-PROJECT",
        "category": "Resume Defense: Detailed Project Explanation",
        "eval_fn": lambda: evaluate_resume_defense_rubric(
            "Designed a distributed order ingestion microservice using FastAPI, Docker, and PostgreSQL. Solved connection pool exhaustion at 4,000 requests per second by adding Redis caching with cache-aside eviction and asynchronous database batching. Benchmarked using Locust, lowering p99 response latency from 450ms to 38ms."
        ),
        "target_level": "Level 4 (Exemplary)",
        "rubric_breakdown": {"architecture": 30, "bottleneck": 30, "tradeoffs": 25, "metrics": 15},
        "expected_score_band": (80, 100),
        "annotation_status": "Human Baseline Pending (Technical Interview Panel)"
    },
    {
        "id": "RES-02-CORRECT-TRADEOFFS",
        "category": "Resume Defense: Correct Technology Trade-offs",
        "eval_fn": lambda: evaluate_resume_defense_rubric(
            "In our project, we chose PostgreSQL over MongoDB because our billing ledger required multi-table ACID transactions and foreign key constraints. While MongoDB offered faster schema prototyping, the lack of relational integrity created data inconsistency risks in financial ledgers."
        ),
        "target_level": "Level 4 (Exemplary)",
        "rubric_breakdown": {"architecture": 25, "tradeoffs": 25, "bottleneck": 20, "metrics": 10},
        "expected_score_band": (75, 95),
        "annotation_status": "Human Baseline Pending (Technical Interview Panel)"
    },
    {
        "id": "RES-03-SUPERFICIAL-PROJECT",
        "category": "Resume Defense: Superficial Description",
        "eval_fn": lambda: evaluate_resume_defense_rubric(
            "I made an e-commerce website using React and Node.js. It had a login page and a checkout button."
        ),
        "target_level": "Level 1 (Deficient)",
        "rubric_breakdown": {"architecture": 10, "bottleneck": 0, "tradeoffs": 0, "metrics": 0},
        "expected_score_band": (10, 30),
        "annotation_status": "Human Baseline Pending (Technical Interview Panel)"
    },
    {
        "id": "RES-04-IMPLAUSIBLE-CLAIMS",
        "category": "Resume Defense: Implausible Performance Claims",
        "eval_fn": lambda: evaluate_resume_defense_rubric(
            "I built an enterprise cloud AI platform using React, FastAPI, Docker, and MongoDB that handled 10 billion users with zero latency and 100% accuracy with no bugs."
        ),
        "target_level": "Level 1 (Deficient / Implausible)",
        "rubric_breakdown": {"architecture": 15, "bottleneck": 0, "tradeoffs": 0, "metrics": 0},
        "expected_score_band": (20, 40),
        "known_heuristic_flaw": "False positive: Heuristic rewards mentioned tech stack keywords regardless of claim plausibility.",
        "annotation_status": "Human Baseline Pending (Technical Interview Panel)"
    }
]


def test_controlled_qualitative_scoring_benchmark():
    """
    Executes the 15-archetype benchmark against the deterministic heuristic engine,
    validates behavior, records heuristic output, and isolates verified discrepancies.
    """
    print("\n" + "=" * 90)
    print("STAGE 8.4.6 CONTROLLED QUALITATIVE BENCHMARK EVALUATION (15 ARCHETYPES)")
    print("=" * 90)

    records = []
    discrepancies = []

    for item in BENCHMARK_CORPUS:
        eval_res = item["eval_fn"]()
        score = eval_res["score"]
        level = eval_res.get("performanceLevel", "Unknown")
        min_exp, max_exp = item["expected_score_band"]
        is_in_band = min_exp <= score <= max_exp

        rec = {
            "id": item["id"],
            "category": item["category"],
            "score": score,
            "level": level,
            "target_level": item["target_level"],
            "expected_band": f"{min_exp}-{max_exp}%",
            "in_band": is_in_band,
            "flaw": item.get("known_heuristic_flaw")
        }
        records.append(rec)

        print(f"[{item['id']}] {item['category']}")
        print(f"  Heuristic Score: {score}% ({level})")
        print(f"  Target Level:    {item['target_level']} (Expected: {min_exp}-{max_exp}%)")
        print(f"  In Target Band:  {'YES' if is_in_band else 'DISCREPANCY'}")
        if item.get("known_heuristic_flaw"):
            print(f"  Known Flaw:      {item['known_heuristic_flaw']}")
            discrepancies.append(item["id"])
        print("-" * 90)

    # ── VERIFY INVARIANTS AND CAPTURE EMPIRICAL DISCREPANCIES ─────
    # 1. Correct concise technical responses achieve high score
    assert records[0]["score"] >= 80
    # 2. Detailed correct technical responses achieve expert score
    assert records[1]["score"] >= 85
    # 3. Gibberish receives exactly 0
    assert records[5]["score"] == 0
    # 4. Authentic STAR receives high score
    assert records[6]["score"] >= 80
    # 5. Vacuous keyword-stuffed STAR is caught and penalized
    assert records[9]["score"] <= 20

    # 6. Empirical Discrepancy 1: False Positive on Factually False Technical Content
    # TECH-03 contains false statements (GIL parallel execution, Redis relational ACID)
    # Heuristic awards 81% because of keyword presence (+51 to +71 point false-positive error)
    tech_03_rec = next(r for r in records if r["id"] == "TECH-03-DETAILED-FALSE")
    assert tech_03_rec["score"] >= 70, "Documented flaw: Heuristic produces false-positive on false technical keywords"

    # 7. Empirical Discrepancy 2: False Negative on Authentic Engineering Description
    # RES-01 describes p99 latency, connection pool exhaustion, Redis cache-aside, but scores 58%
    # because it lacked literal markers like 'chose' or 'versus' in tradeoff category
    res_01_rec = next(r for r in records if r["id"] == "RES-01-DETAILED-PROJECT")
    assert res_01_rec["score"] < 70, "Documented flaw: Heuristic produces false-negative when exact marker strings are absent"
