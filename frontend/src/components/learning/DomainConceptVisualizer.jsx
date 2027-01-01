import React, { useState, Suspense, lazy } from "react";
import { ArrowRight, CheckCircle2, Layers, Box } from "lucide-react";

const NeuralNet3DPreview = lazy(() => import("./NeuralNet3DPreview"));

const SCENARIOS = {
  rag: {
    label: "RAG & LLM Pipeline Trace",
    nodes: ["Docs", "Chunks", "Embeddings", "Top-K Vector Search", "Prompt Context", "Grounded Answer"],
    steps: [
      {
        title: "Chunk Source Documents & Generate Embeddings",
        what: "Raw PDFs/notes are split into overlapping 400-token chunks and mapped into dense vectors.",
        why: "Fixed-size chunks fit model context limits cleanly and preserve semantic meaning.",
        expected: "3 vector entries indexed with source document IDs.",
        mistake: "Indexing huge multi-page chunks dilutes vector similarity matching.",
        activeNode: 2,
        stateCards: [
          { k: "Chunk #1", v: "Binary Search halves range in O(log n)", highlight: true },
          { k: "Vector Dim", v: "[0.81, -0.24, 0.43, ...]", highlight: true },
        ],
      },
      {
        title: "Retrieve Top-K Matches & Assemble Context",
        what: "User query vector matches top-2 relevant chunks via cosine similarity before prompt assembly.",
        why: "Grounding the prompt on verified corpus passages prevents hallucinations.",
        expected: "Retrieved Chunk #1 (score 0.92) + Citation ID attached.",
        mistake: "Generating an answer without returning retrieved source citations.",
        activeNode: 4,
        stateCards: [
          { k: "Query", v: "Why is Binary Search O(log n)?", highlight: false },
          { k: "Top Match", v: "Score 0.92 · algorithms.md", highlight: true },
        ],
      },
      {
        title: "Generate Grounded Output + Citations",
        what: "Model synthesizes explanation strictly using retrieved context and surfaces source badge.",
        why: "Students verify facts directly from primary curriculum knowledge.",
        expected: "Grounded explanation + [Source: algorithms.md].",
        mistake: "Allowing ungrounded guesses when similarity falls below threshold.",
        activeNode: 5,
        stateCards: [
          { k: "Output Status", v: "Grounded + Verified Citation", highlight: true },
          { k: "Hallucination Guard", v: "Passed (evidence score 0.92)", highlight: true },
        ],
      },
    ],
  },
  ml: {
    label: "Machine Learning Train -> Predict -> Evaluate",
    nodes: ["Raw Dataset", "Feature Scaling", "Train Split (80%)", "Model Fit", "Prediction", "Confusion Matrix"],
    steps: [
      {
        title: "Feature Selection & Preprocessing",
        what: "Extracts numeric placement features (CGPA, solved count, mock score) and normalizes scale.",
        why: "Unscaled features skew gradient descent and distance-based classifiers.",
        expected: "Zero-mean / unit-variance feature matrix X.",
        mistake: "Fitting scaler on test data before train/test split causes data leakage!",
        activeNode: 1,
        stateCards: [
          { k: "Feature Vector", v: "[CGPA: 0.85, Solved: 0.91]", highlight: true },
          { k: "Data Leakage", v: "Prevented (train-only fit)", highlight: true },
        ],
      },
      {
        title: "Model Prediction & Confusion Matrix",
        what: "Evaluates unseen 20% test split -> TP: 18, FP: 2, FN: 1, TN: 19.",
        why: "Accuracy alone misleads imbalanced datasets; precision & recall expose false errors.",
        expected: "Precision = 90%, Recall = 94.7%.",
        mistake: "Evaluating accuracy solely on the training set instead of holdout validation.",
        activeNode: 5,
        stateCards: [
          { k: "True Pos / Neg", v: "TP: 18 | TN: 19", highlight: true },
          { k: "False Errors", v: "FP: 2 | FN: 1", highlight: false },
        ],
      },
    ],
  },
  dl: {
    label: "Neural Network Forward & Backpropagation",
    nodes: ["Input x", "Linear Weights (W·x + b)", "ReLU Activation", "Loss (MSE / CE)", "Backprop dL/dW", "Weight Update"],
    steps: [
      {
        title: "Forward Pass & ReLU Non-Linearity",
        what: "Computes weighted sum z = 0.6(2.0) + 0.4(1.0) = 1.6 -> ReLU(1.6) = 1.6 -> Prediction 0.83.",
        why: "Without non-linear activations, stacked layers collapse into a single linear equation.",
        expected: "Predicted probability y_hat = 0.83 vs target y = 1.0.",
        mistake: "Initializing all weights to zero makes every neuron learn identical gradients.",
        activeNode: 2,
        stateCards: [
          { k: "Hidden Output", v: "ReLU(1.60) = 1.60", highlight: true },
          { k: "Prediction y_hat", v: "0.83 (Target: 1.00)", highlight: false },
        ],
      },
      {
        title: "Compute Loss & Backpropagate Gradients",
        what: "Loss = 0.029; chain rule computes dL/dW to nudge weights W <- W - lr * grad.",
        why: "Gradient descent systematically reduces prediction error across training epochs.",
        expected: "Updated weights move next prediction closer to 1.00.",
        mistake: "Setting learning rate too high overshoots the loss minimum.",
        activeNode: 5,
        stateCards: [
          { k: "Loss Delta", v: "0.029 -> decreasing", highlight: true },
          { k: "Optimizer Step", v: "W updated (-lr * dL/dW)", highlight: true },
        ],
      },
    ],
  },
  web: {
    label: "Full-Stack Web Request -> API -> DB -> UI State",
    nodes: ["Browser Action", "HTTP Request + JWT", "FastAPI Router", "MongoDB Query", "JSON Response", "React Re-Render"],
    steps: [
      {
        title: "Client Triggers Authenticated API Request",
        what: "Frontend submits GET /api/dashboard with Bearer JWT header.",
        why: "Stateless JWT verifies identity before any user-scoped database query runs.",
        expected: "200 OK JSON payload returned strictly for authenticated user_id.",
        mistake: "Storing authorization role checks only in React state instead of FastAPI dependencies.",
        activeNode: 2,
        stateCards: [
          { k: "HTTP Request", v: "GET /api/learning/paths", highlight: true },
          { k: "Auth Guard", v: "JWT Validated (User Scoped)", highlight: true },
        ],
      },
      {
        title: "Database Query -> State Update -> DOM Render",
        what: "Service returns structured JSON -> React updates state -> UI components re-render progress bars.",
        why: "Declarative React state syncs UI directly from single source of truth backend state.",
        expected: "Updated completion badge displayed immediately without page reload.",
        mistake: "Mutating React arrays directly in place prevents re-rendering.",
        activeNode: 5,
        stateCards: [
          { k: "Response", v: "200 OK · JSON Payload", highlight: true },
          { k: "UI State", v: "Re-rendered Cleanly", highlight: true },
        ],
      },
    ],
  },
  net: {
    label: "Networking Request Lifecycle (DNS -> TCP -> HTTP)",
    nodes: ["Browser URL", "DNS Lookup", "TCP + TLS Handshake", "HTTP Request", "App Server", "HTTP Response"],
    steps: [
      {
        title: "DNS Resolution & TLS Handshake",
        what: "Resolves domain hostname -> server IP address, then establishes encrypted TLS session.",
        why: "TLS protects credentials and session tokens in transit against eavesdropping.",
        expected: "Verified HTTPS socket ready for application data.",
        mistake: "Confusing HTTP stateless requests with underlying stateful TCP connections.",
        activeNode: 2,
        stateCards: [
          { k: "DNS Record", v: "A -> 203.0.113.42", highlight: true },
          { k: "Cipher", v: "TLS 1.3 Verified", highlight: true },
        ],
      },
      {
        title: "Request Dispatch & Status Response",
        what: "Sends HTTP headers/method -> server responds with status 200 & JSON/HTML body.",
        why: "Standard status codes (2xx, 4xx, 5xx) let clients handle retries and auth cleanly.",
        expected: "HTTP/1.1 200 OK payload delivered.",
        mistake: "Returning HTTP 200 OK for server validation errors instead of 400/422.",
        activeNode: 5,
        stateCards: [
          { k: "Status Code", v: "200 OK", highlight: true },
          { k: "Content-Type", v: "application/json", highlight: false },
        ],
      },
    ],
  },
  os: {
    label: "OS Process Scheduling & Virtual Memory Paging",
    nodes: ["Ready Queue", "Scheduler Dispatch", "CPU Execution", "Page Table Lookup", "Context Switch"],
    steps: [
      {
        title: "Round-Robin Time Quantum & Ready Queue",
        what: "Process P1 enters CPU for quantum Q = 4ms while P2 waits cleanly in Ready Queue.",
        why: "Time slicing keeps interactive applications responsive across concurrent processes.",
        expected: "No single CPU-bound task starves UI threads.",
        mistake: "Confusing thread shared heap memory with isolated process address spaces.",
        activeNode: 2,
        stateCards: [
          { k: "Running", v: "PID 104 (Quantum 4ms)", highlight: true },
          { k: "Ready Queue", v: "[PID 108, PID 112]", highlight: false },
        ],
      },
      {
        title: "Virtual -> Physical Page Translation & Context Switch",
        what: "MMU maps Virtual Page #3 -> Physical Frame #7; kernel saves PCB registers before switching to P2.",
        why: "Paging isolates process memory safely even without contiguous physical RAM.",
        expected: "P2 resumes cleanly without memory corruption.",
        mistake: "Acquiring two locks in opposite order across processes causes Deadlock.",
        activeNode: 4,
        stateCards: [
          { k: "MMU Map", v: "VP #3 -> PF #7 (Valid)", highlight: true },
          { k: "PCB State", v: "Saved & Switched", highlight: true },
        ],
      },
    ],
  },
  dbms: {
    label: "DBMS B+ Tree Index Lookup & Acid Integrity",
    nodes: ["Query Predicate", "B+ Tree Root", "Internal Key Range", "Leaf Node Pointer", "Direct Disk Row"],
    steps: [
      {
        title: "Traverse B+ Tree Index Instead of Full Table Scan",
        what: "Compares search key `id = 42` at root (splits <=50 left) down to leaf node in 3 page hops.",
        why: "Balanced tree fanout keeps million-row lookups in ~3–4 hops O(log n) vs O(n) sequential scan.",
        expected: "Direct row pointer located without scanning unrelated pages.",
        mistake: "Wrapping an indexed column in a function (`WHERE LOWER(email) = ...`) bypasses standard B-Tree indexes!",
        activeNode: 3,
        stateCards: [
          { k: "Root Compare", v: "42 <= 50 -> Left Subtree", highlight: true },
          { k: "Pages Read", v: "3 vs 10,000 Full Scan", highlight: true },
        ],
      },
      {
        title: "Fetch Target Tuple & Verify Transaction Consistency",
        what: "Reads exact tuple from heap page under ACID isolation rules.",
        why: "Maintains primary key uniqueness and consistent concurrent reads.",
        expected: "Exact record returned cleanly.",
        mistake: "Over-indexing every column slows down INSERT/UPDATE write throughput.",
        activeNode: 4,
        stateCards: [
          { k: "Row Pointer", v: "Page #18 · Slot 4", highlight: true },
          { k: "Complexity", v: "O(log n) Index Seek", highlight: true },
        ],
      },
    ],
  },
  code: {
    label: "Program Execution: Variables -> Control Flow -> Stack Frame",
    nodes: ["Input Bindings", "Loop / Branch Check", "Stack Frame State", "Return Value"],
    steps: [
      {
        title: "Bind Input Parameters in Local Scope",
        what: "Function initializes parameters and accumulators in its isolated stack frame.",
        why: "Lexical scoping keeps helper mutations from leaking unexpectedly outside the function.",
        expected: "Deterministic initial variable bindings.",
        mistake: "Using mutable default arguments in Python (`def f(arr=[])`) shares state across calls!",
        activeNode: 0,
        stateCards: [
          { k: "Local Frame", v: "items = [3, 7, 2] · acc = 0", highlight: true },
          { k: "Scope", v: "Isolated Call Stack", highlight: false },
        ],
      },
      {
        title: "Iterate & Produce Verified Return Output",
        what: "Evaluates loop invariant item-by-item and returns pure computed value.",
        why: "Explicit invariants guarantee termination and clear edge-case behavior.",
        expected: "Clean return value ready for unit test assertion.",
        mistake: "Returning prematurely inside the first loop iteration instead of after accumulation.",
        activeNode: 3,
        stateCards: [
          { k: "Trace Result", v: "acc = 12 (3 iterations)", highlight: true },
          { k: "Edge Safe", v: "Empty list -> 0", highlight: true },
        ],
      },
    ],
  },
  cpp_memory: {
    label: "C/C++ Stack vs Heap Ownership & RAII Lifecycle",
    nodes: ["Stack Pointer (unique_ptr)", "Heap Allocation", "Scope Operations", "Automatic Destructor Free"],
    steps: [
      {
        title: "Bind Heap Address to Stack RAII Owner",
        what: "`auto ptr = std::make_unique<int>(95)` allocates 95 on Heap while tying ownership to stack variable `ptr`.",
        why: "Zero-overhead ownership guarantees deterministic deallocation even across early returns.",
        expected: "Unique single-owner pointer initialized safely.",
        mistake: "Returning `&local_stack_var` creates a dangling pointer once the stack frame unwinds.",
        activeNode: 1,
        stateCards: [
          { k: "Stack Owner", v: "ptr (0x7FFE...A0) -> owns Heap", highlight: true },
          { k: "Heap Value", v: "int(95) @ 0x55A0...10", highlight: true },
        ],
      },
      {
        title: "Scope Exit Automatically Invokes Destructor",
        what: "When control leaves scope, `~unique_ptr()` frees Heap address `0x55A0...10` deterministically.",
        why: "Eliminates heap memory leaks without manual `delete` bookkeeping.",
        expected: "0 leaked bytes cleanly.",
        mistake: "Copying raw aliases of heap pointers and double-freeing them manually.",
        activeNode: 3,
        stateCards: [
          { k: "Cleanup Status", v: "Freed deterministically at }", highlight: true },
          { k: "Leak Count", v: "0 bytes leaked", highlight: true },
        ],
      },
    ],
  },
  agent_loop: {
    label: "AI Agent Bounded Control Loop (Schema -> Execute -> Guard)",
    nodes: ["User Goal + State", "Structured Intent", "Pydantic Tool Validate", "Sandboxed Execution", "Step Budget / Output"],
    steps: [
      {
        title: "Validate Typed Tool Arguments Before Execution",
        what: "Pydantic schema verifies `tool_name` belongs to an explicit allowlist and bounds input lengths.",
        why: "Untrusted LLM outputs must never execute raw shell or arbitrary SQL commands.",
        expected: "Only validated read/sandbox actions proceed.",
        mistake: "Running an unbounded `while True:` loop with unvalidated tool strings.",
        activeNode: 2,
        stateCards: [
          { k: "Validation", v: "Allowed Tool + Schema Passed", highlight: true },
          { k: "Iteration", v: "Step 1 of MAX_STEPS (5)", highlight: false },
        ],
      },
      {
        title: "Observe Tool Result & Return Grounded Answer",
        what: "Loop inspects real tool output (or honest API status fallback) and exits cleanly under budget.",
        why: "Honest observations ensure results trace strictly to verified executions.",
        expected: "Deterministic response grounded in real tool telemetry.",
        mistake: "Silently returning mocked success when an external provider returns HTTP 503.",
        activeNode: 4,
        stateCards: [
          { k: "Guardrail", v: "Bounded Steps + Explicit Fallback", highlight: true },
          { k: "Citation Integrity", v: "Real Observation Attached", highlight: true },
        ],
      },
    ],
  },
  devops_cicd: {
    label: "Git -> Docker Layer Cache -> CI/CD Staging Pipeline",
    nodes: ["Feature Commit", "Unit & Build Gates", "Cached Container Build", "Runtime Env Inject", "Health Probe Live"],
    steps: [
      {
        title: "Automated CI Test & Production Build Gate",
        what: "Pull request triggers `pytest --noconftest` (test DB) + `vite build` + `git diff --check`.",
        why: "Catching regressions before image packaging keeps broken builds out of staging.",
        expected: "Green build & zero failing assertions before deploy step runs.",
        mistake: "Committing `.env` secrets or bypassing test gates under deadline pressure.",
        activeNode: 1,
        stateCards: [
          { k: "CI Tests", v: "18 Passed · Vite Build Clean", highlight: true },
          { k: "Secrets Guard", v: "Zero `.env` secrets in Git", highlight: true },
        ],
      },
      {
        title: "Container Build & Health Check Rollout",
        what: "Builds cached layers (`COPY requirements.txt` before `COPY .`), injects runtime secrets, and probes `/api/health`.",
        why: "Health-checked zero-downtime routing prevents swapping live traffic to crashed containers.",
        expected: "HTTP 200 `/api/health` + verified database ping.",
        mistake: "Hardcoding localhost ports or ignoring failing startup DB health checks.",
        activeNode: 4,
        stateCards: [
          { k: "Health Probe", v: "GET /api/health -> 200 OK", highlight: true },
          { k: "Runtime Env", v: "Injected Safely Out-of-Image", highlight: true },
        ],
      },
    ],
  },
};

export function resolveDomainScenarioKey(topicId = "", category = "", title = "") {
  const txt = `${topicId} ${category} ${title}`.toLowerCase();
  if (txt.includes("c-cpp") || txt.includes("pointer") || txt.includes("raii") || txt.includes("stl")) return "cpp_memory";
  if (txt.includes("agent") || txt.includes("tool")) return "agent_loop";
  if (txt.includes("devops") || txt.includes("git") || txt.includes("linux") || txt.includes("ci/cd") || txt.includes("docker")) return "devops_cicd";
  if (txt.includes("ai-math") || txt.includes("vector") || txt.includes("probability")) return "ml";
  if (txt.includes("vision") || txt.includes("nlp") || txt.includes("token")) return "dl";
  if (txt.includes("rag") || txt.includes("llm") || txt.includes("nlp") || txt.includes("genai")) return "rag";
  if (txt.includes("deep") || txt.includes("neural") || txt.includes("cnn") || txt.includes("rnn") || txt.includes("transformer")) return "dl";
  if (txt.includes("machine") || txt.includes("regression") || txt.includes("classification") || txt.includes("statistic") || txt.includes("ml")) return "ml";
  if (txt.includes("network") || txt.includes("dns") || txt.includes("tcp") || txt.includes("http")) return "net";
  if (txt.includes("operating") || txt.includes("process") || txt.includes("thread") || txt.includes("paging") || txt.includes("os") || txt.includes("deadlock")) return "os";
  if (txt.includes("dbms") || txt.includes("index") || txt.includes("normal") || txt.includes("nosql") || txt.includes("mongo") || txt.includes("acid")) return "dbms";
  if (txt.includes("react") || txt.includes("html") || txt.includes("css") || txt.includes("node") || txt.includes("express") || txt.includes("rest") || txt.includes("fastapi") || txt.includes("web") || txt.includes("full stack") || txt.includes("docker")) return "web";
  return "code";
}

export function getDomainVisualScenario(topicId = "", category = "", title = "") {
  const key = resolveDomainScenarioKey(topicId, category, title);
  return { key, ...(SCENARIOS[key] || SCENARIOS.code) };
}

function MLDecisionVisual({ activeNode = 1 }) {
  const isEvalStage = activeNode >= 4;
  return (
    <div className="p-3.5 rounded-2xl border border-border bg-surface space-y-2" data-testid="ml-visual-stage">
      <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-text-muted">
        <span>2D Feature Space &amp; Decision Boundary</span>
        <span className="text-primary-600 dark:text-primary-400 font-bold">
          {isEvalStage ? "Holdout Accuracy: 92.5%" : "Train Scaling & Fit"}
        </span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
        <svg viewBox="0 0 120 70" className="w-full h-28 rounded-xl bg-bg-base border border-border p-1" role="img" aria-label="ML decision boundary scatter plot">
          <line x1="12" y1="62" x2="112" y2="62" stroke="var(--border-strong)" strokeWidth="0.8" />
          <line x1="12" y1="8" x2="12" y2="62" stroke="var(--border-strong)" strokeWidth="0.8" />
          <line x1="18" y1="58" x2="108" y2="12" stroke="var(--primary-500)" strokeWidth="1.4" strokeDasharray={isEvalStage ? undefined : "3,2"} />
          {[[26, 20], [34, 28], [48, 16], [58, 22]].map(([cx, cy], i) => (
            <circle key={`a-${i}`} cx={cx} cy={cy} r="2.6" fill="#0F766E" />
          ))}
          {[[72, 48], [86, 40], [96, 52], [66, 54]].map(([cx, cy], i) => (
            <rect key={`b-${i}`} x={cx - 2.3} y={cy - 2.3} width="4.6" height="4.6" rx="1" fill="#C83E21" />
          ))}
        </svg>
        <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px]">
          <div className={`p-2 rounded-lg border ${isEvalStage ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-700 dark:text-emerald-300" : "bg-surface-2 border-border text-text-secondary"}`}>
            <div className="text-[9px] uppercase opacity-80">True Pos (TP)</div>
            <div className="font-bold">18 Predicted +</div>
          </div>
          <div className="p-2 rounded-lg border bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-300">
            <div className="text-[9px] uppercase opacity-80">False Pos (FP)</div>
            <div className="font-bold">2</div>
          </div>
          <div className="p-2 rounded-lg border bg-amber-500/10 border-amber-500/30 text-amber-700 dark:text-amber-300">
            <div className="text-[9px] uppercase opacity-80">False Neg (FN)</div>
            <div className="font-bold">1</div>
          </div>
          <div className={`p-2 rounded-lg border ${isEvalStage ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-700 dark:text-emerald-300" : "bg-surface-2 border-border text-text-secondary"}`}>
            <div className="text-[9px] uppercase opacity-80">True Neg (TN)</div>
            <div className="font-bold">19 Predicted -</div>
          </div>
        </div>
      </div>
    </div>
  );
}

function NeuralNetVisualStage({ activeNode = 2 }) {
  const [use3D, setUse3D] = useState(false);
  const inPts = [[18, 22], [18, 52]];
  const hidPts = [[60, 14], [60, 37], [60, 60]];
  const outPts = [[102, 37]];
  const isBackprop = activeNode >= 4;

  return (
    <div className="p-3.5 rounded-2xl border border-border bg-surface space-y-2" data-testid="dl-visual-stage">
      <div className="flex items-center justify-between gap-2 text-[10px] font-mono uppercase tracking-wider text-text-muted">
        <span>{isBackprop ? "Backpropagation Gradient Pass (dL/dW)" : "Forward Pass: Input -> ReLU Hidden -> Output"}</span>
        <button
          type="button"
          onClick={() => setUse3D((v) => !v)}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border border-border bg-surface-2 text-text-primary hover:border-primary-500/50 cursor-pointer"
        >
          <Box className="w-3 h-3 text-primary-500" />
          <span>{use3D ? "2D Layer Diagram" : "3D Layers"}</span>
        </button>
      </div>

      {use3D ? (
        <div className="rounded-xl border border-border bg-bg-base/80 overflow-hidden">
          <Suspense fallback={<div className="p-6 text-center text-xs font-mono text-text-muted">Loading 3D Neural Network...</div>}>
            <NeuralNet3DPreview activeStage={activeNode} />
          </Suspense>
        </div>
      ) : (
        <svg viewBox="0 0 120 74" className="w-full h-36 rounded-xl bg-bg-base border border-border" role="img" aria-label="3-layer neural network architecture diagram">
          {inPts.map(([ix, iy], ii) =>
            hidPts.map(([hx, hy], hi) => (
              <line
                key={`ih-${ii}-${hi}`}
                x1={ix} y1={iy} x2={hx} y2={hy}
                stroke={isBackprop ? "#D97706" : "var(--primary-500)"}
                strokeOpacity={activeNode >= 1 ? "0.7" : "0.25"}
                strokeWidth="0.9"
              />
            ))
          )}
          {hidPts.map(([hx, hy], hi) =>
            outPts.map(([ox, oy], oi) => (
              <line
                key={`ho-${hi}-${oi}`}
                x1={hx} y1={hy} x2={ox} y2={oy}
                stroke={isBackprop ? "#D97706" : "#059669"}
                strokeOpacity={activeNode >= 2 ? "0.8" : "0.25"}
                strokeWidth="1.05"
              />
            ))
          )}
          {inPts.map(([cx, cy], i) => (
            <g key={`in-${i}`}>
              <circle cx={cx} cy={cy} r="5.5" fill="#0F766E" />
              <text x={cx} y={cy + 1.5} textAnchor="middle" fontSize="3.8" fill="#FFF" fontFamily="monospace">x{i + 1}</text>
            </g>
          ))}
          {hidPts.map(([cx, cy], i) => (
            <g key={`hid-${i}`}>
              <circle cx={cx} cy={cy} r="5.8" fill={activeNode >= 2 ? "#C83E21" : "var(--surface-2)"} stroke="#C83E21" strokeWidth="0.8" />
              <text x={cx} y={cy + 1.5} textAnchor="middle" fontSize="3.5" fill={activeNode >= 2 ? "#FFF" : "var(--text-primary)"} fontFamily="monospace">h{i + 1}</text>
            </g>
          ))}
          {outPts.map(([cx, cy], i) => (
            <g key={`out-${i}`}>
              <circle cx={cx} cy={cy} r="6.2" fill={activeNode >= 3 ? "#059669" : "var(--surface-2)"} stroke="#059669" strokeWidth="0.8" />
              <text x={cx} y={cy + 1.5} textAnchor="middle" fontSize="3.8" fill={activeNode >= 3 ? "#FFF" : "var(--text-primary)"} fontFamily="monospace">y^</text>
            </g>
          ))}
        </svg>
      )}
    </div>
  );
}

export function DomainConceptStageCanvas({ scenario, stepData }) {
  if (!scenario || !stepData) return null;

  return (
    <div className="space-y-4 w-full" data-testid="domain-concept-visual-stage">
      <div className="flex items-center justify-between gap-2 text-[11px] font-mono">
        <span className="inline-flex items-center gap-1.5 font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400">
          <Layers className="w-3.5 h-3.5" /> {scenario.label}
        </span>
        <span className="text-text-muted">{scenario.nodes.length}-Stage Pipeline</span>
      </div>

      {/* Connected Node Pipeline */}
      <div className="p-4 rounded-2xl bg-surface border border-border flex flex-wrap items-center justify-center gap-2">
        {scenario.nodes.map((label, idx) => {
          const isActive = idx === stepData.activeNode;
          const isPassed = idx < (stepData.activeNode ?? 0);
          return (
            <React.Fragment key={label}>
              <div
                className={`px-3 py-2 rounded-xl border text-xs font-mono font-bold transition-all flex items-center gap-1.5 ${
                  isActive
                    ? "bg-primary-600 text-white border-primary-500 scale-105 shadow-md"
                    : isPassed
                      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/40"
                      : "bg-surface-2 text-text-secondary border-border"
                }`}
              >
                {isPassed && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
                <span>{label}</span>
              </div>
              {idx < scenario.nodes.length - 1 && (
                <ArrowRight className="w-3.5 h-3.5 text-text-muted shrink-0" />
              )}
            </React.Fragment>
          );
        })}
      </div>

      {/* Interactive Domain-Tailored Diagrams for ML & Deep Learning */}
      {scenario.key === "ml" && <MLDecisionVisual activeNode={stepData.activeNode} />}
      {scenario.key === "dl" && <NeuralNetVisualStage activeNode={stepData.activeNode} />}

      {/* State Cards */}
      {stepData.stateCards?.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {stepData.stateCards.map((sc, i) => (
            <div
              key={i}
              className={`p-3.5 rounded-2xl border transition-colors ${
                sc.highlight
                  ? "bg-primary-500/8 border-primary-500/40"
                  : "bg-surface border-border"
              }`}
            >
              <div className="text-[10px] font-mono uppercase tracking-wider text-text-muted">
                {sc.k}
              </div>
              <div className="text-xs sm:text-sm font-mono font-bold text-text-primary mt-1">
                {sc.v}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
