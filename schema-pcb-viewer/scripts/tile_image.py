#!/usr/bin/env python3
"""Split a large bitmap into overlapping tiles sized for an image-reading model.

Usage:
  python tile_image.py in.png outdir [--edge 1600] [--overlap 0.12]

Writes tile-rRRcCC.png plus tiles.json. tiles.json records each tile's origin in
the source image so findings on a tile can be mapped back to source pixels.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

MAX_TILES_WARN = 64


def load_pil():
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        sys.exit("Pillow is not installed. Run: python -m pip install --user pillow")
    return Image


def axis_starts(total: int, edge: int, step: int) -> list[int]:
    if total <= edge:
        return [0]
    count = 1 + math.ceil((total - edge) / step)
    return [min(i * step, total - edge) for i in range(count)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("outdir", type=Path)
    parser.add_argument("--edge", type=int, default=1600, help="tile long side in px")
    parser.add_argument(
        "--overlap",
        type=float,
        default=0.12,
        help="fractional overlap between neighbouring tiles (0.10-0.15 typical)",
    )
    args = parser.parse_args()

    if not args.src.is_file():
        sys.exit(f"error: input not found: {args.src}")
    if args.edge < 256:
        sys.exit("error: --edge must be >= 256")
    if not 0.0 <= args.overlap < 0.5:
        sys.exit("error: --overlap must be in [0, 0.5)")

    Image = load_pil()
    img = Image.open(args.src)
    img.load()
    if img.mode not in ("RGB", "RGBA", "L"):
        img = img.convert("RGB")
    width, height = img.size

    step = max(1, int(round(args.edge * (1.0 - args.overlap))))
    xs = axis_starts(width, args.edge, step)
    ys = axis_starts(height, args.edge, step)
    if len(xs) * len(ys) > MAX_TILES_WARN:
        print(
            f"warn: {len(xs) * len(ys)} tiles; consider a larger --edge or "
            "region-by-region crops instead of tiling the whole image",
            file=sys.stderr,
        )

    args.outdir.mkdir(parents=True, exist_ok=True)
    tiles: list[dict] = []
    for row, top in enumerate(ys, start=1):
        for col, left in enumerate(xs, start=1):
            right = min(left + args.edge, width)
            bottom = min(top + args.edge, height)
            name = f"tile-r{row:02d}c{col:02d}.png"
            img.crop((left, top, right, bottom)).save(args.outdir / name)
            tiles.append(
                {
                    "file": name,
                    "row": row,
                    "col": col,
                    "x": left,
                    "y": top,
                    "w": right - left,
                    "h": bottom - top,
                }
            )

    manifest = {
        "source": args.src.name,
        "source_px": [width, height],
        "edge": args.edge,
        "overlap": args.overlap,
        "step": step,
        "tile_count": len(tiles),
        "tiles": tiles,
    }
    (args.outdir / "tiles.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"wrote {len(tiles)} tile(s) to {args.outdir} "
        f"(source {width}x{height}px, edge={args.edge}, step={step})"
    )
    for tile in tiles:
        print(
            f"  {tile['file']}: origin=({tile['x']},{tile['y']}) "
            f"{tile['w']}x{tile['h']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
