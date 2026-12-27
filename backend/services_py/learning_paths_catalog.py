"""
Maintainable Learning Paths Catalog for InterviewPilot AI Learning Hub.

Hierarchy supported:
Category -> Learning Path -> Module -> Topic -> Lesson -> Example -> Practice -> Assessment

How to add your own educational content later:
1. Add or update a topic entry in `TOPIC_CONTENT_LIBRARY` (supports standalone lesson access at `/learning/<topicId>`).
2. Reference its `topicId` inside any module in `LEARNING_PATHS_CATALOG`.
No database migration or frontend changes are required; the API and UI pick up new entries automatically.
"""
from typing import Any, Dict, List, Optional


LEARNING_CATEGORIES: List[Dict[str, str]] = [
    {"id": "programming-languages", "name": "Programming Languages", "description": "Python, JavaScript/TypeScript, C++, and Java idioms for interviews."},
    {"id": "dsa", "name": "Data Structures and Algorithms", "description": "Core linear, non-linear, and algorithmic problem-solving patterns."},
    {"id": "frontend", "name": "Frontend Development", "description": "React, DOM internals, state architecture, accessibility, and web performance."},
    {"id": "backend", "name": "Backend Development", "description": "FastAPI, Node.js, REST APIs, authentication, caching, and queues."},
    {"id": "full-stack", "name": "Full Stack Development", "description": "End-to-end architecture connecting React SPAs, APIs, and persistent storage."},
    {"id": "databases", "name": "Database Management", "description": "Relational modeling, indexing, transactions, and MongoDB document design."},
    {"id": "ai", "name": "Artificial Intelligence", "description": "Search, reasoning, intelligent agents, and evaluation foundations."},
    {"id": "machine-learning", "name": "Machine Learning", "description": "Supervised/unsupervised learning, feature engineering, and model evaluation."},
    {"id": "deep-learning", "name": "Deep Learning", "description": "Neural networks, backpropagation, CNNs, and Transformer attention."},
    {"id": "genai-llms", "name": "Generative AI and LLMs", "description": "Prompt engineering, embeddings, RAG pipelines, and guardrails."},
    {"id": "cs-fundamentals", "name": "Computer Science Fundamentals", "description": "Operating Systems, Computer Networks, OOP, and System Design."},
    {"id": "interview-prep", "name": "Interview Preparation", "description": "Coding patterns, behavioral STAR stories, and architecture walkthroughs."},
]


# Curated, concise starter lessons for categories beyond the original 22 DSA/CS topics.
# Each entry can also be accessed standalone at /learning/<topicId>.
EXTENSION_TOPICS: List[Dict[str, Any]] = [
    {
        "topicId": "python-internals",
        "title": "Python Memory & Asyncio Essentials",
        "category": "Programming Languages",
        "difficulty": "Medium",
        "duration": "35 mins",
        "summary": "Reference counting, GIL behavior, generators, and asyncio event loops for backend interviews.",
        "conceptOverview": (
            "Python uses reference counting plus a cyclic garbage collector for memory management. "
            "Because CPython's Global Interpreter Lock (GIL) allows one thread to execute Python bytecode at a time, "
            "asyncio and multiprocessing are preferred for I/O-bound vs CPU-bound workloads respectively."
        ),
        "whyItMatters": "Backend and AI engineering interviews frequently test GIL tradeoffs, generator memory efficiency, and async API concurrency.",
        "realWorldAnalogy": "Asyncio works like a single chef starting water to boil, prepping vegetables while waiting, and serving multiple tables without blocking on one stove.",
        "code": {
            "python": (
                "import asyncio\n\n"
                "async def fetch_service(name: str, delay: float) -> str:\n"
                "    await asyncio.sleep(delay)\n"
                "    return f'{name}:ok'\n\n"
                "async def main():\n"
                "    results = await asyncio.gather(\n"
                "        fetch_service('auth', 0.1),\n"
                "        fetch_service('resume', 0.1),\n"
                "    )\n"
                "    return results\n"
            ),
            "javascript": (
                "async function fetchService(name, delayMs) {\n"
                "  await new Promise((r) => setTimeout(r, delayMs));\n"
                "  return `${name}:ok`;\n"
                "}\n\n"
                "async function main() {\n"
                "  return Promise.all([fetchService('auth', 100), fetchService('resume', 100)]);\n"
                "}\n"
            ),
        },
        "complexity": {"time": "O(max(t_i)) concurrent I/O", "space": "O(N) coroutines"},
        "commonMistakes": [
            "Calling blocking time.sleep() or synchronous requests inside an async FastAPI route handler.",
            "Using mutable default arguments like def add_item(x, items=[]).",
        ],
        "interviewTips": [
            "Explain clearly when to pick threading vs asyncio (I/O-bound) vs multiprocessing (CPU-bound).",
            "Mention generators (yield) when asked how to stream large files without blowing up RAM.",
        ],
        "examples": [
            {
                "title": "Streaming Resume Upload Validation with Generators",
                "scenario": "Reading a large upload in 64KB chunks keeps peak memory O(1) instead of loading entire buffers eagerly.",
                "snippet": "def read_chunks(f, size=65536):\n    while chunk := f.read(size):\n        yield chunk",
            }
        ],
        "exercises": [
            {
                "id": "py-ex-1",
                "prompt": "Convert a sequential 3-call I/O fetcher taking 300ms total into concurrent asyncio.gather taking ~100ms.",
                "hint": "Await asyncio.gather(c1, c2, c3) inside an async def coroutine.",
                "expectedOutcome": "Total runtime drops from sum(t_i) to max(t_i).",
            }
        ],
        "quiz": [
            {
                "question": "Which concurrency model best bypasses CPython's GIL for CPU-heavy PDF/image work?",
                "options": ["asyncio", "threading", "multiprocessing", "coroutines"],
                "correctOptionIndex": 2,
                "explanation": "Multiprocessing spawns separate OS processes with independent Python interpreters and memory spaces.",
            },
            {
                "question": "Why does calling time.sleep(2) inside an async FastAPI endpoint hurt throughput?",
                "options": ["It allocates extra heap memory", "It blocks the shared event loop thread", "It clears MongoDB connections", "It disables Pydantic validation"],
                "correctOptionIndex": 1,
                "explanation": "Blocking calls freeze the single event loop thread so other concurrent requests cannot advance.",
            },
            {
                "question": "What happens when a function uses `def f(x, arr=[]):`?",
                "options": ["A fresh list is created per call", "It raises SyntaxError", "The same default list instance is reused across calls", "The list becomes immutable"],
                "correctOptionIndex": 2,
                "explanation": "Default arguments in Python are evaluated once at function definition time.",
            },
        ],
    },
    {
        "topicId": "react-architecture",
        "title": "React Rendering, Hooks & State Architecture",
        "category": "Frontend Development",
        "difficulty": "Medium",
        "duration": "40 mins",
        "summary": "Reconciliation, hook dependencies, lifted vs context state, and avoiding unnecessary re-renders.",
        "conceptOverview": (
            "React compares virtual DOM trees across renders (reconciliation) using component identity and `key` props. "
            "Keeping derived state computed during render rather than duplicated in `useEffect` prevents stale UI and cascading renders."
        ),
        "whyItMatters": "Frontend rounds routinely ask candidates to debug stale closures, infinite `useEffect` loops, and slow list rendering.",
        "realWorldAnalogy": "Reconciliation is like diffing two blueprints and repainting only the modified wall rather than rebuilding the whole house.",
        "code": {
            "javascript": (
                "import { useMemo, useState } from 'react';\n\n"
                "export function FilteredTopics({ topics }) {\n"
                "  const [query, setQuery] = useState('');\n"
                "  const visible = useMemo(\n"
                "    () => topics.filter((t) => t.title.toLowerCase().includes(query.toLowerCase())),\n"
                "    [topics, query]\n"
                "  );\n"
                "  return visible.length;\n"
                "}\n"
            ),
            "python": "# Conceptual equivalent: derive filtered views lazily instead of syncing mutable copies.",
        },
        "complexity": {"time": "O(N) reconciliation per updated subtree", "space": "O(N) fiber tree"},
        "commonMistakes": [
            "Using array index as `key` in reorderable or filterable lists.",
            "Mirroring props into `useState` + `useEffect` instead of computing derived values directly.",
        ],
        "interviewTips": [
            "State clearly why `useMemo`/`useCallback` have overhead and should be paired with `React.memo` or expensive computations.",
        ],
        "examples": [
            {
                "title": "Stable List Keys in Dynamic Resume Sections",
                "scenario": "Use `item.id` instead of `idx` when editing or deleting skills or suggestions so React preserves input focus cleanly.",
                "snippet": "{suggestions.map((s) => <SuggestionRow key={s.id} item={s} />)}",
            }
        ],
        "exercises": [
            {
                "id": "fe-ex-1",
                "prompt": "Identify why `useEffect(() => { setCount(count + 1); }, [count])` causes an infinite render loop and fix it.",
                "hint": "Updating a dependency unconditionally triggers the effect again on every commit.",
                "expectedOutcome": "Use a functional update on user event or derive state cleanly.",
            }
        ],
        "quiz": [
            {
                "question": "Why should you avoid array index as `key` on a filterable list with stateful rows?",
                "options": ["React rejects numeric keys", "Row state can bind to the wrong item after filtering/reordering", "It disables CSS transitions", "Keys must be UUIDv4 strings"],
                "correctOptionIndex": 1,
                "explanation": "Reusing index keys makes React associate previous component state with a shifted element at the same index.",
            },
            {
                "question": "When is derived state best computed in React?",
                "options": ["Inside useEffect calling setState", "Directly during render (optionally with useMemo)", "Inside localStorage listeners", "In index.html"],
                "correctOptionIndex": 1,
                "explanation": "Computing derived values during render eliminates extra render passes and synchronization bugs.",
            },
        ],
    },
    {
        "topicId": "fastapi-backend-design",
        "title": "REST APIs, Auth & Pydantic Validation",
        "category": "Backend Development",
        "difficulty": "Medium",
        "duration": "40 mins",
        "summary": "Schema validation, dependency injection, JWT cookies, rate limiting, and clean error contracts.",
        "conceptOverview": (
            "FastAPI combines type-annotated Pydantic schemas with dependency injection (`Depends`) so request validation, "
            "authentication checks, and structured OpenAPI contracts happen consistently at the boundary."
        ),
        "whyItMatters": "Full-stack and backend interviews evaluate API contract discipline, idempotency, status codes, and input sanitization.",
        "realWorldAnalogy": "Pydantic models act like airport security scanners: malformed bags are stopped at the gate with clear reasons before reaching operations.",
        "code": {
            "python": (
                "from pydantic import BaseModel, Field\n\n"
                "class QuizSubmission(BaseModel):\n"
                "    topicId: str = Field(..., min_length=1)\n"
                "    answers: list[int] = Field(..., min_length=1)\n"
            ),
            "javascript": "// Frontend posts JSON matching QuizSubmission and inspects HTTP status + error detail.",
        },
        "complexity": {"time": "O(payload size) validation", "space": "O(payload size)"},
        "commonMistakes": [
            "Returning HTTP 200 OK with `{error: ...}` instead of semantic 4xx/5xx status codes.",
            "Accepting unvalidated raw dicts in database update calls (mass-assignment risk).",
        ],
        "interviewTips": [
            "Mention HttpOnly cookies vs Bearer tokens, explicit CORS allowlists, and graceful validation errors.",
        ],
        "examples": [
            {
                "title": "Evidence-Safe Resume Verification Endpoint",
                "scenario": "Accept only allowlisted fields in `ExtractedResumeVerificationSchema` rather than overwriting arbitrary MongoDB keys.",
                "snippet": "PUT /api/resume/verify -> validates personalDetails, skills, experience, projects.",
            }
        ],
        "exercises": [
            {
                "id": "be-ex-1",
                "prompt": "Design HTTP status codes for missing auth, invalid upload extension, and missing resource.",
                "hint": "Map auth -> 401, disallowed media/validation -> 400/422, absent resource -> 404.",
                "expectedOutcome": "Clear, consistent REST status semantics.",
            }
        ],
        "quiz": [
            {
                "question": "Which HTTP status code indicates unauthenticated access?",
                "options": ["400", "401", "404", "422"],
                "correctOptionIndex": 1,
                "explanation": "401 Unauthorized indicates missing or invalid authentication credentials.",
            },
            {
                "question": "Why validate request payloads with Pydantic instead of reading raw JSON dicts directly into MongoDB updates?",
                "options": ["It speeds up CSS loading", "It prevents unexpected/malicious fields and enforces types", "MongoDB requires Pydantic", "It disables HTTPS"],
                "correctOptionIndex": 1,
                "explanation": "Allowlisted Pydantic models block mass-assignment bugs and enforce field constraints.",
            },
        ],
    },
    {
        "topicId": "ml-foundations",
        "title": "Machine Learning Evaluation & Bias-Variance",
        "category": "Machine Learning",
        "difficulty": "Medium",
        "duration": "45 mins",
        "summary": "Train/val/test splits, precision/recall/F1, ROC-AUC, and diagnosing overfitting vs underfitting.",
        "conceptOverview": (
            "A model's generalization error decomposes into bias (systematic error from overly simple assumptions) and variance "
            "(sensitivity to training set fluctuations). Always evaluate on held-out splits with metrics matching class imbalance."
        ),
        "whyItMatters": "AI/ML placements test metric choice on imbalanced datasets (fraud, ATS relevance) more than memorizing formulas.",
        "realWorldAnalogy": "High bias is always shooting low and left of a bullseye; high variance is shots scattered widely around the center.",
        "code": {
            "python": (
                "def precision_recall_f1(tp: int, fp: int, fn: int) -> tuple[float, float, float]:\n"
                "    precision = tp / (tp + fp) if (tp + fp) else 0.0\n"
                "    recall = tp / (tp + fn) if (tp + fn) else 0.0\n"
                "    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0\n"
                "    return round(precision, 4), round(recall, 4), round(f1, 4)\n"
            ),
            "javascript": "// Compute precision = tp / (tp + fp), recall = tp / (tp + fn)",
        },
        "complexity": {"time": "O(N) metric pass", "space": "O(1)"},
        "commonMistakes": [
            "Reporting raw accuracy on a 99% negative class dataset.",
            "Normalizing features across the entire dataset before splitting (data leakage).",
        ],
        "interviewTips": [
            "Fit scalers/imputers strictly on training folds, then `.transform()` validation/test folds.",
        ],
        "examples": [
            {
                "title": "ATS Skill Extraction Precision vs Recall",
                "scenario": "False positives (claiming a skill not in resume) erode trust; evidence-backed matching improves precision without hurting recall.",
                "snippet": "tp=12, fp=1, fn=2 -> precision=0.923, recall=0.857",
            }
        ],
        "exercises": [
            {
                "id": "ml-ex-1",
                "prompt": "Given 990 negative and 10 positive samples where a dummy classifier predicts all negative, compute accuracy vs recall.",
                "hint": "Accuracy = 990/1000; Recall = TP / (TP + FN).",
                "expectedOutcome": "Accuracy is 99%, Recall is 0% — showing why accuracy misleads.",
            }
        ],
        "quiz": [
            {
                "question": "What causes data leakage when using StandardScaler?",
                "options": ["Scaling too slowly", "Fitting mean/std on train+test together before splitting", "Using float64 precision", "Dropping unused columns"],
                "correctOptionIndex": 1,
                "explanation": "Computing test statistics inside training normalization leaks test distribution information.",
            },
            {
                "question": "If false positives are far costlier than false negatives, which metric should you prioritize?",
                "options": ["Precision", "Recall", "Training loss", "Epoch count"],
                "correctOptionIndex": 0,
                "explanation": "Precision = TP / (TP + FP) directly measures how trustworthy positive predictions are.",
            },
        ],
    },
    {
        "topicId": "deep-learning-transformers",
        "title": "Neural Networks & Transformer Attention",
        "category": "Deep Learning",
        "difficulty": "Hard",
        "duration": "50 mins",
        "summary": "Backpropagation, activations, vanishing gradients, residual connections, and scaled dot-product attention.",
        "conceptOverview": (
            "Deep networks learn hierarchical representations via chain-rule gradient updates. Transformers replace sequential recurrence "
            "with scaled dot-product self-attention, enabling parallel sequence modeling across long contexts."
        ),
        "whyItMatters": "Modern AI engineer interviews expect intuition on why Attention(Q,K,V) scales by 1/sqrt(d_k) and how residual paths stabilize training.",
        "realWorldAnalogy": "Self-attention acts like reading a sentence where every word highlights which earlier words resolve its pronouns.",
        "code": {
            "python": (
                "import math\n\n"
                "def scaled_dot_attention_score(q: list[float], k: list[float]) -> float:\n"
                "    dot = sum(qi * ki for qi, ki in zip(q, k))\n"
                "    return dot / math.sqrt(len(k))\n"
            ),
            "javascript": "const scaledDot = (q, k) => q.reduce((s, v, i) => s + v * k[i], 0) / Math.sqrt(k.length);",
        },
        "complexity": {"time": "O(L^2 * d) self-attention", "space": "O(L^2) attention matrix"},
        "commonMistakes": [
            "Forgetting the 1/sqrt(d_k) scaling factor, causing softmax saturation on large embedding dimensions.",
            "Confusing causal encoder-decoder masking with bidirectional encoder attention.",
        ],
        "interviewTips": [
            "Explain quadratic O(L^2) context-window memory growth and why KV-caching speeds autoregressive decoding.",
        ],
        "examples": [
            {
                "title": "Softmax Saturation Without Scaling",
                "scenario": "For d_k = 512, unscaled dot products have variance 512, pushing softmax weights near 0 or 1 and vanishing gradients.",
                "snippet": "score = (Q @ K^T) / sqrt(d_k)",
            }
        ],
        "exercises": [
            {
                "id": "dl-ex-1",
                "prompt": "Trace why attention over a 4,096-token context consumes much more memory than 512 tokens.",
                "hint": "Compare (4096/512)^2.",
                "expectedOutcome": "8x longer context increases the L x L attention map 64x.",
            }
        ],
        "quiz": [
            {
                "question": "Why is Q*K^T divided by sqrt(d_k) in Transformer attention?",
                "options": ["To speed up disk I/O", "To keep dot-product variance near 1 so softmax gradients stay healthy", "To remove positional embeddings", "To quantize weights"],
                "correctOptionIndex": 1,
                "explanation": "Scaling by 1/sqrt(d_k) prevents huge dot products from saturating softmax into near-zero gradients.",
            },
            {
                "question": "What is the time complexity of standard self-attention with sequence length L?",
                "options": ["O(L)", "O(L log L)", "O(L^2)", "O(1)"],
                "correctOptionIndex": 2,
                "explanation": "Every token attends to every other token, producing an L x L attention matrix.",
            },
        ],
    },
    {
        "topicId": "genai-rag-systems",
        "title": "Generative AI, RAG & Grounded Guardrails",
        "category": "Generative AI and LLMs",
        "difficulty": "Medium",
        "duration": "45 mins",
        "summary": "Chunking, hybrid retrieval, reranking, grounded context prompting, and preventing hallucinations.",
        "conceptOverview": (
            "Retrieval-Augmented Generation (RAG) retrieves relevant verified passages before generation so the LLM answers from grounded evidence "
            "rather than parametric guesswork. Good RAG pairs lexical/semantic matching, reranking, source attribution, and strict fallback rules."
        ),
        "whyItMatters": "GenAI engineering rounds focus heavily on reducing hallucinations, citation faithfulness, and failure modes when retrieval misses.",
        "realWorldAnalogy": "An open-book exam where the candidate first highlights exact textbook pages and cites page numbers instead of guessing from memory.",
        "code": {
            "python": (
                "def build_grounded_prompt(question: str, sources: list[dict]) -> str:\n"
                "    if not sources:\n"
                "        return f'State insufficient context clearly before answering carefully: {question}'\n"
                "    ctx = '\\n'.join(f\"[{s['title']}] {s['snippet']}\" for s in sources[:3])\n"
                "    return f'Verified Context:\\n{ctx}\\n\\nQuestion: {question}'\n"
            ),
            "javascript": "// InterviewPilot AI Teacher retrieves curated + DB sources before calling Gemini.",
        },
        "complexity": {"time": "O(D) scan or O(log N) ANN index + LLM latency", "space": "O(top_k context tokens)"},
        "commonMistakes": [
            "Stuffing 20 irrelevant chunks into the prompt (lost-in-the-middle degradation).",
            "Forcing the LLM to answer as if sources exist when retrieval returned zero relevant hits.",
        ],
        "interviewTips": [
            "Walk through chunk size tradeoffs, hybrid keyword+semantic reranking, and deterministic output validation (Pydantic).",
        ],
        "examples": [
            {
                "title": "Hybrid Intent + Reranking in InterviewPilot AI",
                "scenario": "Word-boundary matching prevents 'tree' from falsely matching 'b-tree' before ranking top curated sources.",
                "snippet": "analyze_query(question) -> retrieve_knowledge_with_sources() -> cite sources",
            }
        ],
        "exercises": [
            {
                "id": "rag-ex-1",
                "prompt": "Identify what your RAG pipeline should output if retrieved score is 0 for an obscure internal policy.",
                "hint": "Refuse fabricated citations cleanly.",
                "expectedOutcome": "Explicitly state retrieved knowledge is insufficient instead of inventing facts.",
            }
        ],
        "quiz": [
            {
                "question": "Why combine keyword matching with semantic retrieval or reranking in RAG?",
                "options": ["To increase GPU temperature", "Exact symbols/terms and conceptual queries complement each other", "To bypass JSON parsing", "To disable citations"],
                "correctOptionIndex": 1,
                "explanation": "Hybrid retrieval catches exact API/identifier matches while semantic signals capture paraphrases.",
            },
            {
                "question": "What should a grounded RAG assistant do when retrieved documents do not contain the answer?",
                "options": ["Invent plausible benchmarks", "State clearly that the retrieved knowledge does not verify the claim", "Return HTTP 500", "Repeat the user prompt twice"],
                "correctOptionIndex": 1,
                "explanation": "Honest uncertainty prevents hallucinated facts from reaching users.",
            },
        ],
    },
    {
        "topicId": "interview-behavioral-star",
        "title": "Technical Interviews, Tradeoffs & STAR Framework",
        "category": "Interview Preparation",
        "difficulty": "Easy",
        "duration": "30 mins",
        "summary": "Clarifying constraints, brute-force-to-optimal communication, and structured STAR project storytelling.",
        "conceptOverview": (
            "Strong interview performance combines problem clarification, explicit tradeoff analysis, dry-run verification on edge cases, "
            "and concise STAR (Situation, Task, Action, Result) stories anchored in real measurable work."
        ),
        "whyItMatters": "Even correct code fails interviews if candidates stay silent, skip edge cases, or give vague team-only answers.",
        "realWorldAnalogy": "Think aloud like a pilot walking through pre-flight checks rather than taking off silently.",
        "code": {
            "python": (
                "# Interview checklist:\n"
                "# 1. Clarify bounds, types, null/empty cases\n"
                "# 2. State brute force complexity -> optimize\n"
                "# 3. Code cleanly -> dry run edge cases manually\n"
            ),
            "javascript": "// STAR: Situation (15%) -> Task (10%) -> Action (55%) -> Verified Result (20%)",
        },
        "complexity": {"time": "45-min interview loop", "space": "Structured notes"},
        "commonMistakes": [
            "Jumping straight into coding before verifying input constraints or empty-input behavior.",
            "Using only 'we did X' in project stories without explaining your own personal contribution.",
        ],
        "interviewTips": [
            "Spend the first 3-5 minutes agreeing on examples and edge cases before touching the editor.",
        ],
        "examples": [
            {
                "title": "STAR Framing for Resume Improvement",
                "scenario": "Replace 'Worked on backend API' with 'Designed Pydantic validation and upload checks for FastAPI resume endpoints.'",
                "snippet": "Personal Action + Measurable Behavior (no invented numbers)",
            }
        ],
        "exercises": [
            {
                "id": "int-ex-1",
                "prompt": "Rewrite one bullet point from your own project in Situation-Action-Outcome format without inventing unverified metrics.",
                "hint": "Focus on specific technical choices and concrete artifacts shipped.",
                "expectedOutcome": "Clear personal ownership statement.",
            }
        ],
        "quiz": [
            {
                "question": "Which part of a STAR story should receive the most time in an engineering interview?",
                "options": ["Situation background", "Your personal technical Actions & tradeoffs", "Company history", "Team size"],
                "correctOptionIndex": 1,
                "explanation": "Interviewers evaluate your individual engineering decisions and ownership.",
            }
        ],
    },
    {
        "topicId": "python-programming",
        "title": "Python Core, Data Model & Generators",
        "category": "Language Runtimes",
        "difficulty": "Easy",
        "duration": "40 mins",
        "summary": "Dynamic typing, mutability vs immutability, comprehensions, generators, and lazy evaluation.",
        "conceptOverview": (
            "Python stores references to heap objects rather than raw unboxed values in variables. "
            "Understanding mutable (list, dict, set) vs immutable (int, str, tuple) types prevents subtle aliasing bugs, "
            "while `yield` generators compute items on demand in O(1) auxiliary memory."
        ),
        "whyItMatters": "Mutable default arguments, shallow copies, and generator memory efficiency appear routinely in Python backend interviews.",
        "realWorldAnalogy": "A generator is like reading pages from a library book one at a time instead of photocopying the entire shelf upfront.",
        "code": {
            "python": "def fibonacci_gen(limit: int):\n    a, b = 0, 1\n    for _ in range(limit):\n        yield a\n        a, b = b, a + b\n\nprint(list(fibonacci_gen(6)))",
            "java": "// Java Stream equivalent using IntStream.iterate",
            "javascript": "function* fibonacciGen(limit) {\n  let a = 0, b = 1;\n  for (let i = 0; i < limit; i++) { yield a; [a, b] = [b, a + b]; }\n}"
        },
        "complexity": {"time": "O(n) iteration", "space": "O(1) per yielded element"},
        "commonMistakes": [
            "Using mutable defaults like `def append_item(x, buf=[]):` which share state across calls.",
            "Materializing multi-million line files into lists instead of streaming via generator expressions."
        ],
        "interviewTips": [
            "Explain why `is` checks identity while `==` checks equality.",
            "Highlight `collections.Counter` and `defaultdict` when optimizing frequency tasks."
        ],
        "quiz": [
            {
                "question": "What happens when you call `def add(v, items=[]): items.append(v); return items` multiple times?",
                "options": ["Creates a fresh list each call", "Reuses and mutates the same default list across calls", "Raises SyntaxError", "Converts list to tuple"],
                "correctOptionIndex": 1,
                "explanation": "Default arguments are evaluated once at function definition time in Python; use `items=None` instead."
            },
            {
                "question": "What is the primary memory advantage of a `yield` generator over returning a list?",
                "options": ["Faster disk I/O", "Produces one value lazily at a time using O(1) memory", "Bypasses Python types", "Runs automatically on GPU"],
                "correctOptionIndex": 1,
                "explanation": "Generators suspend stack frames between `next()` calls rather than buffering every output element in memory."
            }
        ],
    },
    {
        "topicId": "java-programming",
        "title": "Java JVM Architecture, Memory & Collections",
        "category": "Language Runtimes",
        "difficulty": "Medium",
        "duration": "45 mins",
        "summary": "Bytecode execution, Stack vs Heap allocation, garbage collection, equals/hashCode, and Collections.",
        "conceptOverview": (
            "Java compiles source `.java` files into platform-independent bytecode run on the JVM. "
            "Primitive locals and call frames reside on thread Stacks, whereas object instances live on the shared Garbage-Collected Heap. "
            "Whenever overriding `equals()`, always override `hashCode()` so HashMap/HashSet contracts stay intact."
        ),
        "whyItMatters": "JVM memory layout, HashMap collision buckets (linked list to red-black tree at 8+ items), and concurrency basics are core Java placement questions.",
        "realWorldAnalogy": "The Stack is a worker's personal notepad for active tasks, while the Heap is the shared warehouse where objects stay until unused.",
        "code": {
            "java": "import java.util.*;\nMap<String, Integer> freq = new HashMap<>();\nfor (String word : List.of(\"sql\", \"java\", \"sql\")) {\n    freq.put(word, freq.getOrDefault(word, 0) + 1);\n}",
            "python": "from collections import Counter\nfreq = Counter(['sql', 'java', 'sql'])",
            "javascript": "const freq = new Map();\nfor (const w of ['sql', 'java', 'sql']) freq.set(w, (freq.get(w) || 0) + 1);"
        },
        "complexity": {"time": "O(1) average HashMap lookup", "space": "O(n) stored entries"},
        "commonMistakes": [
            "Comparing Strings with `==` (reference identity) instead of `.equals()`.",
            "Overriding `equals()` without updating `hashCode()`, breaking HashMap key lookup."
        ],
        "interviewTips": [
            "Explain String Pool interning and immutability when asked why `String` is safe as a HashMap key.",
            "Contrast `ArrayList` (contiguous array, fast random read) vs `LinkedList`."
        ],
        "quiz": [
            {
                "question": "If two Java objects are equal via `a.equals(b) == true`, what MUST hold for `hashCode()`?",
                "options": ["They must return different hash codes", "They must return identical integer hash codes", "One must return 0", "hashCode() becomes optional"],
                "correctOptionIndex": 1,
                "explanation": "Equal objects must produce the same `hashCode()` so hash-based collections locate keys in the same bucket."
            },
            {
                "question": "Where are newly instantiated Java objects (`new Object()`) allocated?",
                "options": ["CPU L1 register only", "JVM Heap", "Thread call stack exclusively", "Classloader static string file"],
                "correctOptionIndex": 1,
                "explanation": "Object instances live on the shared JVM Heap managed by Garbage Collection."
            }
        ],
    },
    {
        "topicId": "arrays",
        "title": "Arrays & Contiguous Memory Patterns",
        "category": "DSA Linear",
        "difficulty": "Easy",
        "duration": "30 mins",
        "summary": "O(1) index calculation, in-place two pointers, prefix sums, and sliding window subarrays.",
        "conceptOverview": (
            "An array stores homogeneous elements in contiguous memory (`base_address + index * element_size`), granting O(1) random access. "
            "Because mid-array insertion/deletion shifts O(n) neighbors, optimal array algorithms rely on Two Pointers, Prefix Sums, and Kadane's scan."
        ),
        "whyItMatters": "Over 40% of screening coding rounds test Two Pointers, Sliding Window, or Prefix Sum on arrays before moving to graphs/DP.",
        "realWorldAnalogy": "A numbered row of lockers: once you know locker #42's offset, you walk straight to it without opening lockers 1 through 41.",
        "code": {
            "python": "def max_subarray_sum(nums: list[int]) -> int:\n    best = cur = nums[0]\n    for x in nums[1:]:\n        cur = max(x, cur + x)\n        best = max(best, cur)\n    return best",
            "java": "int maxSubArray(int[] nums) {\n    int best = nums[0], cur = nums[0];\n    for (int i = 1; i < nums.length; i++) {\n        cur = Math.max(nums[i], cur + nums[i]);\n        best = Math.max(best, cur);\n    }\n    return best;\n}",
            "javascript": "function maxSubArray(nums) {\n  let best = nums[0], cur = nums[0];\n  for (let i = 1; i < nums.length; i++) {\n    cur = Math.max(nums[i], cur + nums[i]);\n    best = Math.max(best, cur);\n  }\n  return best;\n}"
        },
        "complexity": {"time": "O(1) read / O(n) scan", "space": "O(1) auxiliary"},
        "commonMistakes": [
            "Off-by-one boundary bugs on `nums.length - 1` or empty input arrays.",
            "Using nested loops `O(n^2)` for subarray sums instead of O(n) prefix sums or sliding window."
        ],
        "interviewTips": [
            "Clarify whether the input array is sorted and whether negatives/duplicates can appear.",
            "Always state trade-offs between O(n) space hash map vs O(n log n) sort + two pointers."
        ],
        "quiz": [
            {
                "question": "Why does reading `arr[k]` take O(1) time in a standard array?",
                "options": ["Binary search runs inside RAM", "Contiguous memory allows direct address math: base + k * size", "Arrays store hash pointers per element", "The OS caches only index 0"],
                "correctOptionIndex": 1,
                "explanation": "Contiguous storage computes the exact memory offset in constant arithmetic operations."
            },
            {
                "question": "What time complexity does inserting an element at index 0 of a size-n array require?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                "correctOptionIndex": 2,
                "explanation": "All n existing elements must shift one position right to preserve contiguity."
            }
        ],
    },
    {
        "topicId": "binary-search",
        "title": "Binary Search & Monotonic Search Spaces",
        "category": "Algorithms",
        "difficulty": "Easy",
        "duration": "30 mins",
        "summary": "Halving sorted or monotonic search spaces with overflow-safe midpoint invariants.",
        "conceptOverview": (
            "Binary Search eliminates half of the remaining candidate space on each probe using a monotonic predicate (`F,F,T,T...`). "
            "Beyond finding exact targets in sorted arrays, Binary Search on Answer solves capacity/speed optimization problems."
        ),
        "whyItMatters": "Clean loop bounds (`left <= right` vs `left < right`) separate reliable bug-free solutions from infinite loops in interviews.",
        "realWorldAnalogy": "Opening a dictionary at the middle word: if your word comes alphabetically earlier, discard the entire right half at once.",
        "code": {
            "python": "def lower_bound(arr: list[int], target: int) -> int:\n    lo, hi = 0, len(arr)\n    while lo < hi:\n        mid = lo + (hi - lo) // 2\n        if arr[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid\n    return lo",
            "java": "int binarySearch(int[] arr, int target) {\n    int lo = 0, hi = arr.length - 1;\n    while (lo <= hi) {\n        int mid = lo + (hi - lo) / 2;\n        if (arr[mid] == target) return mid;\n        if (arr[mid] < target) lo = mid + 1; else hi = mid - 1;\n    }\n    return -1;\n}",
            "javascript": "function binarySearch(arr, target) {\n  let lo = 0, hi = arr.length - 1;\n  while (lo <= hi) {\n    const mid = lo + Math.floor((hi - lo) / 2);\n    if (arr[mid] === target) return mid;\n    if (arr[mid] < target) lo = mid + 1; else hi = mid - 1;\n  }\n  return -1;\n}"
        },
        "complexity": {"time": "O(log n)", "space": "O(1) iterative"},
        "commonMistakes": [
            "Infinite loop when `lo = mid` without rounding `mid` or shrinking the interval.",
            "Using `(lo + hi) / 2` in 32-bit languages where `lo + hi` can integer-overflow."
        ],
        "interviewTips": [
            "Define your invariant explicitly before writing the `while` loop (`[lo, hi]` vs `[lo, hi)`).",
            "Mention `lo + (hi - lo) // 2` overflow prevention."
        ],
        "quiz": [
            {
                "question": "How many comparisons does Binary Search need at most for a sorted array of 1,024 elements?",
                "options": ["10-11", "512", "1,024", "100"],
                "correctOptionIndex": 0,
                "explanation": "log2(1024) = 10 halvings, so at most 11 checks."
            }
        ],
    },
    {
        "topicId": "dynamic-programming",
        "title": "Dynamic Programming (Memoization & Tabulation)",
        "category": "Algorithms",
        "difficulty": "Hard",
        "duration": "60 mins",
        "summary": "Identifying overlapping subproblems, state definitions, transitions, and rolling-array space optimization.",
        "conceptOverview": (
            "Dynamic Programming optimizes problems having Optimal Substructure and Overlapping Subproblems by caching subproblem answers once. "
            "Top-Down Memoization recurses from the target state with a cache; Bottom-Up Tabulation iterates topological base cases upward."
        ),
        "whyItMatters": "Top-tier SDE interviews evaluate your ability to turn exponential recursion into polynomial DP and reduce 2D tables to 1D.",
        "realWorldAnalogy": "Keeping a cheat-sheet of already computed subtotals on a whiteboard so you never re-add the same column twice.",
        "code": {
            "python": "def climb_stairs(n: int) -> int:\n    if n <= 2:\n        return n\n    a, b = 1, 2\n    for _ in range(3, n + 1):\n        a, b = b, a + b\n    return b",
            "java": "int climbStairs(int n) {\n    if (n <= 2) return n;\n    int a = 1, b = 2;\n    for (int i = 3; i <= n; i++) { int c = a + b; a = b; b = c; }\n    return b;\n}",
            "javascript": "function climbStairs(n) {\n  if (n <= 2) return n;\n  let a = 1, b = 2;\n  for (let i = 3; i <= n; i++) [a, b] = [b, a + b];\n  return b;\n}"
        },
        "complexity": {"time": "O(states * transition)", "space": "O(states) or O(1) rolling"},
        "commonMistakes": [
            "Coding transitions before clearly defining what `dp[i]` represents.",
            "Using greedy choices where subproblems interact non-greedily (e.g., 0/1 Knapsack)."
        ],
        "interviewTips": [
            "Always walk through: State definition -> Base case -> Recurrence relation -> Iteration order -> Space optimization."
        ],
        "quiz": [
            {
                "question": "Which two properties signal that a problem can be solved via Dynamic Programming?",
                "options": ["Randomness and unordered keys", "Optimal substructure and overlapping subproblems", "Single recursion call only", "Bitwise symmetry"],
                "correctOptionIndex": 1,
                "explanation": "Optimal substructure lets optimal sub-answers build the global answer; overlapping subproblems justify caching."
            }
        ],
    },
    {
        "topicId": "sql-relations",
        "title": "Relational Modeling, Constraints & Normalization",
        "category": "CS Core & Architecture",
        "difficulty": "Easy",
        "duration": "35 mins",
        "summary": "Entity-relationship cardinality, foreign key integrity, and eliminating anomalies via 1NF-3NF.",
        "conceptOverview": (
            "Relational schemas organize business entities into normalized tables joined via Primary/Foreign keys. "
            "1NF ensures atomic columns, 2NF removes partial dependencies on composite keys, and 3NF removes transitive dependencies."
        ),
        "whyItMatters": "DBMS schema design and normalization rounds ask how to stop update/delete anomalies while keeping reads fast.",
        "realWorldAnalogy": "Keeping customer addresses in one Customer table rather than copying them onto every order invoice.",
        "code": {
            "python": "# SQL DDL schema snippet\nschema_sql = '''\nCREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL);\nCREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id));\n'''",
            "javascript": "// Prefer relational tables + FK references over repeating attributes"
        },
        "complexity": {"time": "Schema integrity at write time", "space": "Zero duplicate attribute storage"},
        "commonMistakes": [
            "Mixing comma-separated values inside a single cell (violates 1NF)."
        ],
        "interviewTips": [
            "Give a concrete 3NF anomaly example (`department_head` stored inside every `student` row)."
        ],
        "quiz": [
            {
                "question": "Which Normal Form bans repeating groups and comma-separated lists inside one column?",
                "options": ["3NF", "BCNF", "1NF (First Normal Form)", "2NF"],
                "correctOptionIndex": 2,
                "explanation": "1NF mandates atomic single-valued attributes in every table cell."
            }
        ],
    },
]

from services_py.core_curriculum_lessons import CORE_16_LESSONS
from services_py.track_extension_lessons import TRACK_EXTENSION_9_LESSONS
EXTENSION_TOPICS.extend(CORE_16_LESSONS)
EXTENSION_TOPICS.extend(TRACK_EXTENSION_9_LESSONS)


TOPIC_PREREQUISITES: Dict[str, List[str]] = {
    "sql-l1-fundamentals": [],
    "sql-l2-basic-queries": ["sql-l1-fundamentals"],
    "sql-l3-dml": ["sql-l2-basic-queries"],
    "sql-l4-functions": ["sql-l2-basic-queries"],
    "sql-l5-joins": ["sql-l2-basic-queries", "sql-l4-functions"],
    "sql-l6-intermediate-advanced": ["sql-l5-joins"],
    "sql-l7-design": ["sql-l1-fundamentals", "sql-l6-intermediate-advanced"],
    "sql-l8-performance-transactions": ["sql-l3-dml", "sql-l7-design"],
    "sql-l9-advanced-architecture": ["sql-l8-performance-transactions"],
    "sql-l10-projects-interviews": ["sql-l6-intermediate-advanced", "sql-l8-performance-transactions"],
    "arrays": [],
    "strings": ["arrays"],
    "linked-lists": ["arrays"],
    "stack": ["arrays"],
    "queue": ["arrays", "linked-lists"],
    "hashing": ["arrays", "strings"],
    "recursion": [],
    "trees": ["recursion", "queue"],
    "bst": ["trees"],
    "heaps": ["trees", "arrays"],
    "graphs": ["trees", "queue", "hashing"],
    "sorting": ["arrays", "recursion"],
    "binary-search": ["arrays", "sorting"],
    "greedy": ["sorting"],
    "backtracking": ["recursion"],
    "dynamic-programming": ["recursion", "hashing"],
    "javascript-core": [],
    "react-architecture": ["javascript-core"],
    "python-programming": [],
    "python-internals": ["python-programming"],
    "fastapi-backend-design": ["python-programming", "python-internals"],
    "sql-relations": [],
    "db-indexing": ["sql-relations"],
    "ml-foundations": ["python-programming"],
    "deep-learning-transformers": ["ml-foundations"],
    "genai-rag-systems": ["deep-learning-transformers"],
    "system-design-intro": ["db-indexing", "fastapi-backend-design"],
    "java-programming": [],
    "interview-behavioral-star": [],
    "c-cpp-pointers-memory": ["arrays"],
    "c-cpp-stl-containers": ["c-cpp-pointers-memory"],
    "c-cpp-concurrency-move": ["c-cpp-stl-containers"],
    "ai-math-vectors-probability": ["ml-foundations"],
    "ai-nlp-computer-vision": ["ai-math-vectors-probability", "deep-learning-transformers"],
    "ai-agents-tool-use": ["genai-rag-systems", "fastapi-backend-design"],
    "devops-git-workflows": [],
    "devops-linux-cli": ["devops-git-workflows"],
    "devops-docker-cicd": ["devops-linux-cli", "fastapi-backend-design"],
}

LEARNING_PATHS_CATALOG: List[Dict[str, Any]] = [
    {
        "pathId": "path-sql-complete-roadmap",
        "title": "SQL Complete Mastery Roadmap (Levels 1–10)",
        "category": "Database Management",
        "categoryId": "databases",
        "level": "Beginner to Advanced",
        "estimatedHours": 12,
        "summary": "Visual prerequisite-connected SQL roadmap from relational keys and queries through joins, CTEs, window functions, transactions, and interviews.",
        "targetRoles": ["Backend Engineer", "Data Analyst", "Full Stack Developer"],
        "projects": ["Student & Enrollment Analytics DB", "E-Commerce Order & Window KPI Reporting"],
        "modules": [
            {
                "moduleId": "sql-rm-1",
                "title": "Module 1: Relational Foundations & Querying (Levels 1–4)",
                "description": "Tables, keys, SELECT/WHERE filtering, safe DML, and aggregate/scalar functions.",
                "topics": ["sql-l1-fundamentals", "sql-l2-basic-queries", "sql-l3-dml", "sql-l4-functions"],
                "practiceTarget": {"label": "Open SQL Interactive Sandbox", "route": "/learning/sql-l1-fundamentals"},
                "assessment": {"label": "SQL Readiness Check", "route": "/assessment"},
            },
            {
                "moduleId": "sql-rm-2",
                "title": "Module 2: Multi-Table Joins & Analytics (Levels 5–6)",
                "description": "INNER/OUTER/SELF joins, GROUP BY, HAVING, CTEs, subqueries, and window functions.",
                "topics": ["sql-l5-joins", "sql-l6-intermediate-advanced"],
                "practiceTarget": {"label": "Practice Multi-Table Joins", "route": "/learning/sql-l5-joins"},
                "assessment": {"label": "Join & Window Check", "route": "/assessment"},
            },
            {
                "moduleId": "sql-rm-3",
                "title": "Module 3: Design, Transactions, Security & Projects (Levels 7–10)",
                "description": "Normalization (1NF-3NF), indexes, ACID transactions, RBAC permissions, and reporting schemas.",
                "topics": ["sql-l7-design", "sql-l8-performance-transactions", "sql-l9-advanced-architecture", "sql-l10-projects-interviews"],
                "practiceTarget": {"label": "Run SQL Capstone Challenges", "route": "/learning/sql-l10-projects-interviews"},
                "assessment": {"label": "SQL Interview Prep", "route": "/assessment"},
            },
        ],
    },
    {
        "pathId": "path-dsa-interview-core",
        "title": "DSA Problem-Solving & Coding Interviews",
        "category": "Data Structures and Algorithms",
        "categoryId": "dsa",
        "level": "Beginner to Advanced",
        "estimatedHours": 14,
        "summary": "Build pattern intuition across linear structures, trees, graphs, greedy choices, and dynamic programming.",
        "targetRoles": ["Software Engineer", "SDE-1", "Backend Engineer"],
        "modules": [
            {
                "moduleId": "mod-linear-foundations",
                "title": "Module 1: Linear Structures & Pointer Mechanics",
                "description": "Master contiguous memory, two pointers, stacks, queues, and hashing.",
                "topics": ["arrays", "strings", "linked-lists", "stack", "queue", "hashing"],
                "practiceTarget": {"label": "Practice Arrays & Hashing in Coding Arena", "route": "/arena"},
                "assessment": {"label": "Take Placement Assessment", "route": "/assessment"},
            },
            {
                "moduleId": "mod-trees-graphs",
                "title": "Module 2: Hierarchical Trees, Heaps & Graphs",
                "description": "Traverse hierarchical structures, priority queues, and shortest-path graphs.",
                "topics": ["trees", "bst", "heaps", "graphs"],
                "practiceTarget": {"label": "Review Errors in Mistake Book", "route": "/mistakes"},
                "assessment": {"label": "Mock Interview Practice", "route": "/assessment"},
            },
            {
                "moduleId": "mod-algorithm-design",
                "title": "Module 3: Recursion, Searching, Greedy & DP",
                "description": "Optimize brute-force search with sorting, binary search, backtracking, and state memoization.",
                "topics": ["recursion", "sorting", "binary-search", "greedy", "backtracking", "dynamic-programming"],
                "practiceTarget": {"label": "Timed DSA Challenges", "route": "/arena"},
                "assessment": {"label": "Algorithmic Readiness Check", "route": "/assessment"},
            },
        ],
    },
    {
        "pathId": "path-fullstack-engineering",
        "title": "Full Stack Web & API Engineering",
        "category": "Full Stack Development",
        "categoryId": "full-stack",
        "level": "Intermediate",
        "estimatedHours": 9,
        "summary": "Connect Python/JavaScript internals, React architecture, databases, and REST APIs into production systems.",
        "targetRoles": ["Full Stack Developer", "Frontend Engineer", "Backend Engineer"],
        "modules": [
            {
                "moduleId": "mod-language-frontend",
                "title": "Module 1: Languages & Modern React Frontend",
                "description": "Understand JavaScript/Python/JVM semantics, async execution, and React state architecture.",
                "topics": ["javascript-core", "react-architecture", "python-programming", "python-internals"],
                "practiceTarget": {"label": "Discuss Tradeoffs with AI Tutor", "route": "#ai-tutor"},
                "assessment": {"label": "Frontend & JS Quiz", "route": "/assessment"},
            },
            {
                "moduleId": "mod-backend-storage",
                "title": "Module 2: Backend APIs & Database Engineering",
                "description": "Design validated FastAPI endpoints backed by relational schemas and B-Tree/LSM indexing.",
                "topics": ["fastapi-backend-design", "sql-relations", "db-indexing"],
                "practiceTarget": {"label": "Inspect Resume Project Alignment", "route": "/resume"},
                "assessment": {"label": "Full Stack System Check", "route": "/assessment"},
            },
        ],
    },
    {
        "pathId": "path-ai-ml-genai",
        "title": "AI, Machine Learning & Generative AI Systems",
        "category": "Generative AI and LLMs",
        "categoryId": "genai-llms",
        "level": "Intermediate to Advanced",
        "estimatedHours": 8,
        "summary": "Bridge ML evaluation fundamentals, Transformer attention, and reliable RAG pipelines.",
        "targetRoles": ["AI Engineer", "Generative AI Engineer", "ML Engineer"],
        "modules": [
            {
                "moduleId": "mod-ml-dl-core",
                "title": "Module 1: ML Evaluation, Math & Vision/NLP",
                "description": "Diagnose bias/variance, vector similarity, CNN spatial filters, and self-attention scaling.",
                "topics": ["ml-foundations", "ai-math-vectors-probability", "deep-learning-transformers", "ai-nlp-computer-vision"],
                "practiceTarget": {"label": "Practice Technical & Quant Drills", "route": "/practice"},
                "assessment": {"label": "AI/ML Readiness Check", "route": "/assessment"},
            },
            {
                "moduleId": "mod-genai-rag",
                "title": "Module 2: Grounded RAG, Agents & Guardrails",
                "description": "Build hybrid retrieval, citation faithfulness, and bounded tool-calling agents.",
                "topics": ["genai-rag-systems", "ai-agents-tool-use", "system-design-intro"],
                "practiceTarget": {"label": "Verify AI Skills on Resume", "route": "/resume"},
                "assessment": {"label": "System & RAG Evaluation", "route": "/assessment"},
            },
        ],
    },
    {
        "pathId": "path-cs-core-placement",
        "title": "CS Fundamentals & Placement Readiness",
        "category": "Computer Science Fundamentals",
        "categoryId": "cs-fundamentals",
        "level": "Beginner to Intermediate",
        "estimatedHours": 7,
        "summary": "Database indexing, JVM/language runtimes, system design, aptitude, and STAR interview communication.",
        "targetRoles": ["Graduate Software Engineer", "Placement Candidate"],
        "modules": [
            {
                "moduleId": "mod-cs-core",
                "title": "Module 1: Runtimes, Databases & System Design",
                "description": "JVM Stack/Heap memory, relational constraints, B-Tree indexes, and CAP theorem.",
                "topics": ["java-programming", "sql-relations", "db-indexing", "system-design-intro"],
                "practiceTarget": {"label": "Aptitude & Reasoning Drills", "route": "/aptitude"},
                "assessment": {"label": "Placement Diagnostic Test", "route": "/assessment"},
            },
            {
                "moduleId": "mod-interview-delivery",
                "title": "Module 2: Coding & Behavioral Communication",
                "description": "Structure problem clarification, dry runs, and STAR project explanations.",
                "topics": ["interview-behavioral-star", "python-internals"],
                "practiceTarget": {"label": "Analyze Mistakes & Weak Concepts", "route": "/mistakes"},
                "assessment": {"label": "Simulate Placement Interview", "route": "/assessment"},
            },
        ],
    },
    {
        "pathId": "path-systems-devops-track",
        "title": "C/C++ Systems, Linux, Git & Docker CI/CD",
        "category": "Development and Deployment",
        "categoryId": "devops",
        "level": "Intermediate to Advanced",
        "estimatedHours": 8,
        "summary": "Memory-safe C/C++ systems programming alongside production Git workflows, Linux CLI, and Docker CI/CD pipelines.",
        "targetRoles": ["Systems Engineer", "Backend Engineer", "DevOps Engineer"],
        "modules": [
            {
                "moduleId": "mod-cpp-systems",
                "title": "Module 1: C/C++ Memory, STL & Concurrency",
                "description": "Pointers, RAII unique_ptr ownership, STL complexity contracts, and deadlock-free locks.",
                "topics": ["c-cpp-pointers-memory", "c-cpp-stl-containers", "c-cpp-concurrency-move"],
                "practiceTarget": {"label": "Practice C/C++ Problems", "route": "/arena"},
                "assessment": {"label": "Systems Assessment", "route": "/assessment"},
            },
            {
                "moduleId": "mod-devops-cicd",
                "title": "Module 2: Git, Linux CLI & Docker CI/CD",
                "description": "Branch safety, POSIX permissions, port debugging, layer caching, and CI test gates.",
                "topics": ["devops-git-workflows", "devops-linux-cli", "devops-docker-cicd"],
                "practiceTarget": {"label": "System Readiness & Resume Sync", "route": "/resume"},
                "assessment": {"label": "Cloud & DevOps Assessment", "route": "/assessment"},
            },
        ],
    },
]


def _base_topic_map(base_topics: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    from services_py.full_domain_catalog import SQL_LESSONS
    merged: Dict[str, Dict[str, Any]] = {}
    for t in base_topics:
        merged[t["topicId"]] = dict(t)
    for ext in EXTENSION_TOPICS:
        merged[ext["topicId"]] = dict(ext)
    for sql_t in SQL_LESSONS:
        merged[sql_t["topicId"]] = dict(sql_t)
    return merged


def get_merged_curriculum_topics(base_topics: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return existing curriculum topics plus curated extension and SQL topics without duplicates."""
    from services_py.full_domain_catalog import SQL_LESSONS
    seen = set()
    combined: List[Dict[str, Any]] = []
    for t in list(base_topics) + list(EXTENSION_TOPICS) + list(SQL_LESSONS):
        tid = t["topicId"]
        if tid in seen:
            continue
        seen.add(tid)
        combined.append(t)
    return combined


def get_extension_topic(topic_id: str) -> Optional[Dict[str, Any]]:
    for ext in EXTENSION_TOPICS:
        if ext["topicId"] == topic_id:
            return dict(ext)
    return None


def _build_path_payload(
    path: Dict[str, Any],
    topic_map: Dict[str, Dict[str, Any]],
    completed_ids: set,
    in_progress_ids: Optional[set] = None,
    revision_ids: Optional[set] = None,
) -> Dict[str, Any]:
    in_prog = in_progress_ids or set()
    needs_rev = revision_ids or set()
    modules_out: List[Dict[str, Any]] = []
    total_topics = 0
    completed_topics = 0

    for mod in path.get("modules", []):
        mod_topics: List[Dict[str, Any]] = []
        mod_done = 0
        for tid in mod.get("topics", []):
            meta = topic_map.get(tid, {})
            is_done = tid in completed_ids
            prereqs = TOPIC_PREREQUISITES.get(tid, [])
            prereqs_met = all(p in completed_ids for p in prereqs)
            if is_done:
                node_status = "COMPLETED"
            elif tid in needs_rev:
                node_status = "NEEDS REVISION"
            elif tid in in_prog:
                node_status = "IN PROGRESS"
            elif prereqs_met:
                node_status = "AVAILABLE"
            else:
                node_status = "NOT STARTED"

            total_topics += 1
            if is_done:
                completed_topics += 1
                mod_done += 1
            mod_topics.append({
                "topicId": tid,
                "title": meta.get("title", tid.replace("-", " ").title()),
                "category": meta.get("category", path["category"]),
                "difficulty": meta.get("difficulty", "Medium"),
                "duration": meta.get("duration", "30 mins"),
                "summary": meta.get("summary", ""),
                "prerequisites": prereqs,
                "nodeStatus": node_status,
                "completed": is_done,
                "lessonUrl": f"/learning/{tid}",
            })
        modules_out.append({
            "moduleId": mod["moduleId"],
            "title": mod["title"],
            "description": mod["description"],
            "topics": mod_topics,
            "completedCount": mod_done,
            "totalCount": len(mod_topics),
            "practiceTarget": mod.get("practiceTarget"),
            "assessment": mod.get("assessment"),
        })

    pct = round((completed_topics / total_topics) * 100) if total_topics else 0
    return {
        "pathId": path["pathId"],
        "title": path["title"],
        "category": path["category"],
        "categoryId": path["categoryId"],
        "level": path["level"],
        "estimatedHours": path["estimatedHours"],
        "durationIsEstimate": True,
        "summary": path["summary"],
        "targetRoles": path.get("targetRoles", []),
        "projects": path.get("projects", []),
        "modules": modules_out,
        "completedTopics": completed_topics,
        "totalTopics": total_topics,
        "completionPercentage": pct,
    }


def get_catalog_overview(
    base_topics: List[Dict[str, Any]],
    completed_ids: Optional[set] = None,
    in_progress_ids: Optional[set] = None,
    revision_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """Return full Learning Hub categories, paths, and hierarchy summary."""
    done = completed_ids or set()
    topic_map = _base_topic_map(base_topics)
    paths = [
        _build_path_payload(p, topic_map, done, in_progress_ids=in_progress_ids, revision_ids=revision_ids)
        for p in LEARNING_PATHS_CATALOG
    ]
    return {
        "hierarchy": ["Category", "Learning Path", "Module", "Topic", "Lesson", "Example", "Practice", "Assessment"],
        "categories": LEARNING_CATEGORIES,
        "paths": paths,
        "totalPaths": len(paths),
        "totalTopics": len(topic_map),
    }


def get_path_detail(
    path_id: str,
    base_topics: List[Dict[str, Any]],
    completed_ids: Optional[set] = None,
    in_progress_ids: Optional[set] = None,
    revision_ids: Optional[set] = None,
) -> Optional[Dict[str, Any]]:
    done = completed_ids or set()
    topic_map = _base_topic_map(base_topics)
    for p in LEARNING_PATHS_CATALOG:
        if p["pathId"] == path_id:
            return _build_path_payload(p, topic_map, done, in_progress_ids=in_progress_ids, revision_ids=revision_ids)
    return None


def get_topic_enrichment(
    topic_id: str,
    base_topics: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build related topics, recommended next lesson, examples, exercises, and ecosystem links."""
    topic_map = _base_topic_map(base_topics)
    meta = topic_map.get(topic_id, {})

    path_context = None
    next_lesson = None
    related_ids: List[str] = []

    for path in LEARNING_PATHS_CATALOG:
        flat_topics: List[Dict[str, Any]] = []
        for mod in path["modules"]:
            for tid in mod["topics"]:
                flat_topics.append({"topicId": tid, "moduleTitle": mod["title"]})

        for idx, entry in enumerate(flat_topics):
            if entry["topicId"] == topic_id:
                path_context = {
                    "pathId": path["pathId"],
                    "pathTitle": path["title"],
                    "category": path["category"],
                    "moduleTitle": entry["moduleTitle"],
                    "stepIndex": idx + 1,
                    "totalSteps": len(flat_topics),
                }
                if idx + 1 < len(flat_topics):
                    nxt_id = flat_topics[idx + 1]["topicId"]
                    nxt_meta = topic_map.get(nxt_id, {})
                    next_lesson = {
                        "topicId": nxt_id,
                        "title": nxt_meta.get("title", nxt_id.replace("-", " ").title()),
                        "moduleTitle": flat_topics[idx + 1]["moduleTitle"],
                        "pathTitle": path["title"],
                    }
                for sibling in flat_topics:
                    if sibling["topicId"] != topic_id and sibling["topicId"] not in related_ids:
                        related_ids.append(sibling["topicId"])
                break
        if path_context:
            break

    # Fallback next lesson across linear topic list if not found in paths
    ordered_ids = list(topic_map.keys())
    if not next_lesson and topic_id in ordered_ids:
        cur_idx = ordered_ids.index(topic_id)
        if cur_idx + 1 < len(ordered_ids):
            nxt_id = ordered_ids[cur_idx + 1]
            nxt_meta = topic_map.get(nxt_id, {})
            next_lesson = {
                "topicId": nxt_id,
                "title": nxt_meta.get("title", nxt_id.replace("-", " ").title()),
                "moduleTitle": nxt_meta.get("category", "Curriculum"),
                "pathTitle": "Complete Curriculum",
            }

    if not related_ids:
        same_cat = [
            tid for tid, tm in topic_map.items()
            if tid != topic_id and tm.get("category") == meta.get("category")
        ]
        related_ids = same_cat[:4] or [tid for tid in ordered_ids if tid != topic_id][:4]

    related_topics = [
        {
            "topicId": tid,
            "title": topic_map.get(tid, {}).get("title", tid.replace("-", " ").title()),
            "category": topic_map.get(tid, {}).get("category", "General"),
            "difficulty": topic_map.get(tid, {}).get("difficulty", "Medium"),
            "duration": topic_map.get(tid, {}).get("duration", "30 mins"),
        }
        for tid in related_ids[:4]
    ]

    ext = get_extension_topic(topic_id)
    from services_py.full_domain_catalog import get_sql_lesson
    sql_lesson = get_sql_lesson(topic_id)

    if sql_lesson:
        if sql_lesson.get("nextRecommendedTopic"):
            nxt_id = sql_lesson["nextRecommendedTopic"]
            nxt_meta = topic_map.get(nxt_id, {})
            next_lesson = {
                "topicId": nxt_id,
                "title": nxt_meta.get("title", nxt_id.replace("-", " ").title()),
                "moduleTitle": f"Level {nxt_meta.get('levelNumber', '')}: {nxt_meta.get('levelName', 'Next SQL Step')}".strip(": "),
                "pathTitle": "Complete SQL Mastery",
            }
        examples = sql_lesson.get("examples", [])
        exercises = sql_lesson.get("exercises", [])
    else:
        examples = (ext.get("examples") if ext else None) or [
            {
                "title": f"Applied Example: {meta.get('title', topic_id.replace('-', ' ').title())}",
                "scenario": f"Trace inputs, invariant checks, and time/space tradeoffs before coding {meta.get('title', topic_id)}.",
                "snippet": "# Break the problem into base case, state transition, and complexity verification.",
            }
        ]
        exercises = (ext.get("exercises") if ext else None) or [
            {
                "id": f"{topic_id}-practice-1",
                "prompt": f"Solve one medium problem on {meta.get('title', topic_id)} and analyze edge cases (empty input, single item, large scale).",
                "hint": "State your brute-force baseline first, then identify the bottleneck data structure or pattern.",
                "expectedOutcome": "Working implementation with documented time/space complexity.",
            }
        ]

    title_label = meta.get("title", topic_id.replace("-", " ").title())
    connections = {
        "visualRoadmap": {"label": "Open Visual Roadmap", "route": "/learning?tab=roadmaps"},
        "codingArena": {"label": "Practice in Coding Arena", "route": "/arena"},
        "mistakeBook": {"label": "Review Mistake Book", "route": "/mistakes"},
        "aptitude": {"label": "Aptitude & Reasoning", "route": "/aptitude"},
        "assessments": {"label": "Take Assessment", "route": "/assessment"},
    }

    return {
        "pathContext": path_context,
        "nextLesson": next_lesson,
        "relatedTopics": related_topics,
        "examples": examples,
        "exercises": exercises,
        "connections": connections,
    }


TOPIC_KEYWORD_TO_ID: Dict[str, str] = {
    "array": "arrays",
    "arrays": "arrays",
    "two pointer": "arrays",
    "sliding window": "arrays",
    "string": "strings",
    "strings": "strings",
    "kmp": "strings",
    "linked list": "linked-lists",
    "stack": "stack",
    "monotonic": "stack",
    "queue": "queue",
    "deque": "queue",
    "hash": "hashing",
    "hashing": "hashing",
    "recursion": "recursion",
    "tree": "trees",
    "binary tree": "trees",
    "bst": "bst",
    "binary search tree": "bst",
    "heap": "heaps",
    "priority queue": "heaps",
    "graph": "graphs",
    "bfs": "graphs",
    "dfs": "graphs",
    "dijkstra": "graphs",
    "sort": "sorting",
    "sorting": "sorting",
    "binary search": "binary-search",
    "greedy": "greedy",
    "backtrack": "backtracking",
    "dynamic programming": "dynamic-programming",
    "dp": "dynamic-programming",
    "python": "python-internals",
    "asyncio": "python-internals",
    "gil": "python-internals",
    "java": "java-programming",
    "jvm": "java-programming",
    "javascript": "javascript-core",
    "typescript": "javascript-core",
    "event loop": "javascript-core",
    "react": "react-architecture",
    "frontend": "react-architecture",
    "fastapi": "fastapi-backend-design",
    "rest api": "fastapi-backend-design",
    "backend": "fastapi-backend-design",
    "pydantic": "fastapi-backend-design",
    "sql": "sql-l1-fundamentals",
    "join": "sql-l5-joins",
    "window function": "sql-l6-intermediate-advanced",
    "cte": "sql-l6-intermediate-advanced",
    "normalization": "sql-l7-design",
    "transaction": "sql-l8-performance-transactions",
    "postgresql": "sql-l1-fundamentals",
    "mysql": "sql-l1-fundamentals",
    "database": "db-indexing",
    "mongodb": "db-indexing",
    "indexing": "db-indexing",
    "b-tree": "db-indexing",
    "system design": "system-design-intro",
    "docker": "devops-docker-cicd",
    "ci/cd": "devops-docker-cicd",
    "git": "devops-git-workflows",
    "linux": "devops-linux-cli",
    "c++": "c-cpp-pointers-memory",
    "pointer": "c-cpp-pointers-memory",
    "stl": "c-cpp-stl-containers",
    "microservices": "system-design-intro",
    "linear algebra": "ai-math-vectors-probability",
    "computer vision": "ai-nlp-computer-vision",
    "cnn": "ai-nlp-computer-vision",
    "agent": "ai-agents-tool-use",
    "machine learning": "ml-foundations",
    "scikit": "ml-foundations",
    "deep learning": "deep-learning-transformers",
    "pytorch": "deep-learning-transformers",
    "transformer": "deep-learning-transformers",
    "generative ai": "genai-rag-systems",
    "llm": "genai-rag-systems",
    "llms": "genai-rag-systems",
    "rag": "genai-rag-systems",
    "embedding": "genai-rag-systems",
    "prompt engineering": "genai-rag-systems",
    "star": "interview-behavioral-star",
    "behavioral": "interview-behavioral-star",
    "interview": "interview-behavioral-star",
}


def resolve_topic_slug(raw_topic: Optional[str]) -> str:
    """Resolve an arbitrary skill, mistake, or syllabus label to a real Learning Hub topicId."""
    text = (raw_topic or "").strip().lower()
    if not text:
        return "arrays"
    # Direct extension or curriculum ID match
    for ext in EXTENSION_TOPICS:
        if ext["topicId"] == text:
            return text
    # Longest keyword match first so "binary search tree" beats "tree"
    for kw in sorted(TOPIC_KEYWORD_TO_ID.keys(), key=len, reverse=True):
        if kw in text:
            return TOPIC_KEYWORD_TO_ID[kw]
    return "arrays"


def match_topics_for_keywords(
    keywords: List[str],
    base_topics: List[Dict[str, Any]],
    completed_ids: Optional[set] = None,
    limit: int = 4,
) -> List[Dict[str, Any]]:
    """Map missing skills, company requirements, or weak areas to non-completed Learning Hub topics."""
    done = completed_ids or set()
    topic_map = _base_topic_map(base_topics)
    results: List[Dict[str, Any]] = []
    seen = set()

    for raw in keywords or []:
        tid = resolve_topic_slug(raw)
        if tid in seen or tid in done:
            continue
        meta = topic_map.get(tid)
        if not meta:
            continue
        seen.add(tid)
        results.append({
            "topicId": tid,
            "title": meta.get("title", tid.replace("-", " ").title()),
            "category": meta.get("category", "Curriculum"),
            "difficulty": meta.get("difficulty", "Medium"),
            "matchedKeyword": raw,
            "route": f"/learning/{tid}",
        })
        if len(results) >= limit:
            break
    return results
