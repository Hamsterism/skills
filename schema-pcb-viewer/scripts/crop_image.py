#!/usr/bin/env python3
"""Crop a region out of an image and optionally upscale it for reading.

Usage:
  python crop_image.py in.png out.png X Y W H [--scale 2] [--sharpen]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def load_pil():
    try:
        from PIL import Image, ImageEnhance, ImageFilter  # noqa: F401
    except ImportError:
        sys.exit("Pillow is not installed. Run: python -m pip install --user pillow")
    from PIL import Image

    return Image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    parser.add_argument("x", type=int)
    parser.add_argument("y", type=int)
    parser.add_argument("w", type=int)
    parser.add_argument("h", type=int)
    parser.add_argument("--scale", type=float, default=2.0, help="upscale factor")
    parser.add_argument("--sharpen", action="store_true", help="light sharpen pass")
    parser.add_argument(
        "--max-edge",
        type=int,
        default=0,
        help="downscale so the long edge is at most this many px (0 = keep)",
    )
    args = parser.parse_args()

    if not args.src.is_file():
        sys.exit(f"error: input not found: {args.src}")
    if args.w <= 0 or args.h <= 0:
        sys.exit("error: crop width and height must be positive")
    if args.scale <= 0:
        sys.exit("error: --scale must be positive")

    Image = load_pil()
    from PIL import ImageEnhance, ImageFilter

    img = Image.open(args.src)
    img.load()
    width, height = img.size

    left = max(0, args.x)
    top = max(0, args.y)
    right = min(width, args.x + args.w)
    bottom = min(height, args.y + args.h)
    if right <= left or bottom <= top:
        sys.exit(
            f"error: crop region lies outside image bounds {width}x{height} "
            f"(x={args.x}, y={args.y}, w={args.w}, h={args.h})"
        )
    if (left, top, right, bottom) != (args.x, args.y, args.x + args.w, args.y + args.h):
        print(
            f"warn: crop clamped to image bounds {width}x{height} -> "
            f"({left},{top},{right - left},{bottom - top})"
        )

    crop = img.crop((left, top, right, bottom))
    if args.scale != 1.0:
        crop = crop.resize(
            (round(crop.width * args.scale), round(crop.height * args.scale)),
            Image.LANCZOS,
        )
    if args.sharpen:
        crop = crop.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
        crop = ImageEnhance.Contrast(crop).enhance(1.05)
    if args.max_edge and max(crop.size) > args.max_edge:
        factor = args.max_edge / max(crop.size)
        crop = crop.resize(
            (max(1, round(crop.width * factor)), max(1, round(crop.height * factor))),
            Image.LANCZOS,
        )

    args.dst.parent.mkdir(parents=True, exist_ok=True)
    crop.save(args.dst)
    print(
        f"wrote {args.dst} {crop.width}x{crop.height}px "
        f"from ({left},{top}) of {width}x{height}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
