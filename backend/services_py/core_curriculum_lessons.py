"""
Complete structured lessons for the 16 core curriculum topics in `LearningService.CURRICULUM_TOPICS`
that were previously falling back to generic starter placeholders.

Reused seamlessly inside `learning_paths_catalog.EXTENSION_TOPICS` and `LearningService.get_topic_details`.
"""
from typing import Any, Dict, List


def _make_topic(
    topic_id: str,
    title: str,
    category: str,
    difficulty: str,
    duration: str,
    summary: str,
    objectives: List[str],
    prerequisites: List[str],
    definition: str,
    why_it_matters: str,
    analogy: str,
    step_by_step: List[str],
    examples: List[Dict[str, str]],
    exercises: List[Dict[str, str]],
    code: Dict[str, str],
    complexity: Dict[str, str],
    real_world: str,
    common_mistakes: List[str],
    interview_tips: List[str],
    quiz: List[Dict[str, Any]],
    summary_recap: str,
    intermediate_notes: str = "",
    advanced_notes: str = "",
) -> Dict[str, Any]:
    return {
        "topicId": topic_id,
        "title": title,
        "category": category,
        "difficulty": difficulty,
        "duration": duration,
        "summary": summary,
        "learningObjectives": objectives,
        "prerequisites": prerequisites,
        "definition": definition,
        "conceptOverview": definition,
        "whyItMatters": why_it_matters,
        "beginnerExplanation": why_it_matters,
        "realWorldAnalogy": analogy,
        "stepByStep": step_by_step,
        "examples": examples,
        "exercises": exercises,
        "code": code,
        "complexity": complexity,
        "realWorldApplication": real_world,
        "commonMistakes": common_mistakes,
        "interviewTips": interview_tips,
        "quiz": quiz,
        "summaryRecap": summary_recap,
        "levels": {
            "beginner": definition,
            "intermediate": intermediate_notes or f"{definition} Focus on invariant proofs and optimal O(n)/O(log n) passes.",
            "advanced": advanced_notes or f"Analyze amortized bounds, memory locality, and edge cases in {title}.",
        },
    }


CORE_16_LESSONS: List[Dict[str, Any]] = [
    _make_topic(
        topic_id="strings",
        title="Strings & Pattern Matching",
        category="DSA Linear",
        difficulty="Easy",
        duration="35 mins",
        summary="Character encodings, immutability cost traps, two-pointer palindrome checks, sliding windows, and KMP prefix scans.",
        objectives=[
            "Avoid O(n^2) concatenation loops caused by immutable strings in Python, Java, and JS",
            "Solve substring & anagram problems cleanly with sliding frequency windows",
            "Understand how KMP LPS prefix tables skip redundant backtracking",
        ],
        prerequisites=["arrays"],
        definition=(
            "Strings represent ordered sequences of characters. In Python, Java, and JavaScript, strings are immutable, "
            "meaning appending one character inside a loop allocates a fresh copy each step unless buffered with lists or StringBuilder."
        ),
        why_it_matters="Nearly every software interview tests string parsing, frequency counting, or substring window invariants.",
        analogy="Like printing tiles glued to a wooden board: to add a tile at the end, you build a fresh board unless you draft on loose index cards first.",
        step_by_step=[
            "Clarify character set (ASCII 26 lowercase vs Unicode/UTF-8) and case sensitivity.",
            "Track frequency with a fixed array of size 26/128 or HashMap during sliding windows.",
            "Use two opposite pointers (`l`, `r`) for symmetry/palindrome checks in O(1) space.",
            "Join collected segments once at the end rather than concatenating inside a loop.",
        ],
        examples=[
            {
                "title": "Valid Anagram via Frequency Delta",
                "scenario": "Check whether two strings share exact character counts in O(n) time.",
                "code": "from collections import Counter\ndef is_anagram(s: str, t: str) -> bool:\n    return len(s) == len(t) and Counter(s) == Counter(t)",
                "expected": "is_anagram('listen', 'silent') -> True",
            },
            {
                "title": "Longest Substring Without Repeating Characters",
                "scenario": "Advance right pointer and shrink left past duplicate occurrences using last-seen indices.",
                "code": "def length_of_longest(s: str) -> int:\n    seen, left, best = {}, 0, 0\n    for r, ch in enumerate(s):\n        if ch in seen and seen[ch] >= left:\n            left = seen[ch] + 1\n        seen[ch] = r\n        best = max(best, r - left + 1)\n    return best",
                "expected": "length_of_longest('abcabcbb') -> 3 ('abc')",
            },
        ],
        exercises=[
            {"id": "str-e1", "prompt": "Return True if string s reads identically forwards and backwards ignoring non-alphanumeric chars.", "hint": "Keep two pointers; skip non-isalnum() characters and compare lowercase values.", "expectedOutcome": "O(n) time and O(1) extra space."},
        ],
        code={
            "python": "def reverse_words(s: str) -> str:\n    return ' '.join(reversed(s.split()))",
            "java": "String reverseString(char[] s) {\n  int l = 0, r = s.length - 1;\n  while (l < r) { char t = s[l]; s[l++] = s[r]; s[r--] = t; }\n  return new String(s);\n}",
            "javascript": "function isPalindrome(s) {\n  let l = 0, r = s.length - 1;\n  while (l < r) if (s[l++] !== s[r--]) return false;\n  return true;\n}",
        },
        complexity={"time": "O(n) linear scan / window", "space": "O(1) ASCII array or O(k) alphabet"},
        real_world="Search autocomplete, URL sanitization, log grep engines, and syntax highlighting.",
        common_mistakes=[
            "Doing `out += ch` inside an N-iteration Java/Python loop causing O(n^2) allocations.",
            "Forgetting `seen[ch] >= left` in sliding window, jumping the left pointer backwards.",
        ],
        interview_tips=["State ASCII vs Unicode upfront and mention StringBuilder / `''.join()` explicitly."],
        quiz=[
            {"question": "Why does building a string via `s += ch` N times degrade to O(n^2) in Java?", "options": ["CPU L1 cache invalidation", "Strings are immutable so each `+` allocates and copies previous chars", "Garbage collector freezes per char", "Strings convert to floats"], "correctOptionIndex": 1, "explanation": "Because Java Strings are immutable, copying prefixes of length 1 + 2 + ... + n sums to O(n^2)."},
            {"question": "Which optimization turns substring search `needle` in `haystack` into O(n + m) worst-case?", "options": ["Bubble comparison", "KMP Prefix (LPS) failure function", "Random probing", "Recursion depth"], "correctOptionIndex": 1, "explanation": "KMP precomputes longest proper prefix suffixes (LPS) so haystack pointers never move backward."},
        ],
        summary_recap="Respect string immutability, maintain clean window frequency maps, and favor two-pointer symmetry checks.",
    ),
    _make_topic(
        topic_id="linked-lists",
        title="Linked Lists & Pointer Manipulation",
        category="DSA Linear",
        difficulty="Medium",
        duration="35 mins",
        summary="Node references, dummy head sentinels, fast-slow cycle detection, and in-place reversal.",
        objectives=[
            "Insert and delete nodes in O(1) once positioned without shifting contiguous elements",
            "Simplify head-edge insertions and deletions using a dummy sentinel node",
            "Master in-place reversal and Floyd's tortoise-and-hare cycle detection",
        ],
        prerequisites=["arrays"],
        definition=(
            "A Linked List stores nodes scattered across heap memory where each node holds data and a `next` reference (plus `prev` in doubly linked lists). "
            "Random index access takes O(n), while splicing known node neighbors runs in O(1)."
        ),
        why_it_matters="LRU Cache (Doubly Linked List + HashMap) and pointer rewiring are staple medium coding round checks.",
        analogy="A scavenger hunt: each clue card gives you a piece of data and directs you to the next hiding spot rather than sitting in numbered lockers.",
        step_by_step=[
            "Allocate a `dummy = Node(0, head)` sentinel whenever the head itself might change.",
            "Save `nxt = curr.next` BEFORE reassigning `curr.next = prev` during reversal.",
            "Move slow by 1 step and fast by 2 steps to detect cycles or find midpoints.",
        ],
        examples=[
            {
                "title": "In-Place Iterative Reversal",
                "scenario": "Reverse node pointers without allocating new list nodes.",
                "code": "def reverse_list(head):\n    prev, curr = None, head\n    while curr:\n        nxt = curr.next\n        curr.next = prev\n        prev = curr\n        curr = nxt\n    return prev",
                "expected": "1 -> 2 -> 3 becomes 3 -> 2 -> 1 in O(1) space.",
            },
            {
                "title": "Floyd's Cycle Detection",
                "scenario": "Detect whether next pointers loop back to an earlier node.",
                "code": "def has_cycle(head):\n    slow = fast = head\n    while fast and fast.next:\n        slow = slow.next\n        fast = fast.next.next\n        if slow is fast:\n            return True\n    return False",
                "expected": "Returns True if a cycle exists in O(1) space.",
            },
        ],
        exercises=[
            {"id": "ll-e1", "prompt": "Find the middle node of a singly linked list in one traversal.", "hint": "Advance slow by 1 while fast advances by 2.", "expectedOutcome": "When fast reaches tail, slow sits cleanly at midpoint."},
        ],
        code={
            "python": "dummy = ListNode(0, head)\nprev, cur = dummy, head",
            "java": "ListNode reverse(ListNode head) {\n  ListNode prev = null, curr = head;\n  while (curr != null) { ListNode n = curr.next; curr.next = prev; prev = curr; curr = n; }\n  return prev;\n}",
            "javascript": "function reverseList(head) {\n  let prev = null, curr = head;\n  while (curr) { const nxt = curr.next; curr.next = prev; prev = curr; curr = nxt; }\n  return prev;\n}",
        },
        complexity={"time": "O(n) traversal / O(1) splice", "space": "O(1) iterative pointers"},
        real_world="Browser forward/back history, LRU caches, and OS kernel free-block chains.",
        common_mistakes=[
            "Overwriting `curr.next` before caching `nxt = curr.next`, losing the remainder of the list.",
            "Accessing `fast.next.next` without checking both `fast` and `fast.next` are non-null.",
        ],
        interview_tips=["Always draw 3 nodes on scratch paper (`prev -> curr -> nxt`) before typing pointer swaps."],
        quiz=[
            {"question": "Why does Floyd's algorithm guarantee fast and slow meet inside a cycle?", "options": ["Fast skips odd nodes", "Their relative speed gap closes the cycle distance by 1 step per iteration", "Slow resets to head", "Fast uses a HashSet"], "correctOptionIndex": 1, "explanation": "Moving +2 vs +1 shrinks their cycle separation by 1 every tick until separation hits 0."},
            {"question": "Which data structure pairs with Doubly Linked Lists to give O(1) LRU Cache get/put?", "options": ["Binary Heap", "HashMap mapping key -> node reference", "Trie", "Stack"], "correctOptionIndex": 1, "explanation": "HashMap finds the node in O(1), and the doubly linked list moves/evicts it in O(1)."},
        ],
        summary_recap="Cache `next` pointers before rewiring, use dummy sentinels for clean head handling, and use fast/slow probes for cycles and midpoints.",
    ),
    _make_topic(
        topic_id="stack",
        title="Stack (LIFO) & Monotonic Stacks",
        category="DSA Linear",
        difficulty="Medium",
        duration="30 mins",
        summary="Last-In-First-Out push/pop mechanics, bracket validation, expression evaluation, and monotonic next-greater element scans.",
        objectives=[
            "Implement O(1) push, pop, and peek using arrays/deques",
            "Validate balanced brackets and undo histories cleanly",
            "Solve Next Greater Element & Daily Temperatures in O(n) via a Monotonic Decreasing Stack",
        ],
        prerequisites=["arrays"],
        definition=(
            "A Stack restricts insertions and removals strictly to one end (the top) following Last-In, First-Out (LIFO). "
            "Monotonic stacks preserve increasing or decreasing invariants by popping dominated items before pushing."
        ),
        why_it_matters="Essential for compiler parsing, recursion simulation, histogram largest-rectangle, and O(n) monotonic scans.",
        analogy="A vertical stack of cafeteria trays: you place a clean tray on top and always pick the topmost tray off first.",
        step_by_step=[
            "Push opening tokens or unresolved element indices onto the stack.",
            "Before accessing `stack[-1]` or popping, verify `len(stack) > 0`.",
            "For monotonic queries, pop indices while the new incoming element resolves their condition.",
        ],
        examples=[
            {
                "title": "Balanced Parentheses Check",
                "scenario": "Validate nested brackets `()[]{}` cleanly.",
                "code": "def is_valid(s: str) -> bool:\n    pairs = {')': '(', ']': '[', '}': '{'}\n    st = []\n    for ch in s:\n        if ch in pairs:\n            if not st or st.pop() != pairs[ch]:\n                return False\n        else:\n            st.append(ch)\n    return not st",
                "expected": "is_valid('({[]})') -> True; is_valid('([)]') -> False",
            },
            {
                "title": "Next Greater Element (Monotonic Stack)",
                "scenario": "Find nearest larger number to the right in one O(n) pass.",
                "code": "def next_greater(nums: list[int]) -> list[int]:\n    res = [-1] * len(nums)\n    st = []\n    for i, x in enumerate(nums):\n        while st and nums[st[-1]] < x:\n            res[st.pop()] = x\n        st.append(i)\n    return res",
                "expected": "next_greater([2, 1, 5]) -> [5, 5, -1]",
            },
        ],
        exercises=[
            {"id": "stk-e1", "prompt": "Evaluate a Reverse Polish Notation token array `['2','1','+','3','*']`.", "hint": "Push numbers; on operators pop two operands cleanly in right/left order.", "expectedOutcome": "Evaluates cleanly to 9."},
        ],
        code={
            "python": "stack = []\nstack.append(10)\ntop = stack.pop()",
            "java": "Deque<Integer> st = new ArrayDeque<>();\nst.push(10);\nint top = st.pop();",
            "javascript": "const st = [];\nst.push(10);\nconst top = st.pop();",
        },
        complexity={"time": "O(1) push/pop; O(n) monotonic total", "space": "O(n) worst case"},
        real_world="Function call stacks, browser back history, IDE undo buffers, and syntax parsers.",
        common_mistakes=[
            "Calling `pop()` on an empty stack causing IndexError / EmptyStackException.",
            "Returning `True` for `is_valid('(')` by forgetting the final `not stack` emptiness check.",
        ],
        interview_tips=["Note that every item is pushed and popped at most once in a monotonic stack, proving O(n) amortized time despite nested while-loops."],
        quiz=[
            {"question": "Why does a nested `while` inside a `for` loop in Monotonic Stack still take O(n) overall time?", "options": ["Binary search skips elements", "Each element enters and leaves the stack at most once", "Loops stop halfway", "Stack sorts items automatically"], "correctOptionIndex": 1, "explanation": "With at most n pushes and n pops across the entire run, total work is bounded by 2n = O(n)."},
            {"question": "Which stack class should Java developers prefer over legacy synchronized `java.util.Stack`?", "options": ["ArrayDeque", "TreeSet", "PriorityQueue", "Vector"], "correctOptionIndex": 0, "explanation": "`ArrayDeque` avoids synchronized per-call overhead and is faster for single-threaded stacks."},
        ],
        summary_recap="Stacks enforce LIFO order in O(1); storing unresolved indices unlocks O(n) monotonic range algorithms.",
    ),
    _make_topic(
        topic_id="queue",
        title="Queue (FIFO), Circular Buffers & Deque",
        category="DSA Linear",
        difficulty="Medium",
        duration="30 mins",
        summary="First-In-First-Out scheduling, O(1) double-ended deque operations, circular ring buffers, and sliding-window maximums.",
        objectives=[
            "Distinguish FIFO Queue vs LIFO Stack use cases in BFS and task scheduling",
            "Avoid O(n) array `pop(0)` overhead by using `collections.deque` or circular modulo indices",
            "Maintain monotonic descending deques for Sliding Window Maximum",
        ],
        prerequisites=["arrays", "stack"],
        definition=(
            "A Queue processes items in First-In, First-Out (FIFO) order: enqueue at rear, dequeue from front. "
            "A Deque (double-ended queue) supports O(1) push/pop at both front and rear."
        ),
        why_it_matters="BFS graph/tree shortest paths, rate limiters, async message brokers, and sliding window extrema all depend on queues/deques.",
        analogy="A ticket counter line: whoever arrives first is served first; no cutting in front.",
        step_by_step=[
            "Use `collections.deque` in Python (`LinkedList`/`ArrayDeque` in Java), never dynamic array shift.",
            "In fixed-size ring buffers, wrap pointers cleanly via `(idx + 1) % capacity`.",
            "In sliding window max, evict front indices older than window start AND pop smaller tail indices.",
        ],
        examples=[
            {
                "title": "Level-Order Queue Pattern",
                "scenario": "Process FIFO tasks batch by batch cleanly.",
                "code": "from collections import deque\nq = deque(['task1', 'task2'])\nq.append('task3')\nfirst = q.popleft()  # 'task1'",
                "expected": "O(1) append and O(1) popleft without shifting.",
            },
            {
                "title": "Sliding Window Maximum via Monotonic Deque",
                "scenario": "Find the max inside every contiguous window of width k in O(n) time.",
                "code": "from collections import deque\ndef max_window(nums, k):\n    dq, out = deque(), []\n    for i, x in enumerate(nums):\n        while dq and nums[dq[-1]] <= x: dq.pop()\n        dq.append(i)\n        if dq[0] <= i - k: dq.popleft()\n        if i >= k - 1: out.append(nums[dq[0]])\n    return out",
                "expected": "max_window([1,3,-1,-3,5,3,6,7], 3) -> [3,3,5,5,6,7]",
            },
        ],
        exercises=[
            {"id": "que-e1", "prompt": "Design a circular queue of capacity k storing rear & front pointers without resizing.", "hint": "Keep `(front + count - 1) % k` or empty vs full count tracking.", "expectedOutcome": "O(1) enQueue, deQueue, Front, Rear."},
        ],
        code={
            "python": "from collections import deque\nq = deque()\nq.append(1)\nval = q.popleft()",
            "java": "Queue<Integer> q = new ArrayDeque<>();\nq.offer(1);\nint val = q.poll();",
            "javascript": "// Prefer index head pointer over array.shift() in hot loops\nconst q = []; let head = 0; q.push(1); const val = q[head++];",
        },
        complexity={"time": "O(1) enqueue / dequeue", "space": "O(n) stored elements"},
        real_world="Print/CPU scheduling queues, Kafka/RabbitMQ task pipelines, and API rate-limit sliding windows.",
        common_mistakes=[
            "Calling Python `list.pop(0)` or JS `Array.shift()` inside BFS loops, degrading O(V+E) into O(V^2).",
            "Forgetting modulo `% cap` wrap-around in circular ring buffers.",
        ],
        interview_tips=["Mention upfront why `deque.popleft()` is O(1) whereas `list.pop(0)` shifts N elements."],
        quiz=[
            {"question": "Why is `list.pop(0)` slow in Python for large BFS queues?", "options": ["Lists cannot hold integers", "Removing index 0 shifts every remaining element left in O(n)", "Lists serialize JSON per pop", "Python forbids pop(0) in threads"], "correctOptionIndex": 1, "explanation": "Dynamic contiguous arrays shift remaining N-1 references on front removal; `deque` uses doubly-linked blocks in O(1)."},
            {"question": "Which operation wraps an index inside a capacity-K circular buffer?", "options": ["idx * cap", "(idx + 1) % cap", "idx // 2", "cap - idx"], "correctOptionIndex": 1, "explanation": "Modulo arithmetic returns index `cap` cleanly back to `0`."},
        ],
        summary_recap="Queues guarantee FIFO fairness in O(1) via deques or modulo ring buffers; monotonic deques track sliding window extrema in O(n).",
    ),
    _make_topic(
        topic_id="hashing",
        title="Hashing, Hash Tables & Collision Handling",
        category="DSA Linear",
        difficulty="Easy",
        duration="35 mins",
        summary="Hash functions, chaining vs open addressing, load factors, Two Sum trade-offs, and prefix-sum lookup.",
        objectives=[
            "Trade O(n) space for O(1) average lookup to beat quadratic search loops",
            "Explain collision handling (Separate Chaining vs Linear Probing) and rehashing",
            "Combine HashMaps with Prefix Sums to count exact target subarrays",
        ],
        prerequisites=["arrays"],
        definition=(
            "A Hash Table maps keys through a deterministic hash function `h(key) % buckets` into array slots for O(1) expected read/write. "
            "Because distinct keys can collide on the same bucket, engines use chaining or probing and resize when load factor passes threshold (~0.75)."
        ),
        why_it_matters="Fast lookup, deduplication, caching, Two Sum, and Subarray Sum Equals K appear in nearly every screening assessment.",
        analogy="An organized coat check dividing coats by ticket's last two digits: most racks hold 1 coat so retrieval is instant.",
        step_by_step=[
            "Verify keys are immutable/hashable before inserting into a Set or Dict.",
            "Store `complement -> index` or `prefix_sum -> frequency` as you sweep arrays once.",
            "Initialize `{0: 1}` in subarray prefix count maps so subarrays starting at index 0 count cleanly.",
        ],
        examples=[
            {
                "title": "Two Sum in Single O(n) Pass",
                "scenario": "Find indices whose elements add up to target.",
                "code": "def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        need = target - x\n        if need in seen: return [seen[need], i]\n        seen[x] = i\n    return []",
                "expected": "two_sum([2, 7, 11, 15], 9) -> [0, 1]",
            },
            {
                "title": "Group Anagrams by Canonical Signature",
                "scenario": "Bucket words sharing identical sorted letter signatures.",
                "code": "from collections import defaultdict\ndef group_anagrams(words):\n    buckets = defaultdict(list)\n    for w in words: buckets[''.join(sorted(w))].append(w)\n    return list(buckets.values())",
                "expected": "['eat','tea','ate'] grouped together cleanly.",
            },
        ],
        exercises=[
            {"id": "hsh-e1", "prompt": "Count subarrays whose sum equals k using negative and positive integers.", "hint": "Maintain running sum and lookup `running - k` inside a frequency dict initialized with `{0: 1}`.", "expectedOutcome": "O(n) time and O(n) space."},
        ],
        code={
            "python": "counts = {}\nfor x in items:\n    counts[x] = counts.get(x, 0) + 1",
            "java": "Map<Integer, Integer> seen = new HashMap<>();\nfor (int i = 0; i < nums.length; i++) seen.put(nums[i], i);",
            "javascript": "const map = new Map();\nitems.forEach((x) => map.set(x, (map.get(x) || 0) + 1));",
        },
        complexity={"time": "O(1) average / O(n) worst collision", "space": "O(n) entries"},
        real_world="Redis caches, database hash joins, compiler symbol tables, and rate-limiter counters.",
        common_mistakes=[
            "Putting mutable lists or arrays as dictionary keys (`TypeError: unhashable type`).",
            "Missing `{0: 1}` base seed in Subarray Sum Equals K maps.",
        ],
        interview_tips=["Discuss worst-case O(n) hash collisions and how Java 8+ balances buckets with >=8 nodes into Red-Black trees."],
        quiz=[
            {"question": "Why must dictionary/HashMap keys generally be immutable?", "options": ["Saves disk space", "Mutating a key changes its hash after placement, making future lookups fail", "Garbage collector ignores mutables", "Immutable keys skip CPU cache"], "correctOptionIndex": 1, "explanation": "If `hash(key)` mutates post-insertion, the bucket index no longer matches where the entry was stored."},
            {"question": "What happens when a HashMap's load factor exceeds its resize threshold (e.g. 0.75)?", "options": ["Duplicates are dropped", "Buckets double and keys are rehashed into the larger table", "It converts to Stack", "Reads freeze permanently"], "correctOptionIndex": 1, "explanation": "Rehashing spreads entries across ~2x slots to preserve O(1) expected chain length."},
        ],
        summary_recap="Hash tables convert nested scans into O(1) expected lookups; guard key immutability and initialize prefix base states cleanly.",
    ),
    _make_topic(
        topic_id="recursion",
        title="Recursion, Recurrence Trees & Call Stack",
        category="Non-Linear",
        difficulty="Medium",
        duration="35 mins",
        summary="Base cases, stack frames, branching recurrences, divide-and-conquer, and avoiding stack overflow.",
        objectives=[
            "Design mathematically sound base cases before writing recursive transitions",
            "Trace call stack depth to determine true auxiliary space complexity",
            "Convert redundant overlapping recursion cleanly into memoization",
        ],
        prerequisites=["stack"],
        definition=(
            "Recursion solves a problem by reducing it into smaller self-similar subproblems until hitting an explicit base case. "
            "Each pending call pushes local parameters and return addresses onto the runtime Call Stack."
        ),
        why_it_matters="Trees, graphs, MergeSort, QuickSort, backtracking, and DP all stem directly from recursive recurrence thinking.",
        analogy="Russian nesting dolls: open one doll to find a smaller identical doll until reaching the solid center doll (base case).",
        step_by_step=[
            "Define exact base case inputs that return immediately without further calls.",
            "Verify every recursive step strictly shrinks distance toward the base case.",
            "Calculate space complexity as O(max tree height) rather than assuming O(1).",
        ],
        examples=[
            {
                "title": "Binary Exponentiation O(log n)",
                "scenario": "Compute x^n cleanly by halving exponent n.",
                "code": "def fast_pow(x: float, n: int) -> float:\n    if n == 0: return 1.0\n    if n < 0: return 1.0 / fast_pow(x, -n)\n    half = fast_pow(x, n // 2)\n    return half * half if n % 2 == 0 else half * half * x",
                "expected": "fast_pow(2, 10) -> 1024.0 in 4 recursive depth frames.",
            },
            {
                "title": "Flattening Nested Subproblem Sum",
                "scenario": "Sum nested integer lists recursively.",
                "code": "def nested_sum(items):\n    total = 0\n    for el in items:\n        total += nested_sum(el) if isinstance(el, list) else el\n    return total",
                "expected": "nested_sum([1, [2, [3, 4]]]) -> 10",
            },
        ],
        exercises=[
            {"id": "rec-e1", "prompt": "Generate all valid pairs of n well-formed parentheses.", "hint": "Track `(open_used, close_used)` and only allow closing when `close_used < open_used`.", "expectedOutcome": "Outputs Catalan-number valid combinations cleanly."},
        ],
        code={
            "python": "def factorial(n: int) -> int:\n    if n <= 1: return 1\n    return n * factorial(n - 1)",
            "java": "int fact(int n) { return n <= 1 ? 1 : n * fact(n - 1); }",
            "javascript": "const fact = (n) => (n <= 1 ? 1 : n * fact(n - 1));",
        },
        complexity={"time": "O(number of calls)", "space": "O(max stack depth)"},
        real_world="JSON/DOM tree traversal, directory crawling, compilers (AST evaluation), and divide-and-conquer engines.",
        common_mistakes=[
            "Missing or unreachable base case causing RecursionError / StackOverflowError.",
            "Ignoring O(recursion_depth) call stack RAM when claiming O(1) space complexity.",
        ],
        interview_tips=["Sketch the recurrence call tree for a small n=3 input to reveal overlapping calls immediately."],
        quiz=[
            {"question": "What determines the auxiliary space complexity of pure recursion (ignoring output)?", "options": ["Always O(1)", "Maximum simultaneous call stack depth (height of recursion tree)", "Total number of subproblems ever run", "Heap garbage count"], "correctOptionIndex": 1, "explanation": "Frames pop on return, so peak RAM depends on the deepest path from root to leaf."},
            {"question": "Why does naive recursive `fib(n-1) + fib(n-2)` run in exponential time?", "options": ["Because addition is slow", "Identical subproblems (`fib(k)`) are recomputed redundantly across both branches", "Python blocks tail recursion", "Stack overflows at 5"], "correctOptionIndex": 1, "explanation": "Without caching (memoization), the binary call tree grows ~O(1.618^n)."},
        ],
        summary_recap="Sound base cases + strictly shrinking progress keep recursion safe; stack depth dictates memory usage.",
    ),
    _make_topic(
        topic_id="trees",
        title="Binary Trees & DFS/BFS Traversals",
        category="Non-Linear",
        difficulty="Medium",
        duration="45 mins",
        summary="Root/leaf hierarchy, Preorder/Inorder/Postorder DFS vs Level-Order BFS, height, diameter, and LCA.",
        objectives=[
            "Traverse trees cleanly in Preorder, Inorder, Postorder, and Level-Order (BFS)",
            "Distinguish top-down parameter passing from bottom-up return aggregation",
            "Compute tree depth, balanced checks, and Lowest Common Ancestor (LCA)",
        ],
        prerequisites=["recursion", "queue"],
        definition=(
            "A Binary Tree is an acyclic connected graph rooted at one node where every node has at most left and right children. "
            "DFS explores deep paths first via recursion/stack, while BFS sweeps level-by-level with a FIFO queue."
        ),
        why_it_matters="Hierarchical JSON/DOM structures, file trees, and divide-and-conquer recursive tree decompositions are top interview questions.",
        analogy="An org chart: you can inspect whole teams layer-by-layer (CEO -> VPs -> Managers = BFS) or audit one reporting chain all the way to interns first (DFS).",
        step_by_step=[
            "Always handle empty root `if not root: return base_value` cleanly at the top.",
            "Use Postorder (left + right then combine) for height, balanced check, and diameter.",
            "Use Queue with `for _ in range(len(q))` snapshot loop for per-level grouping in BFS.",
        ],
        examples=[
            {
                "title": "Max Depth (Bottom-Up Postorder)",
                "scenario": "Compute height cleanly from leaves up to root.",
                "code": "def max_depth(root) -> int:\n    if not root: return 0\n    return 1 + max(max_depth(root.left), max_depth(root.right))",
                "expected": "Empty tree -> 0; single root -> 1.",
            },
            {
                "title": "Level Order Traversal (BFS Queue)",
                "scenario": "Collect node values grouped row by row.",
                "code": "from collections import deque\ndef level_order(root):\n    if not root: return []\n    q, levels = deque([root]), []\n    while q:\n        row = []\n        for _ in range(len(q)):\n            node = q.popleft()\n            row.append(node.val)\n            if node.left: q.append(node.left)\n            if node.right: q.append(node.right)\n        levels.append(row)\n    return levels",
                "expected": "Returns [[root], [left, right], ...] cleanly.",
            },
        ],
        exercises=[
            {"id": "tre-e1", "prompt": "Find the diameter (longest path in edges between any two nodes) of a binary tree.", "hint": "Track global `max(best, left_h + right_h)` inside recursive height function.", "expectedOutcome": "Single O(n) DFS pass rather than O(n^2) recomputation."},
        ],
        code={
            "python": "def inorder(root, out):\n    if not root: return\n    inorder(root.left, out)\n    out.append(root.val)\n    inorder(root.right, out)",
            "java": "void inorder(TreeNode r, List<Integer> out) {\n  if (r == null) return;\n  inorder(r.left, out); out.add(r.val); inorder(r.right, out);\n}",
            "javascript": "function inorder(r, out = []) {\n  if (!r) return out;\n  inorder(r.left, out); out.push(r.val); inorder(r.right, out); return out;\n}",
        },
        complexity={"time": "O(n) visits every node once", "space": "O(h) DFS / O(w) BFS queue width"},
        real_world="Browser HTML DOM, compiler Abstract Syntax Trees, and file directories.",
        common_mistakes=[
            "Recomputing `height(left)` inside every node independently resulting in O(n^2) time.",
            "Forgetting `len(q)` snapshot before iterating a BFS level loop.",
        ],
        interview_tips=["Mention space complexity differences: O(log n) for balanced trees vs O(n) for skewed chains."],
        quiz=[
            {"question": "Which traversal collects nodes horizontally layer by layer from top to bottom?", "options": ["Preorder DFS", "Postorder DFS", "Level-Order BFS using a Queue", "Inorder DFS"], "correctOptionIndex": 2, "explanation": "A FIFO Queue explores all distance-k children before moving to depth k+1."},
            {"question": "Why compute diameter inside one Postorder height DFS instead of calling `height()` separately per node?", "options": ["Postorder skips leaves", "Separately calling height per node degrades O(n) to O(n^2) on skewed trees", "Inorder is faster than Postorder", "Queue removes cycles"], "correctOptionIndex": 1, "explanation": "Each node computes height once and updates best left+right path simultaneously in O(n)."},
        ],
        summary_recap="Trees decompose naturally into null base cases plus left/right subtree combinations.",
    ),
    _make_topic(
        topic_id="bst",
        title="Binary Search Trees (BST) & Range Invariants",
        category="Non-Linear",
        difficulty="Medium",
        duration="45 mins",
        summary="Ordered left < root < right subtree invariant, O(log n) lookup, sorted inorder projection, and validation traps.",
        objectives=[
            "Validate true subtree `(low, high)` bounds rather than checking only immediate children",
            "Extract sorted elements via Inorder DFS and find k-th smallest values",
            "Contrast average O(log n) balanced lookup vs skewed O(n) worst case",
        ],
        prerequisites=["trees", "binary-search"],
        definition=(
            "A Binary Search Tree enforces strictly ordered invariants across entire subtrees: every node inside `root.left` is smaller than `root.val`, "
            "and every node inside `root.right` is larger than `root.val`. An Inorder traversal of a valid BST yields ascending order."
        ),
        why_it_matters="Explains how databases and language ordered maps (`TreeMap`, `std::set`) preserve sorted lookups dynamically.",
        analogy="A phonebook shelf where volumes A–L always sit left of M and N–Z always sit right of M at every shelf level.",
        step_by_step=[
            "Pass inherited `(min_allowed, max_allowed)` interval bounds recursively down each branch.",
            "Use Inorder (`left -> node -> right`) whenever asked for k-th smallest or sorted range.",
            "Leverage both values vs current root to find BST LCA in O(h) height without extra memory.",
        ],
        examples=[
            {
                "title": "Validate BST with Bound Ranges",
                "scenario": "Avoid the trap of checking only `root.left.val < root.val`.",
                "code": "def is_valid_bst(node, lo=float('-inf'), hi=float('inf')):\n    if not node: return True\n    if not (lo < node.val < hi): return False\n    return is_valid_bst(node.left, lo, node.val) and is_valid_bst(node.right, node.val, hi)",
                "expected": "Catches invalid deep nodes violating ancestor boundaries.",
            },
            {
                "title": "BST Lowest Common Ancestor",
                "scenario": "Step down single side until p and q diverge around current node.",
                "code": "def bst_lca(root, p, q):\n    cur = root\n    while cur:\n        if p < cur.val and q < cur.val: cur = cur.left\n        elif p > cur.val and q > cur.val: cur = cur.right\n        else: return cur",
                "expected": "O(h) time and O(1) space without full DFS.",
            },
        ],
        exercises=[
            {"id": "bst-e1", "prompt": "Return the k-th smallest element in a valid BST cleanly.", "hint": "Stop an iterative or recursive Inorder walk as soon as visited count hits k.", "expectedOutcome": "O(h + k) time without scanning larger subtrees."},
        ],
        code={
            "python": "def search_bst(root, val):\n    while root and root.val != val:\n        root = root.left if val < root.val else root.right\n    return root",
            "java": "TreeNode searchBST(TreeNode r, int v) {\n  while (r != null && r.val != v) r = v < r.val ? r.left : r.right;\n  return r;\n}",
            "javascript": "function searchBST(r, v) {\n  while (r && r.val !== v) r = v < r.val ? r.left : r.right;\n  return r;\n}",
        },
        complexity={"time": "O(h) -> O(log n) balanced, O(n) skewed", "space": "O(1) iterative / O(h) recursive"},
        real_world="Java TreeMap / C++ std::map / B-Tree range scan foundations.",
        common_mistakes=[
            "Checking ONLY immediate child `node.left.val < node.val` while missing a right-child's left grandchild exceeding root!",
        ],
        interview_tips=["Mention self-balancing trees (AVL / Red-Black) when asked how production maps prevent O(n) sorted insertion skew."],
        quiz=[
            {"question": "Why does checking only `node.left.val < node.val < node.right.val` fail to validate a BST?", "options": ["Recursion skips leaves", "A deeper descendant in left subtree could still exceed an ancestor's root value", "Equal keys always cause loops", "BFS runs faster"], "correctOptionIndex": 1, "explanation": "Subtree min/max `(lo, hi)` bounds ensure all ancestors' constraints propagate down cleanly."},
            {"question": "What traversal produces keys of a valid BST in ascending sorted order?", "options": ["Preorder", "Postorder", "Inorder", "Reverse BFS"], "correctOptionIndex": 2, "explanation": "Visiting left (smaller) -> root -> right (larger) yields sorted sequence."},
        ],
        summary_recap="Propagate `(min, max)` invariants top-down and exploit sorted BST splits for O(h) searches and LCA.",
    ),
    _make_topic(
        topic_id="heaps",
        title="Heaps & Priority Queues (Top-K)",
        category="Non-Linear",
        difficulty="Medium",
        duration="40 mins",
        summary="Binary heap array layout (`2i+1`, `2i+2`), O(log n) sift-up/down, O(n) heapify, and Top-K streaming patterns.",
        objectives=[
            "Understand how complete binary heaps map cleanly onto compact flat arrays",
            "Build O(N log K) Top-K algorithms using a bounded size-K Min-Heap",
            "Use negative inversion in Python `heapq` (Min-Heap) when Max-Heap behavior is required",
        ],
        prerequisites=["arrays", "trees"],
        definition=(
            "A Binary Heap is a complete tree stored inside an array where every parent strictly dominates its children (Min-Heap: parent <= children; Max-Heap: parent >= children). "
            "Peeking the extreme element takes O(1), while push/pop maintains heap order in O(log n)."
        ),
        why_it_matters="Essential for Top-K Frequent Elements, Merge K Sorted Lists, Median Stream, and Dijkstra's Shortest Path.",
        analogy="An ER triage desk: regardless of arrival order, the highest-priority patient always sits next at the front without sorting the whole waiting room.",
        step_by_step=[
            "For K-Largest elements, use a MIN-HEAP bounded strictly at length K (pop whenever size > K).",
            "For Median of Data Stream, balance lower-half Max-Heap against upper-half Min-Heap.",
            "Remember `heapq.heapify(arr)` builds a heap bottom-up in O(n), faster than N individual pushes.",
        ],
        examples=[
            {
                "title": "K-th Largest Element with Size-K Min-Heap",
                "scenario": "Avoid sorting N elements when K << N.",
                "code": "import heapq\ndef kth_largest(nums, k):\n    pq = []\n    for x in nums:\n        heapq.heappush(pq, x)\n        if len(pq) > k: heapq.heappop(pq)\n    return pq[0]",
                "expected": "Runs in O(N log K) time and O(K) space.",
            },
            {
                "title": "Max-Heap Emulation via Negation in Python",
                "scenario": "Pop largest numbers first using Python's min-heap stdlib.",
                "code": "import heapq\nmax_h = [-x for x in [4, 1, 9]]\nheapq.heapify(max_h)\nlargest = -heapq.heappop(max_h)  # 9",
                "expected": "O(n) heapify + O(log n) pop.",
            },
        ],
        exercises=[
            {"id": "hp-e1", "prompt": "Explain how to merge K sorted linked lists in O(N log K) time.", "hint": "Keep `(val, list_idx, node)` inside a Min-Heap of size at most K.", "expectedOutcome": "Each node enters and exits heap once in O(log K)."},
        ],
        code={
            "python": "import heapq\nh = []\nheapq.heappush(h, 5)\nmin_val = heapq.heappop(h)",
            "java": "PriorityQueue<Integer> pq = new PriorityQueue<>();\npq.offer(5);\nint min = pq.poll();",
            "javascript": "// Custom BinaryHeap wrapper or sorted insert; JS has no built-in stdlib PriorityQueue",
        },
        complexity={"time": "O(1) peek / O(log n) push/pop / O(n) heapify", "space": "O(k) or O(n)"},
        real_world="Task schedulers, Dijkstra routing, streaming top-K analytics, and rate-limit priority queues.",
        common_mistakes=[
            "Using a Max-Heap of size N for Top-K instead of a bounded Min-Heap of size K (uses unnecessary space/time).",
            "Pushing non-comparable objects `(val, node)` without tie-breaker index causing TypeError when values match in Python.",
        ],
        interview_tips=["Always explain WHY Top-K Largest uses a Min-Heap (evicting the smallest leaves top K largest standing!)."],
        quiz=[
            {"question": "To find the K LARGEST items from a stream of 1 million scores in minimal RAM, which heap should you keep at size K?", "options": ["Max-Heap of size N", "Min-Heap bounded to size K", "Sorted Linked List", "Monotonic Stack"], "correctOptionIndex": 1, "explanation": "A Min-Heap of size K keeps its root as the smallest of the top K, popping anything smaller in O(log K)."},
            {"question": "What is the time complexity of building a heap from an existing size-N array via bottom-up `heapify`?", "options": ["O(1)", "O(log N)", "O(N)", "O(N log N)"], "correctOptionIndex": 2, "explanation": "Most nodes sit near bottom leaves requiring 0-1 swaps; the geometric series converges to O(N)."},
        ],
        summary_recap="Size-K bounded heaps solve streaming Top-K in O(N log K) and power shortest-path priority selection.",
    ),
    _make_topic(
        topic_id="graphs",
        title="Graphs: Adjacency Lists, BFS, DFS & Shortest Paths",
        category="Non-Linear",
        difficulty="Hard",
        duration="55 mins",
        summary="Directed/undirected adjacency lists, visited sets against cycles, topological sort (Kahn's), and Dijkstra routing.",
        objectives=[
            "Model entities and relations cleanly as Adjacency Lists (O(V+E)) vs Matrices (O(V^2))",
            "Prevent infinite loops in cyclic graphs using visited sets before pushing",
            "Pick BFS (unweighted shortest path), Topological Sort (DAG dependencies), or Dijkstra (positive weights)",
        ],
        prerequisites=["queue", "trees", "heaps"],
        definition=(
            "A Graph `G = (V, E)` models arbitrary pairwise relationships between vertices via edges, supporting cycles, components, weights, and directionality. "
            "Unlike trees, traversals MUST record `visited` states to avoid revisiting cyclic paths."
        ),
        why_it_matters="Models social networks, build dependencies, course prerequisites, grid islands, and map routing — high-weight interview rounds.",
        analogy="A city transit network: intersections are vertices, one-way/two-way roads are edges, and marking visited stations stops endless loops.",
        step_by_step=[
            "Mark nodes `visited` IMMEDIATELY upon enqueueing in BFS to avoid queueing duplicates.",
            "In grids, treat `(r, c)` tuples with 4-direction offsets cleanly as implicit graphs.",
            "For dependency order (DAG), run Kahn's BFS starting from `in_degree == 0` nodes.",
        ],
        examples=[
            {
                "title": "Grid Islands Count (DFS Flood Fill)",
                "scenario": "Count connected land clusters in a 2D map.",
                "code": "def num_islands(grid):\n    rows, cols, count = len(grid), len(grid[0]), 0\n    def sink(r, c):\n        if r < 0 or c < 0 or r >= rows or c >= cols or grid[r][c] != '1': return\n        grid[r][c] = '0'\n        for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)): sink(r+dr, c+dc)\n    for r in range(rows):\n        for c in range(cols):\n            if grid[r][c] == '1': count += 1; sink(r, c)\n    return count",
                "expected": "O(R*C) single flood pass.",
            },
            {
                "title": "Dijkstra Shortest Path (Positive Weights)",
                "scenario": "Expand minimum accumulated distance edge using a Min-Heap.",
                "code": "import heapq\ndef dijkstra(adj, src):\n    dist = {src: 0}; pq = [(0, src)]\n    while pq:\n        d, u = heapq.heappop(pq)\n        if d > dist[u]: continue\n        for v, w in adj[u]:\n            nd = d + w\n            if nd < dist.get(v, float('inf')):\n                dist[v] = nd; heapq.heappush(pq, (nd, v))\n    return dist",
                "expected": "O((V + E) log V) shortest weighted distances.",
            },
        ],
        exercises=[
            {"id": "grp-e1", "prompt": "Detect whether Course Schedule prerequisite pairs contain a cycle.", "hint": "Use Kahn's algorithm: if topological count visited < total courses, a cycle blocked dependencies.", "expectedOutcome": "Returns False on cycles cleanly in O(V+E)."},
        ],
        code={
            "python": "from collections import deque\ndef bfs(adj, start):\n    q, vis = deque([start]), {start}\n    while q:\n        u = q.popleft()\n        for v in adj[u]:\n            if v not in vis: vis.add(v); q.append(v)",
            "java": "Queue<Integer> q = new ArrayDeque<>(List.of(start));\nboolean[] vis = new boolean[n]; vis[start] = true;",
            "javascript": "const q = [start], vis = new Set([start]);\nwhile (q.length) { const u = q.shift(); for (const v of adj[u]) if (!vis.has(v)) { vis.add(v); q.push(v); } }",
        },
        complexity={"time": "O(V + E) BFS/DFS / O((V+E)log V) Dijkstra", "space": "O(V + E) adjacency list"},
        real_world="Package dependency managers (npm/pip), GPS maps routing, social graph recommendations, and network topology.",
        common_mistakes=[
            "Forgetting `if d > dist[u]: continue` in Dijkstra, causing stale heap pop waste.",
            "Using Dijkstra when negative edge weights exist (requires Bellman-Ford).",
        ],
        interview_tips=["State upfront why Adjacency Lists beat Matrices for sparse real-world graphs."],
        quiz=[
            {"question": "Which algorithm computes shortest unweighted hop distances in a graph?", "options": ["DFS", "BFS (Breadth-First Search)", "QuickSort", "Inorder"], "correctOptionIndex": 1, "explanation": "BFS explores vertices in strictly non-decreasing distance from source."},
            {"question": "When does Dijkstra's greedy shortest-path guarantee break?", "options": ["Sparse graphs", "Undirected edges", "Negative edge weights", "Disconnected components"], "correctOptionIndex": 2, "explanation": "Dijkstra assumes popping the smallest distance node cannot later be reduced by negative edges."},
        ],
        summary_recap="Track visited sets against cycles; match BFS to hops, Kahn's to DAG ordering, and Dijkstra to positive-weight shortest paths.",
    ),
    _make_topic(
        topic_id="sorting",
        title="Sorting Algorithms, Stability & Partitions",
        category="Algorithms",
        difficulty="Medium",
        duration="45 mins",
        summary="Comparison lower bounds O(n log n), MergeSort divide-and-conquer, QuickSort pivot partitioning, and Dutch National Flag.",
        objectives=[
            "Contrast MergeSort (stable, guaranteed O(n log n), O(n) space) vs QuickSort (in-place average O(n log n), O(n^2) bad pivot)",
            "Explain stability and why library TimSort exploits pre-sorted runs",
            "Use QuickSelect / 3-way partition for K-th elements and 0/1/2 color sorting",
        ],
        prerequisites=["arrays", "recursion"],
        definition=(
            "Sorting arranges items into monotonic order. Comparison-based sorts cannot beat O(n log n) in general, "
            "whereas Counting/Radix sorts achieve linear time on bounded integer keys."
        ),
        why_it_matters="Sorting unlocks Two Pointers, Binary Search, Merge Intervals, and custom multi-key comparators.",
        analogy="MergeSort splits a shuffled deck cleanly down to single cards and zips sorted halves together; QuickSort picks a divider card and tosses smaller cards left, larger right.",
        step_by_step=[
            "For MergeSort: recurse left/right halves, then merge via two index pointers.",
            "For QuickSort: pick randomized pivot to evade sorted-input O(n^2) worst case.",
            "Check stability whenever equal keys carry secondary ordering (e.g., sort by name then date).",
        ],
        examples=[
            {
                "title": "MergeSort (Stable Guaranteed O(n log n))",
                "scenario": "Split recursively and merge sorted halves cleanly.",
                "code": "def merge_sort(arr):\n    if len(arr) <= 1: return arr\n    mid = len(arr) // 2\n    L, R = merge_sort(arr[:mid]), merge_sort(arr[mid:])\n    out, i, j = [], 0, 0\n    while i < len(L) and j < len(R):\n        if L[i] <= R[j]: out.append(L[i]); i += 1\n        else: out.append(R[j]); j += 1\n    return out + L[i:] + R[j:]",
                "expected": "Stable O(n log n) guaranteed across sorted/reverse/random inputs.",
            },
            {
                "title": "Merge Overlapping Intervals",
                "scenario": "Sort intervals by start time, then coalesce touching ends.",
                "code": "def merge_intervals(iv):\n    iv.sort(key=lambda x: x[0])\n    res = [iv[0]]\n    for s, e in iv[1:]:\n        if s <= res[-1][1]: res[-1][1] = max(res[-1][1], e)\n        else: res.append([s, e])\n    return res",
                "expected": "[[1,3],[2,6],[8,10]] -> [[1,6],[8,10]]",
            },
        ],
        exercises=[
            {"id": "srt-e1", "prompt": "Sort an array containing only 0s, 1s, and 2s in a single O(n) pass and O(1) space.", "hint": "Use three pointers (`low`, `mid`, `high`) — increment `mid` after swapping 0 left, NOT after swapping 2 from right.", "expectedOutcome": "Dutch National Flag runs in 1 pass."},
        ],
        code={
            "python": "arr.sort(key=lambda item: (item[0], -item[1]))",
            "java": "Arrays.sort(arr, (a, b) -> a[0] != b[0] ? Integer.compare(a[0], b[0]) : Integer.compare(b[1], a[1]));",
            "javascript": "arr.sort((a, b) => a[0] - b[0] || b[1] - a[1]);",
        },
        complexity={"time": "O(n log n) comparison sort", "space": "O(n) MergeSort / O(log n) stack QuickSort"},
        real_world="TimSort in Python/Java objects, external disk merge-sorting in SQL databases, and interval scheduling.",
        common_mistakes=[
            "Calling JS `.sort()` on numbers without a comparator (`[10, 2].sort()` becomes `[10, 2]` lexicographically!).",
            "Subtracting large integers `(a - b)` in Java comparators causing integer overflow; use `Integer.compare(a, b)`.",
        ],
        interview_tips=["Knowing MergeSort's link to Inversion Count and External Sorting scores strong systems points."],
        quiz=[
            {"question": "What does `[10, 2, 30].sort()` return in JavaScript when called without a comparator function?", "options": ["[2, 10, 30]", "[10, 2, 30]", "[30, 10, 2]", "Throws TypeError"], "correctOptionIndex": 1, "explanation": "Default JS `Array.prototype.sort()` coerces items to strings ('10' < '2' < '30')."},
            {"question": "Which O(n log n) sorting algorithm preserves equal-key relative order cleanly?", "options": ["HeapSort", "Standard unstable QuickSort", "MergeSort", "Selection Sort"], "correctOptionIndex": 2, "explanation": "Choosing left element on `<=` ties guarantees stability in MergeSort."},
        ],
        summary_recap="Sort once cleanly (O(n log n)) to unlock O(n) interval merges, comparators, and two-pointer searches.",
    ),
    _make_topic(
        topic_id="greedy",
        title="Greedy Algorithms & Exchange Arguments",
        category="Algorithms",
        difficulty="Medium",
        duration="40 mins",
        summary="Making locally optimal choices safely, interval scheduling by earliest end, Jump Game reachability, and proving counterexamples.",
        objectives=[
            "Recognize when a greedy choice holds vs when Dynamic Programming is mandatory",
            "Sort intervals by END time to maximize non-overlapping meeting count",
            "Test small greedy counterexamples (e.g., non-canonical coin denominations `[1,3,4]`) before committing",
        ],
        prerequisites=["sorting"],
        definition=(
            "A Greedy algorithm makes the best locally optimal decision at each step hoping it leads to the global optimum without revisiting past choices. "
            "Unlike DP, greedy passes do NOT explore alternative subtrees, so verifying an exchange invariant or checking counterexamples is vital."
        ),
        why_it_matters="Classic interval scheduling, Huffman compression, Kruskal's MST, and Jump Game appear regularly in product-company interviews.",
        analogy="Booking meetings into one conference room: picking whichever meeting ends EARLIEST always leaves the maximum remaining afternoon for others.",
        step_by_step=[
            "Sort candidates cleanly on the key driving the greedy invariant (often end time or ratio).",
            "Maintain running boundary state (`end_time`, `max_reach`, `fuel`).",
            "Stress-test against a counterexample before writing code; if optimal choice depends on later items, switch to DP.",
        ],
        examples=[
            {
                "title": "Non-Overlapping Interval Scheduling",
                "scenario": "Select maximum compatible meetings sorted by end time.",
                "code": "def max_meetings(intervals):\n    intervals.sort(key=lambda x: x[1])\n    count, last_end = 0, float('-inf')\n    for s, e in intervals:\n        if s >= last_end: count += 1; last_end = e\n    return count",
                "expected": "Greedy earliest-finish is provably optimal in O(n log n).",
            },
            {
                "title": "Jump Game Reachability",
                "scenario": "Track farthest reachable index in single linear scan.",
                "code": "def can_jump(nums):\n    reach = 0\n    for i, jump in enumerate(nums):\n        if i > reach: return False\n        reach = max(reach, i + jump)\n    return True",
                "expected": "O(n) time, O(1) space cleanly.",
            },
        ],
        exercises=[
            {"id": "grd-e1", "prompt": "Test why greedy Coin Change fails for coins `[1, 3, 4]` and target `6`.", "hint": "Greedy picks `4 + 1 + 1` (3 coins), whereas optimal is `3 + 3` (2 coins).", "expectedOutcome": "Demonstrates when DP is required over greedy."},
        ],
        code={
            "python": "intervals.sort(key=lambda x: x[1])",
            "java": "Arrays.sort(iv, Comparator.comparingInt(a -> a[1]));",
            "javascript": "iv.sort((a, b) => a[1] - b[1]);",
        },
        complexity={"time": "O(n log n) with sort or O(n) linear scan", "space": "O(1) auxiliary"},
        real_world="Huffman file compression, CPU job scheduling, Kruskal network routing, and ad-slot allocation.",
        common_mistakes=[
            "Sorting intervals by start time or duration instead of earliest END time.",
            "Applying greedy coin selection to arbitrary denominations where DP is needed.",
        ],
        interview_tips=["State your counterexample check aloud: 'Let me verify whether choosing the largest/earliest item could block a better pair.'"],
        quiz=[
            {"question": "To fit the MAXIMUM number of non-overlapping meetings into one room, how should you sort intervals?", "options": ["By longest duration first", "By earliest end time", "By latest start time", "Alphabetically"], "correctOptionIndex": 1, "explanation": "Finishing earliest leaves maximum remaining room availability for subsequent meetings."},
            {"question": "For coins `[1, 3, 4]` making sum `6`, why does Greedy fail?", "options": ["Greedy returns 4+1+1 (3 coins) while DP finds 3+3 (2 coins)", "Array isn't sorted", "Greedy cannot sum odd numbers", "Time complexity exceeds O(n^2)"], "correctOptionIndex": 0, "explanation": "Arbitrary coin sets lack the greedy-choice property cleanly."},
        ],
        summary_recap="Sort by the right monotonic criterion and verify no counterexample breaks your greedy invariant.",
    ),
    _make_topic(
        topic_id="backtracking",
        title="Backtracking Patterns & State-Space Pruning",
        category="Algorithms",
        difficulty="Hard",
        duration="50 mins",
        summary="Choose -> Explore -> Unchoose recursion trees, subsets, permutations, combinations, and constraint pruning.",
        objectives=[
            "Follow the `append -> recurse -> pop` state restoration pattern reliably",
            "Avoid duplicate results in Subsets/Combinations with duplicates via sorting + `i > start and nums[i] == nums[i-1]`",
            "Prune invalid branches early in N-Queens and Sudoku style constraints",
        ],
        prerequisites=["recursion", "sorting"],
        definition=(
            "Backtracking systematically searches combinatorial decision trees by building a candidate choice step-by-step "
            "and undoing (`unchoose` / `pop`) whenever a branch violates constraints or completes exploration."
        ),
        why_it_matters="Essential whenever the task asks for ALL valid combinations, permutations, partitions, or constraint board solvers.",
        analogy="Exploring a maze with chalk: walk down a fork marking footsteps; when hitting a dead end, erase the last step back to the junction and try the next corridor.",
        step_by_step=[
            "Record a COPY (`path[:]`) when appending a valid leaf solution to results.",
            "Make choice (`path.append(x)`), recurse deeper, and cleanly restore (`path.pop()`).",
            "Pass `start` index for combinations/subsets; use `used[]` array for permutations.",
        ],
        examples=[
            {
                "title": "Generate All Subsets (Power Set)",
                "scenario": "Include/exclude choices across 2^n subsets cleanly.",
                "code": "def subsets(nums):\n    res, path = [], []\n    def dfs(start):\n        res.append(path[:])\n        for i in range(start, len(nums)):\n            path.append(nums[i])\n            dfs(i + 1)\n            path.pop()\n    dfs(0)\n    return res",
                "expected": "subsets([1, 2]) -> [[], [1], [1, 2], [2]]",
            },
            {
                "title": "Combination Sum (Reusable Candidates)",
                "scenario": "Prune immediately when remaining target drops below 0.",
                "code": "def comb_sum(cands, target):\n    cands.sort(); res, path = [], []\n    def dfs(start, rem):\n        if rem == 0: res.append(path[:]); return\n        for i in range(start, len(cands)):\n            if cands[i] > rem: break\n            path.append(cands[i]); dfs(i, rem - cands[i]); path.pop()\n    dfs(0, target); return res",
                "expected": "Early break avoids exploring guaranteed-invalid sums.",
            },
        ],
        exercises=[
            {"id": "bkt-e1", "prompt": "Return all unique permutations of `[1, 1, 2]` without duplicate tuples.", "hint": "Sort input and skip if `i > 0 and nums[i] == nums[i-1] and not used[i-1]`.", "expectedOutcome": "Returns exactly 3 distinct permutations cleanly."},
        ],
        code={
            "python": "path.append(choice)\ndfs(next_idx)\npath.pop()  # Backtrack state restoration",
            "java": "path.add(nums[i]);\ndfs(i + 1, path, res);\npath.remove(path.size() - 1);",
            "javascript": "path.push(nums[i]);\ndfs(i + 1);\npath.pop();",
        },
        complexity={"time": "O(2^n) subsets / O(n! * n) permutations", "space": "O(n) active recursion depth"},
        real_world="Constraint SAT solvers, regex backtracking, compiler type inference, and route puzzles.",
        common_mistakes=[
            "Writing `res.append(path)` instead of copying `path[:]` — final output turns into empty arrays after `pop()`!",
            "Skipping `pop()` on early return paths leaving dirty state in `path`.",
        ],
        interview_tips=["Compare branching complexity (`2^n` vs `n!`) clearly and point out exact pruning conditions."],
        quiz=[
            {"question": "What bug happens if you write `res.append(path)` instead of `res.append(path[:])` in Python backtracking?", "options": ["SyntaxError", "All saved references point to the same mutated list, ending empty", "Code runs O(n^3)", "Recursion depth halves"], "correctOptionIndex": 1, "explanation": "`path` mutates in place; cloning (`list(path)` / `path[:]`) snapshots the combination safely."},
            {"question": "Sorting plus `cands[i] > rem: break` inside Combination Sum achieves what?", "options": ["Converts O(2^n) into O(log n)", "Prunes remaining larger branches early once sum already overflows target", "Eliminates base cases", "Sorts output reversed"], "correctOptionIndex": 1, "explanation": "Because candidates are ascending, every subsequent item would also exceed `rem`."},
        ],
        summary_recap="Snapshot leaf copies (`path[:]`), restore choices symmetrically with `pop()`, and prune sorted constraints early.",
    ),
    _make_topic(
        topic_id="javascript-core",
        title="JavaScript Core, Closures, Promises & Event Loop",
        category="Language Runtimes",
        difficulty="Medium",
        duration="45 mins",
        summary="V8 call stack vs Web APIs, Microtask queue (`Promise.then`) vs Macrotask queue (`setTimeout`), closures, and `async/await`.",
        objectives=[
            "Predict exact console output ordering across Call Stack, Microtasks, and Macrotasks",
            "Use lexical closures cleanly for encapsulation, debounce, and React hook awareness",
            "Run independent asynchronous fetches concurrently via `Promise.all` / `Promise.allSettled`",
        ],
        prerequisites=["arrays"],
        definition=(
            "JavaScript runs user script on a single Call Stack inside V8/browsers, offloading timers and network I/O to host APIs. "
            "The Event Loop drains EVERY queued Microtask (`Promise.then`, `queueMicrotask`) before picking the next Macrotask (`setTimeout`, DOM click)."
        ),
        why_it_matters="Event-loop output prediction, debouncing, and stale closure bugs are standard frontend & full-stack screening questions.",
        analogy="A single-lane restaurant cashier (Call Stack) who handles VIP counter follow-ups (Microtasks) completely before calling the next queued ticket (Macrotask).",
        step_by_step=[
            "Run all synchronous top-level lines immediately on the Call Stack.",
            "Queue resolved `.then()` callbacks into the high-priority Microtask Queue.",
            "Drain ALL Microtasks cleanly after each synchronous frame before dequeuing one Macrotask timer.",
        ],
        examples=[
            {
                "title": "Microtask vs Macrotask Execution Order",
                "scenario": "Predict why Promise logs before 0ms setTimeout.",
                "code": "console.log('1: sync');\nsetTimeout(() => console.log('4: macrotask'), 0);\nPromise.resolve().then(() => console.log('3: microtask'));\nconsole.log('2: sync');",
                "expected": "Logs strictly: 1: sync -> 2: sync -> 3: microtask -> 4: macrotask.",
            },
            {
                "title": "Lexical Closure Debounce Utility",
                "scenario": "Capture timer ID inside closure scope across calls.",
                "code": "function debounce(fn, delayMs) {\n  let timer;\n  return (...args) => {\n    clearTimeout(timer);\n    timer = setTimeout(() => fn(...args), delayMs);\n  };\n}",
                "expected": "Only invokes search API after user stops typing for `delayMs`.",
            },
        ],
        exercises=[
            {"id": "js-e1", "prompt": "Refactor 3 sequential `await fetch(...)` calls for independent endpoints to execute concurrently.", "hint": "Combine promises using `await Promise.all([fetch(u1), fetch(u2), fetch(u3)])`.", "expectedOutcome": "Total latency matches max(t) instead of sum(t)."},
        ],
        code={
            "javascript": "async function loadParallel(urls) {\n  const res = await Promise.all(urls.map((u) => fetch(u).then((r) => r.json())));\n  return res;\n}",
            "python": "# Equivalent concurrent I/O pattern in Python asyncio\nimport asyncio\n# results = await asyncio.gather(*coros)",
            "java": "// CompletableFuture.allOf(f1, f2).join();",
        },
        complexity={"time": "O(1) event dispatch / O(max t_i) Promise.all", "space": "O(k) queued closures"},
        real_world="React UI responsiveness, debounced search inputs, streaming API error handling, and Node/Express non-blocking I/O.",
        common_mistakes=[
            "Sequentially `await`ing inside `for` loops when requests are independent.",
            "Mutating shared React state directly or trusting stale closure variables inside old intervals.",
        ],
        interview_tips=["Trace `Call Stack -> Microtasks -> Render/Macrotask` step-by-step on any output puzzle."],
        quiz=[
            {"question": "Given `setTimeout(fn1, 0)` followed by `Promise.resolve().then(fn2)`, which runs first?", "options": ["fn1 (setTimeout 0ms)", "fn2 (Promise Microtask)", "Simultaneous execution", "Depends on CPU count"], "correctOptionIndex": 1, "explanation": "The Event Loop flushes the entire Microtask Queue before picking the next Macrotask timer."},
            {"question": "What does a JavaScript closure retain access to after its outer function returns?", "options": ["Global variables only", "Variables from the outer lexical scope captured at creation time", "Deleted DOM nodes only", "Compiled bytecode strings"], "correctOptionIndex": 1, "explanation": "Inner functions preserve references to lexical outer bindings in heap scope."},
        ],
        summary_recap="Drain Microtasks before Macrotasks, leverage closures for debouncing, and parallelize independent awaits via `Promise.all`.",
    ),
    _make_topic(
        topic_id="db-indexing",
        title="Database Indexing Structures (B+ Trees, Composite & LSM)",
        category="CS Core & Architecture",
        difficulty="Medium",
        duration="40 mins",
        summary="B+ Tree balanced disk page lookups, Leftmost-Prefix composite rules, covering indexes, and write amplification tradeoffs.",
        objectives=[
            "Trace why B+ Trees perform million-row equality & range scans in 3–4 disk hops",
            "Design composite indexes respecting Leftmost Prefix order (`(a, b)` serves `a` or `a,b`, not `b` alone)",
            "Evaluate read latency improvements against INSERT/UPDATE index maintenance costs",
        ],
        prerequisites=["sql-relations", "bst"],
        definition=(
            "A database index is an auxiliary sorted structure (typically a B+ Tree storing sorted keys and row pointers in disk-aligned pages) "
            "that narrows `WHERE`, `JOIN`, and `ORDER BY` lookups from O(n) sequential full-table scans to O(log n) tree hops."
        ),
        why_it_matters="Explains why slow SQL queries time out under load and how query planners (`EXPLAIN`) eliminate full scans.",
        analogy="A textbook's back-of-book alphabetical index: rather than reading all 900 pages to find 'B+ Tree', you check 2 index pages and jump straight to page 412.",
        step_by_step=[
            "Check `EXPLAIN ANALYZE` for `Seq Scan` vs `Index Scan` / `Index Only Scan`.",
            "Order composite index columns cleanly: Equality (`=`) columns first, range/sort (`>`, `ORDER BY`) columns second.",
            "Avoid un-indexable column expressions (`WHERE LOWER(email) = ...`) unless indexing an expression.",
        ],
        examples=[
            {
                "title": "Composite Index & Leftmost Prefix Rule",
                "scenario": "Design one index serving both user-status filters and recent chronological sorting.",
                "code": "CREATE INDEX idx_orders_user_created ON orders(user_id, created_at DESC);\n-- Uses index cleanly:\nSELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 10;",
                "expected": "Index-backed Top-10 read without sorting the full table.",
            },
            {
                "title": "Covering Index (Index-Only Scan)",
                "scenario": "Include projected column in index leaf so the engine skips heap table fetches.",
                "code": "CREATE INDEX idx_students_dept_gpa ON students(dept_id, gpa);\nSELECT gpa FROM students WHERE dept_id = 10;",
                "expected": "Satisfied directly from index pages cleanly.",
            },
        ],
        exercises=[
            {"id": "idx-e1", "prompt": "Given index `(tenant_id, status, created_at)`, explain whether `WHERE status = 'OPEN'` uses the index efficiently.", "hint": "Notice `tenant_id` (the leftmost column) is absent from the predicate.", "expectedOutcome": "Cannot exploit B-Tree prefix efficiently without leading `tenant_id`."},
        ],
        code={
            "sql": "EXPLAIN QUERY PLAN SELECT name, gpa FROM students WHERE dept_id = 10;",
            "python": "# Index write cost reminder: every extra index updates on INSERT/UPDATE/DELETE",
        },
        complexity={"time": "O(log_B n) B+ Tree seek vs O(n) table scan", "space": "O(n) auxiliary index pages"},
        real_world="PostgreSQL B-Tree / GIN indexes, MongoDB compound indexes (ESR rule), and LSM compaction in RocksDB/Cassandra.",
        common_mistakes=[
            "Creating indexes on every single column, destroying bulk write/INSERT throughput.",
            "Wrapping indexed columns in functions inside WHERE predicates, silently forcing a Sequential Scan.",
        ],
        interview_tips=["State B+ Tree fanout clearly: keeping all keys in leaf linked pages supports fast range scans (`BETWEEN`) without traversing internal nodes repeatedly."],
        quiz=[
            {"question": "Which column ordering rule applies to a composite B-Tree index `(a, b)`?", "options": ["Only `WHERE b = 5` uses it cleanly", "Queries filtering on leading prefix `a` or `(a, b)` use the index cleanly", "Composite indexes work only for strings", "It hashes `a + b`"], "correctOptionIndex": 1, "explanation": "Entries are sorted primarily by `a`, then by `b` within equal `a` — matching leftmost prefixes."},
            {"question": "Why are B+ Trees preferred over binary trees for disk/SSD database indexes?", "options": ["High branching factor packs hundreds of keys per page, keeping tree height ~3–4", "They disallow duplicate keys", "They never rebalance", "They run exclusively in GPU RAM"], "correctOptionIndex": 0, "explanation": "Fewer tree levels mean far fewer random page reads from disk/cache."},
        ],
        summary_recap="Respect Leftmost Prefix order, inspect `EXPLAIN` plans, and balance read speedups against index write overhead.",
    ),
    _make_topic(
        topic_id="system-design-intro",
        title="System Design: Load Balancing, Caching, Sharding & CAP",
        category="CS Core & Architecture",
        difficulty="Medium",
        duration="50 mins",
        summary="Horizontal scaling, reverse proxies, Redis cache-aside invalidation, database partitioning, and CAP theorem tradeoffs.",
        objectives=[
            "Differentiate vertical scaling vs horizontal scaling behind stateless load balancers",
            "Design Cache-Aside / Read-Through caching and understand invalidation & stampede protections",
            "Articulate Consistency vs Availability (CP vs AP) tradeoffs under network partitions",
        ],
        prerequisites=["db-indexing", "fastapi-backend-design"],
        definition=(
            "Scalable System Design coordinates stateless app servers, load balancers, distributed caches, and partitioned storage "
            "to sustain high throughput, low tail latency, and fault tolerance."
        ),
        why_it_matters="Every mid/senior & top product campus placement loop includes architecture design (URL shortener, notification engine, feed).",
        analogy="A popular restaurant scales by opening parallel kitchen counters behind one host stand (load balancer) and keeping bestsellers hot on a warming tray (cache).",
        step_by_step=[
            "Clarify functional scope, read:write ratio (e.g., 100:1), and SLA/QPS estimates first.",
            "Keep API servers stateless (JWT/Redis session store) so horizontal replicas scale cleanly.",
            "Protect primary DB reads with Cache-Aside + TTLs and offload heavy work (emails/PDF) to async queues.",
        ],
        examples=[
            {
                "title": "Cache-Aside Pattern (Read Heavy 100:1)",
                "scenario": "Serve hot profile lookups from Redis before querying primary DB.",
                "code": "# 1. Read cache\nval = cache.get(f'profile:{uid}')\nif val: return val\n# 2. Fallback DB + backfill with jittered TTL\nval = db.find_user(uid)\ncache.setex(f'profile:{uid}', ttl=300, value=val)\nreturn val",
                "expected": "Reduces primary DB read load by >90% on hot keys.",
            },
            {
                "title": "Consistent Hashing for Cache/DB Shards",
                "scenario": "Minimize key remapping to ~1/N keys when adding a new node.",
                "code": "# Ring assignment: hash(key) maps clockwise onto virtual shard nodes",
                "expected": "Avoids thundering full-cache invalidation on cluster resize.",
            },
        ],
        exercises=[
            {"id": "sys-e1", "prompt": "Design a URL shortener supporting 100M reads/day and 1M writes/day.", "hint": "Use Base62 ID generation (62^7 ≈ 3.5T keys), Cache-Aside on redirect lookups, and 301/302 cache tradeoffs.", "expectedOutcome": "Low-latency redirect architecture without DB bottlenecks."},
        ],
        code={
            "python": "# Stateless API Worker -> Redis Cache -> Primary DB + Read Replicas",
        },
        complexity={"time": "O(1) edge/cache hit (~1-5ms) vs DB disk seek", "space": "Horizontal multi-node sharding"},
        real_world="High-traffic web APIs, CDN edge caching, job queues, and distributed key-value stores.",
        common_mistakes=[
            "Storing in-memory session dicts inside one FastAPI server process, breaking round-robin load balancing.",
            "Caching endlessly without TTLs or invalidation on updates, serving stale data forever.",
        ],
        interview_tips=["Always identify the bottleneck first (Read QPS vs Write throughput vs Storage size) before adding complexity."],
        quiz=[
            {"question": "During a network partition (P) in the CAP theorem, what must a distributed store sacrifice between?", "options": ["CPU vs RAM", "Strict Consistency (linearizability) vs 100% Availability on every node", "SQL vs JSON", "HTTPS vs HTTP"], "correctOptionIndex": 1, "explanation": "When nodes cannot communicate across a split, either reject stale writes (CP) or serve potentially stale responses (AP)."},
            {"question": "Why must API servers remain stateless behind a round-robin load balancer?", "options": ["Stateless servers skip JSON parsing", "Any backend replica can serve the next user request safely without sticky sessions", "Stateless skips authentication", "Databases become unnecessary"], "correctOptionIndex": 1, "explanation": "Shared external session/JWT verification allows horizontal auto-scaling without losing session state."},
        ],
        summary_recap="Scale stateless API tiers behind load balancers, cache hot reads safely, partition by key, and trade CP vs AP explicitly.",
    ),
]
