#!/usr/bin/env python3
"""Lint a concept figure PDF at the size it will be printed.

    python check_figure.py figures/fig_overview.pdf --width 7.16

--width is the width in inches at which the paper includes the figure; it
defaults to the PDF's own width. Exit status is 1 when there are errors.
Extraction needs PyMuPDF. A clean report does not mean a good figure: look at it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

POINTS_PER_INCH = 72.0
WATERMARK = "PLACEHOLDER DATA"  # written by figkit.Canvas.watermark


# ------------------------------------------------------------- geometry ---
def _area(box) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def _intersection(a, b) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _core(box):
    """The part of a text box that the glyphs really occupy."""
    w, h = box[2] - box[0], box[3] - box[1]
    return (box[0] + 0.08 * w, box[1] + 0.28 * h, box[2] - 0.08 * w, box[3] - 0.28 * h)


def _segment_hits(p, q, box) -> bool:
    """Does the segment p-q pass through the rectangle? (Liang-Barsky clipping.)"""
    x0, y0, x1, y1 = box
    dx, dy = q[0] - p[0], q[1] - p[1]
    lo, hi = 0.0, 1.0
    for delta, distance in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if delta == 0:
            if distance < 0:
                return False
            continue
        t = distance / delta
        if delta < 0:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
        if lo > hi:
            return False
    return True


def find_scripts(spans: list[dict]) -> set[int]:
    """Indices of sub- or superscripts: short, smaller, and touching a larger span."""
    scripts: set[int] = set()
    for i, small in enumerate(spans):
        if len(small["text"].strip()) > 4:
            continue
        sb, size = small["bbox"], small["size"]
        for j, big in enumerate(spans):
            if i == j or big["size"] < size * 1.15:
                continue
            bb = big["bbox"]
            near_x = sb[0] <= bb[2] + 0.5 * size and sb[2] >= bb[0] - 0.5 * size
            near_y = min(sb[3], bb[3]) - max(sb[1], bb[1]) > 0
            if near_x and near_y:
                scripts.add(i)
                break
    return scripts


def _short(text: str) -> str:
    text = " ".join(text.split())
    return repr(text if len(text) <= 32 else text[:29] + "...")


# -------------------------------------------------------------- analysis ---
def analyze(
    page: dict,
    width_in: float | None = None,
    min_pt: float = 6.5,
    min_script_pt: float = 4.5,
    max_words: int = 70,
    min_dpi: float = 200.0,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for extracted page data (see `extract`)."""
    errors: list[str] = []
    warnings: list[str] = []
    drawn_in = page["width"] / POINTS_PER_INCH
    scale = (width_in or drawn_in) / drawn_in
    if not 0.9 <= scale <= 1.2:
        warnings.append(
            f"drawn {drawn_in:.2f} in wide but printed at {width_in:.2f} in "
            f"(x{scale:.2f}); draw the canvas at the printed width"
        )
    for font in page.get("fonts", []):
        if font["type"].lower() == "type3":
            errors.append(f"Type 3 font {font['name']}; in matplotlib set pdf.fonttype = 42")

    spans = [s for s in page["spans"] if s["text"].strip()]
    if any(WATERMARK in s["text"] for s in spans):
        errors.append("placeholder preview: redraw from measured data before it goes in a paper")
        spans = [s for s in spans if WATERMARK not in s["text"]]
    if not spans:
        errors.append("no text found: labels may be outlines or pixels and cannot be checked")
    scripts = find_scripts(spans)
    for i, span in enumerate(spans):
        printed = span["size"] * scale
        floor = min_script_pt if i in scripts else min_pt
        if printed < floor - 0.05:
            kind = "script" if i in scripts else "text"
            errors.append(f"{kind} {_short(span['text'])} prints at {printed:.1f} pt (< {floor})")
        box = span["bbox"]
        if box[0] < -0.5 or box[1] < -0.5 or box[2] > page["width"] + 0.5 or box[3] > page["height"] + 0.5:
            errors.append(f"text {_short(span['text'])} extends off the page")

    for i, a in enumerate(spans):
        for j in range(i + 1, len(spans)):
            if i in scripts or j in scripts:
                continue
            b = spans[j]
            core_a, core_b = _core(a["bbox"]), _core(b["bbox"])
            smaller = min(_area(core_a), _area(core_b))
            if smaller and _intersection(core_a, core_b) / smaller > 0.15:
                errors.append(f"labels overlap: {_short(a['text'])} and {_short(b['text'])}")

    for i, span in enumerate(spans):
        if i in scripts:
            continue
        core = _core(span["bbox"])
        if any(_segment_hits(p, q, core) for p, q in page.get("strokes", [])):
            warnings.append(f"a line crosses the label {_short(span['text'])}")

    words = sum(1 for s in spans for w in s["text"].split() if sum(c.isalpha() for c in w) >= 2)
    if words > max_words:
        warnings.append(f"{words} words in the figure (> {max_words}); move detail to the caption")

    for image in page.get("images", []):
        box = image["bbox"]
        printed_in = (box[2] - box[0]) / POINTS_PER_INCH * scale
        if printed_in > 0 and image["width"] / printed_in < min_dpi:
            warnings.append(
                f"raster image prints at {image['width'] / printed_in:.0f} dpi (< {min_dpi:.0f}); "
                "save the PDF with a higher dpi unless this is the data's own resolution"
            )
    return errors, warnings


# ------------------------------------------------------------ extraction ---
def extract(pdf: Path) -> dict:
    """Text spans, stroked segments, images and fonts of the first page."""
    import fitz  # PyMuPDF

    with fitz.open(pdf) as doc:
        page = doc[0]
        spans = [
            {"text": s["text"], "size": s["size"], "bbox": list(s["bbox"])}
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for s in line["spans"]
        ]
        strokes = []
        for drawing in page.get_drawings():
            if "s" not in drawing["type"] or drawing.get("color") is None:
                continue
            for item in drawing["items"]:
                if item[0] == "l":
                    strokes.append(((item[1].x, item[1].y), (item[2].x, item[2].y)))
                elif item[0] == "c":  # approximate a Bezier curve by chords
                    p0, p1, p2, p3 = item[1:5]
                    points = []
                    for k in range(9):
                        t, u = k / 8, 1 - k / 8
                        points.append(tuple(
                            u**3 * getattr(p0, a) + 3 * u * u * t * getattr(p1, a)
                            + 3 * u * t * t * getattr(p2, a) + t**3 * getattr(p3, a)
                            for a in ("x", "y")
                        ))
                    strokes.extend(zip(points, points[1:]))
                elif item[0] == "re":
                    r = item[1]
                    corners = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]
                    strokes.extend(zip(corners, corners[1:] + corners[:1]))
        images = [
            {"bbox": list(info["bbox"]), "width": info["width"], "height": info["height"]}
            for info in page.get_image_info()
        ]
        fonts = [{"name": f[3], "type": f[2]} for f in page.get_fonts()]
        return {
            "width": page.rect.width, "height": page.rect.height, "spans": spans,
            "strokes": strokes, "images": images, "fonts": fonts,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--width", type=float, help="printed width in inches")
    parser.add_argument("--min-pt", type=float, default=6.5)
    parser.add_argument("--min-script-pt", type=float, default=4.5)
    parser.add_argument("--max-words", type=int, default=70)
    parser.add_argument("--min-dpi", type=float, default=200.0)
    parser.add_argument("--json", type=Path, help="also write the report here")
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        parser.error(f"no such file: {args.pdf}")
    try:
        page = extract(args.pdf)
    except ImportError:
        print("check_figure needs PyMuPDF: pip install pymupdf", file=sys.stderr)
        return 2
    errors, warnings = analyze(
        page, args.width, args.min_pt, args.min_script_pt, args.max_words, args.min_dpi
    )
    for message in errors:
        print(f"ERROR   {message}")
    for message in warnings:
        print(f"warning {message}")
    print(f"{args.pdf.name}: {len(errors)} error(s), {len(warnings)} warning(s)")
    if args.json:
        args.json.write_text(json.dumps({"errors": errors, "warnings": warnings}, indent=2) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
