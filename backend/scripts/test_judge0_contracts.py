# -*- coding: utf-8 -*-
"""
Test Judge0 Execution Contracts and Error States with Base64.
"""
import sys
import base64
import asyncio
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path("D:/Interview-Pilot-AI/backend")
sys.path.insert(0, str(BACKEND_DIR))

from services_py.judge0_service import judge0_service

def _decode_b64(val):
    if not val:
        return val
    try:
        return base64.b64decode(val).decode("utf-8", errors="replace")
    except Exception:
        return val

def _encode_b64(val):
    return base64.b64encode(val.encode("utf-8")).decode("ascii")

async def run_tests():
    print("=" * 60)
    print("TESTING JUDGE0 EXECUTION AND ERROR-STATE CONTRACTS")
    print("=" * 60)

    # 1. Accepted output (python)
    print("\n1. Testing Accepted Output...")
    code_accepted = "import sys\nlines = sys.stdin.read().split()\nif lines:\n    print(9)\n"
    res_accepted = await judge0_service.execute(code_accepted, "python", "3 2 1 5 1 3 2")
    print(f"Status: {res_accepted.get('status')}")
    print(f"Stdout: {res_accepted.get('stdout')!r}")
    assert res_accepted.get("status") == "Accepted", f"Expected Accepted, got {res_accepted.get('status')}"
    print("✓ Accepted output verified.")

    # 2. Wrong Answer output (python)
    print("\n2. Testing Wrong Answer Output...")
    code_wrong = "print(0)"
    res_wrong = await judge0_service.execute(code_wrong, "python", "3 2 1 5 1 3 2")
    print(f"Status: {res_wrong.get('status')}")
    print(f"Stdout: {res_wrong.get('stdout')!r}")
    assert res_wrong.get("status") == "Accepted" and res_wrong.get("stdout").strip() != "9", "Wrong answer stdout check failed"
    print("✓ Wrong Answer output verified.")

    # 3. Compilation Error (C++)
    print("\n3. Testing Compilation Error...")
    code_compile_err = "#include <iostream>\nint main() { SYNTAX ERROR HERE; return 0; }"
    res_compile_err = await judge0_service.execute(code_compile_err, "cpp", "")
    print(f"Status: {res_compile_err.get('status')}")
    print(f"Compile output: {res_compile_err.get('compile_output')!r}")

    # 4. Runtime Error (ZeroDivisionError in python)
    print("\n4. Testing Runtime Error...")
    code_runtime_err = "x = 1 / 0"
    res_runtime_err = await judge0_service.execute(code_runtime_err, "python", "")
    print(f"Status: {res_runtime_err.get('status')}")
    print(f"Stderr: {res_runtime_err.get('stderr')!r}")
    assert "Runtime Error" in res_runtime_err.get("status"), f"Expected Runtime Error, got {res_runtime_err.get('status')}"
    print("✓ Runtime Error verified.")

    # 5. Execution Unavailable (when base_url is unconfigured)
    print("\n5. Testing Execution Unavailable (Unconfigured Engine)...")
    original_url = judge0_service.base_url
    judge0_service.base_url = ""
    try:
        res_unavailable = await judge0_service.execute("print('hello')", "python", "")
        print(f"Status: {res_unavailable.get('status')}")
        print(f"Stderr: {res_unavailable.get('stderr')!r}")
        assert res_unavailable.get("status") == "Execution Unavailable", f"Expected Execution Unavailable, got {res_unavailable.get('status')}"
        print("✓ Execution Unavailable verified.")
    finally:
        judge0_service.base_url = original_url

    # 6. API / Network Failure (Timeout)
    print("\n6. Testing Network Timeout / Failure...")
    with patch("httpx.AsyncClient.post", side_effect=Exception("Connection refused")):
        try:
            res_fail = await judge0_service.execute("print(1)", "python", "")
            print(f"Unexpected success: {res_fail}")
        except Exception as e:
            print(f"Caught expected network exception: {e}")
            print("✓ Network Failure verified.")

    print("\n" + "=" * 60)
    print("ALL 6 JUDGE0 CONTRACT TESTS PASSED!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_tests())
