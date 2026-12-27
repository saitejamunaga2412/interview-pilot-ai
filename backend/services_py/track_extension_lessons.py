"""
Structured lessons completing the 3 previously IN_AUTHORING domain courses:
  1. prog-c-cpp (`c-cpp-pointers-memory`, `c-cpp-stl-containers`, `c-cpp-concurrency-move`)
  2. ai-math-cv-agents (`ai-math-vectors-probability`, `ai-nlp-computer-vision`, `ai-agents-tool-use`)
  3. devops-containers-cicd (`devops-git-workflows`, `devops-linux-cli`, `devops-docker-cicd`)
"""
from typing import Any, Dict, List
from services_py.core_curriculum_lessons import _make_topic


TRACK_EXTENSION_9_LESSONS: List[Dict[str, Any]] = [
    # ---- Track 1: C & C++ Systems Foundations (prog-c-cpp) ----
    _make_topic(
        topic_id="c-cpp-pointers-memory",
        title="C & C++ Pointers, Stack vs Heap & RAII Smart Pointers",
        category="Programming Languages",
        difficulty="Medium",
        duration="40 mins",
        summary="Memory addresses, dereferencing, dangling-pointer prevention, Stack frames vs Heap allocations, and RAII (`unique_ptr` / `shared_ptr`).",
        objectives=[
            "Differentiate pointer addresses (`&x`, `*ptr`) from references (`int& ref`) safely",
            "Prevent memory leaks and double-frees by owning Heap memory with `std::unique_ptr` (RAII)",
            "Avoid dangling pointers referencing destroyed stack frames after function return",
        ],
        prerequisites=["arrays"],
        definition=(
            "Pointers store raw virtual memory addresses (`&var` reads address, `*ptr` dereferences value). Stack allocations automatically unwind when scopes exit, "
            "whereas Heap allocations (`new` / `malloc`) persist until released — modern C++ ties Heap ownership to stack objects via RAII smart pointers."
        ),
        why_it_matters="Low-level performance, systems engineering, embedded roles, and memory-safety bug debugging test pointer & RAII discipline directly.",
        analogy="Stack memory is a hotel notepad torn up automatically at checkout; Heap memory is a rented storage locker that stays billed until returned — RAII hands the key to an automatic lockbox.",
        step_by_step=[
            "Prefer stack allocation or `std::vector` / `std::string` before manual `new` calls.",
            "Wrap single-owner heap resources inside `std::make_unique<T>(...)` so scope exit auto-frees cleanly.",
            "Set raw pointers to `nullptr` after cleanup and never return `&local_var` from functions.",
        ],
        examples=[
            {
                "title": "RAII Unique Ownership (`std::unique_ptr`)",
                "scenario": "Allocate dynamically without risking leaks even if an early return or exception occurs.",
                "code": "#include <memory>\nstd::unique_ptr<int> buildScore() {\n    auto ptr = std::make_unique<int>(95);\n    return ptr; // ownership moves cleanly; automatically deleted when caller exits\n}",
                "expected": "Zero memory leaks without explicit `delete` calls.",
            },
            {
                "title": "Pass Large Structs by `const` Reference",
                "scenario": "Avoid expensive deep copies while guaranteeing read-only safety.",
                "code": "int sumGrades(const std::vector<int>& grades) {\n    int s = 0;\n    for (int g : grades) s += g;\n    return s;\n}",
                "expected": "Zero-copy O(1) argument pass with immutable safety.",
            },
        ],
        exercises=[
            {"id": "cpp1-e1", "prompt": "Explain why returning `int* bad() { int x = 5; return &x; }` triggers undefined behavior.", "hint": "`x` lives inside `bad()`'s stack frame, which pops immediately upon return.", "expectedOutcome": "Dangling pointer resolved by returning `int` by value or smart pointer."},
        ],
        code={
            "cpp": "auto p = std::make_unique<int>(42);\nint val = *p;",
            "c": "int x = 42;\nint *p = &x;\n*p = 100; // mutates x in place",
            "python": "# Python handles object refcounting + GC automatically; pointers stay hidden behind object references",
        },
        complexity={"time": "O(1) address dereference", "space": "Deterministic RAII cleanup on scope exit"},
        real_world="Game engines, database storage engines (RocksDB/SQLite), high-frequency trading, and OS kernels.",
        common_mistakes=[
            "Returning pointers/references to local stack variables destroyed on function return.",
            "Using raw `new` / `delete` pairs around throwing code instead of `std::unique_ptr`.",
        ],
        interview_tips=["Compare `std::unique_ptr` (zero runtime overhead vs raw pointer) vs `std::shared_ptr` (atomic refcount cost)."],
        quiz=[
            {"question": "Why does modern C++ prefer `std::make_unique<T>()` over raw `new` / `delete`?", "options": ["Allocates on CPU L1 cache", "RAII automatically frees heap memory on scope exit even during early returns or exceptions", "Disables type checking", "Converts objects into globals"], "correctOptionIndex": 1, "explanation": "Binding heap lifetime to a stack owner eliminates leaked resources cleanly."},
            {"question": "What bug occurs when returning `&localVar` from a C/C++ function?", "options": ["Compile error on integers", "Dangling pointer reading reclaimed stack memory (Undefined Behavior)", "Memory doubles automatically", "Converts stack to heap"], "correctOptionIndex": 1, "explanation": "Local variables pop when the function returns, invalidating any captured address."},
        ],
        summary_recap="Respect stack vs heap lifetimes, pass read-only structs by `const&`, and default to RAII smart pointers.",
    ),
    _make_topic(
        topic_id="c-cpp-stl-containers",
        title="C++ STL Containers, Iterators & Complexity Contracts",
        category="Programming Languages",
        difficulty="Medium",
        duration="35 mins",
        summary="`std::vector`, `unordered_map` vs `map`, iterator invalidation hazards, and `emplace_back` vs `push_back`.",
        objectives=[
            "Select `vector` vs `deque` vs `unordered_map` vs `map` strictly by amortized complexity",
            "Avoid undefined-behavior iterator invalidation when mutating vectors inside loops",
            "Reserve capacity cleanly (`vec.reserve(n)`) to eliminate repeated O(n) reallocations",
        ],
        prerequisites=["c-cpp-pointers-memory"],
        definition=(
            "The C++ Standard Template Library (STL) provides generic zero-overhead containers backed by explicit Big-O guarantees: "
            "contiguous `std::vector`, hash-bucketed `unordered_map` (O(1) avg), and Red-Black balanced `std::map` (O(log n) ordered)."
        ),
        why_it_matters="Competitive programming and C++ backend interviews expect instant STL container selection and iterator-safety awareness.",
        analogy="A warehouse catalog where each container guarantees exact retrieval speeds if you respect invalidation rules when expanding shelves.",
        step_by_step=[
            "Call `v.reserve(n)` when final vector size is known ahead of pushes.",
            "Prefer `emplace_back` to construct items in place without temporary copies.",
            "Update iterators from `it = container.erase(it)` rather than incrementing a stale erased iterator.",
        ],
        examples=[
            {
                "title": "Safe Erase-Remove Idiom",
                "scenario": "Remove matching elements cleanly in O(n) without iterator invalidation bugs.",
                "code": "#include <algorithm>\n#include <vector>\nvoid dropNegatives(std::vector<int>& v) {\n    v.erase(std::remove_if(v.begin(), v.end(), [](int x){ return x < 0; }), v.end());\n}",
                "expected": "Linear single-pass compaction with zero invalid iterators.",
            },
            {
                "title": "`unordered_map` vs Ordered `map` Choice",
                "scenario": "Choose hash lookups for exact ID matching vs ordered tree for range queries (`lower_bound`).",
                "code": "std::unordered_map<int, int> counts;\ncounts[42]++; // O(1) avg lookup\nstd::map<int, int> ordered; // use for lower_bound / sorted iteration",
                "expected": "Matches lookup pattern cleanly to O(1) vs O(log n).",
            },
        ],
        exercises=[
            {"id": "cpp2-e1", "prompt": "What happens to existing iterators or references pointing inside `std::vector` after `push_back` triggers capacity growth?", "hint": "Growing allocates a new contiguous buffer and moves elements.", "expectedOutcome": "Existing iterators/pointers invalidate on reallocation."},
        ],
        code={
            "cpp": "std::vector<int> v;\nv.reserve(100);\nv.emplace_back(7);",
            "python": "# Dynamic list uses exponential over-allocation cleanly via list.append(7)",
        },
        complexity={"time": "O(1) amortized vector push / O(log n) std::map", "space": "Contiguous vs node-allocated"},
        real_world="Low-latency backend caches, CAD geometry engines, and competitive algorithms.",
        common_mistakes=[
            "Holding references/iterators to `std::vector` elements across `push_back()` reallocations.",
            "Using `std::map` unnecessarily when sorted key ordering is unused (paying O(log n) pointer chasing).",
        ],
        interview_tips=["State memory locality advantage: contiguous `vector` frequently beats `list` even on mid-size scans due to CPU L1/L2 cache lines."],
        quiz=[
            {"question": "Why does calling `vec.push_back()` potentially crash code holding an earlier `auto it = vec.begin()`?", "options": ["Vector reverses elements", "Capacity expansion allocates a new buffer and frees old memory, invalidating old iterators", "Push sorts elements", "STL bans iterators on vectors"], "correctOptionIndex": 1, "explanation": "Reallocation moves buffer addresses; previously captured pointers/iterators point to freed storage."},
            {"question": "Which STL container guarantees strictly ascending key order with O(log n) `lower_bound`?", "options": ["std::unordered_map", "std::map", "std::vector", "std::stack"], "correctOptionIndex": 1, "explanation": "`std::map` is backed by a balanced Red-Black BST keeping keys sorted."},
        ],
        summary_recap="Reserve contiguous buffers upfront, guard iterators around mutations, and pick hash vs ordered maps consciously.",
    ),
    _make_topic(
        topic_id="c-cpp-concurrency-move",
        title="Move Semantics, Mutex Locks & Deadlock Prevention",
        category="Programming Languages",
        difficulty="Hard",
        duration="40 mins",
        summary="Rvalue references (`std::move`), avoiding copies, `std::lock_guard`, and lock-ordering deadlock avoidance.",
        objectives=[
            "Transfer ownership of large buffers in O(1) via move semantics (`std::move`)",
            "Protect shared mutable state cleanly via RAII `std::scoped_lock`",
            "Prevent deadlocks by enforcing consistent global lock acquisition ordering",
        ],
        prerequisites=["c-cpp-stl-containers"],
        definition=(
            "Move semantics transfer internal heap pointers from temporary rvalues (`T&&`) instead of copying buffers byte-by-byte. "
            "Concurrent threads require RAII synchronization (`std::scoped_lock` / `lock_guard`) so shared data stays race-free without deadlocks."
        ),
        why_it_matters="Explains zero-copy performance engineering and multithreaded backend safety.",
        analogy="Signing over a house deed (move) hands over keys in 1 second instead of rebuilding an identical house brick by brick (copy).",
        step_by_step=[
            "Pass temporary/consumed large vectors with `std::move(vec)` to invoke O(1) pointer theft.",
            "Lock mutexes solely via `std::lock_guard` or `std::scoped_lock(m1, m2)` (never bare `.lock()`).",
            "Acquire multiple locks atomically via `std::scoped_lock` to avoid circular Coffman wait cycles.",
        ],
        examples=[
            {
                "title": "O(1) Ownership Transfer via `std::move`",
                "scenario": "Avoid deep-copying a 10M-element buffer into a queue.",
                "code": "std::vector<int> buf(1000000, 1);\nstd::vector<int> dst = std::move(buf); // swaps internal pointers O(1)",
                "expected": "`dst` owns the buffer immediately; zero array element copies.",
            },
            {
                "title": "Deadlock-Free Multi-Mutex Acquisition",
                "scenario": "Lock two bank accounts safely without Thread A waiting on B while B waits on A.",
                "code": "std::scoped_lock lock(acctA.mtx, acctB.mtx); // atomic deadlock-avoidance lock\nacctA.balance -= 50; acctB.balance += 50;",
                "expected": "Unlocks both cleanly at scope exit with zero circular deadlock risk.",
            },
        ],
        exercises=[
            {"id": "cpp3-e1", "prompt": "Why does Thread 1 locking `(M1 -> M2)` while Thread 2 locks `(M2 -> M1)` risk permanent hang?", "hint": "Circular wait condition (both threads hold one lock and wait forever for the other).", "expectedOutcome": "Resolved via canonical lock ordering or `std::scoped_lock(M1, M2)`."},
        ],
        code={
            "cpp": "std::mutex m;\n{\n  std::lock_guard<std::mutex> guard(m);\n  sharedCounter++;\n}",
            "python": "import threading\nlock = threading.Lock()\nwith lock:\n    shared_counter += 1",
        },
        complexity={"time": "O(1) move pointer transfer", "space": "O(1) extra buffer on move"},
        real_world="Database transaction engines, multithreaded web servers, and media streaming buffers.",
        common_mistakes=[
            "Reading a moved-from object assuming its original contents remain intact.",
            "Calling `m.lock()` manually and returning early before `m.unlock()`, permanently deadlocking other threads.",
        ],
        interview_tips=["Name the 4 Coffman Deadlock Conditions and explain how consistent lock ordering breaks Circular Wait."],
        quiz=[
            {"question": "What does `std::move(largeVec)` actually execute at runtime?", "options": ["Copies every element twice", "Casts `largeVec` to an rvalue reference enabling O(1) internal buffer transfer", "Deletes vector immediately", "Spawns a background thread"], "correctOptionIndex": 1, "explanation": "`std::move` permits the move constructor/assignment operator to steal internal pointers in O(1)."},
            {"question": "How does `std::scoped_lock(m1, m2)` eliminate two-lock deadlocks?", "options": ["Runs single-threaded", "Uses deadlock-avoidance locking across both mutexes cleanly and unlocks via RAII", "Ignores mutex contention", "Disables OS scheduling"], "correctOptionIndex": 1, "explanation": "C++ `std::scoped_lock` acquires multiple locks cleanly without circular ordering traps and auto-releases."},
        ],
        summary_recap="Transfer large resources in O(1) via `std::move` and guard mutexes cleanly via RAII `scoped_lock`.",
    ),

    # ---- Track 2: Math for AI, NLP, Vision & AI Agents (ai-math-cv-agents) ----
    _make_topic(
        topic_id="ai-math-vectors-probability",
        title="Linear Algebra, Dot Products, Gradients & Bayes Probability",
        category="Artificial Intelligence",
        difficulty="Medium",
        duration="40 mins",
        summary="Vectors, cosine similarity, matrix multiplication shapes, gradient descent steps, and Bayesian conditional probability.",
        objectives=[
            "Compute vector dot products & cosine similarity backing embedding search",
            "Verify matrix dimension compatibility (`(m, k) @ (k, n) -> (m, n)`) inside neural layers",
            "Apply Bayes Theorem to evaluate classifier false positives cleanly",
        ],
        prerequisites=["ml-foundations"],
        definition=(
            "Modern AI relies on vector spaces (embeddings), linear projections (`W @ x + b`), calculus gradients pointing uphill (`-grad` goes downhill toward minimal loss), "
            "and Bayes' theorem updating belief probabilities given observed evidence."
        ),
        why_it_matters="Explains how vector RAG search scores similarity and why matrix dimensions or learning rates behave cleanly.",
        analogy="Gradient descent is walking blindfolded down a foggy hill by taking small steps opposite the steepest upward slope under your feet.",
        step_by_step=[
            "Normalize vectors before cosine similarity (`dot(u, v) / (||u|| * ||v||)`).",
            "Align inner matrix axes cleanly (`inputs [B, D] @ weights [D, H] -> [B, H]`).",
            "Check Bayes base-rate (`P(A|B)`) when evaluating rare anomaly detectors.",
        ],
        examples=[
            {
                "title": "Cosine Similarity Between Two Embedding Vectors",
                "scenario": "Measure semantic direction closeness regardless of vector length.",
                "code": "import math\ndef cosine_sim(a, b):\n    dot = sum(x*y for x, y in zip(a, b))\n    na = math.sqrt(sum(x*x for x in a)); nb = math.sqrt(sum(y*y for y in b))\n    return dot / (na * nb) if na and nb else 0.0",
                "expected": "cosine_sim([1, 2], [2, 4]) -> 1.0 (identical direction).",
            },
            {
                "title": "Single Gradient Descent Update Step",
                "scenario": "Minimize `f(w) = (w - 3)^2` using derivative `2*(w - 3)`.",
                "code": "w, lr = 0.0, 0.1\nfor _ in range(5):\n    grad = 2 * (w - 3)\n    w -= lr * grad\n# w converges monotonically toward 3.0",
                "expected": "Each `-lr * grad` update moves `w` closer to minimum `3.0`.",
            },
        ],
        exercises=[
            {"id": "aim-e1", "prompt": "Compute output shape of `(32, 768) @ (768, 128)` linear layer projection.", "hint": "Match inner `768` axis -> outer dimensions stay `(32, 128)`.", "expectedOutcome": "Batch 32 projected to 128 hidden features."},
        ],
        code={
            "python": "import math\ndot = sum(x*y for x, y in zip(v1, v2))",
        },
        complexity={"time": "O(m*k*n) matrix multiply / O(d) dot product", "space": "O(d) vector storage"},
        real_world="Embedding vector search (RAG), Transformer self-attention `Q @ K^T`, and fraud probability scoring.",
        common_mistakes=[
            "Forgetting base rates (`P(Disease)`) when interpreting a 99% accurate medical test (Base-Rate Fallacy).",
            "Mixing matrix axes without checking `(rows, cols)` shapes before projection.",
        ],
        interview_tips=["Connect Cosine Similarity directly to dot product of L2-normalized vectors used in vector databases."],
        quiz=[
            {"question": "Why is Cosine Similarity popular over raw Euclidean distance in text embedding RAG search?", "options": ["Runs in O(1)", "Measures semantic angle independently of vector norm/document length differences", "Works without floats", "Requires zero normalization"], "correctOptionIndex": 1, "explanation": "Two documents covering the same topic with different word counts stay aligned angularly cleanly."},
            {"question": "When multiplying matrices A of shape `(64, 512)` and B of shape `(512, 128)`, what is the output shape?", "options": ["(512, 512)", "(64, 128)", "(128, 64)", "Dimension mismatch error"], "correctOptionIndex": 1, "explanation": "Inner axis `512` contracts, yielding outer dimensions `(64, 128)` cleanly."},
        ],
        summary_recap="Linear projections reshape feature spaces, cosine similarity scores vector orientation, and negative gradients minimize loss.",
    ),
    _make_topic(
        topic_id="ai-nlp-computer-vision",
        title="NLP Tokenization, Word Vectors & CNN Computer Vision",
        category="Artificial Intelligence",
        difficulty="Medium",
        duration="45 mins",
        summary="Subword BPE tokenization, out-of-vocabulary handling, 2D convolution filters, pooling, and receptive fields.",
        objectives=[
            "Explain why BPE/SentencePiece subword tokenization solves OOV word explosion in LLMs",
            "Trace how 2D CNN kernels extract hierarchical edges -> textures -> objects from pixel grids",
            "Recognize spatial inductive biases of pooling layers and stride sizes",
        ],
        prerequisites=["ai-math-vectors-probability", "deep-learning-transformers"],
        definition=(
            "Natural Language Processing converts raw text into subword token IDs and dense context vectors, while Convolutional Neural Networks (CNNs) "
            "slide shared spatial filters across image channels to capture translation-invariant edges and shapes."
        ),
        why_it_matters="Explains LLM context token limits, multi-modal embeddings, and image classification engineering cleanly.",
        analogy="Tokenization breaks long unfamiliar words into Lego prefixes/roots (`un + believe + able`); a CNN filter is a magnifying stencil sliding over an image to spot vertical edges everywhere.",
        step_by_step=[
            "Split text cleanly with subword vocabularies (~32k–100k tokens) before lookup embeddings.",
            "Apply small 3x3 convolutional kernels with ReLU to detect local spatial motifs.",
            "Use MaxPooling or strided convs to compress spatial resolution while doubling channel depth.",
        ],
        examples=[
            {
                "title": "Valid 2D Convolution Output Dimension Math",
                "scenario": "Compute feature map size given input width W=32, kernel K=3, padding P=1, stride S=1.",
                "code": "def conv_out(W, K, P=0, S=1):\n    return ((W - K + 2 * P) // S) + 1\n# conv_out(32, 3, P=1, S=1) -> 32 (preserves spatial grid)",
                "expected": "Same-padding (`P=1` for `K=3`) preserves `32x32` spatial shape.",
            },
            {
                "title": "Token Count Estimation Guard Before LLM Call",
                "scenario": "Truncate huge inputs cleanly so context tokens stay inside model limits.",
                "code": "words = raw_text.split()\nsafe_tokens_est = int(len(words) * 1.35)",
                "expected": "Prevents unexpected HTTP 400 context overflow failures.",
            },
        ],
        exercises=[
            {"id": "cv-e1", "prompt": "Calculate output size of a `28x28` image passed through a `5x5` valid conv (`P=0, S=1`).", "hint": "Use `((28 - 5 + 0) // 1) + 1`.", "expectedOutcome": "Feature map size becomes `24x24` cleanly."},
        ],
        code={
            "python": "out_dim = ((W - K + 2 * P) // S) + 1",
        },
        complexity={"time": "O(K^2 * C_in * C_out * H * W) per conv layer", "space": "Weight sharing cuts parameter count sharply vs Dense MLP"},
        real_world="Document OCR layout detection, medical X-ray triage, spam/intent classification, and tokenizer budgeting.",
        common_mistakes=[
            "Flattening high-resolution RGB images straight into a giant MLP instead of using convolutional weight sharing.",
            "Confusing character length with subword token count when budgeting LLM API windows.",
        ],
        interview_tips=["State why CNN weight sharing grants translation equivariance with dramatically fewer parameters than fully connected layers."],
        quiz=[
            {"question": "Why do modern LLMs use subword tokenization (like BPE) instead of whole-word vocabularies?", "options": ["Eliminates GPUs", "Handles rare/unseen words by decomposing them into known subword pieces without OOV `<unk>` loss", "Compresses integers to 1 bit", "Requires zero training"], "correctOptionIndex": 1, "explanation": "Subword tokens balance compact vocabulary size (~50k) with zero unknown-word failures."},
            {"question": "Why does a 2D Convolution layer use far fewer weights than an MLP on images?", "options": ["Ignores RGB channels", "The same small kernel slides across all `(x, y)` locations (weight sharing)", "Skips activation functions", "Uses 1D arrays only"], "correctOptionIndex": 1, "explanation": "Sharing one local filter spatially cuts parameter explosion dramatically."},
        ],
        summary_recap="Subword tokenization feeds dense sequence models cleanly; shared 2D conv kernels extract spatial features efficiently.",
    ),
    _make_topic(
        topic_id="ai-agents-tool-use",
        title="AI Agents: Tool Calling, Orchestration Loops & Guardrails",
        category="Artificial Intelligence",
        difficulty="Medium",
        duration="40 mins",
        summary="Think -> Tool Call -> Observation loop, JSON schema validation, iteration caps, and deterministic fallbacks.",
        objectives=[
            "Architect bounded tool-using agent loops with explicit max-step termination guards",
            "Validate strict JSON tool arguments via Pydantic before running side effects",
            "Design clean read/write permission boundaries and deterministic fallback responses",
        ],
        prerequisites=["genai-rag-systems", "fastapi-backend-design"],
        definition=(
            "An AI Agent wraps an LLM inside a structured control loop: inspect state -> select an authorized typed tool or final answer -> "
            "execute sandboxed tool -> observe real output -> repeat safely up to a hard step/budget limit."
        ),
        why_it_matters="Production AI systems require strict schema validation, step caps, and non-hallucinated tool execution rather than naive open prompts.",
        analogy="Like an engineer following an operations runbook: consult the diagnostic manual (tool), inspect real server output (observation), and stop cleanly after a fixed retry budget.",
        step_by_step=[
            "Expose tools strictly with typed Pydantic schemas + allowlisted safe actions.",
            "Enforce a hard `max_steps` loop counter AND timeout per external API call.",
            "Validate tool output explicitly and NEVER claim an action ran unless tool execution succeeded.",
        ],
        examples=[
            {
                "title": "Bounded ReAct-Style Agent Loop",
                "scenario": "Cap iterations cleanly so malformed model outputs never spin infinitely.",
                "code": "for step in range(MAX_STEPS):\n    decision = call_model_json(state)\n    if decision['type'] == 'final':\n        return decision['answer']\n    obs = run_validated_tool(decision['tool'], decision['args'])\n    state.append(obs)\nraise TimeoutError('Agent exceeded MAX_STEPS budget')",
                "expected": "Deterministic termination guaranteed regardless of LLM drift.",
            },
            {
                "title": "Pydantic Tool Input Guard",
                "scenario": "Reject unexpected fields or unallowlisted actions cleanly before execution.",
                "code": "from pydantic import BaseModel, Field\nclass SqlLookupArgs(BaseModel):\n    topic_id: str = Field(..., min_length=2, max_length=64)",
                "expected": "Prevents injection or malformed tool payloads before DB calls run.",
            },
        ],
        exercises=[
            {"id": "agt-e1", "prompt": "What three safeguards prevent runaway cost or unsafe writes in tool-calling agents?", "hint": "Max step budget, typed schema validation (`allowlist`), and human confirmation on state-changing writes.", "expectedOutcome": "Bounded, auditable agent architecture."},
        ],
        code={
            "python": "MAX_AGENT_STEPS = 5\n# Validate -> Execute -> Observe -> Stop cleanly",
        },
        complexity={"time": "O(steps * tool_latency)", "space": "O(steps) bounded context transcript"},
        real_world="Automated triage bots, code-test repair runners, SQL analyst copilots, and structured extraction workflows.",
        common_mistakes=[
            "Writing `while True:` agent loops without max-step caps or token budgets.",
            "Executing raw unsanitized strings emitted by an LLM directly in shell/SQL.",
        ],
        interview_tips=["Emphasize determinism: keep control-flow orchestration in Python code and treat LLM output strictly as untrusted structured input."],
        quiz=[
            {"question": "Why should production AI agent loops enforce a strict `max_steps` limit and Pydantic validation?", "options": ["Speeds up CSS", "Prevents infinite token spend loops and blocks malformed/unsafe tool arguments", "Disables JSON parsing", "Removes logging"], "correctOptionIndex": 1, "explanation": "Unbounded loops burn quota on repeated errors; schema validation stops unsafe parameters before execution."},
            {"question": "If an external LLM API returns HTTP 503 during a workflow, what must the system report?", "options": ["Fabricate an AI success response", "Use explicit fallback handling cleanly and surface accurate status without faking LLM generation", "Crash the entire server", "Retry forever with 0ms delay"], "correctOptionIndex": 1, "explanation": "Honest status reporting preserves user trust and avoids silent phantom failures."},
        ],
        summary_recap="Bound iterations with max-step budgets, enforce Pydantic tool schemas, and treat LLM outputs as untrusted inputs.",
    ),

    # ---- Track 3: Git, Linux CLI, Docker & CI/CD (devops-containers-cicd) ----
    _make_topic(
        topic_id="devops-git-workflows",
        title="Git Internals, Branching, Merge vs Rebase & Recovery",
        category="Development and Deployment",
        difficulty="Easy",
        duration="35 mins",
        summary="Commits as content snapshots, feature branching, clean `merge` vs linear `rebase`, and safe reflog recovery.",
        objectives=[
            "Understand commits as DAG snapshots rather than diffs",
            "Choose `git merge` (shared main) vs `git rebase` (clean local feature) without rewriting shared history",
            "Inspect changes safely (`git status`, `git diff`, `git log --oneline`) before destructive resets",
        ],
        prerequisites=[],
        definition=(
            "Git stores content-addressed immutable snapshots linked by parent SHA-1 hashes. Branches are lightweight movable pointers; "
            "`merge` preserves full branch topology while `rebase` replays local commits cleanly onto an updated base."
        ),
        why_it_matters="Clean PR hygiene, conflict resolution, and avoiding accidental work loss are everyday expectations on engineering teams.",
        analogy="A branching notebook where each entry is a full photocopied page stamped with a hash of its predecessor.",
        step_by_step=[
            "Always run `git status` and inspect diffs cleanly before staging commits.",
            "Pull upstream updates onto feature branches cleanly; NEVER force-push rewritten history onto shared `main`.",
            "Resolve merge conflicts file-by-file, verifying tests pass cleanly afterward.",
        ],
        examples=[
            {
                "title": "Safe Feature Branch Sync",
                "scenario": "Update your local feature branch cleanly with upstream commits.",
                "code": "git fetch origin\ngit switch feature/sql-lab\ngit rebase origin/main  # local unpublished branch only",
                "expected": "Linear commit history with zero redundant merge noise.",
            },
            {
                "title": "Check Line-Ending & Whitespace Cleanliness",
                "scenario": "Catch trailing whitespace before opening a PR.",
                "code": "git diff --check",
                "expected": "Exits 0 when diffs contain no whitespace errors.",
            },
        ],
        exercises=[
            {"id": "git-e1", "prompt": "Why should you NEVER run `git push --force` on shared `main` after `git rebase`?", "hint": "Rebasing generates brand-new commit SHAs, desynchronizing every teammate's clone.", "expectedOutcome": "Rebase only unpushed local branches; merge shared branches."},
        ],
        code={
            "bash": "git status -sb\ngit diff --stat\ngit log --oneline -n 5",
        },
        complexity={"time": "O(1) branch switch pointer move", "space": "Compressed delta packfiles"},
        real_world="Collaborative PR review, bisecting regressions (`git bisect`), and automated CI checks on pull requests.",
        common_mistakes=[
            "Running `git reset --hard` or `git checkout .` blindly and destroying hours of uncommitted work.",
            "Committing `.env` secret keys or large `node_modules/` directories into Git history.",
        ],
        interview_tips=["Distinguish `git fetch` (safe read update of remote tracking refs) vs `git pull` (`fetch` + auto merge/rebase)."],
        quiz=[
            {"question": "What does `git fetch` do compared to `git pull`?", "options": ["Deletes local branches", "`fetch` safely downloads remote metadata without altering working tree files; `pull` merges/rebases immediately", "Pushes local commits", "Formats code"], "correctOptionIndex": 1, "explanation": "`git fetch` updates remote-tracking refs safely so you inspect changes before integrating."},
            {"question": "Why must `.env` files containing database URIs and API secrets be in `.gitignore`?", "options": ["Slows Vite down", "Committed secrets stay permanently in Git history even after a later deletion commit", "Git cannot read `.env` text", "Breaks HTTPS"], "correctOptionIndex": 1, "explanation": "Every historical Git commit retains past blobs cleanly until rewritten/rotated."},
        ],
        summary_recap="Keep secrets out of Git, respect shared branch immutability, and verify diffs cleanly before commits.",
    ),
    _make_topic(
        topic_id="devops-linux-cli",
        title="Linux CLI: Processes, File Permissions, Logs & Networking",
        category="Development and Deployment",
        difficulty="Medium",
        duration="35 mins",
        summary="POSIX permissions (`rwx` / `chmod`), piping logs (`grep`/`tail`/`awk`), port debugging (`ss`/`lsof`), and process signals (`SIGTERM`).",
        objectives=[
            "Read and fix POSIX file/directory permission bits cleanly (`chmod 755`, `chmod 600`)",
            "Diagnose stuck servers, port collisions, and error traces via Linux CLI tools",
            "Distinguish graceful `SIGTERM` shutdown from immediate `SIGKILL` (`kill -9`)",
        ],
        prerequisites=["devops-git-workflows"],
        definition=(
            "Production backends almost universally deploy on Linux containers/VMs. Fluency with file ownership (`rwx` user/group/other), "
            "process inspection (`ps`, `top`), socket bindings (`ss -tulpn`), and log filtering speeds up live production debugging cleanly."
        ),
        why_it_matters="Essential for deploying FastAPI/Node apps to Render/Docker/VMs and debugging EACCES or port-in-use errors.",
        analogy="An aircraft cockpit instrument panel showing live engine temperatures, open communication ports, and access locks directly.",
        step_by_step=[
            "Check active listening sockets first when debugging 'Address already in use' or connection refused.",
            "Inspect trailing server logs (`journalctl` / stdout) cleanly for startup tracebacks.",
            "Send `SIGTERM` first so servers run graceful shutdown hooks (`close_database()`) cleanly.",
        ],
        examples=[
            {
                "title": "Diagnose Port Binding & Health Endpoint",
                "scenario": "Confirm Uvicorn listens on expected port and responds HTTP 200.",
                "code": "ss -tulpn | grep 5000\ncurl -fsS http://127.0.0.1:5000/api/health",
                "expected": "Prints socket listener and JSON health status cleanly.",
            },
            {
                "title": "Protect Private SSH Key Permissions",
                "scenario": "Restrict key readability strictly to owner only.",
                "code": "chmod 600 ~/.ssh/id_ed25519",
                "expected": "Owner read/write (`6`), zero group/world access (`00`).",
            },
        ],
        exercises=[
            {"id": "lin-e1", "prompt": "What do the 3 octal digits in `chmod 755 run.sh` grant?", "hint": "4=read, 2=write, 1=execute across User (7=rwx), Group (5=r-x), Other (5=r-x).", "expectedOutcome": "Owner full control; group/others can read and execute."},
        ],
        code={
            "bash": "ps aux | grep uvicorn\nss -tulpn | grep :5000",
        },
        complexity={"time": "O(n log lines) stream filter", "space": "O(1) Unix pipe streaming"},
        real_world="Render/AWS server troubleshooting, Docker entrypoint scripts, and cron/systemd jobs.",
        common_mistakes=[
            "Running `chmod 777` wildly in production, exposing sensitive files to every local account.",
            "Killing DB-connected workers with `SIGKILL` (`-9`) before trying `SIGTERM`, risking torn locks/buffers.",
        ],
        interview_tips=["Explain Unix pipes (`|`) streaming line-by-line rather than loading multi-GB logs into RAM."],
        quiz=[
            {"question": "Why should you send `SIGTERM` before `SIGKILL` (`kill -9`) when stopping a backend API server?", "options": ["Faster CPU clock", "`SIGTERM` lets the app run graceful cleanup (closing DB pools & inflight requests); `SIGKILL` terminates abruptly", "`SIGKILL` deletes code", "Only `SIGTERM` works on root"], "correctOptionIndex": 1, "explanation": "Graceful shutdown prevents dropped active client connections cleanly."},
            {"question": "What permissions does `chmod 600 secret.pem` enforce?", "options": ["World readable/writable", "Owner read/write only; zero group or other permissions", "Executable by everyone", "Read-only for everyone"], "correctOptionIndex": 1, "explanation": "`6 = 4(read)+2(write)` for owner, `0` for group and others."},
        ],
        summary_recap="Use streaming pipes to inspect logs, tight `chmod` permissions for secrets, and `SIGTERM` for graceful stops.",
    ),
    _make_topic(
        topic_id="devops-docker-cicd",
        title="Docker Containers, Multi-Stage Builds & CI/CD Pipelines",
        category="Development and Deployment",
        difficulty="Medium",
        duration="40 mins",
        summary="Images vs containers, layer caching order, non-root users, env-var injection, and automated Test -> Build -> Deploy CI/CD.",
        objectives=[
            "Order Dockerfile `COPY requirements.txt` -> `RUN pip install` -> `COPY .` to maximize layer cache speed",
            "Keep API keys out of Docker images by injecting them strictly at container runtime (`ENV` / secrets)",
            "Design clean CI/CD gates running Lint, Unit Tests, and Production Build BEFORE deployment",
        ],
        prerequisites=["devops-linux-cli", "fastapi-backend-design"],
        definition=(
            "Docker packages an application + exact runtime dependencies into portable layered images without full VM OS overhead. "
            "CI/CD automates automated build & test validation on every commit before staging/production rollout."
        ),
        why_it_matters="Eliminates 'works on my machine' deployment surprises across Render, Cloud Run, Kubernetes, and Vercel.",
        analogy="Shipping freight inside standardized intermodal containers: cranes (servers) run any container uniformly regardless of fragile internal cargo.",
        step_by_step=[
            "Copy lockfiles/requirements BEFORE app source code so dependency layers stay cached across edits.",
            "Include `.dockerignore` (`node_modules`, `.venv`, `.env`, `.git`) to avoid bloating image layers or leaking secrets.",
            "Gate CD deploys cleanly on passing pytest + `vite build` + health probe checks.",
        ],
        examples=[
            {
                "title": "Cache-Friendly FastAPI Dockerfile Layout",
                "scenario": "Avoid reinstalling pip packages every time a route Python file changes.",
                "code": "FROM python:3.11-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nCMD [\"uvicorn\", \"main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"10000\"]",
                "expected": "Rebuilds only final code layer (~1s) unless `requirements.txt` changes.",
            },
            {
                "title": "CI/CD Pipeline Gate Order",
                "scenario": "Block broken builds cleanly before reaching staging.",
                "code": "Step 1: Lint & Diff Check -> Step 2: Automated Test Suite (test DB) -> Step 3: Production Build -> Step 4: Deploy & Health Probe",
                "expected": "Failed tests halt rollout automatically before affecting live users.",
            },
        ],
        exercises=[
            {"id": "dck-e1", "prompt": "What breaks cache efficiency if you put `COPY . .` BEFORE `RUN pip install -r requirements.txt`?", "hint": "Any 1-line edit anywhere in `src/` invalidates the heavy `pip install` layer below it!", "expectedOutcome": "Copy dependency manifests first, application source last."},
        ],
        code={
            "yaml": "jobs:\n  verify:\n    steps:\n      - run: pytest\n      - run: npm --prefix frontend run build",
        },
        complexity={"time": "Seconds per incremental cached layer rebuild", "space": "Slim images ~150MB vs GB VM disks"},
        real_world="Render Web Services, Vercel CI previews, GitHub Actions test pipelines, and Kubernetes clusters.",
        common_mistakes=[
            "Baking `.env` or secret tokens inside Dockerfile `ENV` / `COPY`, leaking secrets to anyone pulling the image.",
            "Running production containers as `root` or omitting `node_modules` / `.venv` from `.dockerignore`.",
        ],
        interview_tips=["Explain container isolation (Linux namespaces + cgroups) vs Hardware Virtual Machines cleanly."],
        quiz=[
            {"question": "Why should `COPY package.json .` + `RUN npm ci` come BEFORE `COPY . .` in a Dockerfile?", "options": ["Reduces RAM allocation", "Maximizes Docker layer cache reuse so code edits skip slow dependency reinstalls", "Prevents HTTPS errors", "Creates smaller JSX output"], "correctOptionIndex": 1, "explanation": "Docker invalidates all layers after the first changed instruction; keeping stable manifests higher preserves cache cleanly."},
            {"question": "Where should secrets like `JWT_SECRET` and `MONGO_URI` be supplied to containers?", "options": ["Hardcoded inside `Dockerfile`", "Injected securely at runtime via platform environment/secret stores", "Committed to Git `config.json`", "Inside `index.html`"], "correctOptionIndex": 1, "explanation": "Runtime secret injection keeps immutable container images shareable and secret-free cleanly."},
        ],
        summary_recap="Order layers for cache efficiency, exclude `.env` via `.dockerignore`, and gate deploys on automated tests + health probes.",
    ),
]
