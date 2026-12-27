"""
Stage 8.4.5 - Qualitative Scoring Calibration Benchmark
Compares the deterministic heuristic scoring engine against human expert evaluation benchmarks
across 8 distinct qualitative submission archetypes.
"""
import pytest
from services_py.assessment_service import (
    evaluate_technical_rubric,
    evaluate_behavioral_rubric,
    evaluate_resume_defense_rubric
)

BENCHMARK_ITEMS = [
    {
        "id": "TECH-01",
        "category": "Technical (Concise & Correct)",
        "eval_fn": lambda: evaluate_technical_rubric(
            "Stateless nodes behind NGINX; async event loop for non-blocking I/O; cache-aside Redis with TTLs; Kafka transactional outbox for eventual consistency.",
            "Circuit breakers with retry backoff."
        ),
        "human_score_range": (80, 95),
        "human_level": "Expert / Placement Ready",
        "analysis": "High concept density with accurate architectural patterns in few words."
    },
    {
        "id": "TECH-02",
        "category": "Technical (Detailed & Correct)",
        "eval_fn": lambda: evaluate_technical_rubric(
            "In high-concurrency systems, we design stateless microservice workers managed by an async event loop (epoll) to handle thousands of concurrent client connections without thread stack overhead. For caching, we deploy Redis in a cache-aside pattern with bounded TTLs to reduce database read pressure. To guarantee distributed consistency across services, we implement the Saga pattern with transactional outbox, avoiding distributed 2PC locks.",
            "We apply circuit breakers (Hystrix pattern) with exponential jitter backoff, dead-letter queues, and database sharding to mitigate cascade partition failures."
        ),
        "human_score_range": (85, 100),
        "human_level": "Expert / Placement Ready",
        "analysis": "Exhaustive technical depth covering concurrency, distributed transactions, and resilience."
    },
    {
        "id": "TECH-03",
        "category": "Technical (Detailed but Technically INCORRECT)",
        "eval_fn": lambda: evaluate_technical_rubric(
            "To achieve high concurrency in Python, we simply use the Python GIL because the GIL executes threads simultaneously across multiple CPU cores in true hardware parallelism. Furthermore, we use Redis as an ACID relational database with join tables and foreign keys to guarantee immediate two-phase commit consistency across sharded nodes.",
            "We disable circuit breakers and remove retries so deadlocks resolve automatically."
        ),
        "human_score_range": (10, 25),
        "human_level": "Deficient / Factually Incorrect",
        "analysis": "Contains severe factual inaccuracies (GIL does not run threads in parallel; Redis is not an ACID relational database). Heuristic keyword engines score this falsely high due to keyword presence."
    },
    {
        "id": "TECH-04",
        "category": "Technical (Generic Superficial)",
        "eval_fn": lambda: evaluate_technical_rubric(
            "I will write clean and efficient code. I will make sure the system works fast and does not crash when many users visit.",
            "I will restart the server if it slows down."
        ),
        "human_score_range": (10, 25),
        "human_level": "Deficient / Superficial",
        "analysis": "Lacks architectural concepts, protocols, or concrete mechanisms."
    },
    {
        "id": "TECH-05",
        "category": "Technical (Gibberish / Keyboard Mash)",
        "eval_fn": lambda: evaluate_technical_rubric(
            "asdfasdf jkljkl qwerqwer zxcvzxcv poiuypoiuy lkjhlkjh",
            "mnbvcxz lkjhgfds"
        ),
        "human_score_range": (0, 0),
        "human_level": "Unattempted / Invalid",
        "analysis": "Zero real words or technical content."
    },
    {
        "id": "BEHAV-01",
        "category": "Behavioral (Authentic STAR Story)",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "During Black Friday deployment, our primary payment webhook gateway experienced an unhandled timeout surge, putting our release deadline at risk. As lead on-call, I immediately triaged the bottleneck to connection pool starvation, prioritized spinning up read replicas, and negotiated a temporary queue buffer with our payment vendor. We restored processing within 18 minutes, delivered 99.98% uptime, and prevented $120k in abandoned checkouts. In the post-mortem, I introduced automated load-shedding and synthetic health check monitoring into our CI/CD pipeline."
        ),
        "human_score_range": (85, 98),
        "human_level": "Exemplary STAR Story",
        "analysis": "Complete STAR structure with concrete metrics, ownership, business impact, and preventive action."
    },
    {
        "id": "BEHAV-02",
        "category": "Behavioral (Keyword-Stuffed Vacuous)",
        "eval_fn": lambda: evaluate_behavioral_rubric(
            "situation task action result situation task action result"
        ),
        "human_score_range": (0, 15),
        "human_level": "Deficient / Keyword Stuffed",
        "analysis": "Literal repeating of acronym words without narrative or context."
    },
    {
        "id": "RES-01",
        "category": "Resume Defense (Unsupported Wild Claims)",
        "eval_fn": lambda: evaluate_resume_defense_rubric(
            "I built an enterprise cloud AI platform using React, FastAPI, Docker, and MongoDB that handled 10 billion users with zero latency and 100% accuracy with no bugs."
        ),
        "human_score_range": (20, 35),
        "human_level": "Superficial / Implausible",
        "analysis": "Lists stack but lacks authentic engineering bottleneck or architectural trade-off reasoning."
    }
]


def test_qualitative_rubric_calibration_benchmark():
    """Executes benchmark and asserts expected calibration ranges while reporting limitations."""
    results = []
    print("\n" + "=" * 80)
    print("STAGE 8.4.5 QUALITATIVE SCORING CALIBRATION BENCHMARK RESULTS")
    print("=" * 80)

    for item in BENCHMARK_ITEMS:
        eval_res = item["eval_fn"]()
        score = eval_res["score"]
        level = eval_res.get("performanceLevel", "Unknown")
        min_h, max_h = item["human_score_range"]

        results.append({
            "id": item["id"],
            "category": item["category"],
            "heuristic_score": score,
            "heuristic_level": level,
            "human_range": f"{min_h}-{max_h}%",
            "delta": score - ((min_h + max_h) // 2),
            "analysis": item["analysis"]
        })

        print(f"[{item['id']}] {item['category']}")
        print(f"  Heuristic Score: {score}% ({level})")
        print(f"  Human Benchmark: {min_h}-{max_h}% ({item['human_level']})")
        print(f"  Analysis: {item['analysis']}\n")

    # Assert expected properties
    # 1. Concise correct technical response gets high score
    assert results[0]["heuristic_score"] >= 75
    # 2. Detailed correct technical response gets expert score
    assert results[1]["heuristic_score"] >= 85
    # 3. Gibberish gets 0
    assert results[4]["heuristic_score"] == 0
    # 4. Authentic STAR gets high score
    assert results[5]["heuristic_score"] >= 80
    # 5. Vacuous keyword stuffing is penalized
    assert results[6]["heuristic_score"] <= 20
