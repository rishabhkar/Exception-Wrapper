#!/usr/bin/env python3
"""
subprocess_errors.py

Run via:
  python subprocess_errors.py --case 0
  ...
Cases:
  0: pass-through (successful subprocess)
  1: subprocess.TimeoutExpired (process exceeds timeout)
  2: subprocess.CalledProcessError (non-zero exit with check=True)
  3: FileNotFoundError (binary missing / not in PATH)
  4: OSError (exec format error / invalid binary)

Notes:
- This script uses the current Python interpreter as a stand-in "binary" for
  timeout and non-zero exit cases, making it portable.
- Case 4 creates a tiny non-executable/invalid "binary" file and tries to run it,
  which deterministically raises OSError on POSIX (typically Exec format error).
  On Windows, behavior differs; the script will still raise OSError deterministically.
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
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

def case_0_pass() -> None:
    # A subprocess that succeeds deterministically.
    r = subprocess.run([sys.executable, "-c", "print('subprocess ok')"], check=True, capture_output=True, text=True)
    print("[CASE 0] PASS. stdout:", r.stdout.strip())


def case_1_timeout_expired() -> None:
    # Sleep longer than the timeout.
    subprocess.run([sys.executable, "-c", "import time; time.sleep(2)"], timeout=0.1, check=True)


def case_2_called_process_error() -> None:
    # Exit with non-zero code.
    subprocess.run([sys.executable, "-c", "import sys; sys.exit(7)"], check=True)


def case_3_file_not_found() -> None:
    # Deliberately call a binary name that should not exist.
    # This is a deterministic FileNotFoundError on typical systems.
    subprocess.run(["definitely_not_a_real_binary_12345"], check=True)


def _make_invalid_binary(path: Path) -> None:
    """
    Create a file that looks like a "binary" but isn't runnable.
    On POSIX, running it will usually raise OSError: Exec format error.
    """
    path.write_bytes(b"NOT_A_REAL_BINARY")
    try:
        # Mark executable on POSIX; Windows ignores this.
        os.chmod(path, 0o755)
    except Exception:
        pass


def case_4_os_error() -> None:
    """
    Trigger an OSError originating from trying to execute something invalid.
    - POSIX: usually OSError [Errno 8] Exec format error
    - Windows: trying to execute random file will also error; if it doesn't,
      we raise a deterministic OSError ourselves.
    """
    tmp_dir = Path(__file__).resolve().parent / "_tmp_subprocess"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    bogus = tmp_dir / ("bogus_binary.exe" if platform.system().lower().startswith("win") else "bogus_binary")
    _make_invalid_binary(bogus)

    try:
        subprocess.run([str(bogus)], check=True)
        # If somehow it ran (extremely unlikely), raise deterministic OSError.
        raise OSError("Invalid binary unexpectedly executed (simulated OSError).")
    except OSError:
        # Re-raise as-is so the logging system sees the original OSError type.
        raise


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_timeout_expired,
    2: case_2_called_process_error,
    3: case_3_file_not_found,
    4: case_4_os_error,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic subprocess/binary exception cases.")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..4 raise subprocess-related exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Running subprocess_errors.py with --case {args.case}")
    CASES[args.case]()
    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())