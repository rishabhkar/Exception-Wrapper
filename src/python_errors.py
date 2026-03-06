#!/usr/bin/env python3
"""
python_errors.py

Run via:
  python python_errors.py --case 0
  python python_errors.py --case 1
  ...
Cases:
  0: pass-through (no error)
  1: ZeroDivisionError
  2: TypeError
  3: ValueError
  4: KeyError
  5: IndexError
  6: AttributeError
  7: AssertionError
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ELA import save_ela_map
import logging

from otel.otel_logging import setup_otel_logging
from exception_wrapper import install_global_exception_handlers


setup_otel_logging()
install_global_exception_handlers(logger=logging.getLogger())

def case_0_pass() -> None:
    """
    A simple success path that mimics a pipeline run without actually
    requiring any dependencies.
    """
    output_path = save_ela_map("../assets/images/GL_IOS_01_C.jpg", "../outputs", quality=80)
    print(f"[CASE 0] PASS. ELA map saved to: {output_path}")


def case_1_zero_division() -> None:
    x = 1
    y = 0
    _ = x / y  # ZeroDivisionError


def case_2_type_error() -> None:
    # Adding incompatible types triggers TypeError deterministically.
    _ = "forgery_score=" + 0.95  # TypeError: can only concatenate str (not "float") to str


def case_3_value_error() -> None:
    # Correct type (string), invalid value for int conversion -> ValueError.
    _ = int("not_an_int")  # ValueError


def case_4_key_error() -> None:
    d = {"model": "detector_v1", "threshold": 0.5}
    _ = d["missing_key"]  # KeyError


def case_5_index_error() -> None:
    arr = [10, 20, 30]
    _ = arr[99]  # IndexError


def case_6_attribute_error() -> None:
    obj = None
    _ = obj.shape  # AttributeError: 'NoneType' object has no attribute 'shape'


def case_7_assertion_error() -> None:
    score = 1.2  # invalid if score is supposed to be in [0, 1]
    assert 0.0 <= score <= 1.0, "Score must be within [0, 1]"  # AssertionError


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_zero_division,
    2: case_2_type_error,
    3: case_3_value_error,
    4: case_4_key_error,
    5: case_5_index_error,
    6: case_6_attribute_error,
    7: case_7_assertion_error,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic Python exception cases for logging tests.")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..7 raise exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    fn = CASES[args.case]

    print(f"Running python_errors.py with --case {args.case}")
    fn()

    # If we got here, no exception was raised.
    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())