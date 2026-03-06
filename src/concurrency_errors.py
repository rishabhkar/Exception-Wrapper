#!/usr/bin/env python3
"""
concurrency_errors.py

Run via:
  python concurrency_errors.py --case 0
  ...
Cases:
  0: pass-through (no error)
  1: Uncaught thread exception (uses threading.excepthook)
  2: Caught thread exception (try/except inside thread)
  3: concurrent.futures.TimeoutError (future.result timeout)
  4: asyncio.TimeoutError (asyncio.wait_for timeout)

Notes:
- Case 1 does NOT crash the main thread by default; the exception is routed to
  threading.excepthook. That's exactly what many logging systems want to capture.
- If we want the process to exit non-zero for case 1, then we can adapt
  excepthook to call os._exit(1) after logging.
"""

from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Dict
import logging

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from otel.otel_logging import setup_otel_logging
from exception_wrapper import install_global_exception_handlers, log_caught_exception


setup_otel_logging()
install_global_exception_handlers(logger=logging.getLogger())


def case_0_pass() -> None:
    print("[CASE 0] PASS. No exception raised.")


def case_1_uncaught_thread_exception() -> None:
    def worker() -> None:
        # Deliberate uncaught error in thread
        _ = 1 / 0  # ZeroDivisionError

    t = threading.Thread(target=worker, name="uncaught-thread")
    t.start()
    t.join()

    # Main thread continues normally; exception is reported via threading.excepthook.
    print("[CASE 1] Main thread continued after uncaught thread exception.")


def case_2_caught_thread_exception() -> None:
    def worker() -> None:
        try:
            _ = int("not_an_int")  # ValueError
        except Exception as exc:
            log_caught_exception(
                exc,
                logger=logging.getLogger(),
                context_label=f"Caught exception (thread={threading.current_thread().name})",
                exit_status=0,
            )

    t = threading.Thread(target=worker, name="caught-thread")
    t.start()
    t.join()

    print("[CASE 2] Thread exception was caught and reported by the thread itself.")


def case_3_concurrent_futures_timeout() -> None:
    def slow_task() -> str:
        time.sleep(2.0)
        return "done"

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(slow_task)
        # Deterministic: timeout shorter than sleep.
        _ = fut.result(timeout=0.1)  # concurrent.futures.TimeoutError


def case_4_asyncio_timeout() -> None:
    async def slow_coro() -> str:
        await asyncio.sleep(2.0)
        return "done"

    async def main_async() -> None:
        # Deterministic: timeout shorter than sleep.
        await asyncio.wait_for(slow_coro(), timeout=0.1)  # asyncio.TimeoutError

    asyncio.run(main_async())


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_uncaught_thread_exception,
    2: case_2_caught_thread_exception,
    3: case_3_concurrent_futures_timeout,
    4: case_4_asyncio_timeout,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic concurrency exception cases.")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..4 trigger concurrency exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Running concurrency_errors.py with --case {args.case}")
    CASES[args.case]()
    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())