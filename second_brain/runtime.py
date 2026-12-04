import os
import sys
import time
import hashlib
import importlib.metadata
from pathlib import Path


def record_mcp_startup(root):
    """Local process evidence, not a live-connection or remote attestation claim."""
    import json
    from .models import now
    from .vault import write_private

    directory = Path(root).resolve() / "runtime"
    directory.mkdir(parents=True, exist_ok=True)
    snapshot = {
        **runtime_snapshot(),
        "recorded_at": now(),
        "surface": "stdio_mcp",
        "live_connection_verified": False,
    }
    write_private(directory / ("mcp-" + str(os.getpid()) + ".json"), json.dumps(snapshot).encode())
    return snapshot


def runtime_snapshot():
    from opentelemetry.version import __version__ as loaded_otel
    import opentelemetry.trace.propagation.tracecontext as propagator

    return {
        "pid": os.getpid(),
        "executable": sys.executable,
        "opentelemetry_api_loaded": loaded_otel,
        "opentelemetry_api_installed_at_snapshot": importlib.metadata.version("opentelemetry-api"),
        "propagator_sha256_at_snapshot": hashlib.sha256(Path(propagator.__file__).read_bytes()).hexdigest(),
    }


def process_usage():
    rss = None
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        get_current = ctypes.windll.kernel32.GetCurrentProcess
        get_current.restype = wintypes.HANDLE
        query = ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if query(get_current(), ctypes.byref(counters), counters.cb):
            rss = counters.WorkingSetSize
    else:
        import resource

        measured = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss = measured if sys.platform == "darwin" else measured * 1024
    return {
        "pid": os.getpid(),
        "cpu_seconds": round(time.process_time(), 3),
        "rss_bytes": rss,
        "rss_kind": "current working set" if sys.platform == "win32" else "peak resident set",
        "platform": sys.platform,
    }
