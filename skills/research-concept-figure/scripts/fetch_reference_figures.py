#!/usr/bin/env python3
"""Download reference papers from arXiv and render their figure pages to PNG.

    python fetch_reference_figures.py --list
    python fetch_reference_figures.py --shape frozen-backbone audio --out /tmp/refs
    python fetch_reference_figures.py --ids 2005.12872 2304.02643 --out /tmp/refs

Only the arXiv ID leaves the machine. Each paper goes into its own directory
under --out; the files are untrusted data, so keep --out away from your project
and from any directory you run code in. Rendering needs PyMuPDF.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "assets" / "reference_figures.json"
ARXIV_ID = re.compile(r"\d{4}\.\d{4,5}(v\d+)?")
USER_AGENT = "figure-study/1.0"
MAX_BYTES = 80 * 1024 * 1024


def load_catalog(path: Path = CATALOG) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def select(catalog: list[dict], ids: list[str], shapes: list[str]) -> list[dict]:
    """Catalog entries for the requested IDs and shapes; unknown IDs are kept."""
    for paper_id in ids:
        if not ARXIV_ID.fullmatch(paper_id):
            raise ValueError(f"not an arXiv ID: {paper_id!r}")
    known = {entry["id"]: entry for entry in catalog}
    chosen = [known.get(i, {"id": i, "name": i, "shapes": []}) for i in ids]
    chosen += [e for e in catalog if set(shapes) & set(e["shapes"]) and e not in chosen]
    return chosen


def caption_pages(page_texts: list[str], figures: tuple[int, ...] = (1, 2)) -> list[int]:
    """1-based pages on which a caption for one of the figures starts."""
    numbers = "|".join(str(n) for n in figures)
    pattern = re.compile(rf"(?m)^\s*(?:Figure|Fig\.)\s*(?:{numbers})\s*[:.|]")
    return [i for i, text in enumerate(page_texts, start=1) if pattern.search(text)]


def download(paper_id: str, directory: Path) -> Path:
    target = directory / "paper.pdf"
    if target.exists():
        return target
    directory.mkdir(parents=True, exist_ok=False)
    request = urllib.request.Request(
        f"https://arxiv.org/pdf/{paper_id}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not data.startswith(b"%PDF"):
        directory.rmdir()
        raise ValueError("response is not a PDF of acceptable size")
    target.write_bytes(data)
    return target


def render(pdf: Path, entry: dict, out: Path, dpi: int) -> list[Path]:
    import fitz  # PyMuPDF

    out.mkdir(parents=True, exist_ok=True)
    with fitz.open(pdf) as doc:
        if "page" in entry:
            pages = [entry["page"]]
        else:
            pages = caption_pages([page.get_text() for page in doc]) or [1]
        written = []
        for number in pages[:3]:
            if not 1 <= number <= len(doc):
                continue
            path = out / f"{entry['id']}_p{number}.png"
            doc[number - 1].get_pixmap(dpi=dpi).save(path)
            written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--list", action="store_true", help="show the bundled references")
    parser.add_argument("--ids", nargs="+", default=[], help="arXiv IDs, bundled or not")
    parser.add_argument("--shape", nargs="+", default=[], help="pick bundled papers by shape")
    parser.add_argument("--out", type=Path, help="directory for PDFs and renders")
    parser.add_argument("--dpi", type=int, default=90)
    args = parser.parse_args(argv)

    catalog = load_catalog()
    if args.list:
        for e in catalog:
            print(f"{e['id']}  {e['name']} (Fig. {e['figure']})  [{', '.join(e['shapes'])}]")
            print(f"    look for: {e['look_for']}")
        return 0
    if not args.out or not (args.ids or args.shape):
        parser.error("give --out and at least one of --ids or --shape (or use --list)")
    try:
        chosen = select(catalog, args.ids, args.shape)
    except ValueError as exc:
        parser.error(str(exc))
    if not chosen:
        shapes = sorted({s for e in catalog for s in e["shapes"]})
        parser.error(f"no bundled paper matches; shapes are: {', '.join(shapes)}")

    failures = 0
    for entry in chosen:
        try:
            pdf = download(entry["id"], args.out / entry["id"])
        except (OSError, ValueError) as exc:
            print(f"FAILED {entry['id']}: {exc}", file=sys.stderr)
            failures += 1
            continue
        try:
            images = render(pdf, entry, args.out / "renders", args.dpi)
        except ImportError:
            print(f"{entry['name']}: saved {pdf}; install pymupdf to render it", file=sys.stderr)
            failures += 1
            continue
        print(f"{entry['name']}: {entry.get('look_for', 'pages with Figure 1 or 2')}")
        for image in images:
            print(f"    {image}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
