#!/usr/bin/env python3
"""
io_errors.py

Run via:
  python io_errors.py --case 0
  ...
Cases:
  0: pass-through (no error)
  1: FileNotFoundError (missing file)
  2: PermissionError (attempt to read file with no permissions) *
  3: IsADirectoryError (open directory as file)
  4: NotADirectoryError (treat file as directory)
  5: UnicodeDecodeError (read invalid UTF-8 as text)
  6: json.JSONDecodeError (parse invalid JSON)

* PermissionError is OS-dependent. This script is deterministic on POSIX
  systems (Linux/macOS) and will gracefully fall back to a deterministic
  alternative if the platform/FS doesn't enforce chmod permissions.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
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

def repo_root() -> Path:
    return REPO_ROOT


ASSETS_DIR = repo_root() / "assets"
TEXT_DIR = ASSETS_DIR / "text"


def ensure_text_dir() -> None:
    TEXT_DIR.mkdir(parents=True, exist_ok=True)


def case_0_pass() -> None:
    ensure_text_dir()
    print(f"[CASE 0] PASS. text_dir={TEXT_DIR} exists={TEXT_DIR.is_dir()}")


def case_1_file_not_found() -> None:
    missing = TEXT_DIR / "definitely_missing_file_12345.txt"
    # Deterministic: file does not exist.
    with missing.open("rb") as f:
        _ = f.read()


def case_2_permission_error() -> None:
    """
    Try to deterministically create PermissionError by removing read permissions.
    On some environments (Windows, or permissive FS / elevated privileges),
    chmod may not behave as expected. We handle that gracefully:
      - If reading still succeeds, we raise PermissionError ourselves with
        a clear message (still useful for logging systems).
    """
    ensure_text_dir()
    p = TEXT_DIR / "no_read_permission.txt"
    p.write_text("secret", encoding="utf-8")

    # Remove all permissions for owner/group/others (POSIX).
    try:
        os.chmod(p, 0)
    except Exception:
        # If chmod isn't supported, just raise deterministically.
        raise PermissionError("chmod not supported in this environment (simulated PermissionError)")

    try:
        # Attempt to read -> should raise PermissionError on POSIX.
        with p.open("r", encoding="utf-8") as f:
            _ = f.read()

        # If we got here, permissions weren’t enforced.
        raise PermissionError(
            "File read succeeded despite chmod(0). Environment likely doesn't enforce permissions "
            "(simulated PermissionError)."
        )
    finally:
        # Restore permissions so the file can be cleaned up/overwritten later.
        try:
            os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)  # user read/write
        except Exception:
            pass


def case_3_is_a_directory_error() -> None:
    ensure_text_dir()
    d = TEXT_DIR / "a_directory"
    d.mkdir(exist_ok=True)

    # Opening a directory as a file triggers IsADirectoryError on most OSes.
    with d.open("rb") as f:
        _ = f.read()


def case_4_not_a_directory_error() -> None:
    ensure_text_dir()
    fpath = TEXT_DIR / "i_am_a_file.txt"
    fpath.write_text("hello", encoding="utf-8")

    # Treat a file path as a directory by trying to open a "child" under it.
    child = fpath / "child.txt"
    with child.open("rb") as f:
        _ = f.read()


def case_5_unicode_decode_error() -> None:
    ensure_text_dir()
    bad = TEXT_DIR / "invalid_utf8.bin"

    # Write bytes that are invalid UTF-8 sequences (0xFF, 0xFE).
    bad.write_bytes(b"\xff\xfe\xfa\xfb\x00abc")

    # Force a UnicodeDecodeError by decoding as UTF-8 text.
    with bad.open("r", encoding="utf-8") as f:
        _ = f.read()


def case_6_json_decode_error() -> None:
    ensure_text_dir()
    bad_json = TEXT_DIR / "invalid.json"
    bad_json.write_text("{ this is not valid JSON }", encoding="utf-8")

    # json.JSONDecodeError
    with bad_json.open("r", encoding="utf-8") as f:
        _ = json.load(f)


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_file_not_found,
    2: case_2_permission_error,
    3: case_3_is_a_directory_error,
    4: case_4_not_a_directory_error,
    5: case_5_unicode_decode_error,
    6: case_6_json_decode_error,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic I/O and data parsing exception cases.")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..6 raise exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Running io_errors.py with --case {args.case}")

    # Ensure assets/text exists for all non-missing-file cases.
    if args.case != 1:
        ensure_text_dir()

    CASES[args.case]()

    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())