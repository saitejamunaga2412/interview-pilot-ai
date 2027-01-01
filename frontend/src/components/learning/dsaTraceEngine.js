/**
 * Deterministic step-trace engine for DSA visualizers.
 * Generates genuine frame-by-frame snapshots for custom user inputs across reusable primitives.
 */

export const DSA_ALGORITHMS = [
  { id: "binary-search", label: "Binary Search", family: "array", defaultInput: "4, 10, 18, 25, 36, 49, 64", defaultTarget: "36", time: "O(log n)", space: "O(1)" },
  { id: "bubble-sort", label: "Sorting (Bubble / Compare & Swap)", family: "array", defaultInput: "42, 17, 64, 11, 29, 8", defaultTarget: "", time: "O(n²)", space: "O(1)" },
  { id: "two-pointers", label: "Arrays & Two Pointers (Pair Sum)", family: "array", defaultInput: "2, 5, 8, 12, 19, 25", defaultTarget: "20", time: "O(n)", space: "O(1)" },
  { id: "stack", label: "Stack (LIFO Push & Pop)", family: "linear", defaultInput: "10, 20, 30, 40", defaultTarget: "", time: "O(1) push/pop", space: "O(n)" },
  { id: "queue", label: "Queue (FIFO Enqueue & Dequeue)", family: "linear", defaultInput: "10, 20, 30, 40", defaultTarget: "", time: "O(1) op", space: "O(n)" },
  { id: "linked-list", label: "Linked List Pointer Traversal", family: "linked", defaultInput: "12, 24, 36, 48", defaultTarget: "36", time: "O(n)", space: "O(n)" },
  { id: "bst-tree", label: "Binary Search Tree (BST Search)", family: "tree", defaultInput: "15, 10, 22, 6, 12, 18, 28", defaultTarget: "18", time: "O(log n) avg", space: "O(h)" },
  { id: "bfs-graph", label: "Graph Breadth-First Search", family: "graph", defaultInput: "A, B, C, D, E", defaultTarget: "E", time: "O(V + E)", space: "O(V)" },
  { id: "dp-fib", label: "Dynamic Programming Tabulation", family: "dp", defaultInput: "6", defaultTarget: "", time: "O(n)", space: "O(n)" },
];

export function resolveAlgorithmKey(topicId = "", title = "") {
  const txt = `${topicId} ${title}`.toLowerCase();
  if (txt.includes("binary-search") || txt.includes("search")) return "binary-search";
  if (txt.includes("sort")) return "bubble-sort";
  if (txt.includes("stack") || txt.includes("recursion") || txt.includes("backtrack")) return "stack";
  if (txt.includes("queue")) return "queue";
  if (txt.includes("linked")) return "linked-list";
  if (txt.includes("tree") || txt.includes("bst") || txt.includes("heap")) return "bst-tree";
  if (txt.includes("graph")) return "bfs-graph";
  if (txt.includes("dynamic") || txt.includes("dp") || txt.includes("greedy")) return "dp-fib";
  if (txt.includes("array") || txt.includes("string") || txt.includes("hashing")) return "two-pointers";
  return "binary-search";
}

export const DSA_CODE_SNIPPETS = {
  "binary-search": {
    python: [
      "def binary_search(arr, target):",
      "    low, high = 0, len(arr) - 1",
      "    while low <= high:",
      "        mid = (low + high) // 2",
      "        if arr[mid] == target: return mid",
      "        if arr[mid] < target: low = mid + 1",
      "        else: high = mid - 1",
      "    return -1",
    ],
    javascript: [
      "function binarySearch(arr, target) {",
      "  let low = 0, high = arr.length - 1;",
      "  while (low <= high) {",
      "    const mid = Math.floor((low + high) / 2);",
      "    if (arr[mid] === target) return mid;",
      "    if (arr[mid] < target) low = mid + 1;",
      "    else high = mid - 1;",
      "  } return -1;",
      "}",
    ],
    java: [
      "int binarySearch(int[] arr, int target) {",
      "  int low = 0, high = arr.length - 1;",
      "  while (low <= high) {",
      "    int mid = low + (high - low) / 2;",
      "    if (arr[mid] == target) return mid;",
      "    if (arr[mid] < target) low = mid + 1;",
      "    else high = mid - 1;",
      "  } return -1;",
      "}",
    ],
    cpp: [
      "int binarySearch(vector<int>& arr, int target) {",
      "  int low = 0, high = (int)arr.size() - 1;",
      "  while (low <= high) {",
      "    int mid = low + (high - low) / 2;",
      "    if (arr[mid] == target) return mid;",
      "    if (arr[mid] < target) low = mid + 1;",
      "    else high = mid - 1;",
      "  } return -1;",
      "}",
    ],
  },
  "bubble-sort": {
    python: [
      "def bubble_sort(arr):",
      "    n = len(arr)",
      "    for i in range(n - 1):",
      "        for j in range(n - 1 - i):",
      "            if arr[j] > arr[j + 1]:",
      "                arr[j], arr[j + 1] = arr[j + 1], arr[j]",
      "    return arr",
    ],
    javascript: [
      "function bubbleSort(arr) {",
      "  for (let i = 0; i < arr.length - 1; i++) {",
      "    for (let j = 0; j < arr.length - 1 - i; j++) {",
      "      if (arr[j] > arr[j + 1]) {",
      "        [arr[j], arr[j + 1]] = [arr[j + 1], arr[j]];",
      "      }",
      "    }",
      "  } return arr;",
      "}",
    ],
    java: [
      "void bubbleSort(int[] arr) {",
      "  for (int i = 0; i < arr.length - 1; i++) {",
      "    for (int j = 0; j < arr.length - 1 - i; j++) {",
      "      if (arr[j] > arr[j + 1]) {",
      "        int tmp = arr[j]; arr[j] = arr[j+1]; arr[j+1] = tmp;",
      "      }",
      "    }",
      "  }",
      "}",
    ],
    cpp: [
      "void bubbleSort(vector<int>& arr) {",
      "  for (size_t i = 0; i + 1 < arr.size(); i++)",
      "    for (size_t j = 0; j + 1 < arr.size() - i; j++)",
      "      if (arr[j] > arr[j + 1]) swap(arr[j], arr[j + 1]);",
      "}",
    ],
  },
  "two-pointers": {
    python: [
      "def pair_sum(arr, target):",
      "    left, right = 0, len(arr) - 1",
      "    while left < right:",
      "        total = arr[left] + arr[right]",
      "        if total == target: return (left, right)",
      "        if total < target: left += 1",
      "        else: right -= 1",
      "    return None",
    ],
    javascript: [
      "function pairSum(arr, target) {",
      "  let left = 0, right = arr.length - 1;",
      "  while (left < right) {",
      "    const sum = arr[left] + arr[right];",
      "    if (sum === target) return [left, right];",
      "    if (sum < target) left++; else right--;",
      "  } return null;",
      "}",
    ],
    java: [
      "int[] pairSum(int[] arr, int target) {",
      "  int l = 0, r = arr.length - 1;",
      "  while (l < r) {",
      "    int sum = arr[l] + arr[r];",
      "    if (sum == target) return new int[]{l, r};",
      "    if (sum < target) l++; else r--;",
      "  } return new int[]{};",
      "}",
    ],
    cpp: [
      "pair<int,int> pairSum(vector<int>& arr, int target) {",
      "  int l = 0, r = (int)arr.size() - 1;",
      "  while (l < r) {",
      "    int s = arr[l] + arr[r];",
      "    if (s == target) return {l, r};",
      "    (s < target) ? ++l : --r;",
      "  } return {-1, -1};",
      "}",
    ],
  },
  stack: {
    python: ["stack = []", "for val in items:", "    stack.append(val)  # Push O(1)", "top = stack.pop()      # Pop LIFO"],
    javascript: ["const stack = [];", "for (const v of items) stack.push(v);", "const top = stack.pop(); // LIFO"],
    java: ["Deque<Integer> stack = new ArrayDeque<>();", "for (int v : items) stack.push(v);", "int top = stack.pop();"],
    cpp: ["stack<int> st;", "for (int v : items) st.push(v);", "int top = st.top(); st.pop();"],
  },
  queue: {
    python: ["from collections import deque", "q = deque()", "for v in items: q.append(v) # Enqueue", "first = q.popleft()         # Dequeue FIFO"],
    javascript: ["const q = [];", "for (const v of items) q.push(v); // Enqueue", "const first = q.shift();         // Dequeue"],
    java: ["Queue<Integer> q = new LinkedList<>();", "for (int v : items) q.offer(v);", "int first = q.poll();"],
    cpp: ["queue<int> q;", "for (int v : items) q.push(v);", "int first = q.front(); q.pop();"],
  },
  "linked-list": {
    python: ["curr = head", "while curr is not None:", "    if curr.val == target: return curr", "    curr = curr.next"],
    javascript: ["let curr = head;", "while (curr !== null) {", "  if (curr.val === target) return curr;", "  curr = curr.next;", "}"],
    java: ["Node curr = head;", "while (curr != null) {", "  if (curr.val == target) return curr;", "  curr = curr.next;", "}"],
    cpp: ["Node* curr = head;", "while (curr != nullptr) {", "  if (curr->val == target) return curr;", "  curr = curr->next;", "}"],
  },
  "bst-tree": {
    python: ["curr = root", "while curr is not None:", "    if curr.val == target: return curr", "    curr = curr.left if target < curr.val else curr.right", "return None"],
    javascript: ["let curr = root;", "while (curr !== null) {", "  if (curr.val === target) return curr;", "  curr = target < curr.val ? curr.left : curr.right;", "} return null;"],
    java: ["TreeNode curr = root;", "while (curr != null) {", "  if (curr.val == target) return curr;", "  curr = (target < curr.val) ? curr.left : curr.right;", "} return null;"],
    cpp: ["TreeNode* curr = root;", "while (curr != nullptr) {", "  if (curr->val == target) return curr;", "  curr = (target < curr->val) ? curr->left : curr->right;", "} return nullptr;"],
  },
  "bfs-graph": {
    python: ["q = deque([start]); visited = {start}", "while q:", "    node = q.popleft()", "    for nbr in adj[node]:", "        if nbr not in visited: visited.add(nbr); q.append(nbr)"],
    javascript: ["const q = [start], visited = new Set([start]);", "while (q.length) {", "  const node = q.shift();", "  for (const nbr of adj[node]) if (!visited.has(nbr)) { visited.add(nbr); q.push(nbr); }", "}"],
    java: ["Queue<String> q = new LinkedList<>(List.of(start));", "while (!q.isEmpty()) {", "  String node = q.poll();", "  for (String nbr : adj.get(node)) ...", "}"],
    cpp: ["queue<string> q; q.push(start);", "while (!q.empty()) {", "  auto node = q.front(); q.pop();", "  for (auto& nbr : adj[node]) ...", "}"],
  },
  "dp-fib": {
    python: ["dp = [0] * (n + 1)", "dp[1] = 1", "for i in range(2, n + 1):", "    dp[i] = dp[i - 1] + dp[i - 2]", "return dp[n]"],
    javascript: ["const dp = Array(n + 1).fill(0);", "dp[1] = 1;", "for (let i = 2; i <= n; i++) {", "  dp[i] = dp[i - 1] + dp[i - 2];", "} return dp[n];"],
    java: ["int[] dp = new int[n + 1]; dp[1] = 1;", "for (int i = 2; i <= n; i++)", "  dp[i] = dp[i - 1] + dp[i - 2];", "return dp[n];"],
    cpp: ["vector<int> dp(n + 1, 0); dp[1] = 1;", "for (int i = 2; i <= n; i++)", "  dp[i] = dp[i - 1] + dp[i - 2];", "return dp[n];"],
  },
};

export function parseNumberArray(raw, fallback = [4, 10, 18, 25, 36, 49, 64]) {
  const nums = String(raw || "")
    .split(/[,\s]+/)
    .map((s) => Number(s.trim()))
    .filter((n) => Number.isFinite(n));
  return (nums.length >= 2 ? nums : fallback).slice(0, 10);
}

export function generateAlgorithmTrace(algoId, rawInput, rawTarget) {
  const steps = [];

  if (algoId === "binary-search") {
    const arr = [...parseNumberArray(rawInput, [4, 10, 18, 25, 36, 49, 64])].sort((a, b) => a - b);
    const target = Number.isFinite(Number(rawTarget)) && String(rawTarget).trim() !== "" ? Number(rawTarget) : arr[Math.min(4, arr.length - 1)];
    let low = 0;
    let high = arr.length - 1;
    steps.push({
      title: `Initialize Sorted Array & Range [${low}, ${high}]`,
      what: `Sorted input to [${arr.join(", ")}]. Looking for target = ${target}.`,
      why: "Binary Search requires monotonic sorted order so half the range can be safely discarded per comparison.",
      expected: `Search space starts with ${arr.length} elements.`,
      mistake: "Running Binary Search on an unsorted array breaks the halving invariant.",
      line: 1,
      visual: { kind: "array", items: arr, pointers: { low, high }, activeIndices: [], foundIndex: -1, eliminated: [] },
    });

    const eliminated = new Set();
    let found = -1;
    while (low <= high && steps.length < 18) {
      const mid = Math.floor((low + high) / 2);
      const val = arr[mid];
      if (val === target) {
        found = mid;
        steps.push({
          title: `Match Found at index ${mid} (${val})`,
          what: `arr[${mid}] = ${val} equals target ${target}. Search terminates cleanly.`,
          why: "Inspecting the midpoint resolved the search in logarithmic comparisons.",
          expected: `Return index ${mid}.`,
          mistake: "Using overflow-prone `(low + high) / 2` in fixed-width languages instead of `low + (high - low) / 2`.",
          line: 4,
          visual: { kind: "array", items: arr, pointers: { low, mid, high }, activeIndices: [mid], foundIndex: mid, eliminated: [...eliminated] },
        });
        break;
      }
      if (val < target) {
        for (let k = low; k <= mid; k++) eliminated.add(k);
        steps.push({
          title: `Mid arr[${mid}]=${val} < ${target} -> Move low`,
          what: `Since ${val} < ${target}, discard indices ${low}..${mid} and set low = ${mid + 1}.`,
          why: "All elements to the left of mid are also smaller than target.",
          expected: `Active window shrinks to [${mid + 1}, ${high}].`,
          mistake: "Setting low = mid instead of mid + 1 causes an infinite loop on 2-element ranges.",
          line: 5,
          visual: { kind: "array", items: arr, pointers: { low, mid, high }, activeIndices: [mid], foundIndex: -1, eliminated: [...eliminated] },
        });
        low = mid + 1;
      } else {
        for (let k = mid; k <= high; k++) eliminated.add(k);
        steps.push({
          title: `Mid arr[${mid}]=${val} > ${target} -> Move high`,
          what: `Since ${val} > ${target}, discard indices ${mid}..${high} and set high = ${mid - 1}.`,
          why: "All elements from mid rightward exceed target.",
          expected: `Active window shrinks to [${low}, ${mid - 1}].`,
          mistake: "Writing `while (low < high)` when returning directly inside loop misses the final 1-element case.",
          line: 6,
          visual: { kind: "array", items: arr, pointers: { low, mid, high }, activeIndices: [mid], foundIndex: -1, eliminated: [...eliminated] },
        });
        high = mid - 1;
      }
    }
    if (found === -1) {
      steps.push({
        title: `Target ${target} Not Found -> Return -1`,
        what: `low (${low}) crossed high (${high}). Target ${target} does not exist in array.`,
        why: "Exhausting the range confirms absence without scanning all items.",
        expected: "Return -1 cleanly.",
        mistake: "Returning index 0 instead of -1 when target is absent.",
        line: 7,
        visual: { kind: "array", items: arr, pointers: { low, high }, activeIndices: [], foundIndex: -1, eliminated: arr.map((_, i) => i) },
      });
    }
    return steps;
  }

  if (algoId === "bubble-sort") {
    const arr = [...parseNumberArray(rawInput, [42, 17, 64, 11, 29, 8])].slice(0, 7);
    const n = arr.length;
    steps.push({
      title: "Initial Unsorted Array",
      what: `Starting sorting trace on [${arr.join(", ")}] with ${n} elements.`,
      why: "Each pass bubbles the largest unsorted element to its locked tail position.",
      expected: `Sorted ascending output after up to ${n - 1} passes.`,
      mistake: "Continuing inner loop past sorted suffix `n - 1 - i` wastes comparisons.",
      line: 1,
      visual: { kind: "array", items: [...arr], pointers: {}, activeIndices: [], swapped: [], lockedIndices: [] },
    });
    const locked = [];
    for (let i = 0; i < n - 1 && steps.length < 24; i++) {
      let didSwap = false;
      for (let j = 0; j < n - 1 - i && steps.length < 24; j++) {
        if (arr[j] > arr[j + 1]) {
          [arr[j], arr[j + 1]] = [arr[j + 1], arr[j]];
          didSwap = true;
          steps.push({
            title: `Pass ${i + 1}: Swap arr[${j}] & arr[${j + 1}]`,
            what: `${arr[j + 1]} > ${arr[j]} -> swapped adjacent positions [${j}, ${j + 1}].`,
            why: "Bubble sort corrects out-of-order adjacent inversions iteratively.",
            expected: `Largest element seen so far shifts right to index ${j + 1}.`,
            mistake: "Forgetting to swap using a temporary variable or tuple destructuring.",
            line: 5,
            visual: { kind: "array", items: [...arr], pointers: { j }, activeIndices: [j, j + 1], swapped: [j, j + 1], lockedIndices: [...locked] },
          });
        } else {
          steps.push({
            title: `Pass ${i + 1}: Compare arr[${j}]=${arr[j]} <= arr[${j + 1}]=${arr[j + 1]}`,
            what: "Already in relative ascending order; no swap needed.",
            why: "Preserving relative order makes Bubble Sort stable.",
            expected: `Advance pointer j to ${j + 1}.`,
            mistake: "Swapping on `>=` breaks stability for duplicate keys.",
            line: 4,
            visual: { kind: "array", items: [...arr], pointers: { j }, activeIndices: [j, j + 1], swapped: [], lockedIndices: [...locked] },
          });
        }
      }
      locked.push(n - 1 - i);
      if (!didSwap) break;
    }
    steps.push({
      title: "Sorting Complete",
      what: `Final sorted array: [${arr.join(", ")}].`,
      why: "All elements satisfy arr[0] <= arr[1] <= ... <= arr[n-1].",
      expected: `[${arr.join(", ")}] locked in place.`,
      mistake: "Omitting early-exit `swapped` flag turns best-case O(n) already-sorted input into O(n²).",
      line: 6,
      visual: { kind: "array", items: [...arr], pointers: {}, activeIndices: [], swapped: [], lockedIndices: arr.map((_, i) => i) },
    });
    return steps;
  }

  if (algoId === "two-pointers") {
    const arr = [...parseNumberArray(rawInput, [2, 5, 8, 12, 19, 25])].sort((a, b) => a - b);
    const target = Number.isFinite(Number(rawTarget)) && String(rawTarget).trim() !== "" ? Number(rawTarget) : arr[1] + arr[arr.length - 2];
    let left = 0;
    let right = arr.length - 1;
    steps.push({
      title: `Initialize Left (0) & Right (${right}) Pointers`,
      what: `Sorted array [${arr.join(", ")}], target sum = ${target}.`,
      why: "Using opposite-end pointers eliminates an O(n²) nested loop.",
      expected: "Converge toward the pair in O(n) single pass.",
      mistake: "Using `left <= right` allows pairing an element with itself.",
      line: 1,
      visual: { kind: "array", items: arr, pointers: { left, right }, activeIndices: [left, right], foundIndex: -1, eliminated: [] },
    });
    const eliminated = new Set();
    let matched = false;
    while (left < right && steps.length < 18) {
      const sum = arr[left] + arr[right];
      if (sum === target) {
        matched = true;
        steps.push({
          title: `Pair Matched: ${arr[left]} + ${arr[right]} = ${target}`,
          what: `Found valid pair at indices (${left}, ${right}).`,
          why: "Direct hit ends traversal immediately.",
          expected: `Return (${left}, ${right}).`,
          mistake: "Forgetting sorting prerequisite when original problem gives unsorted input.",
          line: 4,
          visual: { kind: "array", items: arr, pointers: { left, right }, activeIndices: [left, right], swapped: [left, right], eliminated: [...eliminated] },
        });
        break;
      } else if (sum < target) {
        eliminated.add(left);
        steps.push({
          title: `${arr[left]} + ${arr[right]} = ${sum} < ${target} -> left++`,
          what: `Sum ${sum} is too small; move left pointer rightward from ${left} to ${left + 1}.`,
          why: "Since arr is sorted, increasing left is the only way to raise the sum.",
          expected: `New window [${left + 1}, ${right}].`,
          mistake: "Moving both pointers simultaneously can skip valid candidate pairs.",
          line: 5,
          visual: { kind: "array", items: arr, pointers: { left, right }, activeIndices: [left, right], eliminated: [...eliminated] },
        });
        left++;
      } else {
        eliminated.add(right);
        steps.push({
          title: `${arr[left]} + ${arr[right]} = ${sum} > ${target} -> right--`,
          what: `Sum ${sum} exceeds ${target}; move right pointer leftward from ${right} to ${right - 1}.`,
          why: "Decreasing right reduces the pair sum cleanly.",
          expected: `New window [${left}, ${right - 1}].`,
          mistake: "Checking only adjacent pairs fails on non-adjacent target combinations.",
          line: 5,
          visual: { kind: "array", items: arr, pointers: { left, right }, activeIndices: [left, right], eliminated: [...eliminated] },
        });
        right--;
      }
    }
    if (!matched) {
      steps.push({
        title: `No Pair Sums to ${target}`,
        what: "Left pointer met right pointer without matching target.",
        why: "Every viable candidate sum has been systematically eliminated.",
        expected: "Return null / empty.",
        mistake: "Not handling the absent-pair return cleanly.",
        line: 6,
        visual: { kind: "array", items: arr, pointers: { left, right }, activeIndices: [], eliminated: arr.map((_, i) => i) },
      });
    }
    return steps;
  }

  if (algoId === "stack" || algoId === "queue") {
    const items = parseNumberArray(rawInput, [10, 20, 30, 40]).slice(0, 6);
    const isStack = algoId === "stack";
    const buf = [];
    items.forEach((v, idx) => {
      buf.push(v);
      steps.push({
        title: `${isStack ? "Push" : "Enqueue"} ${v}`,
        what: `Appended ${v} onto ${isStack ? "top of Stack" : "rear of Queue"}. Active size: ${buf.length}.`,
        why: isStack ? "LIFO pushes add in O(1) to the active top pointer." : "FIFO enqueues append cleanly to the tail.",
        expected: `Buffer: [${buf.join(", ")}]`,
        mistake: isStack ? "Popping without checking empty underflow." : "Shifting JavaScript arrays repeatedly in hot loops gives O(n) instead of circular buffer O(1).",
        line: idx === 0 ? 1 : 2,
        visual: { kind: isStack ? "stack" : "queue", items: [...buf], activeValue: v },
      });
    });
    const removed = isStack ? buf.pop() : buf.shift();
    steps.push({
      title: `${isStack ? "Pop Top" : "Dequeue Front"} (${removed})`,
      what: isStack
        ? `LIFO removal extracted most recent element ${removed}.`
        : `FIFO removal extracted oldest element ${removed}.`,
      why: isStack ? "Last In, First Out drives call stacks, undo, and parenthesis matching." : "First In, First Out drives BFS levels and task queues.",
      expected: `Returned ${removed}; remaining: [${buf.join(", ")}].`,
      mistake: "Calling pop/shift on an empty structure throws underflow / undefined bugs.",
      line: isStack ? 3 : 3,
      visual: { kind: isStack ? "stack" : "queue", items: [...buf], poppedValue: removed },
    });
    return steps;
  }

  if (algoId === "linked-list") {
    const nodes = parseNumberArray(rawInput, [12, 24, 36, 48]).slice(0, 6);
    const target = Number.isFinite(Number(rawTarget)) && String(rawTarget).trim() !== "" ? Number(rawTarget) : nodes[Math.min(2, nodes.length - 1)];
    for (let i = 0; i < nodes.length; i++) {
      const matched = nodes[i] === target;
      steps.push({
        title: matched ? `Node Found: val = ${nodes[i]}` : `Traverse Node ${i} (val = ${nodes[i]})`,
        what: matched
          ? `Pointer curr at node #${i} matches target ${target}.`
          : `curr.val (${nodes[i]}) != ${target}. Follow next pointer -> Node #${i + 1}.`,
        why: "Linked lists do not allow O(1) random index math; pointers must walk sequentially.",
        expected: matched ? `Return reference to node #${i}.` : "Follow next link safely while curr !== null.",
        mistake: "Dereferencing curr.next when curr is null causes NullPointerException.",
        line: matched ? 2 : 3,
        visual: { kind: "linked", nodes, currIndex: i, foundIndex: matched ? i : -1 },
      });
      if (matched) break;
    }
    return steps;
  }

  if (algoId === "bst-tree") {
    const vals = parseNumberArray(rawInput, [15, 10, 22, 6, 12, 18, 28]).slice(0, 9);
    const target = Number.isFinite(Number(rawTarget)) && String(rawTarget).trim() !== ""
      ? Number(rawTarget)
      : vals[Math.min(5, vals.length - 1)];

    // Build BST structure safely from level/insertion order
    const treeNodes = [];
    const insertVal = (v) => {
      if (treeNodes.length === 0) {
        treeNodes.push({ id: 0, val: v, left: null, right: null, parent: null, x: 50, y: 18, depth: 0 });
        return;
      }
      let cur = 0;
      let depth = 0;
      let x = 50;
      let span = 24;
      while (true) {
        const node = treeNodes[cur];
        if (v < node.val) {
          x -= span;
          depth += 1;
          span *= 0.52;
          if (node.left === null) {
            const nextId = treeNodes.length;
            node.left = nextId;
            treeNodes.push({ id: nextId, val: v, left: null, right: null, parent: cur, x: Math.max(8, Math.min(92, x)), y: Math.min(86, 18 + depth * 28), depth });
            break;
          }
          cur = node.left;
        } else {
          x += span;
          depth += 1;
          span *= 0.52;
          if (node.right === null) {
            const nextId = treeNodes.length;
            node.right = nextId;
            treeNodes.push({ id: nextId, val: v, left: null, right: null, parent: cur, x: Math.max(8, Math.min(92, x)), y: Math.min(86, 18 + depth * 28), depth });
            break;
          }
          cur = node.right;
        }
      }
    };
    vals.forEach(insertVal);

    const visitedIds = [];
    steps.push({
      title: `Initialize Search at BST Root (${treeNodes[0]?.val})`,
      what: `Start at root node ${treeNodes[0]?.val} comparing against target = ${target}.`,
      why: "Binary Search Trees enforce Left < Node <= Right, eliminating half the subtree per hop.",
      expected: `Walk O(height) nodes cleanly toward ${target}.`,
      mistake: "Checking only immediate children or scanning both subtrees wastes BST O(log n) ordering.",
      line: 0,
      visual: { kind: "tree", nodes: treeNodes, activeId: 0, visitedIds: [], foundId: -1 },
    });

    let curId = 0;
    let foundId = -1;
    while (curId !== null && steps.length < 16) {
      const node = treeNodes[curId];
      visitedIds.push(curId);
      if (node.val === target) {
        foundId = curId;
        steps.push({
          title: `Target ${target} Found at Node (${node.val})`,
          what: `curr.val (${node.val}) === ${target}. Match returned in ${visitedIds.length} comparison(s).`,
          why: "BST invariant steered directly to the node without touching unrelated branches.",
          expected: `Return Node(${node.val}).`,
          mistake: "Returning boolean when caller expects the node reference (or vice versa).",
          line: 2,
          visual: { kind: "tree", nodes: treeNodes, activeId: curId, visitedIds: [...visitedIds], foundId },
        });
        break;
      }
      const goLeft = target < node.val;
      const nextId = goLeft ? node.left : node.right;
      steps.push({
        title: `${target} ${goLeft ? "<" : ">"} ${node.val} -> Branch ${goLeft ? "Left" : "Right"}`,
        what: `Since ${target} ${goLeft ? "<" : ">"} ${node.val}, move curr to ${goLeft ? "left" : "right"} child${nextId !== null ? ` (${treeNodes[nextId].val})` : " (null)"}.`,
        why: goLeft ? "Every node in the right subtree is strictly larger and safely pruned." : "Every node in the left subtree is strictly smaller and safely pruned.",
        expected: nextId !== null ? `Next comparison at ${treeNodes[nextId].val}.` : "Null pointer reached — target absent.",
        mistake: "Forgetting base check for `curr == null` before dereferencing `.left` or `.right`.",
        line: 3,
        visual: { kind: "tree", nodes: treeNodes, activeId: curId, visitedIds: [...visitedIds], foundId: -1 },
      });
      curId = nextId;
    }

    if (foundId === -1) {
      steps.push({
        title: `Target ${target} Not Found -> Return Null`,
        what: `Reached empty child leaf after checking [${visitedIds.map((i) => treeNodes[i].val).join(" -> ")}].`,
        why: "No node on the unique BST descent path matched target.",
        expected: "Return null cleanly without modifying tree.",
        mistake: "Recursing infinitely without returning null at missing child links.",
        line: 4,
        visual: { kind: "tree", nodes: treeNodes, activeId: -1, visitedIds: [...visitedIds], foundId: -1 },
      });
    }
    return steps;
  }

  if (algoId === "dp-fib") {
    const rawN = parseInt(String(rawInput || "6").split(/[,\s]+/)[0], 10);
    const n = Number.isFinite(rawN) ? Math.max(2, Math.min(rawN, 8)) : 6;
    const dp = Array(n + 1).fill(0);
    dp[1] = 1;
    steps.push({
      title: "Initialize Base Cases dp[0] = 0, dp[1] = 1",
      what: `Allocated bottom-up DP table of size ${n + 1}.`,
      why: "Tabulation fills smaller subproblems before larger ones to avoid duplicate recursive calls.",
      expected: `Base state: [${dp.join(", ")}]`,
      mistake: "Forgetting n=0 base return causes IndexError on size-1 table.",
      line: 1,
      visual: { kind: "dp", dp: [...dp], activeIndex: 1, deps: [0, 1] },
    });
    for (let i = 2; i <= n; i++) {
      dp[i] = dp[i - 1] + dp[i - 2];
      steps.push({
        title: `Compute dp[${i}] = dp[${i - 1}] (${dp[i - 1]}) + dp[${i - 2}] (${dp[i - 2]}) = ${dp[i]}`,
        what: `Reused stored subproblem solutions at indices ${i - 1} and ${i - 2}.`,
        why: "Overlapping subproblems drop exponential O(2^n) recursion down to O(n).",
        expected: `dp[${i}] = ${dp[i]}`,
        mistake: "Overwriting dp[i] using wrong recurrence bounds produces off-by-one values.",
        line: 3,
        visual: { kind: "dp", dp: [...dp], activeIndex: i, deps: [i - 1, i - 2] },
      });
    }
    return steps;
  }

  // BFS Graph default
  const graphNodes = ["A", "B", "C", "D", "E"];
  const adj = { A: ["B", "C"], B: ["D"], C: ["D", "E"], D: [], E: [] };
  const visited = [];
  const queue = ["A"];
  const seen = new Set(["A"]);
  steps.push({
    title: "Initialize BFS Queue at Root A",
    what: "Seed queue = [A] and visited = {A}.",
    why: "BFS guarantees shortest unweighted hop distance by exploring wave-by-wave.",
    expected: "Visit order progresses level 0 -> level 1 -> level 2.",
    mistake: "Marking visited AFTER dequeue instead of on enqueue causes duplicate queue insertions!",
    line: 0,
    visual: { kind: "graph", nodes: graphNodes, adj, queue: [...queue], visited: [...visited], current: null },
  });
  while (queue.length > 0 && steps.length < 14) {
    const curr = queue.shift();
    visited.push(curr);
    for (const nbr of adj[curr] || []) {
      if (!seen.has(nbr)) {
        seen.add(nbr);
        queue.push(nbr);
      }
    }
    steps.push({
      title: `Visit Node ${curr} -> Enqueue Neighbors`,
      what: `Dequeued ${curr}, added unseen neighbors; Queue now [${queue.join(", ") || "empty"}].`,
      why: "Layer-by-layer FIFO ordering discovers level 1 (B, C) before level 2 (D, E).",
      expected: `Visited: [${visited.join(" -> ")}]`,
      mistake: "Using a LIFO stack instead of FIFO queue silently turns BFS into DFS.",
      line: 3,
      visual: { kind: "graph", nodes: graphNodes, adj, queue: [...queue], visited: [...visited], current: curr },
    });
  }
  return steps;
}
