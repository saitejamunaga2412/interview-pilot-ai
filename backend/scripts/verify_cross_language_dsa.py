import sys
import os
import json
import asyncio
from pathlib import Path

backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from core.config import settings
settings.DB_NAME = "interview_ai_test"

from pymongo import MongoClient
from bson import ObjectId
from services_py.judge0_service import judge0_service, LANGUAGE_MAP

async def run_cross_language_verification():
    print("=" * 80)
    print("STAGE 4.1: CROSS-LANGUAGE AND ALGORITHM VERIFICATION")
    print(f"Target Database: {settings.DB_NAME} (Loopback)")
    print(f"Judge0 URL: {settings.JUDGE0_URL}")
    print("=" * 80)

    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client[settings.DB_NAME]

    questions = [
        ("6a8b006899920ee9b17f74b7", "Maximum Sum Subarray of Size K", "Sliding Window"),
        ("6a8b006899920ee9b17f74bc", "Two Sum Target Pair", "Two Pointers")
    ]
    languages = ["python", "javascript", "java", "cpp"]

    results = []

    for qid_str, title, topic in questions:
        doc = db["questions"].find_one({"_id": ObjectId(qid_str)})
        if not doc:
            print(f"[ERROR] Question {qid_str} not found in {settings.DB_NAME}!")
            continue

        test_cases = doc.get("testCases", [])
        starter_code_dict = doc.get("starterCode", {})

        print(f"\nEvaluating Question: {title} ({qid_str}) | {len(test_cases)} Test Cases")

        for lang in languages:
            code = starter_code_dict.get(lang)
            lang_id = LANGUAGE_MAP.get(lang)

            if not code:
                print(f"  [MISSING] No starter code for language: {lang}")
                for i, tc in enumerate(test_cases):
                    results.append({
                        "qid": qid_str,
                        "title": title,
                        "language": lang,
                        "judge0_lang_id": lang_id,
                        "test_index": i + 1,
                        "input": tc.get("input"),
                        "expected": tc.get("expectedOutput"),
                        "actual": None,
                        "status": "FAIL",
                        "error": "Missing starter code"
                    })
                continue

            print(f"  Testing Language: {lang.upper()} (Judge0 ID: {lang_id})")

            for i, tc in enumerate(test_cases):
                inp = tc.get("input", "")
                exp = (tc.get("expectedOutput") or "").strip()

                try:
                    exec_res = await judge0_service.execute(code, lang, inp)
                    status_desc = exec_res.get("status")
                    actual_out = (exec_res.get("stdout") or "").strip()
                    stderr = exec_res.get("stderr")
                    compile_out = exec_res.get("compile_output")
                    time_taken = exec_res.get("time")
                    memory_used = exec_res.get("memory")

                    passed = (status_desc == "Accepted") and (actual_out == exp)
                    result_entry = {
                        "qid": qid_str,
                        "title": title,
                        "language": lang,
                        "judge0_lang_id": lang_id,
                        "test_index": i + 1,
                        "input": inp,
                        "expected": exp,
                        "actual": actual_out,
                        "status": "PASS" if passed else "FAIL",
                        "judge0_status": status_desc,
                        "stderr": stderr,
                        "compile_output": compile_out,
                        "time": time_taken,
                        "memory": memory_used
                    }
                    results.append(result_entry)
                    print(f"    Case {i+1}: In='{inp}' -> Exp='{exp}' | Act='{actual_out}' | Status={status_desc} | Passed={passed}")
                    if not passed and (stderr or compile_out):
                        print(f"      [DEBUG] stderr: {stderr} | compile_output: {compile_out}")

                except Exception as e:
                    print(f"    Case {i+1}: Exception during Judge0 call: {e}")
                    results.append({
                        "qid": qid_str,
                        "title": title,
                        "language": lang,
                        "judge0_lang_id": lang_id,
                        "test_index": i + 1,
                        "input": inp,
                        "expected": exp,
                        "actual": None,
                        "status": "BLOCKED" if "Connect" in str(e) or "Timeout" in str(e) else "FAIL",
                        "judge0_status": "Exception",
                        "stderr": str(e),
                        "compile_output": None
                    })

    # Summary calculation
    total_execs = len(results)
    passed_execs = sum(1 for r in results if r["status"] == "PASS")
    failed_execs = sum(1 for r in results if r["status"] == "FAIL")
    blocked_execs = sum(1 for r in results if r["status"] == "BLOCKED")

    print("\n" + "=" * 80)
    print(f"CROSS-LANGUAGE SUMMARY: Total={total_execs} | PASS={passed_execs} | FAIL={failed_execs} | BLOCKED={blocked_execs}")
    print("=" * 80)

    # Save detailed JSON output for reporting
    out_file = Path(backend_dir) / "backups" / "cross_language_verification_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Detailed results saved to: {out_file}")

if __name__ == "__main__":
    asyncio.run(run_cross_language_verification())

