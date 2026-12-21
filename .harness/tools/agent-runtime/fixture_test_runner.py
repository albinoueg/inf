#!/usr/bin/env python3
"""
INF Harness — Controlled Tool & Test Execution: Phase P40-A Win32 Containment
Primitive (v0.6.0 / Prompt 40).

Phase A implements ONLY the private Win32 process-containment primitive and
closed probe catalog for physical feasibility proof on Windows:
- Unnamed private non-inheritable Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
  + `JOB_OBJECT_LIMIT_ACTIVE_PROCESS=6`, zero breakaway flags)
- Explicit handle inheritance allowlist (`PROC_THREAD_ATTRIBUTE_HANDLE_LIST`
  with NUL stdin + stdout/stderr pipe write ends only)
- `CreateProcessW` with `CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT |
  CREATE_NO_WINDOW | EXTENDED_STARTUPINFO_PRESENT`
- Mandatory `AssignProcessToJobObject` + `IsProcessInJob` verification BEFORE
  `ResumeThread` (single resume, zero fallback, zero retry)
- Non-blocking `PeekNamedPipe` combined byte-cap reader (`<= 16 KiB`), monotonic
  timeout, residual-descendant detection when root exits first, `TerminateJobObject`,
  and bounded verification of `ActiveProcesses == 0`

Security boundaries (explicitly declared):
- `network_isolation_verified = False`, `filesystem_sandbox_verified = False`,
  `full_host_isolation_verified = False`. Job Objects do NOT isolate filesystem
  or network access against arbitrary untrusted code.
- Not exposed to CLI, coordinator, tool_adapter, or untrusted task inputs.
"""

from __future__ import annotations

import copy
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import functools
import hmac
import os
import re
import secrets
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

from jsonschema import Draft202012Validator, SchemaError
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

from contracts import (
    MAX_INPUT_BYTES,
    SHA256_HEX_RE,
    ContractError,
    SchemaValidationError,
    _collect_schema_property_names,
    _format_safe_json_path,
    canonical_json_bytes,
    parse_json_strict,
    sha256_bytes,
)
from execution_policy import (
    CODE_TOKEN_RE,
    COMPILED_EXECUTION_ENVIRONMENT,
    SAFE_ID_RE,
    SAFE_SLUG_ID_RE,
    MonotonicClockFn,
    UtcClockFn,
    validate_fixture_target_rel_path,
)
from fixture_executor import (
    WORKSPACE_ROOT_CANONICAL,
    ConfinementError,
    FileIdentity,
    FixtureConfinementGuard,
    ManifestSnapshot,
    RegisteredPhysicalFixture,
)


# ---------------------------------------------------------------------------
# Pinned Executable & Budget Constants
# ---------------------------------------------------------------------------

VENV_PYTHON_REL_PATH = Path(".venv") / "Scripts" / "python.exe"
VENV_PYTHON_CANONICAL = (WORKSPACE_ROOT_CANONICAL / VENV_PYTHON_REL_PATH).resolve()
VENV_PYVENV_CFG_CANONICAL = (WORKSPACE_ROOT_CANONICAL / ".venv" / "pyvenv.cfg").resolve()

MAX_ACTIVE_JOB_PROCESSES = 6
MIN_TIMEOUT_SECONDS = 1
MAX_TIMEOUT_SECONDS = 15
MIN_OUTPUT_BYTES = 1
MAX_OUTPUT_BYTES = 16_384  # 16 KiB combined stdout + stderr hard cap
CLEANUP_BUDGET_SECONDS = 5.0

# Win32 constants
CREATE_SUSPENDED = 0x00000004
CREATE_UNICODE_ENVIRONMENT = 0x00000400
CREATE_NO_WINDOW = 0x08000000
EXTENDED_STARTUPINFO_PRESENT = 0x00080000

STARTF_USESTDHANDLES = 0x00000100
HANDLE_FLAG_INHERIT = 0x00000001

PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x00020002

JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS = 1
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9

JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x00000800
JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 0x00001000
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
WAIT_OBJECT_0 = 0x00000000
ERROR_BROKEN_PIPE = 109
STILL_ACTIVE = 259


class ProcessContainmentError(ContractError):
    """Fail-closed error raised by the Win32 containment primitive."""


# ---------------------------------------------------------------------------
# Win32 Structures & Kernel32 Bindings (64-bit / 32-bit portable via ctypes)
# ---------------------------------------------------------------------------

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32
SIZE_T = ULONG_PTR


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("nLength", wintypes.DWORD),
        ("lpSecurityDescriptor", wintypes.LPVOID),
        ("bInheritHandle", wintypes.BOOL),
    ]


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD),
        ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD),
        ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.POINTER(wintypes.BYTE)),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [
        ("StartupInfo", STARTUPINFOW),
        ("lpAttributeList", wintypes.LPVOID),
    ]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", SIZE_T),
        ("MaximumWorkingSetSize", SIZE_T),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ULONG_PTR),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", SIZE_T),
        ("JobMemoryLimit", SIZE_T),
        ("PeakProcessMemoryUsed", SIZE_T),
        ("PeakJobMemoryUsed", SIZE_T),
    ]


class JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_int64),
        ("TotalKernelTime", ctypes.c_int64),
        ("ThisPeriodTotalUserTime", ctypes.c_int64),
        ("ThisPeriodTotalKernelTime", ctypes.c_int64),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


def _load_kernel32() -> ctypes.WinDLL:
    if sys.platform != "win32":
        raise ProcessContainmentError("WINDOWS_PLATFORM_REQUIRED", "policy")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    k32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    k32.CreateJobObjectW.restype = wintypes.HANDLE

    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    k32.SetInformationJobObject.restype = wintypes.BOOL

    k32.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k32.QueryInformationJobObject.restype = wintypes.BOOL

    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.AssignProcessToJobObject.restype = wintypes.BOOL

    k32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    k32.IsProcessInJob.restype = wintypes.BOOL

    k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.TerminateJobObject.restype = wintypes.BOOL

    k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.TerminateProcess.restype = wintypes.BOOL

    k32.CreatePipe.argtypes = [
        ctypes.POINTER(wintypes.HANDLE),
        ctypes.POINTER(wintypes.HANDLE),
        ctypes.POINTER(SECURITY_ATTRIBUTES),
        wintypes.DWORD,
    ]
    k32.CreatePipe.restype = wintypes.BOOL

    k32.SetHandleInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD]
    k32.SetHandleInformation.restype = wintypes.BOOL

    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(SECURITY_ATTRIBUTES),
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    k32.CreateFileW.restype = wintypes.HANDLE

    k32.InitializeProcThreadAttributeList.argtypes = [
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(SIZE_T),
    ]
    k32.InitializeProcThreadAttributeList.restype = wintypes.BOOL

    k32.UpdateProcThreadAttribute.argtypes = [
        wintypes.LPVOID,
        wintypes.DWORD,
        ULONG_PTR,
        wintypes.LPVOID,
        SIZE_T,
        wintypes.LPVOID,
        wintypes.LPVOID,
    ]
    k32.UpdateProcThreadAttribute.restype = wintypes.BOOL

    k32.DeleteProcThreadAttributeList.argtypes = [wintypes.LPVOID]
    k32.DeleteProcThreadAttributeList.restype = None

    k32.CreateProcessW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.LPCWSTR,
        wintypes.LPVOID,
        ctypes.POINTER(PROCESS_INFORMATION),
    ]
    k32.CreateProcessW.restype = wintypes.BOOL

    k32.ResumeThread.argtypes = [wintypes.HANDLE]
    k32.ResumeThread.restype = wintypes.DWORD

    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.WaitForSingleObject.restype = wintypes.DWORD

    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.GetExitCodeProcess.restype = wintypes.BOOL

    k32.PeekNamedPipe.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
    ]
    k32.PeekNamedPipe.restype = wintypes.BOOL

    k32.ReadFile.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPVOID,
    ]
    k32.ReadFile.restype = wintypes.BOOL

    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    return k32


# ---------------------------------------------------------------------------
# Pinned Executable & Minimal Environment Helpers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PinnedExecutableIdentity:
    """Verified local `.venv\\Scripts\\python.exe` identity and SHA-256."""

    exe_path: Path
    exe_sha256: str
    exe_identity: FileIdentity
    pyvenv_cfg_sha256: str


def pin_venv_python_executable(guard: FixtureConfinementGuard) -> PinnedExecutableIdentity:
    """
    Pin the canonical `.venv\\Scripts\\python.exe` (never via PATH) and its
    immediate `pyvenv.cfg`, verifying regular file, single link, and non-reparse.
    """
    exe_ident = guard.lstat_fail_closed(VENV_PYTHON_CANONICAL)
    guard.assert_regular_single_link(exe_ident)
    exe_sha = sha256_bytes(VENV_PYTHON_CANONICAL.read_bytes())

    cfg_ident = guard.lstat_fail_closed(VENV_PYVENV_CFG_CANONICAL)
    guard.assert_regular_single_link(cfg_ident)
    cfg_sha = sha256_bytes(VENV_PYVENV_CFG_CANONICAL.read_bytes())

    return PinnedExecutableIdentity(
        exe_path=VENV_PYTHON_CANONICAL,
        exe_sha256=exe_sha,
        exe_identity=exe_ident,
        pyvenv_cfg_sha256=cfg_sha,
    )


def _quote_windows_arg(arg: str) -> str:
    if not arg:
        return '""'
    if not any(ch in arg for ch in (' ', '\t', '"')):
        return arg
    out: List[str] = ['"']
    bs_count = 0
    for ch in arg:
        if ch == "\\":
            bs_count += 1
        elif ch == '"':
            out.append("\\" * (bs_count * 2 + 1))
            out.append('"')
            bs_count = 0
        else:
            if bs_count:
                out.append("\\" * bs_count)
                bs_count = 0
            out.append(ch)
    if bs_count:
        out.append("\\" * (bs_count * 2))
    out.append('"')
    return "".join(out)


def build_windows_cmdline(argv: Sequence[str]) -> str:
    return " ".join(_quote_windows_arg(a) for a in argv)


def build_minimal_allowlisted_env(private_temp_dir: Path) -> Dict[str, str]:
    """
    Build a minimal Unicode environment block from scratch (NEVER copying os.environ).
    Excludes PATH, PYTHONPATH, PYTHONHOME, user profile, proxies, and credentials.
    """
    sys_root = os.environ.get("SystemRoot") or r"C:\WINDOWS"
    return {
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONNOUSERSITE": "1",
        "SystemRoot": sys_root,
        "TEMP": str(private_temp_dir),
        "TMP": str(private_temp_dir),
    }


def _encode_unicode_env_block(env_map: Mapping[str, str]) -> ctypes.Array[ctypes.c_wchar]:
    parts = [f"{k}={env_map[k]}" for k in sorted(env_map.keys())]
    block = "\x00".join(parts) + "\x00\x00"
    return ctypes.create_unicode_buffer(block)


# ---------------------------------------------------------------------------
# Phase P40-A Contained Process Execution Result & Private Primitive
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ContainedProcessResult:
    """Structured diagnostic result of a single Win32 Job-contained process execution."""

    status: str  # completed | timeout | output_overflow | residual_child_terminated | failed
    exit_code: Optional[int]
    process_created_suspended: bool
    job_assigned_verified: bool
    process_resumed: bool
    termination_requested: bool
    tree_termination_verified: bool
    cleanup_completed: bool
    job_limit_flags_verified: int
    job_active_limit_verified: int
    total_processes_observed: int
    max_active_processes_observed: int
    final_active_processes: int
    total_terminated_processes: int
    duration_seconds: float
    cleanup_duration_seconds: float
    stdout_bytes_observed: int
    stderr_bytes_observed: int
    combined_bytes_captured: int
    output_overflow: bool
    captured_stdout: bytes
    captured_stderr: bytes
    reason_codes: Tuple[str, ...]
    win32_error: Optional[int]
    network_isolation_verified: bool = False
    filesystem_sandbox_verified: bool = False
    full_host_isolation_verified: bool = False


def _query_job_accounting(k32: ctypes.WinDLL, h_job: int) -> Tuple[int, int, int]:
    acct = JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
    ret_len = wintypes.DWORD(0)
    ok = k32.QueryInformationJobObject(
        h_job,
        JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS,
        ctypes.byref(acct),
        ctypes.sizeof(acct),
        ctypes.byref(ret_len),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "QueryInformationJobObject(Accounting) failed")
    return int(acct.TotalProcesses), int(acct.ActiveProcesses), int(acct.TotalTerminatedProcesses)


def _execute_contained_win32_process(
    *,
    pinned_exe: PinnedExecutableIdentity,
    script_abs_path: Path,
    script_expected_sha256: str,
    cwd_path: Path,
    env_map: Mapping[str, str],
    timeout_seconds: float,
    max_output_bytes: int,
    extra_args: Sequence[str] = (),
    pre_resume_validator: Optional[Callable[[], Optional[str]]] = None,
    _fault_hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
) -> ContainedProcessResult:
    """
    Private Win32 Job-contained process launcher.
    Enforces: CreateJobObjectW -> SetInformationJobObject (verified via Query) ->
    CreateProcessW(CREATE_SUSPENDED, PROC_THREAD_ATTRIBUTE_HANDLE_LIST) ->
    AssignProcessToJobObject + IsProcessInJob -> pre_resume_validator ->
    ResumeThread -> non-blocking PeekNamedPipe supervision -> TerminateJobObject
    on timeout/overflow/residual-child -> verified ActiveProcesses == 0 -> CloseHandle.
    """
    if not (MIN_TIMEOUT_SECONDS <= timeout_seconds <= MAX_TIMEOUT_SECONDS):
        raise ProcessContainmentError("TIMEOUT_OUT_OF_BOUNDS", "policy")
    if not (MIN_OUTPUT_BYTES <= max_output_bytes <= MAX_OUTPUT_BYTES):
        raise ProcessContainmentError("OUTPUT_CAP_OUT_OF_BOUNDS", "policy")

    hooks = _fault_hooks or {}
    k32 = _load_kernel32()

    # Verify script exact bytes right before CreateProcessW
    if not hmac.compare_digest(sha256_bytes(script_abs_path.read_bytes()), script_expected_sha256):
        raise ProcessContainmentError("SCRIPT_DIGEST_DRIFT_BEFORE_CREATE", "integrity")

    argv = [str(pinned_exe.exe_path), "-I", "-S", "-B", "-u", str(script_abs_path), *list(extra_args)]
    cmdline_buf = ctypes.create_unicode_buffer(build_windows_cmdline(argv))
    env_buf = _encode_unicode_env_block(env_map)

    h_job: Optional[int] = None
    h_stdin: Optional[int] = None
    h_stdout_r: Optional[int] = None
    h_stdout_w: Optional[int] = None
    h_stderr_r: Optional[int] = None
    h_stderr_w: Optional[int] = None
    h_proc: Optional[int] = None
    h_thread: Optional[int] = None
    attr_list_buf: Optional[Any] = None
    attr_list_initialized = False

    process_created_suspended = False
    job_assigned_verified = False
    process_resumed = False
    termination_requested = False
    tree_termination_verified = False
    cleanup_completed = False
    job_limit_flags_verified = 0
    job_active_limit_verified = 0
    total_procs = 0
    max_active_procs = 0
    final_active_procs = 0
    total_term_procs = 0
    exit_code: Optional[int] = None
    stdout_obs = 0
    stderr_obs = 0
    overflow = False
    out_chunks: List[bytes] = []
    err_chunks: List[bytes] = []
    captured_total = 0
    reasons: List[str] = []
    win32_err: Optional[int] = None
    status = "failed"
    t_start = time.monotonic()
    cleanup_dur = 0.0

    try:
        # 1. Create unnamed private non-inheritable Job Object & configure limits
        h_job = k32.CreateJobObjectW(None, None)
        if not h_job:
            win32_err = ctypes.get_last_error()
            reasons.append("CREATE_JOB_OBJECT_FAILED")
            raise OSError(win32_err, "CreateJobObjectW failed")

        ext_set = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        expected_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_ACTIVE_PROCESS
        ext_set.BasicLimitInformation.LimitFlags = expected_flags
        ext_set.BasicLimitInformation.ActiveProcessLimit = MAX_ACTIVE_JOB_PROCESSES

        if not k32.SetInformationJobObject(
            h_job,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
            ctypes.byref(ext_set),
            ctypes.sizeof(ext_set),
        ):
            win32_err = ctypes.get_last_error()
            reasons.append("SET_JOB_LIMITS_FAILED")
            raise OSError(win32_err, "SetInformationJobObject failed")

        # Read back and verify Job Object limits
        ext_q = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        ret_len = wintypes.DWORD(0)
        if not k32.QueryInformationJobObject(
            h_job,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
            ctypes.byref(ext_q),
            ctypes.sizeof(ext_q),
            ctypes.byref(ret_len),
        ):
            win32_err = ctypes.get_last_error()
            reasons.append("QUERY_JOB_LIMITS_FAILED")
            raise OSError(win32_err, "QueryInformationJobObject failed")

        job_limit_flags_verified = int(ext_q.BasicLimitInformation.LimitFlags)
        job_active_limit_verified = int(ext_q.BasicLimitInformation.ActiveProcessLimit)
        if (
            (job_limit_flags_verified & expected_flags) != expected_flags
            or (job_limit_flags_verified & (JOB_OBJECT_LIMIT_BREAKAWAY_OK | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK)) != 0
            or job_active_limit_verified != MAX_ACTIVE_JOB_PROCESSES
        ):
            reasons.append("JOB_LIMITS_VERIFICATION_FAILED")
            raise OSError(0, "Job limits verification mismatch")

        # 2. Create pipes and NUL stdin with explicit handle allowlist
        sa_inherit = SECURITY_ATTRIBUTES()
        sa_inherit.nLength = ctypes.sizeof(SECURITY_ATTRIBUTES)
        sa_inherit.lpSecurityDescriptor = None
        sa_inherit.bInheritHandle = True

        r_out, w_out = wintypes.HANDLE(), wintypes.HANDLE()
        if not k32.CreatePipe(ctypes.byref(r_out), ctypes.byref(w_out), ctypes.byref(sa_inherit), 0):
            win32_err = ctypes.get_last_error()
            reasons.append("CREATE_STDOUT_PIPE_FAILED")
            raise OSError(win32_err, "CreatePipe stdout failed")
        h_stdout_r, h_stdout_w = int(r_out.value), int(w_out.value)
        if not k32.SetHandleInformation(h_stdout_r, HANDLE_FLAG_INHERIT, 0):
            win32_err = ctypes.get_last_error()
            reasons.append("SET_HANDLE_INFO_FAILED")
            raise OSError(win32_err, "SetHandleInformation stdout read failed")

        r_err, w_err = wintypes.HANDLE(), wintypes.HANDLE()
        if not k32.CreatePipe(ctypes.byref(r_err), ctypes.byref(w_err), ctypes.byref(sa_inherit), 0):
            win32_err = ctypes.get_last_error()
            reasons.append("CREATE_STDERR_PIPE_FAILED")
            raise OSError(win32_err, "CreatePipe stderr failed")
        h_stderr_r, h_stderr_w = int(r_err.value), int(w_err.value)
        if not k32.SetHandleInformation(h_stderr_r, HANDLE_FLAG_INHERIT, 0):
            win32_err = ctypes.get_last_error()
            reasons.append("SET_HANDLE_INFO_FAILED")
            raise OSError(win32_err, "SetHandleInformation stderr read failed")

        h_stdin_raw = k32.CreateFileW(
            "NUL",
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            ctypes.byref(sa_inherit),
            OPEN_EXISTING,
            0,
            None,
        )
        if not h_stdin_raw or h_stdin_raw == INVALID_HANDLE_VALUE:
            win32_err = ctypes.get_last_error()
            reasons.append("CREATE_NUL_STDIN_FAILED")
            raise OSError(win32_err, "CreateFileW NUL failed")
        h_stdin = int(h_stdin_raw)

        # Build PROC_THREAD_ATTRIBUTE_HANDLE_LIST containing ONLY [h_stdin, h_stdout_w, h_stderr_w]
        handle_arr = (wintypes.HANDLE * 3)(h_stdin, h_stdout_w, h_stderr_w)
        attr_size = SIZE_T(0)
        k32.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(attr_size))
        attr_list_buf = ctypes.create_string_buffer(attr_size.value)
        if not k32.InitializeProcThreadAttributeList(attr_list_buf, 1, 0, ctypes.byref(attr_size)):
            win32_err = ctypes.get_last_error()
            reasons.append("INIT_PROC_ATTR_LIST_FAILED")
            raise OSError(win32_err, "InitializeProcThreadAttributeList failed")
        attr_list_initialized = True

        if not k32.UpdateProcThreadAttribute(
            attr_list_buf,
            0,
            PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
            ctypes.byref(handle_arr),
            ctypes.sizeof(handle_arr),
            None,
            None,
        ):
            win32_err = ctypes.get_last_error()
            reasons.append("UPDATE_PROC_ATTR_LIST_FAILED")
            raise OSError(win32_err, "UpdateProcThreadAttribute failed")

        # 3. CreateProcessW SUSPENDED
        si_ex = STARTUPINFOEXW()
        si_ex.StartupInfo.cb = ctypes.sizeof(STARTUPINFOEXW)
        si_ex.StartupInfo.dwFlags = STARTF_USESTDHANDLES
        si_ex.StartupInfo.hStdInput = h_stdin
        si_ex.StartupInfo.hStdOutput = h_stdout_w
        si_ex.StartupInfo.hStdError = h_stderr_w
        si_ex.lpAttributeList = ctypes.cast(attr_list_buf, wintypes.LPVOID)

        pi = PROCESS_INFORMATION()
        creation_flags = (
            CREATE_SUSPENDED
            | CREATE_UNICODE_ENVIRONMENT
            | CREATE_NO_WINDOW
            | EXTENDED_STARTUPINFO_PRESENT
        )

        t_start = time.monotonic()
        deadline = t_start + float(timeout_seconds)

        ok_create = k32.CreateProcessW(
            str(pinned_exe.exe_path),
            cmdline_buf,
            None,
            None,
            True,
            creation_flags,
            env_buf,
            str(cwd_path),
            ctypes.byref(si_ex),
            ctypes.byref(pi),
        )
        if not ok_create:
            win32_err = ctypes.get_last_error()
            reasons.append("CREATE_PROCESS_FAILED")
            raise OSError(win32_err, "CreateProcessW failed")

        h_proc = int(pi.hProcess)
        h_thread = int(pi.hThread)
        process_created_suspended = True

        # Close parent's write ends & stdin immediately so EOF works cleanly
        for h_close in (h_stdin, h_stdout_w, h_stderr_w):
            if h_close is not None:
                k32.CloseHandle(h_close)
        h_stdin = h_stdout_w = h_stderr_w = None

        # 4. AssignProcessToJobObject + IsProcessInJob BEFORE ResumeThread
        if "fail_assign_job" in hooks:
            hooks["fail_assign_job"]()
            reasons.append("JOB_ASSIGNMENT_FAILED_INJECTED")
            raise OSError(5, "Injected AssignProcessToJobObject failure")

        if not k32.AssignProcessToJobObject(h_job, h_proc):
            win32_err = ctypes.get_last_error()
            reasons.append("ASSIGN_PROCESS_TO_JOB_FAILED")
            raise OSError(win32_err, "AssignProcessToJobObject failed")

        in_job = wintypes.BOOL(False)
        if not k32.IsProcessInJob(h_proc, h_job, ctypes.byref(in_job)) or not in_job.value:
            win32_err = ctypes.get_last_error()
            reasons.append("IS_PROCESS_IN_JOB_VERIFICATION_FAILED")
            raise OSError(win32_err, "IsProcessInJob verification failed")
        job_assigned_verified = True

        # Pre-resume revalidation (script digest + optional caller validator)
        if not hmac.compare_digest(sha256_bytes(script_abs_path.read_bytes()), script_expected_sha256):
            reasons.append("SCRIPT_DIGEST_DRIFT_BEFORE_RESUME")
            raise OSError(0, "Script drift before resume")

        if pre_resume_validator is not None:
            val_err = pre_resume_validator()
            if val_err is not None:
                reasons.append(val_err)
                raise OSError(0, f"Pre-resume validation rejected: {val_err}")

        # 5. Single ResumeThread
        if "fail_resume_thread" in hooks:
            hooks["fail_resume_thread"]()
            reasons.append("RESUME_THREAD_FAILED_INJECTED")
            raise OSError(5, "Injected ResumeThread failure")

        prev_suspend = k32.ResumeThread(h_thread)
        if prev_suspend == 0xFFFFFFFF:
            win32_err = ctypes.get_last_error()
            reasons.append("RESUME_THREAD_FAILED")
            raise OSError(win32_err, "ResumeThread failed")
        process_resumed = True

        # 6. Non-blocking PeekNamedPipe supervision loop
        stdout_eof = False
        stderr_eof = False
        root_exited = False
        residual_child = False
        timed_out = False

        def _drain_pipe(h_pipe: int, is_stdout: bool) -> bool:
            nonlocal stdout_obs, stderr_obs, captured_total, overflow
            avail = wintypes.DWORD(0)
            ok_peek = k32.PeekNamedPipe(h_pipe, None, 0, None, ctypes.byref(avail), None)
            if not ok_peek:
                err = ctypes.get_last_error()
                if err == ERROR_BROKEN_PIPE:
                    return True  # EOF
                return True
            if avail.value == 0:
                return False

            remaining = max_output_bytes - captured_total
            to_read = min(int(avail.value), 4096, max(1, remaining + 1))
            buf = ctypes.create_string_buffer(to_read)
            bytes_read = wintypes.DWORD(0)
            ok_read = k32.ReadFile(h_pipe, buf, to_read, ctypes.byref(bytes_read), None)
            if not ok_read or bytes_read.value == 0:
                return True
            data = buf.raw[: bytes_read.value]
            if is_stdout:
                stdout_obs += len(data)
            else:
                stderr_obs += len(data)

            if captured_total + len(data) > max_output_bytes:
                keep = max(0, max_output_bytes - captured_total)
                if keep > 0:
                    (out_chunks if is_stdout else err_chunks).append(data[:keep])
                    captured_total += keep
                overflow = True
                return False
            (out_chunks if is_stdout else err_chunks).append(data)
            captured_total += len(data)
            return False

        while True:
            # Drain both pipes non-blockingly
            if not stdout_eof and h_stdout_r is not None:
                stdout_eof = _drain_pipe(h_stdout_r, True)
            if not stderr_eof and h_stderr_r is not None:
                stderr_eof = _drain_pipe(h_stderr_r, False)

            t_tot, t_act, t_term = _query_job_accounting(k32, h_job)
            total_procs = max(total_procs, t_tot)
            max_active_procs = max(max_active_procs, t_act)
            final_active_procs = t_act
            total_term_procs = t_term

            if overflow:
                termination_requested = True
                reasons.append("OUTPUT_LIMIT_EXCEEDED")
                status = "output_overflow"
                break

            if time.monotonic() >= deadline:
                timed_out = True
                termination_requested = True
                reasons.append("PROCESS_TIMEOUT_EXCEEDED")
                status = "timeout"
                break

            if not root_exited:
                wres = k32.WaitForSingleObject(h_proc, 0)
                if wres == WAIT_OBJECT_0:
                    root_exited = True

            if root_exited:
                # Re-query accounting right after root exited
                t_tot, t_act, t_term = _query_job_accounting(k32, h_job)
                total_procs = max(total_procs, t_tot)
                max_active_procs = max(max_active_procs, t_act)
                final_active_procs = t_act
                total_term_procs = t_term

                if t_act > 0:
                    # Root exited while descendant process(es) still active in job!
                    # Give 50ms grace only for venv stub launcher exit if child is exiting,
                    # otherwise classify residual child and terminate entire job!
                    time.sleep(0.05)
                    t_tot, t_act, t_term = _query_job_accounting(k32, h_job)
                    total_procs = max(total_procs, t_tot)
                    max_active_procs = max(max_active_procs, t_act)
                    final_active_procs = t_act
                    total_term_procs = t_term
                    if t_act > 0:
                        residual_child = True
                        termination_requested = True
                        reasons.append("RESIDUAL_DESCENDANT_AFTER_ROOT_EXIT")
                        status = "residual_child_terminated"
                        break

                if t_act == 0:
                    # Drain any remaining buffered pipe bytes cleanly
                    while not stdout_eof and h_stdout_r is not None:
                        before_obs = stdout_obs
                        stdout_eof = _drain_pipe(h_stdout_r, True)
                        if overflow or stdout_obs == before_obs:
                            break
                    while not stderr_eof and h_stderr_r is not None:
                        before_obs = stderr_obs
                        stderr_eof = _drain_pipe(h_stderr_r, False)
                        if overflow or stderr_obs == before_obs:
                            break
                    if overflow:
                        termination_requested = True
                        reasons.append("OUTPUT_LIMIT_EXCEEDED")
                        status = "output_overflow"
                        break

                    code_dw = wintypes.DWORD(0)
                    if k32.GetExitCodeProcess(h_proc, ctypes.byref(code_dw)):
                        exit_code = int(code_dw.value)
                    status = "completed"
                    reasons.append("PROCESS_COMPLETED_VERIFIED")
                    tree_termination_verified = True
                    cleanup_completed = True
                    break

            time.sleep(0.005)

    except OSError:
        if not reasons:
            reasons.append("WIN32_PROCESS_ERROR")
        status = "failed"
    finally:
        t_clean_start = time.monotonic()
        # Terminate job or unassigned suspended process conservatively
        if h_proc is not None and not tree_termination_verified:
            termination_requested = True
            if job_assigned_verified and h_job is not None:
                k32.TerminateJobObject(h_job, 1)
            else:
                k32.TerminateProcess(h_proc, 1)

            clean_deadline = t_clean_start + CLEANUP_BUDGET_SECONDS
            root_signaled = False
            while time.monotonic() < clean_deadline:
                if k32.WaitForSingleObject(h_proc, 20) == WAIT_OBJECT_0:
                    root_signaled = True
                if job_assigned_verified and h_job is not None:
                    try:
                        t_tot, t_act, t_term = _query_job_accounting(k32, h_job)
                        total_procs = max(total_procs, t_tot)
                        max_active_procs = max(max_active_procs, t_act)
                        final_active_procs = t_act
                        total_term_procs = t_term
                    except OSError:
                        break
                    if root_signaled and t_act == 0:
                        tree_termination_verified = True
                        cleanup_completed = True
                        break
                elif root_signaled:
                    tree_termination_verified = True
                    cleanup_completed = True
                    break
                time.sleep(0.01)

        cleanup_dur = round(time.monotonic() - t_clean_start, 4)

        # Close all handles unconditionally
        for h in (h_stdin, h_stdout_w, h_stderr_w, h_stdout_r, h_stderr_r, h_thread, h_proc, h_job):
            if h is not None:
                try:
                    k32.CloseHandle(h)
                except Exception:
                    pass
        if attr_list_initialized and attr_list_buf is not None:
            try:
                k32.DeleteProcThreadAttributeList(attr_list_buf)
            except Exception:
                pass

    duration = round(time.monotonic() - t_start, 4)
    return ContainedProcessResult(
        status=status,
        exit_code=exit_code,
        process_created_suspended=process_created_suspended,
        job_assigned_verified=job_assigned_verified,
        process_resumed=process_resumed,
        termination_requested=termination_requested,
        tree_termination_verified=tree_termination_verified,
        cleanup_completed=cleanup_completed,
        job_limit_flags_verified=job_limit_flags_verified,
        job_active_limit_verified=job_active_limit_verified,
        total_processes_observed=total_procs,
        max_active_processes_observed=max_active_procs,
        final_active_processes=final_active_procs,
        total_terminated_processes=total_term_procs,
        duration_seconds=duration,
        cleanup_duration_seconds=cleanup_dur,
        stdout_bytes_observed=stdout_obs,
        stderr_bytes_observed=stderr_obs,
        combined_bytes_captured=captured_total,
        output_overflow=overflow,
        captured_stdout=b"".join(out_chunks),
        captured_stderr=b"".join(err_chunks),
        reason_codes=tuple(sorted(set(reasons))),
        win32_error=win32_err,
        network_isolation_verified=False,
        filesystem_sandbox_verified=False,
        full_host_isolation_verified=False,
    )


# ---------------------------------------------------------------------------
# Phase P40-A Closed Internal Probe Catalog (suite-only, zero task access)
# ---------------------------------------------------------------------------

ALLOWED_PHASE_A_PROBES: FrozenSet[str] = frozenset(
    {
        "probe_exit",
        "probe_timeout_tree",
        "probe_parent_exits_first",
        "probe_output_boundary",
        "probe_output_overflow",
    }
)


def run_phase_a_probe(
    *,
    probe_id: str,
    guard: FixtureConfinementGuard,
    fixture: RegisteredPhysicalFixture,
    script_rel_path: str,
    script_expected_sha256: str,
    private_temp_dir: Path,
    timeout_seconds: float,
    max_output_bytes: int,
    extra_args: Sequence[str] = (),
    _fault_hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
) -> ContainedProcessResult:
    """
    Internal Phase P40-A probe runner. Accepts ONLY closed `ALLOWED_PHASE_A_PROBES`
    IDs over a registered disposable synthetic fixture.
    """
    if probe_id not in ALLOWED_PHASE_A_PROBES:
        raise ProcessContainmentError("UNKNOWN_PHASE_A_PROBE_ID", "policy")

    pinned_exe = pin_venv_python_executable(guard)
    _, _, script_path, _ = guard.resolve_and_verify_target_ancestry(
        fixture, script_rel_path, expect_existing_file=True
    )
    _, live_sha, _, _ = guard.read_confined_file(fixture, script_rel_path)
    if not hmac.compare_digest(live_sha, script_expected_sha256):
        raise ProcessContainmentError("PROBE_SCRIPT_DIGEST_MISMATCH", "integrity")

    env_map = build_minimal_allowlisted_env(private_temp_dir)
    return _execute_contained_win32_process(
        pinned_exe=pinned_exe,
        script_abs_path=script_path,
        script_expected_sha256=script_expected_sha256,
        cwd_path=fixture.root_path,
        env_map=env_map,
        timeout_seconds=timeout_seconds,
        max_output_bytes=max_output_bytes,
        extra_args=extra_args,
        _fault_hooks=_fault_hooks,
    )


# ===========================================================================
# PHASE P40-B — Controlled Fixture Test Adapter (unlocked ONLY after P40-A PASS)
# ===========================================================================

P40_SCHEMAS_DIR = (
    Path(__file__).resolve().parents[2] / "runtime" / "controlled-execution" / "schemas"
)
P40_TEST_PLAN_SCHEMA_PATH = P40_SCHEMAS_DIR / "fixture-test-plan.schema.json"
P40_TEST_EVIDENCE_SCHEMA_PATH = P40_SCHEMAS_DIR / "fixture-test-evidence.schema.json"

P40_CANDIDATE_CAPABILITY = "fixture.test.run"
P40_CANDIDATE_SCENARIO = "fixture.smoke.unittest"
P40_EXECUTABLE_LOGICAL_ID = "harness_venv_python_312"
P40_MAX_GRANT_TTL_SECONDS = 300
P40_SMOKE_MARKER_RE = re.compile(rb"^INF_P40_SMOKE_OK:tests=(\d+)\r?$", re.MULTILINE)

P40_UNTRUSTED_FORBIDDEN_KEYS: FrozenSet[str] = frozenset(
    {
        "grant",
        "grant_id",
        "process_grant_id",
        "approval",
        "approval_decision",
        "command",
        "argv",
        "args",
        "env",
        "cwd",
        "fixture_root",
        "executable",
        "script_code",
        "shell",
        "force",
        "operational_authorized",
    }
)


def _p40_offline_blocker(uri: str) -> Resource[Any]:
    raise NoSuchResource(ref=uri)


@functools.lru_cache(maxsize=4)
def load_p40_schema(schema_path: Path) -> Tuple[Dict[str, Any], Registry[Any]]:
    resolved = schema_path.resolve()
    if not resolved.is_file():
        raise SchemaValidationError("P40_SCHEMA_MISSING", "validation")
    schema_obj = parse_json_strict(resolved.read_bytes(), max_bytes=MAX_INPUT_BYTES)
    if not isinstance(schema_obj, dict):
        raise SchemaValidationError("P40_SCHEMA_NOT_OBJECT", "validation")
    try:
        Draft202012Validator.check_schema(schema_obj)
    except SchemaError as exc:
        raise SchemaValidationError("INVALID_JSON_SCHEMA", "validation") from exc
    sid = schema_obj.get("$id")
    if not isinstance(sid, str) or not sid:
        raise SchemaValidationError("SCHEMA_MISSING_ID", "validation")
    reg: Registry[Any] = Registry(retrieve=_p40_offline_blocker).with_resource(
        uri=sid, resource=Resource.from_contents(schema_obj)
    )
    return schema_obj, reg


def _validate_p40_schema_instance(schema_path: Path, instance: Any) -> List[Dict[str, str]]:
    schema_obj, reg = load_p40_schema(schema_path)
    allowed_keys = _collect_schema_property_names(schema_obj)
    validator = Draft202012Validator(schema_obj, registry=reg)
    errors: List[Dict[str, str]] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: (list(e.absolute_path), e.validator)):
        errors.append(
            {
                "code": f"SCHEMA_{str(err.validator).upper()}_VIOLATION",
                "category": "validation",
                "field_path": _format_safe_json_path(err.absolute_path, allowed_keys=allowed_keys),
            }
        )
    return errors


def validate_fixture_test_evidence(instance: Any) -> List[Dict[str, str]]:
    """Validate P40 FixtureTestEvidence against Draft 2020-12 schema AND semantic invariants."""
    errors = _validate_p40_schema_instance(P40_TEST_EVIDENCE_SCHEMA_PATH, instance)
    if errors:
        return errors

    if instance["operational_authorized"] is not False:
        errors.append({"code": "OPERATIONAL_AUTHORIZED_MUST_BE_FALSE", "category": "policy", "field_path": "/operational_authorized"})
    if (
        instance["network_isolation_verified"] is not False
        or instance["filesystem_sandbox_verified"] is not False
        or instance["full_host_isolation_verified"] is not False
    ):
        errors.append({"code": "ISOLATION_CLAIM_FORBIDDEN", "category": "policy", "field_path": "/network_isolation_verified"})

    state = instance["final_state"]
    kind = instance["execution_kind"]
    outcome = instance["outcome"]

    if state == "completed":
        if kind != "controlled_fixture_test" or outcome != "fixture_test_verified":
            errors.append({"code": "COMPLETED_REQUIRES_VERIFIED_TEST", "category": "validation", "field_path": "/outcome"})
        if instance["authorization_scope"] != "p40_development_test_only" or not instance["authorization_consumed"]:
            errors.append({"code": "COMPLETED_REQUIRES_P40_GRANT", "category": "authorization", "field_path": "/authorization_scope"})
        if (
            instance["dispatch_count"] != 1
            or not instance["process_created_suspended"]
            or not instance["job_assigned_verified"]
            or not instance["process_resumed"]
            or not instance["tree_termination_verified"]
            or not instance["cleanup_completed"]
            or instance["final_active_processes"] != 0
            or instance["output_overflow"]
            or instance["unexpected_fixture_effects"]
            or instance["exit_code"] != 0
        ):
            errors.append({"code": "COMPLETED_INVARIANTS_VIOLATED", "category": "validation", "field_path": "/final_state"})
    elif state == "blocked":
        if (
            kind != "blocked"
            or instance["dispatch_count"] != 0
            or instance["process_created_suspended"]
            or instance["process_resumed"]
            or instance["effect_status"] != "none"
        ):
            errors.append({"code": "BLOCKED_CANNOT_HAVE_PROCESS_EFFECTS", "category": "validation", "field_path": "/final_state"})
    elif state == "failed":
        if outcome == "fixture_test_verified":
            errors.append({"code": "FAILED_CANNOT_HAVE_SUCCESS_OUTCOME", "category": "validation", "field_path": "/outcome"})

    return errors


# ---------------------------------------------------------------------------
# Compiled Closed P40 Laboratory Policy (strictly separate from P38/P39)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LoadedP40LabPolicy:
    policy_id: str
    policy_digest: str
    default_decision: str
    execution_environment: str
    authorization_scope: str
    operational_authorized: bool
    corporate_repositories_writable: bool
    candidate_capability: str
    candidate_scenario: str
    forbidden_capabilities: FrozenSet[str]
    max_timeout_seconds: int
    max_output_bytes: int
    max_active_processes: int
    max_grant_ttl_seconds: int
    allowed_effects: FrozenSet[str]


@functools.lru_cache(maxsize=1)
def get_compiled_p40_lab_policy() -> LoadedP40LabPolicy:
    """Return the immutable compiled default-deny P40 laboratory policy."""
    raw = {
        "schema_version": 1,
        "policy_id": "inf-p40-lab-process-policy-v1",
        "default_decision": "deny",
        "execution_environment": COMPILED_EXECUTION_ENVIRONMENT,
        "authorization_scope": "p40_development_test_only",
        "operational_authorized": False,
        "corporate_repositories_writable": False,
        "candidate_capability": P40_CANDIDATE_CAPABILITY,
        "candidate_scenario": P40_CANDIDATE_SCENARIO,
        "forbidden_capabilities": [
            "command.execute",
            "test.run",
            "fixture.file.replace",
            "controlled_write_execute",
            "corporate_write",
            "external_handoff",
        ],
        "max_timeout_seconds": MAX_TIMEOUT_SECONDS,
        "max_output_bytes": MAX_OUTPUT_BYTES,
        "max_active_processes": MAX_ACTIVE_JOB_PROCESSES,
        "max_grant_ttl_seconds": P40_MAX_GRANT_TTL_SECONDS,
        "allowed_effects": [
            "spawn_contained_root_python_in_job",
            "capture_bounded_stdout_stderr_pipes",
        ],
    }
    digest = sha256_bytes(canonical_json_bytes(raw))
    return LoadedP40LabPolicy(
        policy_id=str(raw["policy_id"]),
        policy_digest=digest,
        default_decision="deny",
        execution_environment=COMPILED_EXECUTION_ENVIRONMENT,
        authorization_scope="p40_development_test_only",
        operational_authorized=False,
        corporate_repositories_writable=False,
        candidate_capability=P40_CANDIDATE_CAPABILITY,
        candidate_scenario=P40_CANDIDATE_SCENARIO,
        forbidden_capabilities=frozenset(raw["forbidden_capabilities"]),
        max_timeout_seconds=MAX_TIMEOUT_SECONDS,
        max_output_bytes=MAX_OUTPUT_BYTES,
        max_active_processes=MAX_ACTIVE_JOB_PROCESSES,
        max_grant_ttl_seconds=P40_MAX_GRANT_TTL_SECONDS,
        allowed_effects=frozenset(raw["allowed_effects"]),
    )


# ---------------------------------------------------------------------------
# Canonical Immutable FixtureTestPlan & Untrusted Proposal Parser
# ---------------------------------------------------------------------------

def compute_test_plan_hash(plan_data: Mapping[str, Any]) -> str:
    material = {k: v for k, v in plan_data.items() if k != "plan_hash"}
    return sha256_bytes(canonical_json_bytes(material))


def _compute_manifest_digest(manifest: ManifestSnapshot) -> str:
    items = [
        {"rel_path": rel, "sha256": entry.sha256, "bytes": entry.byte_length}
        for rel, entry in sorted(manifest.files.items())
    ]
    return sha256_bytes(canonical_json_bytes({"dirs": sorted(manifest.directories), "files": items}))


@dataclass(frozen=True)
class CanonicalFixtureTestPlan:
    plan_id: str
    task_id: str
    plan_hash: str
    policy_digest: str
    fixture_id: str
    capability_id: str
    scenario_id: str
    exe_sha256: str
    pyvenv_cfg_sha256: str
    test_script_rel_path: str
    test_script_sha256: str
    manifest_digest: str
    argv_digest: str
    env_digest: str
    timeout_seconds: int
    max_output_bytes: int
    _canonical_bytes: bytes

    def to_dict(self) -> Dict[str, Any]:
        return parse_json_strict(self._canonical_bytes, max_bytes=MAX_INPUT_BYTES)


def validate_fixture_test_plan(plan_data: Any) -> CanonicalFixtureTestPlan:
    if not isinstance(plan_data, Mapping):
        raise ProcessContainmentError("TEST_PLAN_INVALID_TYPE", "validation")
    if "redacted_preview" in plan_data:
        raise ProcessContainmentError("TEST_PLAN_PREVIEW_NOT_CANONICAL", "integrity")
    errs = _validate_p40_schema_instance(P40_TEST_PLAN_SCHEMA_PATH, plan_data)
    if errs:
        raise ProcessContainmentError("TEST_PLAN_SCHEMA_INVALID", "validation", detail_code=errs[0]["code"])

    frozen = copy.deepcopy(dict(plan_data))
    if not validate_fixture_target_rel_path(frozen["test_script_rel_path"]):
        raise ProcessContainmentError("UNSAFE_TEST_SCRIPT_REL_PATH", "policy")

    recomputed = compute_test_plan_hash(frozen)
    if not hmac.compare_digest(frozen["plan_hash"], recomputed):
        raise ProcessContainmentError("TEST_PLAN_HASH_MISMATCH", "integrity")

    return CanonicalFixtureTestPlan(
        plan_id=str(frozen["plan_id"]),
        task_id=str(frozen["task_id"]),
        plan_hash=str(frozen["plan_hash"]),
        policy_digest=str(frozen["policy_digest"]),
        fixture_id=str(frozen["fixture_id"]),
        capability_id=str(frozen["capability_id"]),
        scenario_id=str(frozen["scenario_id"]),
        exe_sha256=str(frozen["exe_sha256"]),
        pyvenv_cfg_sha256=str(frozen["pyvenv_cfg_sha256"]),
        test_script_rel_path=str(frozen["test_script_rel_path"]),
        test_script_sha256=str(frozen["test_script_sha256"]),
        manifest_digest=str(frozen["manifest_digest"]),
        argv_digest=str(frozen["argv_digest"]),
        env_digest=str(frozen["env_digest"]),
        timeout_seconds=int(frozen["timeout_seconds"]),
        max_output_bytes=int(frozen["max_output_bytes"]),
        _canonical_bytes=canonical_json_bytes(frozen),
    )


def build_sanitized_test_plan_preview(plan: CanonicalFixtureTestPlan) -> Dict[str, Any]:
    return {
        "redacted_preview": True,
        "plan_id": plan.plan_id,
        "task_id": plan.task_id,
        "canonical_plan_hash": plan.plan_hash,
        "policy_digest": plan.policy_digest,
        "fixture_id": plan.fixture_id,
        "capability_id": plan.capability_id,
        "scenario_id": plan.scenario_id,
        "test_script_rel_path": plan.test_script_rel_path,
        "test_script_sha256": plan.test_script_sha256,
        "timeout_seconds": plan.timeout_seconds,
        "max_output_bytes": plan.max_output_bytes,
    }


def parse_untrusted_test_proposal(raw_json: str | bytes) -> Dict[str, Any]:
    """Strictly parse untrusted test proposal; reject any command/arg/env/grant/path injection."""
    parsed = parse_json_strict(raw_json, max_bytes=MAX_INPUT_BYTES)
    if not isinstance(parsed, dict):
        raise ProcessContainmentError("TEST_PROPOSAL_NOT_OBJECT", "validation")
    for k in parsed.keys():
        if k in P40_UNTRUSTED_FORBIDDEN_KEYS:
            raise ProcessContainmentError("UNTRUSTED_PRIVILEGED_FIELD_REJECTED", "authorization")
    allowed = frozenset({"task_id", "plan_id", "fixture_id", "capability_id", "scenario_id"})
    if set(parsed.keys()) != allowed:
        raise ProcessContainmentError("TEST_PROPOSAL_INVALID_KEYS", "validation")
    if parsed["capability_id"] != P40_CANDIDATE_CAPABILITY or parsed["scenario_id"] != P40_CANDIDATE_SCENARIO:
        raise ProcessContainmentError("CAPABILITY_OR_SCENARIO_FORBIDDEN", "policy")
    return copy.deepcopy(parsed)


# ---------------------------------------------------------------------------
# Private P40 Process Test Session & FixtureTestRunner (independent of P38/P39)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _RegisteredTestFixture:
    physical: RegisteredPhysicalFixture
    private_temp_dir: Path
    private_temp_ident: FileIdentity
    test_script_rel_path: str
    expected_test_cases: int


@dataclass
class _P40ProcessGrantEntry:
    grant_id: str
    test_session_id: str
    fixture_id: str
    plan_hash: str
    policy_digest: str
    root_identity: FileIdentity
    script_identity: FileIdentity
    script_sha256: str
    exe_sha256: str
    pyvenv_cfg_sha256: str
    manifest_digest: str
    argv_digest: str
    env_digest: str
    issued_at_utc: datetime
    expires_at_utc: datetime
    issued_mono: float
    expires_mono: float
    consumed: bool = False
    revoked: bool = False


def _default_utc() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc_ts(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FixtureProcessTestSession:
    """
    Independent in-memory P40 laboratory process test session.
    Completely separate from P38 ApprovalSession and P39 FixtureTestSession:
    write grants/approvals CANNOT authorize process execution.
    """

    def __init__(
        self,
        *,
        guard: FixtureConfinementGuard,
        test_session_id: Optional[str] = None,
        clock_utc: Optional[UtcClockFn] = None,
        clock_monotonic: Optional[MonotonicClockFn] = None,
    ) -> None:
        tsid = test_session_id or f"p40-sess-{secrets.token_hex(6)}"
        if not isinstance(tsid, str) or not SAFE_ID_RE.match(tsid):
            raise ProcessContainmentError("INVALID_TEST_SESSION_ID", "validation")
        self._test_session_id = tsid
        self._guard = guard
        self._clock_utc: UtcClockFn = clock_utc or _default_utc
        self._clock_monotonic: MonotonicClockFn = clock_monotonic or time.monotonic
        self._lock = threading.Lock()
        self._closed = False
        self._fixtures: Dict[str, _RegisteredTestFixture] = {}
        self._grants: Dict[str, _P40ProcessGrantEntry] = {}
        self._evidence_counter = 0

    @property
    def test_session_id(self) -> str:
        return self._test_session_id

    @property
    def guard(self) -> FixtureConfinementGuard:
        return self._guard

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for g in self._grants.values():
                g.revoked = True

    def _now_utc(self) -> datetime:
        dt = self._clock_utc()
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def _next_evidence_id(self) -> str:
        self._evidence_counter += 1
        return f"p40ev-{self._test_session_id[:14]}-{self._evidence_counter:04d}"

    def register_test_fixture(
        self,
        *,
        fixture_id: str,
        root_path: Path,
        private_temp_dir: Path,
        test_script_rel_path: str,
        source_rel_paths: Sequence[str] = (),
        expected_test_cases: int = 2,
    ) -> RegisteredPhysicalFixture:
        if not isinstance(fixture_id, str) or not SAFE_SLUG_ID_RE.match(fixture_id):
            raise ProcessContainmentError("INVALID_FIXTURE_ID", "validation")
        resolved_root, root_ident = self._guard.validate_fixture_root(root_path)
        resolved_tmp, tmp_ident = self._guard.validate_fixture_root(private_temp_dir)
        manifest = self._guard.snapshot_manifest(resolved_root, root_ident)
        if test_script_rel_path not in manifest.files:
            raise ConfinementError("TEST_SCRIPT_MISSING_IN_MANIFEST", "confinement")

        reg = RegisteredPhysicalFixture(
            fixture_id=fixture_id,
            root_path=resolved_root,
            root_identity=root_ident,
            allowed_targets=frozenset({test_script_rel_path}),
            source_rel_paths=frozenset(source_rel_paths),
            baseline_manifest=manifest,
        )
        with self._lock:
            if self._closed:
                raise ProcessContainmentError("TEST_SESSION_CLOSED", "authorization")
            self._fixtures[fixture_id] = _RegisteredTestFixture(
                physical=reg,
                private_temp_dir=resolved_tmp,
                private_temp_ident=tmp_ident,
                test_script_rel_path=test_script_rel_path,
                expected_test_cases=int(expected_test_cases),
            )
        return reg

    def preview_and_build_test_plan(
        self,
        *,
        fixture_id: str,
        task_id: str,
        plan_id: str,
        timeout_seconds: int = 5,
        max_output_bytes: int = 4096,
    ) -> Tuple[CanonicalFixtureTestPlan, Dict[str, Any]]:
        policy = get_compiled_p40_lab_policy()
        with self._lock:
            entry = self._fixtures.get(fixture_id)
        if entry is None:
            raise ConfinementError("FIXTURE_NOT_REGISTERED_IN_P40_SESSION", "confinement")

        pinned = pin_venv_python_executable(self._guard)
        manifest = self._guard.snapshot_manifest(entry.physical.root_path, entry.physical.root_identity)
        if entry.test_script_rel_path not in manifest.files:
            raise ConfinementError("TEST_SCRIPT_MISSING_IN_MANIFEST", "confinement")
        script_sha = manifest.files[entry.test_script_rel_path].sha256
        script_abs = entry.physical.root_path / entry.test_script_rel_path

        argv = [str(pinned.exe_path), "-I", "-S", "-B", "-u", str(script_abs)]
        env_map = build_minimal_allowlisted_env(entry.private_temp_dir)

        draft: Dict[str, Any] = {
            "schema_version": 1,
            "plan_id": plan_id,
            "task_id": task_id,
            "execution_environment": COMPILED_EXECUTION_ENVIRONMENT,
            "fixture_id": fixture_id,
            "capability_id": P40_CANDIDATE_CAPABILITY,
            "scenario_id": P40_CANDIDATE_SCENARIO,
            "executable_logical_id": P40_EXECUTABLE_LOGICAL_ID,
            "exe_sha256": pinned.exe_sha256,
            "pyvenv_cfg_sha256": pinned.pyvenv_cfg_sha256,
            "test_script_rel_path": entry.test_script_rel_path,
            "test_script_sha256": script_sha,
            "manifest_digest": _compute_manifest_digest(manifest),
            "argv_digest": sha256_bytes(canonical_json_bytes(argv)),
            "env_digest": sha256_bytes(canonical_json_bytes(env_map)),
            "timeout_seconds": int(timeout_seconds),
            "max_output_bytes": int(max_output_bytes),
            "max_active_processes": MAX_ACTIVE_JOB_PROCESSES,
            "allowed_effects": sorted(policy.allowed_effects),
            "policy_digest": policy.policy_digest,
            "plan_hash": "0" * 64,
        }
        draft["plan_hash"] = compute_test_plan_hash(draft)
        plan = validate_fixture_test_plan(draft)
        return plan, build_sanitized_test_plan_preview(plan)

    def issue_p40_process_grant(
        self,
        *,
        fixture_id: str,
        plan: CanonicalFixtureTestPlan,
        ttl_seconds: int = 60,
        grant_id: Optional[str] = None,
    ) -> str:
        policy = get_compiled_p40_lab_policy()
        if not isinstance(plan, CanonicalFixtureTestPlan):
            raise ProcessContainmentError("CANONICAL_TEST_PLAN_REQUIRED", "integrity")
        if type(ttl_seconds) is not int or not (1 <= ttl_seconds <= policy.max_grant_ttl_seconds):
            raise ProcessContainmentError("INVALID_P40_GRANT_TTL", "policy")
        if not hmac.compare_digest(plan.policy_digest, policy.policy_digest):
            raise ProcessContainmentError("POLICY_DIGEST_DRIFT", "policy")

        gid = grant_id or f"p40grant-{secrets.token_hex(8)}"
        if not isinstance(gid, str) or not SAFE_ID_RE.match(gid):
            raise ProcessContainmentError("INVALID_P40_GRANT_ID", "validation")

        with self._lock:
            if self._closed:
                raise ProcessContainmentError("TEST_SESSION_CLOSED", "authorization")
            if gid in self._grants:
                raise ProcessContainmentError("DUPLICATE_P40_GRANT_ID", "integrity")
            entry = self._fixtures.get(fixture_id)
            if entry is None or fixture_id != plan.fixture_id:
                raise ConfinementError("FIXTURE_NOT_REGISTERED_IN_P40_SESSION", "confinement")

            pinned = pin_venv_python_executable(self._guard)
            manifest = self._guard.snapshot_manifest(entry.physical.root_path, entry.physical.root_identity)
            if plan.test_script_rel_path not in manifest.files:
                raise ConfinementError("TEST_SCRIPT_MISSING_IN_MANIFEST", "confinement")
            script_entry = manifest.files[plan.test_script_rel_path]
            if not hmac.compare_digest(script_entry.sha256, plan.test_script_sha256):
                raise ProcessContainmentError("SCRIPT_DIGEST_DRIFT", "integrity")

            now_utc = self._now_utc()
            now_mono = float(self._clock_monotonic())
            self._grants[gid] = _P40ProcessGrantEntry(
                grant_id=gid,
                test_session_id=self._test_session_id,
                fixture_id=fixture_id,
                plan_hash=plan.plan_hash,
                policy_digest=policy.policy_digest,
                root_identity=entry.physical.root_identity,
                script_identity=script_entry.identity,
                script_sha256=script_entry.sha256,
                exe_sha256=pinned.exe_sha256,
                pyvenv_cfg_sha256=pinned.pyvenv_cfg_sha256,
                manifest_digest=_compute_manifest_digest(manifest),
                argv_digest=plan.argv_digest,
                env_digest=plan.env_digest,
                issued_at_utc=now_utc,
                expires_at_utc=now_utc + timedelta(seconds=ttl_seconds),
                issued_mono=now_mono,
                expires_mono=now_mono + float(ttl_seconds),
                consumed=False,
                revoked=False,
            )
            return gid

    def revoke_grant(self, grant_id: str) -> bool:
        with self._lock:
            g = self._grants.get(grant_id)
            if g is None:
                return False
            g.revoked = True
            return True

    def is_grant_consumed(self, grant_id: str) -> bool:
        with self._lock:
            g = self._grants.get(grant_id)
            return bool(g is not None and g.consumed)


class FixtureTestRunner:
    """
    Controlled laboratory runner for the single fixed `fixture.smoke.unittest`
    scenario inside a registered disposable synthetic fixture.
    Reuses ONLY the proven Phase P40-A Win32 Job Object primitive.
    """

    def execute_controlled_smoke_test(
        self,
        *,
        test_session: FixtureProcessTestSession,
        fixture_id: str,
        plan: Any,
        process_grant_id: Any,
        _test_hooks: Optional[Mapping[str, Callable[..., Any]]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(test_session, FixtureProcessTestSession):
            raise ProcessContainmentError("P40_TEST_SESSION_REQUIRED", "authorization")

        hooks = _test_hooks or {}
        policy = get_compiled_p40_lab_policy()
        guard = test_session.guard

        with test_session._lock:
            p_task = plan.task_id if isinstance(plan, CanonicalFixtureTestPlan) else None
            p_plan_id = plan.plan_id if isinstance(plan, CanonicalFixtureTestPlan) else None
            p_hash = plan.plan_hash if isinstance(plan, CanonicalFixtureTestPlan) else None
            p_cap = plan.capability_id if isinstance(plan, CanonicalFixtureTestPlan) else None
            p_scen = plan.scenario_id if isinstance(plan, CanonicalFixtureTestPlan) else None
            p_to = plan.timeout_seconds if isinstance(plan, CanonicalFixtureTestPlan) else 0
            p_cap_b = plan.max_output_bytes if isinstance(plan, CanonicalFixtureTestPlan) else 0
            gid_safe = process_grant_id if isinstance(process_grant_id, str) and SAFE_ID_RE.match(process_grant_id) else None
            fix_safe = fixture_id if isinstance(fixture_id, str) and SAFE_SLUG_ID_RE.match(fixture_id) else None

            def _emit(
                *,
                final_state: str,
                execution_kind: str,
                outcome: str,
                auth_scope: str,
                auth_consumed: bool,
                dispatch_count: int,
                proc_res: Optional[ContainedProcessResult],
                effect_status: str,
                unexpected_fx: bool,
                expected_cases: int,
                observed_cases: Optional[int],
                reason_codes: Sequence[str],
                disclaimer: str,
            ) -> Dict[str, Any]:
                safe_codes = sorted(
                    {c for c in reason_codes if isinstance(c, str) and CODE_TOKEN_RE.match(c)}
                ) or ["INTERNAL_BLOCK"]
                ev: Dict[str, Any] = {
                    "schema_version": 1,
                    "evidence_id": test_session._next_evidence_id(),
                    "task_id": p_task if isinstance(p_task, str) and SAFE_ID_RE.match(p_task) else None,
                    "plan_id": p_plan_id if isinstance(p_plan_id, str) and SAFE_ID_RE.match(p_plan_id) else None,
                    "plan_hash": p_hash if isinstance(p_hash, str) and SHA256_HEX_RE.match(p_hash) else None,
                    "policy_digest": policy.policy_digest,
                    "fixture_id": fix_safe,
                    "test_session_id": test_session.test_session_id,
                    "process_grant_id": gid_safe,
                    "capability_id": p_cap if p_cap == P40_CANDIDATE_CAPABILITY else None,
                    "scenario_id": p_scen if p_scen == P40_CANDIDATE_SCENARIO else None,
                    "execution_environment": COMPILED_EXECUTION_ENVIRONMENT,
                    "authorization_scope": auth_scope,
                    "operational_authorized": False,
                    "execution_kind": execution_kind,
                    "final_state": final_state,
                    "outcome": outcome,
                    "authorization_consumed": bool(auth_consumed),
                    "dispatch_count": int(dispatch_count),
                    "process_created_suspended": bool(proc_res.process_created_suspended) if proc_res else False,
                    "job_assigned_verified": bool(proc_res.job_assigned_verified) if proc_res else False,
                    "process_resumed": bool(proc_res.process_resumed) if proc_res else False,
                    "termination_requested": bool(proc_res.termination_requested) if proc_res else False,
                    "tree_termination_verified": bool(proc_res.tree_termination_verified) if proc_res else False,
                    "cleanup_completed": bool(proc_res.cleanup_completed) if proc_res else False,
                    "effect_status": effect_status,
                    "unexpected_fixture_effects": bool(unexpected_fx),
                    "total_processes_observed": int(proc_res.total_processes_observed) if proc_res else 0,
                    "max_active_processes_observed": int(proc_res.max_active_processes_observed) if proc_res else 0,
                    "final_active_processes": int(proc_res.final_active_processes) if proc_res else 0,
                    "timeout_seconds": int(p_to),
                    "duration_seconds": float(proc_res.duration_seconds) if proc_res else 0.0,
                    "cleanup_duration_seconds": float(proc_res.cleanup_duration_seconds) if proc_res else 0.0,
                    "max_output_bytes": int(p_cap_b),
                    "stdout_bytes_observed": int(proc_res.stdout_bytes_observed) if proc_res else 0,
                    "stderr_bytes_observed": int(proc_res.stderr_bytes_observed) if proc_res else 0,
                    "combined_bytes_captured": int(proc_res.combined_bytes_captured) if proc_res else 0,
                    "output_overflow": bool(proc_res.output_overflow) if proc_res else False,
                    "exit_code": proc_res.exit_code if proc_res else None,
                    "expected_test_cases": int(expected_cases),
                    "observed_test_cases_passed": observed_cases,
                    "network_isolation_verified": False,
                    "filesystem_sandbox_verified": False,
                    "full_host_isolation_verified": False,
                    "reason_codes": safe_codes,
                    "recorded_at_utc": _format_utc_ts(test_session._now_utc()),
                    "disclaimer": disclaimer[:256],
                }
                errs = validate_fixture_test_evidence(ev)
                if errs:
                    raise ProcessContainmentError("P40_EVIDENCE_CONTRACT_VIOLATION", "validation", detail_code=errs[0]["code"])
                return ev

            def _blocked(outcome: str, codes: Sequence[str], *, consumed: bool = False) -> Dict[str, Any]:
                return _emit(
                    final_state="blocked",
                    execution_kind="blocked",
                    outcome=outcome,
                    auth_scope="none",
                    auth_consumed=consumed,
                    dispatch_count=0,
                    proc_res=None,
                    effect_status="none",
                    unexpected_fx=False,
                    expected_cases=0,
                    observed_cases=None,
                    reason_codes=codes,
                    disclaimer="P40 gate blocked prior to process creation: zero processes spawned.",
                )

            # 1. Session, plan & policy checks
            if test_session._closed:
                return _blocked("blocked_by_session", ["TEST_SESSION_CLOSED"])
            if isinstance(plan, Mapping) and "redacted_preview" in plan:
                return _blocked("blocked_by_integrity", ["TEST_PLAN_PREVIEW_NOT_CANONICAL"])
            if not isinstance(plan, CanonicalFixtureTestPlan):
                return _blocked("blocked_by_validation", ["CANONICAL_TEST_PLAN_REQUIRED"])
            try:
                validate_fixture_test_plan(plan.to_dict())
            except ProcessContainmentError as exc:
                return _blocked("blocked_by_integrity", [exc.code])
            if not hmac.compare_digest(plan.policy_digest, policy.policy_digest):
                return _blocked("blocked_by_drift", ["POLICY_DIGEST_DRIFT"])

            # 2. Fixture & grant checks
            reg_entry = test_session._fixtures.get(fixture_id) if isinstance(fixture_id, str) else None
            if reg_entry is None or reg_entry.physical.fixture_id != plan.fixture_id:
                return _blocked("blocked_by_confinement", ["FIXTURE_NOT_REGISTERED_IN_P40_SESSION"])

            if not isinstance(process_grant_id, str) or process_grant_id not in test_session._grants:
                return _blocked("blocked_by_grant", ["P40_GRANT_MISSING_OR_UNREGISTERED"])
            grant = test_session._grants[process_grant_id]
            if grant.revoked:
                return _blocked("blocked_by_grant", ["P40_GRANT_REVOKED"])
            if grant.consumed:
                return _blocked("blocked_by_grant", ["P40_GRANT_ALREADY_CONSUMED"])

            now_utc = test_session._now_utc()
            now_mono = float(test_session._clock_monotonic())
            if now_utc < grant.issued_at_utc or now_mono < grant.issued_mono:
                return _blocked("blocked_by_grant", ["CLOCK_ROLLBACK_DETECTED"])
            if now_utc >= grant.expires_at_utc or now_mono >= grant.expires_mono:
                return _blocked("blocked_by_grant", ["P40_GRANT_EXPIRED"])

            # 3. Live physical preflight (exe, pyvenv.cfg, manifest, script, env, argv)
            try:
                pinned = pin_venv_python_executable(guard)
                live_manifest = guard.snapshot_manifest(reg_entry.physical.root_path, reg_entry.physical.root_identity)
                live_tmp_ident = guard.lstat_fail_closed(reg_entry.private_temp_dir)
                guard.assert_directory(live_tmp_ident)
                if not live_tmp_ident.matches_same_object(reg_entry.private_temp_ident):
                    return _blocked("blocked_by_drift", ["PRIVATE_TEMP_IDENTITY_CHANGED"])
            except (ConfinementError, OSError) as exc:
                code = exc.code if isinstance(exc, ConfinementError) else "PREFLIGHT_IO_ERROR"
                return _blocked("blocked_by_confinement", [code])

            if plan.test_script_rel_path not in live_manifest.files:
                return _blocked("blocked_by_confinement", ["TEST_SCRIPT_MISSING_IN_MANIFEST"])
            live_script = live_manifest.files[plan.test_script_rel_path]
            live_manifest_digest = _compute_manifest_digest(live_manifest)
            script_abs = reg_entry.physical.root_path / plan.test_script_rel_path
            argv = [str(pinned.exe_path), "-I", "-S", "-B", "-u", str(script_abs)]
            env_map = build_minimal_allowlisted_env(reg_entry.private_temp_dir)
            live_argv_digest = sha256_bytes(canonical_json_bytes(argv))
            live_env_digest = sha256_bytes(canonical_json_bytes(env_map))

            if (
                grant.fixture_id != plan.fixture_id
                or not hmac.compare_digest(grant.plan_hash, plan.plan_hash)
                or not hmac.compare_digest(grant.policy_digest, policy.policy_digest)
                or not hmac.compare_digest(pinned.exe_sha256, grant.exe_sha256)
                or not hmac.compare_digest(pinned.pyvenv_cfg_sha256, grant.pyvenv_cfg_sha256)
                or not hmac.compare_digest(live_script.sha256, grant.script_sha256)
                or not live_script.identity.matches_same_object(grant.script_identity)
                or not hmac.compare_digest(live_manifest_digest, grant.manifest_digest)
                or not hmac.compare_digest(live_argv_digest, grant.argv_digest)
                or not hmac.compare_digest(live_env_digest, grant.env_digest)
            ):
                return _blocked("blocked_by_drift", ["P40_PREFLIGHT_BINDING_OR_DRIFT_MISMATCH"])

            # 4. Atomic single-use grant consumption BEFORE CreateProcessW
            grant.consumed = True

            def _pre_resume_check() -> Optional[str]:
                if "before_resume" in hooks:
                    hooks["before_resume"]()
                if test_session._now_utc() >= grant.expires_at_utc or float(test_session._clock_monotonic()) >= grant.expires_mono:
                    return "P40_GRANT_EXPIRED_BEFORE_RESUME"
                try:
                    p2 = pin_venv_python_executable(guard)
                    if not hmac.compare_digest(p2.exe_sha256, grant.exe_sha256):
                        return "EXE_DRIFT_BEFORE_RESUME"
                    _, s2_sha, s2_ident, _ = guard.read_confined_file(reg_entry.physical, plan.test_script_rel_path)
                    if not hmac.compare_digest(s2_sha, grant.script_sha256) or not s2_ident.matches_same_object(grant.script_identity):
                        return "SCRIPT_DRIFT_BEFORE_RESUME"
                except ConfinementError as exc:
                    return exc.code
                return None

            # 5. Execute via proven Phase P40-A Win32 primitive
            proc_res = _execute_contained_win32_process(
                pinned_exe=pinned,
                script_abs_path=script_abs,
                script_expected_sha256=plan.test_script_sha256,
                cwd_path=reg_entry.physical.root_path,
                env_map=env_map,
                timeout_seconds=plan.timeout_seconds,
                max_output_bytes=plan.max_output_bytes,
                pre_resume_validator=_pre_resume_check,
                _fault_hooks=hooks.get("win32_fault_hooks"),
            )

            # 6. Independent post-verification of fixture manifest & private temp dir
            if "after_process_before_verify" in hooks:
                hooks["after_process_before_verify"]()

            unexpected_fx = False
            post_reasons = list(proc_res.reason_codes)
            try:
                post_manifest = guard.snapshot_manifest(reg_entry.physical.root_path, reg_entry.physical.root_identity)
                if not hmac.compare_digest(_compute_manifest_digest(post_manifest), grant.manifest_digest):
                    unexpected_fx = True
                    post_reasons.append("UNEXPECTED_FIXTURE_MANIFEST_MUTATION")
                tmp_manifest = guard.snapshot_manifest(reg_entry.private_temp_dir, reg_entry.private_temp_ident)
                if tmp_manifest.files or tmp_manifest.directories:
                    unexpected_fx = True
                    post_reasons.append("UNEXPECTED_PRIVATE_TEMP_ARTIFACTS")
            except ConfinementError as exc:
                unexpected_fx = True
                post_reasons.append(exc.code)

            # Parse strictly bounded smoke marker (never echo raw output)
            observed_cases: Optional[int] = None
            m = P40_SMOKE_MARKER_RE.search(proc_res.captured_stdout)
            if m:
                observed_cases = int(m.group(1))

            effect_status = (
                "unknown"
                if not proc_res.tree_termination_verified
                else ("observed" if proc_res.process_created_suspended else "none")
            )

            if not proc_res.tree_termination_verified:
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="child_tree_cleanup_unverified",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1 if proc_res.process_created_suspended else 0,
                    proc_res=proc_res,
                    effect_status="unknown",
                    unexpected_fx=unexpected_fx,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Process tree termination could not be verified; manual inspection required.",
                )

            if proc_res.status == "timeout":
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="process_timeout",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=unexpected_fx,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Process exceeded timeout and entire job tree was terminated.",
                )

            if proc_res.status == "output_overflow":
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="output_limit_exceeded",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=unexpected_fx,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Combined output exceeded cap and entire job tree was terminated.",
                )

            if proc_res.status == "residual_child_terminated":
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="residual_child_terminated",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=unexpected_fx,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Residual descendant remained after root exit; job tree terminated.",
                )

            if not proc_res.job_assigned_verified:
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="job_assignment_failed",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1 if proc_res.process_created_suspended else 0,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=unexpected_fx,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Job assignment failed; suspended process terminated without running code.",
                )

            if unexpected_fx:
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="postcondition_failed",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=True,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Post-verification detected unexpected fixture/temp modification.",
                )

            if (
                proc_res.status != "completed"
                or proc_res.exit_code != 0
                or observed_cases != reg_entry.expected_test_cases
            ):
                post_reasons.append("SMOKE_UNITTEST_DID_NOT_PASS_EXPECTED_CASES")
                return _emit(
                    final_state="failed",
                    execution_kind="controlled_fixture_test",
                    outcome="test_execution_failed",
                    auth_scope="p40_development_test_only",
                    auth_consumed=True,
                    dispatch_count=1 if proc_res.process_created_suspended else 0,
                    proc_res=proc_res,
                    effect_status=effect_status,
                    unexpected_fx=False,
                    expected_cases=reg_entry.expected_test_cases,
                    observed_cases=observed_cases,
                    reason_codes=post_reasons,
                    disclaimer="Contained smoke unittest failed or did not match expected case count.",
                )

            return _emit(
                final_state="completed",
                execution_kind="controlled_fixture_test",
                outcome="fixture_test_verified",
                auth_scope="p40_development_test_only",
                auth_consumed=True,
                dispatch_count=1,
                proc_res=proc_res,
                effect_status="observed",
                unexpected_fx=False,
                expected_cases=reg_entry.expected_test_cases,
                observed_cases=observed_cases,
                reason_codes=["FIXTURE_SMOKE_UNITTEST_VERIFIED_P40_LAB_ONLY"],
                disclaimer=(
                    "P40 laboratory smoke unittest verified in Win32 Job Object; "
                    "operational_authorized=false; no OS filesystem or network sandbox claimed."
                ),
            )
