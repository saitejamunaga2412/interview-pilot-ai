#!/usr/bin/env python3
"""
repair_dsa_test_metadata.py

Applies targeted DSA metadata repair to the TEST database `interview_ai_test`.
SAFETY ENFORCEMENT:
- Dry-run by default.
- Requires explicit --apply flag.
- Rejects ANY database other than 'interview_ai_test'.
- NEVER touches 'interview_ai'.
"""

import sys
import argparse
from datetime import datetime, timezone
from pymongo import MongoClient
from bson import ObjectId

ID_SLIDING_WINDOW = ObjectId("6a8b006899920ee9b17f74b7")
ID_TWO_POINTERS = ObjectId("6a8b006899920ee9b17f74bc")

CPP_STARTER_SLIDING_WINDOW = (
    "#include <iostream>\n"
    "#include <vector>\n"
    "#include <algorithm>\n"
    "using namespace std;\n\n"
    "int maxSubArrayOfSizeK(int k, const vector<int>& arr) {\n"
    "    int maxSum = 0, windowSum = 0, windowStart = 0;\n"
    "    for (int windowEnd = 0; windowEnd < (int)arr.size(); windowEnd++) {\n"
    "        windowSum += arr[windowEnd];\n"
    "        if (windowEnd >= k - 1) {\n"
    "            maxSum = max(maxSum, windowSum);\n"
    "            windowSum -= arr[windowStart];\n"
    "            windowStart++;\n"
    "        }\n"
    "    }\n"
    "    return maxSum;\n"
    "}\n\n"
    "int main() {\n"
    "    int k;\n"
    "    if (cin >> k) {\n"
    "        vector<int> arr;\n"
    "        int val;\n"
    "        while (cin >> val) {\n"
    "            arr.push_back(val);\n"
    "        }\n"
    "        cout << maxSubArrayOfSizeK(k, arr) << endl;\n"
    "    }\n"
    "    return 0;\n"
    "}\n"
)

CPP_STARTER_TWO_POINTERS = (
    "#include <iostream>\n"
    "#include <vector>\n"
    "using namespace std;\n\n"
    "int hasTargetPair(int target, const vector<int>& arr) {\n"
    "    int left = 0, right = (int)arr.size() - 1;\n"
    "    while (left < right) {\n"
    "        int sum = arr[left] + arr[right];\n"
    "        if (sum == target) return 1;\n"
    "        if (sum < target) left++;\n"
    "        else right--;\n"
    "    }\n"
    "    return 0;\n"
    "}\n\n"
    "int main() {\n"
    "    int target;\n"
    "    if (cin >> target) {\n"
    "        vector<int> arr;\n"
    "        int val;\n"
    "        while (cin >> val) {\n"
    "            arr.push_back(val);\n"
    "        }\n"
    "        cout << hasTargetPair(target, arr) << endl;\n"
    "    }\n"
    "    return 0;\n"
    "}\n"
)

PROPOSED_CHANGES = {
    ID_SLIDING_WINDOW: {
        "explanation": (
            "Use the sliding window technique to maintain a running sum of size K. "
            "As the window slides forward, add the incoming element and subtract the outgoing element "
            "to calculate the maximum sum in O(N) time and O(1) auxiliary space."
        ),
        "estimatedTimeSeconds": 900,
        "starterCode.cpp": CPP_STARTER_SLIDING_WINDOW,
        "examples": [
            {
                "input": "3 2 1 5 1 3 2",
                "output": "9",
                "explanation": "Subarray with maximum sum is [5, 1, 3] with sum 9."
            },
            {
                "input": "2 2 3 4 1 5",
                "output": "7",
                "explanation": "Subarray with maximum sum is [3, 4] with sum 7."
            }
        ],
        "optimalSolution": {
            "explanation": "Maintain running sum of window of size K. When window hits size K, record max and subtract outgoing element.",
            "timeComplexity": "O(N)",
            "spaceComplexity": "O(1)",
            "language": "Python",
            "code": (
                "def max_sub_array_of_size_k(k, arr):\n"
                "    max_sum, window_sum, window_start = 0, 0, 0\n"
                "    for window_end in range(len(arr)):\n"
                "        window_sum += arr[window_end]\n"
                "        if window_end >= k - 1:\n"
                "            max_sum = max(max_sum, window_sum)\n"
                "            window_sum -= arr[window_start]\n"
                "            window_start += 1\n"
                "    return max_sum"
            )
        },
        "bruteForce": {
            "explanation": "Calculate sum of every contiguous subarray of size K and track the maximum.",
            "timeComplexity": "O(N * K)",
            "spaceComplexity": "O(1)",
            "language": "Python",
            "code": (
                "def max_sub_array_brute(k, arr):\n"
                "    max_sum = 0\n"
                "    for i in range(len(arr) - k + 1):\n"
                "        curr_sum = sum(arr[i:i+k])\n"
                "        max_sum = max(max_sum, curr_sum)\n"
                "    return max_sum"
            )
        }
    },
    ID_TWO_POINTERS: {
        "explanation": (
            "Initialize two pointers at opposite ends of the sorted array. "
            "If the sum equals the target, return 1. If sum is less than target, advance the left pointer; "
            "otherwise advance the right pointer. Runs in O(N) time and O(1) auxiliary space."
        ),
        "estimatedTimeSeconds": 900,
        "starterCode.cpp": CPP_STARTER_TWO_POINTERS,
        "examples": [
            {
                "input": "9 2 7 11 15",
                "output": "1",
                "explanation": "Pair (2, 7) sums to 9."
            },
            {
                "input": "100 1 2 3",
                "output": "0",
                "explanation": "No pair sums to 100."
            }
        ],
        "optimalSolution": {
            "explanation": "Two pointers approach on sorted array gives optimal O(N) time search.",
            "timeComplexity": "O(N)",
            "spaceComplexity": "O(1)",
            "language": "Python",
            "code": (
                "def has_target_pair(target, arr):\n"
                "    left, right = 0, len(arr) - 1\n"
                "    while left < right:\n"
                "        curr = arr[left] + arr[right]\n"
                "        if curr == target:\n"
                "            return 1\n"
                "        elif curr < target:\n"
                "            left += 1\n"
                "        else:\n"
                "            right -= 1\n"
                "    return 0"
            )
        },
        "bruteForce": {
            "explanation": "Test all pairs using two nested loops.",
            "timeComplexity": "O(N^2)",
            "spaceComplexity": "O(1)",
            "language": "Python",
            "code": (
                "def has_target_pair_brute(target, arr):\n"
                "    for i in range(len(arr)):\n"
                "        for j in range(i + 1, len(arr)):\n"
                "            if arr[i] + arr[j] == target:\n"
                "                return 1\n"
                "    return 0"
            )
        }
    }
}

def repair_dsa_metadata(apply: bool = False, db_name: str = "interview_ai_test"):
    # STRICT SAFETY CHECK
    if db_name != "interview_ai_test":
        raise RuntimeError(
            f"SAFETY VIOLATION: Refusing to run metadata repair on '{db_name}'. "
            "This script is strictly restricted to 'interview_ai_test'."
        )

    client = MongoClient(f"mongodb://127.0.0.1:27017/{db_name}")
    db = client[db_name]
    coll = db["questions"]

    print(f"=== DSA METADATA REPAIR (Database: {db_name}, Apply: {apply}) ===")

    for qid, changes in PROPOSED_CHANGES.items():
        doc = coll.find_one({"_id": qid})
        if not doc:
            print(f"[!] Warning: Record {qid} not found in {db_name}!")
            continue

        print(f"\nTarget: {doc.get('title')} ({qid})")
        print("  - Before:")
        print(f"      correctAnswer: {repr(doc.get('correctAnswer'))}")
        print(f"      explanation: {repr(doc.get('explanation'))}")
        print(f"      estimatedTimeSeconds: {doc.get('estimatedTimeSeconds')}")
        print(f"      has starterCode.cpp: {'cpp' in doc.get('starterCode', {})}")
        print(f"      has examples: {'examples' in doc}")
        print(f"      has optimalSolution: {'optimalSolution' in doc}")
        print(f"      has bruteForce: {'bruteForce' in doc}")

        set_fields = {
            "explanation": changes["explanation"],
            "estimatedTimeSeconds": changes["estimatedTimeSeconds"],
            "starterCode.cpp": changes["starterCode.cpp"],
            "examples": changes["examples"],
            "optimalSolution": changes["optimalSolution"],
            "bruteForce": changes["bruteForce"],
            "updatedAt": datetime.now(timezone.utc)
        }
        unset_fields = {"correctAnswer": ""}

        print("  - Proposed changes:")
        print(f"      $unset correctAnswer: True")
        print(f"      $set explanation: {repr(changes['explanation'][:60])}...")
        print(f"      $set estimatedTimeSeconds: {changes['estimatedTimeSeconds']}")
        print(f"      $set starterCode.cpp: ({len(changes['starterCode.cpp'])} chars)")
        print(f"      $set examples: ({len(changes['examples'])} items)")
        print(f"      $set optimalSolution: (time: {changes['optimalSolution']['timeComplexity']})")
        print(f"      $set bruteForce: (time: {changes['bruteForce']['timeComplexity']})")

        if apply:
            coll.update_one(
                {"_id": qid},
                {"$set": set_fields, "$unset": unset_fields}
            )
            print("  -> APPLIED SUCCESS")
        else:
            print("  -> DRY-RUN ONLY (no write performed)")

    print("\nOperation completed successfully.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Repair DSA question metadata in test database.")
    parser.add_argument("--apply", action="store_true", help="Apply changes (default: dry-run)")
    parser.add_argument("--db", default="interview_ai_test", help="Target database (MUST be interview_ai_test)")
    args = parser.parse_args()

    repair_dsa_metadata(apply=args.apply, db_name=args.db)

