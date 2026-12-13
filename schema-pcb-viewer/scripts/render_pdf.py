#!/usr/bin/env python3
"""Render PDF pages to PNG and dump per-word text boxes with coordinates.

Outputs, per selected page:
  page-NN.png          RGB render at --dpi
  page-NN.words.json   [{"t": text, "x": pt, "y": pt, "x1": pt, "y1": pt}, ...]
and index.json summing up page size in px and pt.

Coordinate conversion: px = pt * dpi / 72
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load_fitz():
    try:
        import fitz  # type: ignore
    except ImportError:
        sys.exit(
            "PyMuPDF is not installed. Run: python -m pip install --user pymupdf"
        )
    return fitz


def parse_pages(spec: str | None, total: int) -> list[int]:
    if not spec:
        return list(range(1, total + 1))
    wanted: set[int] = set()
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            left, right = chunk.split("-", 1)
            start, end = int(left), int(right)
            if start > end:
                start, end = end, start
            wanted.update(range(start, end + 1))
        else:
            wanted.add(int(chunk))
    kept = [page for page in sorted(wanted) if 1 <= page <= total]
    dropped = sorted(wanted - set(kept))
    if dropped:
        print(f"warn: page(s) out of range, skipped: {dropped}", file=sys.stderr)
    if not kept:
        sys.exit("error: no page selected")
    return kept


def render(pdf: Path, outdir: Path, dpi: int, pages_spec: str | None, want_words: bool) -> int:
    fitz = load_fitz()
    outdir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(pdf))
    try:
        pages = parse_pages(pages_spec, doc.page_count)
        index: list[dict] = []
        for page_no in pages:
            page = doc[page_no - 1]
            pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
            png_name = f"page-{page_no:02d}.png"
            pix.save(str(outdir / png_name))

            if want_words:
                words = [
                    {
                        "t": word[4],
                        "x": round(word[0], 1),
                        "y": round(word[1], 1),
                        "x1": round(word[2], 1),
                        "y1": round(word[3], 1),
                    }
                    for word in page.get_text("words")
                ]
                (outdir / f"page-{page_no:02d}.words.json").write_text(
                    json.dumps(words, ensure_ascii=False, indent=0), encoding="utf-8"
                )

            entry = {
                "page": page_no,
                "png": png_name,
                "px": [pix.width, pix.height],
                "pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
                "words": len(words) if want_words else 0,
            }
            index.append(entry)
            print(
                f"page {page_no}: {png_name} {pix.width}x{pix.height}px "
                f"({entry['pt'][0]}x{entry['pt'][1]}pt) words={entry['words']}"
            )

        (outdir / "index.json").write_text(
            json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"wrote {outdir / 'index.json'} ({len(index)} page(s), dpi={dpi})")
        print(f"scale for coordinate check: 1 pt = {dpi / 72:.4f} px")
        try:
            toc = doc.get_toc()
        except Exception:  # malformed outline should not fail the render
            toc = []
        if toc:
            print("outline:")
            for level, title, page_no in toc[:40]:
                print(f"  {'  ' * (level - 1)}{title} -> p.{page_no}")
        return 0
    finally:
        doc.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="input PDF")
    parser.add_argument("outdir", type=Path, help="output directory")
    parser.add_argument("--dpi", type=int, default=400, help="render dpi (default 400)")
    parser.add_argument(
        "--pages",
        default=None,
        help="pages to render, e.g. 1-6,9 (default: all)",
    )
    parser.add_argument(
        "--no-words", action="store_true", help="skip text layer extraction"
    )
    args = parser.parse_args()

    if not args.pdf.is_file():
        sys.exit(f"error: PDF not found: {args.pdf}")
    if args.dpi < 72:
        sys.exit("error: --dpi must be >= 72")
    return render(args.pdf, args.outdir, args.dpi, args.pages, not args.no_words)


if __name__ == "__main__":
    raise SystemExit(main())
