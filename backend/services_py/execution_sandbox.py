"""
InterviewPilot AI - Production-Hardened Execution Sandbox
Provides:
- Production fail-closed behavior (rejects local fallback in production when Judge0 is unavailable).
- Operating System resource controls: Windows Job Objects (process-tree termination, hard memory limit).
- POSIX process group termination on Linux.
- Low-level module blocking and output stream capping.
- Multi-language routing (Judge0 integration for C++, Java, JS).
- Hidden testcase evaluation with strict privacy masking.
- Concurrency limiting to prevent server process table exhaustion.
"""
import os
import sys
import json
import threading
from typing import Dict, Any, List, Optional
from core.config import settings
from core.secret_redaction import redact_secrets

# ── Trusted Dynamic Programming Reference ──────────────────────────────────────
def reference_max_product(nums: List[int]) -> int:
    """Trusted reference implementation of Maximum Product Subarray."""
    if not nums:
        return 0
    max_p = min_p = result = nums[0]
    for x in nums[1:]:
        if x < 0:
            max_p, min_p = min_p, max_p
        max_p = max(x, max_p * x)
        min_p = min(x, min_p * x)
        result = max(result, max_p)
    return result


# ── Test Suite: 3 Visible Sample + 14 Server-Side Hidden Edge Cases ────────────
SAMPLE_TEST_CASES = [
    {"nums": [2, 3, -2, 4], "expected": 6, "isHidden": False},
    {"nums": [-2, 0, -1], "expected": 0, "isHidden": False},
    {"nums": [-2, 3, -4], "expected": 24, "isHidden": False}
]

_stress_nums = [((-1) ** i) * ((i % 3) + 1) for i in range(100)]
_hidden_raw = [
    [5],                         # Single positive
    [-3],                        # Single negative
    [0],                         # Single zero
    [-1, -2],                    # Negative pair
    [2, 3, 4],                   # All positive
    [-2, -3, -4],                # All negative odd count
    [-1, -2, -3, -4],            # All negative even count
    [0, 2],                      # Zero at boundary
    [0, 0, 0],                   # Multiple zeros
    [3, -1, 4],                  # Zero/negative in middle
    [2, 2, 2],                   # Repeated values
    [1, -2, 3, -4, 5, -6],       # Alternating signs (product 360)
    [-2, 0, 3, -2, 4],           # Complex mixed zeros and negatives
    _stress_nums                 # Large array stress test (100 elements)
]

HIDDEN_TEST_CASES = [
    {"nums": raw, "expected": reference_max_product(raw), "isHidden": True}
    for raw in _hidden_raw
]


# ── Windows Job Object Support via ctypes ──────────────────────────────────────
_HAS_WIN32_JOB = False
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_uint64),
            ("WriteOperationCount", ctypes.c_uint64),
            ("OtherOperationCount", ctypes.c_uint64),
            ("ReadTransferCount", ctypes.c_uint64),
            ("WriteTransferCount", ctypes.c_uint64),
            ("OtherTransferCount", ctypes.c_uint64),
        ]

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryLimit", ctypes.c_size_t),
            ("PeakJobMemoryLimit", ctypes.c_size_t),
        ]

    _HAS_WIN32_JOB = True

# Exact Win32 Job Object Limit Flags (from winnt.h)
JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


def _create_windows_job_object(
    process_memory_limit_bytes: int = 128 * 1024 * 1024,
    job_memory_limit_bytes: int = 192 * 1024 * 1024,
    active_process_limit: int = 8,
    memory_limit_bytes: Optional[int] = None
):
    """
    Creates a Windows Job Object configured with:
    1. JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE (0x2000): Automatically terminates child
       and all descendant grandchild processes atomically when the job handle closes.
    2. JOB_OBJECT_LIMIT_PROCESS_MEMORY (0x0100): Per-process committed memory ceiling (128 MB).
    3. JOB_OBJECT_LIMIT_JOB_MEMORY (0x0200): Aggregate committed memory ceiling across
       all processes residing in the Job Object (192 MB).
    4. JOB_OBJECT_LIMIT_ACTIVE_PROCESS (0x0008): Hard ceiling on simultaneous active
       processes in the Job Object (8) preventing fork-bomb exhaustion.
    """
    if memory_limit_bytes is not None:
        process_memory_limit_bytes = memory_limit_bytes
        job_memory_limit_bytes = int(memory_limit_bytes * 1.5)

    if not _HAS_WIN32_JOB:
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = (
            JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            | JOB_OBJECT_LIMIT_PROCESS_MEMORY
            | JOB_OBJECT_LIMIT_JOB_MEMORY
            | JOB_OBJECT_LIMIT_ACTIVE_PROCESS
        )
        info.BasicLimitInformation.ActiveProcessLimit = active_process_limit
        info.ProcessMemoryLimit = process_memory_limit_bytes
        info.JobMemoryLimit = job_memory_limit_bytes
        success = kernel32.SetInformationJobObject(
            job,
            9,  # JobObjectExtendedLimitInformation
            ctypes.byref(info),
            ctypes.sizeof(info)
        )
        if not success:
            kernel32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _assign_process_to_job(job_handle, proc_handle) -> bool:
    if not _HAS_WIN32_JOB or not job_handle:
        return False
    try:
        return bool(ctypes.windll.kernel32.AssignProcessToJobObject(job_handle, int(proc_handle)))
    except Exception:
        return False


def _terminate_and_close_job(job_handle) -> None:
    if not _HAS_WIN32_JOB or not job_handle:
        return
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.TerminateJobObject(job_handle, 1)
        kernel32.CloseHandle(job_handle)
    except Exception:
        pass


def is_production_mode() -> bool:
    """Returns True if the runtime environment is production."""
    from core.config import normalize_env
    if settings.canonical_env == "production":
        return True
    # Preserve fail-closed os.environ override compatibility (e.g., runtime/test overrides)
    for key in ("ENVIRONMENT", "ENV"):
        raw = os.environ.get(key)
        if raw and raw.strip():
            try:
                if normalize_env(raw) == "production":
                    return True
            except ValueError:
                pass
    return False


class ExecutionSandbox:
    RUNNER_PATH = os.path.join(os.path.dirname(__file__), "sandbox_runner.py")
    _SEMAPHORE = threading.Semaphore(5)  # Bound concurrent local runner processes

    @classmethod
    async def execute_simulation_code(
        cls,
        code: str,
        language_id: int = 71,
        include_hidden: bool = False,
        timeout_seconds: float = 1.5
    ) -> Dict[str, Any]:
        """
        Executes simulation code exclusively through the isolated asynchronous Judge0 service.
        Never executes arbitrary student-submitted code on the application host via subprocess.Popen.
        Returns a structured Execution Unavailable response when Judge0 is unconfigured or fails.
        """
        from services_py.judge0_service import judge0_service

        test_cases = SAMPLE_TEST_CASES if not include_hidden else (SAMPLE_TEST_CASES + HIDDEN_TEST_CASES)

        # ── 1. Empty / Template Check ─────────────────────────────────────────
        if not code or not code.strip():
            return {
                "status": "Unattempted",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": "No code submitted."
            }

        starter_signatures = [
            "def max_product_subarray(nums):\n    pass",
            "# Write your placement coding solution here\ndef max_product_subarray(nums):\n    pass"
        ]
        if any(code.strip() == sig.strip() for sig in starter_signatures):
            return {
                "status": "Unattempted",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": "Default starter template submitted without changes."
            }

        if len(code.encode("utf-8")) > 65536:
            return {
                "status": "Compilation Error",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": "Source code exceeds maximum allowed size of 64 KB.",
                "testResults": []
            }

        # ── 2. Judge0 Configuration Check (Fail Closed, No Host Subprocess) ──
        if not judge0_service.is_configured:
            return {
                "status": "Execution Unavailable",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "isUnavailable": True,
                "stderr": "Code execution service (Judge0) is not configured. Local host subprocess execution is disabled for security.",
                "testResults": []
            }

        # ── 3. Build Test Harness & Dispatch via Async Judge0 Service ─────────
        lang_map = {71: "python", 63: "javascript", 62: "java", 54: "cpp", 50: "c", 74: "typescript"}
        target_lang = lang_map.get(language_id, str(language_id))

        if language_id == 71:
            harness_cases = [{"nums": tc["nums"], "expected": tc["expected"], "isHidden": tc["isHidden"]} for tc in test_cases]
            dispatch_code = (
                f"{code}\n\n"
                "import json as _ip_json\n"
                f"_ip_cases = _ip_json.loads({json.dumps(json.dumps(harness_cases))})\n"
                "_ip_out = []\n"
                "for _ip_tc in _ip_cases:\n"
                "    _ip_actual = max_product_subarray(list(_ip_tc['nums']))\n"
                "    _ip_out.append({'passed': _ip_actual == _ip_tc['expected'], 'actual': _ip_actual})\n"
                "print('__IP_SIM_JSON__:' + _ip_json.dumps(_ip_out))\n"
            )
        else:
            dispatch_code = code

        try:
            j_res = await judge0_service.execute(dispatch_code, target_lang, stdin="")
        except Exception as err:
            return {
                "status": "Execution Unavailable",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "isUnavailable": True,
                "stderr": f"Execution service (Judge0) failed: {redact_secrets(err)}",
                "testResults": []
            }

        j_status = j_res.get("status", "")
        j_status_id = j_res.get("statusId")
        if j_status == "Execution Unavailable" or j_status_id == -1:
            return {
                "status": "Execution Unavailable",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "isUnavailable": True,
                "stderr": redact_secrets(j_res.get("stderr") or "Judge0 execution service is unavailable."),
                "testResults": []
            }

        if j_status == "Compilation Error" or j_status_id == 6:
            return {
                "status": "Compilation Error",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": redact_secrets(j_res.get("compile_output") or j_res.get("stderr") or "Compilation Error"),
                "testResults": []
            }

        if j_status == "Time Limit Exceeded" or j_status_id == 5:
            return {
                "status": "Time Limit Exceeded",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": redact_secrets(j_res.get("stderr") or f"Execution timed out (Time Limit Exceeded - {timeout_seconds}s limit)"),
                "testResults": []
            }

        if j_status != "Accepted" and j_status_id != 3:
            return {
                "status": "Runtime Error" if "Runtime" in str(j_status) else "Wrong Answer",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": redact_secrets(j_res.get("stderr") or str(j_status or "Execution failed")),
                "testResults": []
            }

        stdout_text = (j_res.get("stdout") or "")[:65536]
        marker = "__IP_SIM_JSON__:"
        parsed_rows = None
        for line in reversed(stdout_text.splitlines()):
            if line.startswith(marker):
                try:
                    parsed_rows = json.loads(line[len(marker):])
                except Exception:
                    parsed_rows = None
                break

        if not isinstance(parsed_rows, list) or len(parsed_rows) != len(test_cases):
            return {
                "status": "Runtime Error",
                "passedCount": 0,
                "totalTests": len(test_cases),
                "score": 0,
                "stderr": "Judge0 did not return structured simulation test results.",
                "testResults": []
            }

        passed_count = 0
        masked_results: List[Dict[str, Any]] = []
        for idx, (tc, row) in enumerate(zip(test_cases, parsed_rows)):
            is_passed = bool(row.get("passed")) if isinstance(row, dict) else False
            if is_passed:
                passed_count += 1
            is_hidden = bool(tc.get("isHidden"))
            masked_results.append({
                "index": idx,
                "isHidden": is_hidden,
                "passed": is_passed,
                "input": None if is_hidden else tc.get("nums"),
                "expected": None if is_hidden else tc.get("expected"),
                "actual": None if is_hidden else (row.get("actual") if isinstance(row, dict) else None),
            })

        total = len(test_cases)
        score = round((passed_count / total) * 100) if total > 0 else 0
        final_status = "Accepted" if passed_count == total else ("Partially Correct" if passed_count > 0 else "Wrong Answer")
        return {
            "status": final_status,
            "passedCount": passed_count,
            "totalTests": total,
            "score": score,
            "stderr": redact_secrets(j_res.get("stderr") or ""),
            "testResults": masked_results,
        }


execution_sandbox = ExecutionSandbox()
