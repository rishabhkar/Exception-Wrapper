#!/usr/bin/env python3
"""
os_errors.py

Run via:
  python os_errors.py --case 0
  ...
Cases:
  0: pass-through (no error)
  1: TimeoutError (deterministic internal timeout)
  2: MemoryError (safe: raises MemoryError deterministically without exhausting RAM)
  3: OSError (deterministic errno)
  4: BlockingIOError (non-blocking operation would block)
  5: RecursionError (hit recursion limit)

Notes:
- MemoryError is intentionally "simulated" by raising MemoryError directly.
  This is safer than actually trying to exhaust system RAM.
"""

from __future__ import annotations

import argparse
import errno
import os
import socket
import sys
import time
from pathlib import Path
from typing import Callable, Dict
import logging

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from otel.otel_logging import setup_otel_logging
from exception_wrapper import install_global_exception_handlers


setup_otel_logging()
install_global_exception_handlers(logger=logging.getLogger())

from ELA import save_ela_map


def case_0_pass() -> None:
    output_path = save_ela_map("../assets/images/GL_IOS_01_C.jpg", "../outputs", quality=80)
    print(f"[CASE 0] PASS. ELA map saved to: {output_path}")


def case_1_timeout_error() -> None:
    """
    Deterministic TimeoutError without relying on external processes.
    """
    deadline = time.monotonic() + 0.01  # 10ms
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError("Operation exceeded the allowed time budget (deterministic TimeoutError).")


def case_2_memory_error() -> None:
    """
    Safe deterministic MemoryError.

    Causing a real OOM on a laptop is risky (can freeze the machine).
    For logging system validation, the key is that a real MemoryError
    instance is raised and captured.
    """
    raise MemoryError("Deterministic MemoryError (simulated; does not allocate huge memory).")


def case_3_os_error() -> None:
    """
    Deterministic OSError with a common errno.
    """
    raise OSError(errno.ENOSPC, "No space left on device (deterministic OSError simulation)")


def case_4_blocking_io_error() -> None:
    """
    Deterministic BlockingIOError by doing a non-blocking socket recv
    when no data is available.
    """
    s1, s2 = socket.socketpair()
    try:
        s1.setblocking(False)
        # No data has been sent, recv will raise BlockingIOError.
        _ = s1.recv(1024)
    finally:
        s1.close()
        s2.close()


def case_5_recursion_error() -> None:
    """
    Deterministic RecursionError by infinite recursion.
    """
    sys.setrecursionlimit(1000)

    def f() -> None:
        return f()

    f()


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_timeout_error,
    2: case_2_memory_error,
    3: case_3_os_error,
    4: case_4_blocking_io_error,
    5: case_5_recursion_error,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic OS/resource exception cases.")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..5 raise exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Running os_errors.py with --case {args.case}")
    CASES[args.case]()
    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())