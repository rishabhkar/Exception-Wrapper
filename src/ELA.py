"""
ELA (Error Level Analysis) generator.

Requires:
  pip install pillow

Usage:
  ela_path = save_ela_map("input.png", "ela_outputs")
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PIL import Image, ImageChops, ImageEnhance


def save_ela_map(
    image_path: str | os.PathLike,
    output_dir: str | os.PathLike,
    quality: int = 90,
    scale: Optional[float] = None,
) -> str:
    """
    Create an ELA map for an image and save it to `output_dir`.

    How it works:
      1) Loads the image.
      2) Re-encodes it as JPEG at `quality`.
      3) Computes absolute difference between original and recompressed.
      4) Enhances brightness so differences are visible.

    Args:
      image_path: Path to the input image (PNG/JPEG/etc).
      output_dir: Folder where the ELA map will be saved (created if missing).
      quality: JPEG quality used for recompression (1-95 recommended).
      scale: If provided, multiply difference brightness by this factor.
             If None, an automatic scale is chosen based on max difference.

    Returns:
      The saved ELA map filepath as a string.
    """
    image_path = Path(image_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not image_path.exists():
        raise FileNotFoundError(f"Input image not found: {image_path}")

    if not (1 <= quality <= 95):
        raise ValueError("quality should be in the range 1..95 (Pillow JPEG encoder).")

    # Load and normalize to RGB for consistent processing
    with Image.open(image_path) as im:
        original = im.convert("RGB")

    # Recompress to JPEG into a temporary file (simple + robust)
    temp_jpeg = output_dir / f".__ela_tmp__{image_path.stem}.jpg"
    original.save(temp_jpeg, "JPEG", quality=quality, optimize=True)

    with Image.open(temp_jpeg) as recompressed_im:
        recompressed = recompressed_im.convert("RGB")

    # Compute pixel-wise difference
    diff = ImageChops.difference(original, recompressed)

    # Auto-scale factor: make the max channel difference map to 255
    if scale is None:
        extrema = diff.getextrema()  # [(minR,maxR),(minG,maxG),(minB,maxB)]
        max_diff = max(channel_max for (_, channel_max) in extrema)
        # Avoid division by zero for identical images
        scale = 1.0 if max_diff == 0 else (255.0 / max_diff)

    ela_map = ImageEnhance.Brightness(diff).enhance(scale)

    # Output filename
    out_path = output_dir / f"{image_path.stem}_ELA_q{quality}.png"
    ela_map.save(out_path, "PNG")

    # Clean up temp
    try:
        temp_jpeg.unlink(missing_ok=True)  # Python 3.8+: set missing_ok=False
    except TypeError:
        # For older Python versions
        if temp_jpeg.exists():
            temp_jpeg.unlink()

    return str(out_path)
