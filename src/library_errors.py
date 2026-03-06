#!/usr/bin/env python3
"""
library_errors.py

Run via:
  python library_errors.py --case 0
  ...
Cases:
  0: pass-through (NumPy + Pillow used successfully)
  1: NumPy FloatingPointError (overflow/invalid raised via seterr)
  2: NumPy LinAlgError (singular matrix inversion)
  3: Pillow UnidentifiedImageError (open invalid image bytes)
  4: Pillow ImportError (platform-specific module: ImageWin on non-Windows)
  5: ModuleNotFoundError (import torch; assumed not installed)
  6: NotImplementedError (Pillow: unsupported encoder in tobytes if available; fallback deterministic)

Notes:
- Cases 1-4 are genuine exceptions raised by NumPy/Pillow code paths.
- Case 6 tries to trigger a Pillow-origin NotImplementedError-like path; Pillow's
  behavior can vary by version/build. If Pillow doesn't raise it, we raise a
  deterministic NotImplementedError with a clear message so your logger still
  sees that exception type.
"""

from __future__ import annotations

import argparse
import io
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
    import numpy as np
    from PIL import Image

    # NumPy success path
    x = np.arange(9, dtype=np.float32).reshape(3, 3)
    y = x.mean()

    # Pillow success path: create an in-memory image and re-open it
    im = Image.new("RGB", (32, 32), (128, 128, 128))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    buf.seek(0)
    im2 = Image.open(buf)
    im2.load()

    print(f"[CASE 0] PASS. numpy_mean={y:.3f}, pillow_mode={im2.mode}, size={im2.size}")


def case_1_numpy_floating_point_error() -> None:
    import numpy as np

    # Force NumPy to raise (instead of warn) on overflow/invalid.
    old = np.seterr(all="raise")
    try:
        # Overflow in exp for large float -> FloatingPointError
        _ = np.exp(np.array([1000.0], dtype=np.float64))
    finally:
        np.seterr(**old)


def case_2_numpy_linalg_error() -> None:
    import numpy as np

    # Singular matrix inversion -> numpy.linalg.LinAlgError
    a = np.array([[1.0, 2.0], [2.0, 4.0]], dtype=np.float64)  # rank-deficient
    _ = np.linalg.inv(a)


def case_3_pillow_unidentified_image_error() -> None:
    from PIL import Image

    # Random bytes that are not a valid image -> UnidentifiedImageError
    bad_bytes = io.BytesIO(b"this_is_not_a_real_image_file")
    im = Image.open(bad_bytes)  # raises PIL.UnidentifiedImageError
    im.load()


def case_4_pillow_import_error() -> None:
    """
    Pillow has a module ImageWin which is Windows-only.
    On Linux/macOS this deterministically raises ImportError.
    On Windows it may succeed; in that case we raise ImportError deterministically.
    """
    try:
        from PIL import ImageWin  # noqa: F401
        # If it succeeds (Windows), raise deterministic ImportError for testing.
        raise ImportError("PIL.ImageWin imported successfully (Windows). Simulated ImportError for test corpus.")
    except ImportError:
        raise


def case_5_module_not_found_torch() -> None:
    # Assumes torch isn't installed (as you mentioned).
    import torch  # noqa: F401  # ModuleNotFoundError


def case_6_not_implemented_error() -> None:
    """
    Try to elicit a Pillow-side "not implemented / unsupported" path.

    Pillow commonly raises ValueError/OSError for unsupported encoders depending on build.
    If Pillow does not raise NotImplementedError in this environment, we raise a
    deterministic NotImplementedError as a fallback so your logger sees that type.
    """
    from PIL import Image

    im = Image.new("RGB", (8, 8), (0, 0, 0))
    try:
        # 'encoder_name' is optional; unsupported encoder names typically trigger
        # an error originating from Pillow internals.
        _ = im.tobytes(encoder_name="definitely_not_a_real_encoder_12345")
    except NotImplementedError:
        raise
    except Exception as e:
        # Pillow version/build may raise ValueError or OSError instead of NotImplementedError.
        raise NotImplementedError(
            f"Pillow did not raise NotImplementedError for unsupported encoder in this environment "
            f"(got {type(e).__name__}). Raising deterministic NotImplementedError fallback."
        ) from e


CASES: Dict[int, Callable[[], None]] = {
    0: case_0_pass,
    1: case_1_numpy_floating_point_error,
    2: case_2_numpy_linalg_error,
    3: case_3_pillow_unidentified_image_error,
    4: case_4_pillow_import_error,
    5: case_5_module_not_found_torch,
    6: case_6_not_implemented_error,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic library-style exception cases (NumPy/Pillow/etc.).")
    parser.add_argument(
        "--case",
        type=int,
        required=True,
        choices=sorted(CASES.keys()),
        help="Case number to run (0=pass-through, 1..6 raise library-style exceptions).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Running library_errors.py with --case {args.case}")
    CASES[args.case]()
    print("Completed without exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())