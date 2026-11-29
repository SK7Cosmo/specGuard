"""Windows process limits for the fixed static parser workers."""

import ctypes as ct
from ctypes import wintypes as wt

_KERNEL = ct.WinDLL("kernel32", use_last_error=True)


class _BasicLimits(ct.Structure):
    _fields_ = [
        ("per_process_time", ct.c_int64),
        ("per_job_time", ct.c_int64),
        ("flags", wt.DWORD),
        ("min_working_set", ct.c_size_t),
        ("max_working_set", ct.c_size_t),
        ("active_process_limit", wt.DWORD),
        ("affinity", ct.c_size_t),
        ("priority", wt.DWORD),
        ("scheduling", wt.DWORD),
    ]


class _ExtendedLimits(ct.Structure):
    _fields_ = [
        ("basic", _BasicLimits),
        ("io_counters", ct.c_uint64 * 6),
        ("process_memory", ct.c_size_t),
        ("job_memory", ct.c_size_t),
        ("peak_process_memory", ct.c_size_t),
        ("peak_job_memory", ct.c_size_t),
    ]


def _fn(name, result, *args):
    function = getattr(_KERNEL, name)
    function.argtypes = args
    function.restype = result
    return function


_create = _fn("CreateJobObjectW", wt.HANDLE, wt.LPVOID, wt.LPCWSTR)
_configure = _fn(
    "SetInformationJobObject", wt.BOOL, wt.HANDLE, ct.c_int, wt.LPVOID, wt.DWORD
)
_open = _fn("OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
_assign = _fn("AssignProcessToJobObject", wt.BOOL, wt.HANDLE, wt.HANDLE)
close_job = _fn("CloseHandle", wt.BOOL, wt.HANDLE)


def limit_worker(pid, memory):
    job = _create(None, None)
    if not job:
        raise ct.WinError(ct.get_last_error())
    try:
        limits = _ExtendedLimits()
        # ACTIVE_PROCESS, PROCESS_MEMORY and KILL_ON_JOB_CLOSE.
        limits.basic.flags = 0x0008 | 0x0100 | 0x2000
        limits.basic.active_process_limit = 1
        limits.process_memory = memory
        # JobObjectExtendedLimitInformation.
        if not _configure(job, 9, ct.byref(limits), ct.sizeof(limits)):
            raise ct.WinError(ct.get_last_error())
        # PROCESS_SET_QUOTA and PROCESS_TERMINATE.
        process = _open(0x0100 | 0x0001, False, pid)
        if not process:
            raise ct.WinError(ct.get_last_error())
        try:
            if not _assign(job, process):
                raise ct.WinError(ct.get_last_error())
        finally:
            close_job(process)
    except OSError:
        close_job(job)
        raise
    return job
