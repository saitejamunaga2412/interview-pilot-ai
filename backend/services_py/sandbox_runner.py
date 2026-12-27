"""
InterviewPilot AI - Sandboxed Child Process Execution Runner
Executes untrusted user code in a dedicated child process with security guards.
"""
import io
import sys
import json
import builtins
import traceback

# 1. Enforce Low-Level Module Blocking & Network Socket Guard
try:
    import socket
    def _blocked_socket(*args, **kwargs):
        raise PermissionError("Network access is blocked in sandbox")
    socket.socket = _blocked_socket
except Exception:
    pass

BLOCKED_MODULES = ["_socket", "ctypes", "_ctypes", "subprocess", "pty", "posixpty"]
for mod in BLOCKED_MODULES:
    sys.modules[mod] = None

# 2. Enforce Filesystem Guard
_orig_open = builtins.open
def _safe_open(file, *args, **kwargs):
    file_str = str(file).lower()
    blocked_patterns = [".env", "config.py", "database.py", "security.py", "id_rsa", "credentials", "secrets"]
    if any(pattern in file_str for pattern in blocked_patterns):
        raise PermissionError(f"Access to protected system file '{file}' is denied.")
    return _orig_open(file, *args, **kwargs)

builtins.open = _safe_open


# 3. Dedicated Bounded Stream for Candidate print() Output
class BoundedBuffer:
    """Captures candidate print output while capping size to prevent memory exhaustion."""
    def __init__(self, max_bytes=32768):
        self._buf = io.StringIO()
        self._max_bytes = max_bytes
        self._bytes_written = 0
        self.overflow = False

    def write(self, s):
        if self.overflow:
            return len(s)
        encoded = str(s).encode("utf-8", errors="replace")
        remaining = self._max_bytes - self._bytes_written
        if len(encoded) > remaining:
            self.overflow = True
            self._buf.write(encoded[:remaining].decode("utf-8", errors="replace"))
            self._bytes_written = self._max_bytes
            return len(s)
        self._bytes_written += len(encoded)
        return self._buf.write(s)

    def flush(self):
        self._buf.flush()

    def getvalue(self):
        return self._buf.getvalue()


def run_tests():
    # Save the true stdout and stderr for runner communication
    real_stdout = sys.stdout
    real_stderr = sys.stderr

    raw_input = sys.stdin.read()
    if not raw_input or not raw_input.strip():
        real_stdout.write(json.dumps({"status": "Error", "stderr": "No input provided to sandbox runner."}))
        return

    try:
        data = json.loads(raw_input)
    except Exception as e:
        real_stdout.write(json.dumps({"status": "Error", "stderr": f"Invalid JSON payload: {e}"}))
        return

    code = data.get("code", "")
    test_cases = data.get("test_cases", [])

    # Compile user code
    try:
        compiled = compile(code, "<submission>", "exec")
    except SyntaxError as se:
        real_stdout.write(json.dumps({
            "status": "Compilation Error",
            "passedCount": 0,
            "totalTests": len(test_cases),
            "score": 0,
            "stderr": f"SyntaxError: {se}",
            "testResults": []
        }))
        return

    # Execute inside isolated namespace
    user_globals = {
        "__builtins__": __builtins__,
        "__name__": "__main__",
        "__doc__": None
    }

    try:
        exec(compiled, user_globals)
    except Exception as e:
        real_stdout.write(json.dumps({
            "status": "Runtime Error",
            "passedCount": 0,
            "totalTests": len(test_cases),
            "score": 0,
            "stderr": f"RuntimeError on module initialization: {e}",
            "testResults": []
        }))
        return

    fn = user_globals.get("max_product_subarray") or user_globals.get("solution")
    if not fn or not callable(fn):
        real_stdout.write(json.dumps({
            "status": "Compilation Error",
            "passedCount": 0,
            "totalTests": len(test_cases),
            "score": 0,
            "stderr": "Callable 'max_product_subarray(nums)' not found in submission.",
            "testResults": []
        }))
        return

    passed_count = 0
    test_results = []
    first_error = None

    for idx, tc in enumerate(test_cases):
        is_hidden = bool(tc.get("isHidden", False))
        nums = tc.get("nums", [])
        expected = tc.get("expected")

        candidate_out = BoundedBuffer(max_bytes=32768)
        candidate_err = BoundedBuffer(max_bytes=32768)
        sys.stdout = candidate_out
        sys.stderr = candidate_err

        try:
            actual = fn(list(nums))
            passed = (actual == expected)
            if candidate_out.overflow and not first_error:
                first_error = "Output limit exceeded (32 KB limit on candidate stdout)"

            if passed:
                passed_count += 1
            elif not first_error:
                first_error = f"Test case {idx + 1} failed: expected {expected}, got {actual}"

            test_results.append({
                "testIndex": idx + 1,
                "passed": passed,
                "actual": actual if not is_hidden else None,
                "input": nums if not is_hidden else None,
                "expected": expected if not is_hidden else None,
                "isHidden": is_hidden,
                "status": "Accepted" if passed else "Wrong Answer"
            })
        except Exception as ex:
            if not first_error:
                first_error = f"Test case {idx + 1} runtime exception: {type(ex).__name__}: {ex}"
            test_results.append({
                "testIndex": idx + 1,
                "passed": False,
                "actual": None,
                "input": nums if not is_hidden else None,
                "expected": expected if not is_hidden else None,
                "isHidden": is_hidden,
                "status": "Runtime Error",
                "error": f"{type(ex).__name__}: {ex}"
            })
        finally:
            sys.stdout = real_stdout
            sys.stderr = real_stderr

    total_tests = len(test_cases)
    score = round((passed_count / max(1, total_tests)) * 100) if total_tests > 0 else 0
    has_runtime_error = any(t.get("status") == "Runtime Error" for t in test_results)

    if passed_count == total_tests:
        status = "Accepted"
    elif has_runtime_error and passed_count == 0:
        status = "Runtime Error"
    elif passed_count > 0:
        status = "Partially Correct"
    else:
        status = "Wrong Answer"

    real_stdout.write(json.dumps({
        "status": status,
        "passedCount": passed_count,
        "totalTests": total_tests,
        "score": score,
        "stderr": first_error,
        "testResults": test_results
    }))


if __name__ == "__main__":
    run_tests()
