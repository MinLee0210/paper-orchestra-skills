#!/usr/bin/env python3
"""Left-to-right concept figure: input, frozen encoder, features, trained head,
signals, and two outputs compared against a reference.

    python pipeline_figure_template.py --data fig_data.npz --out figures/fig_overview
    python pipeline_figure_template.py --placeholder --out /tmp/preview

Keys of the .npz file (all measured on one real example):

    input_image   (H, W)     what goes in: an image, spectrogram, sequence map
    features      (D, T)     the representation leaving the encoder
    signals       (K, T)     per-item outputs of the head, in [0, 1]; row 0 is highlighted
    signal_names  (K,)       short names for those rows
    n_items       ()         number of queries or classes, for the tile row
    time          (T,)       x values of the signals
    output_a      (N, 2)     intervals from the first method
    output_b      (M, 2)     intervals from the second method
    reference     (R, 2)     ground-truth intervals
    threshold_a   ()         level at which method A applies its decision
    threshold_b   ()         level at which method B applies its decision

Edit TEXT to match the paper. This file is a starting point: reshape it when the
idea is not a pipeline. Requires numpy, matplotlib and figkit.py.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scripts")]
import figkit as fk  # noqa: E402

TEXT = {
    "input": "input",
    "encoder": "Frozen\nencoder",
    "encoder_note": "pretrained\nno gradient",
    "features": "features",
    "head": "Trained head",
    "head_note": "this work",
    "module": "sequence\nmodel",
    "items": "learned queries\n(one per class)",
    "signals": "Scores",
    "fork_note": "same scores,\ntwo methods",
    "a": "Method A",
    "a_note": "cuts frames",
    "b": "Method B",
    "b_note": "selects events",
    "legend": "bars: colour = detected, black = reference",
}
REQUIRED = (
    "input_image", "features", "signals", "signal_names", "n_items", "time",
    "output_a", "output_b", "reference", "threshold_a", "threshold_b",
)


def placeholder_data(seed: int = 0) -> dict:
    """Synthetic arrays for previewing the layout only. Never publish them."""
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 10, 250)
    bump = lambda a, b, h: h / ((1 + np.exp(-8 * (t - a))) * (1 + np.exp(8 * (t - b))))
    main = 0.12 + bump(3, 7, 0.5) + 0.02 * rng.standard_normal(t.size)
    other = 0.1 + bump(0.8, 1.9, 0.3) + 0.02 * rng.standard_normal(t.size)
    return {
        "input_image": rng.random((48, 120)),
        "features": rng.random((64, 250)),
        "signals": np.clip(np.stack([main, other]), 0, 1),
        "signal_names": np.array(["class A", "class B"]),
        "n_items": 10,
        "time": t,
        "output_a": np.array([[3.4, 3.9], [4.2, 7.0]]),
        "output_b": np.array([[3.0, 7.4]]),
        "reference": np.array([[3.1, 6.9]]),
        "threshold_a": 0.5,
        "threshold_b": 0.4,
    }


def draw(d: dict, out: Path, width: float = fk.WIDTHS["ieee"][1], placeholder: bool = False):
    missing = [k for k in REQUIRED if k not in d]
    if missing:
        raise SystemExit(f"data file lacks: {', '.join(missing)}")
    c = fk.Canvas(width, 2.36)
    # Layout below is for a 7.16 in canvas; X() rescales it to other full widths.
    X = lambda x: x * width / 7.16
    mid = 1.22
    t, signals = d["time"], d["signals"]
    main_colour, other_colour = fk.DATA[0], fk.DATA[-1]

    def show(ax, image, cmap):  # percentile limits change the display, not the data
        lo, hi = np.percentile(image, [2, 99])
        ax.imshow(image, origin="lower", aspect="auto", cmap=cmap, vmin=lo, vmax=hi)

    ax = c.panel(X(0.04), mid - 0.36, X(0.80), 0.72)
    show(ax, d["input_image"], "magma")
    c.text(X(0.44), mid - 0.50, TEXT["input"])
    c.arrow((X(0.87), mid), (X(1.01), mid))

    c.encoder(X(1.03), mid, X(0.83), 1.64, 1.04, TEXT["encoder"], TEXT["encoder_note"])
    c.arrow((X(1.89), mid), (X(2.02), mid))

    ax = c.panel(X(2.04), mid - 0.50, X(0.34), 1.00)
    show(ax, d["features"], "Greys")
    c.text(X(2.21), mid - 0.64, TEXT["features"])
    c.arrow((X(2.41), mid), (X(2.55), mid))

    c.group(X(2.58), mid - 0.74, X(0.98), 1.50, TEXT["head"], TEXT["head_note"])
    c.block(X(2.69), mid + 0.22, X(0.76), 0.40, TEXT["module"], role="trained")
    node = (X(3.07), mid - 0.07)
    c.arrow((node[0], mid + 0.22), (node[0], mid + 0.03))
    c.dot(*node)
    c.tiles(node[0], mid - 0.40, int(d["n_items"]), {0: main_colour, 1: other_colour})
    c.arrow((node[0], mid - 0.33), (node[0], mid - 0.17))
    c.text(node[0], mid - 0.55, TEXT["items"], linespacing=1.15)
    c.arrow((node[0] + 0.095, node[1]), (X(3.88), node[1]))

    ax = c.panel(X(3.90), mid - 0.50, X(0.94), 0.80)
    names = [str(n) for n in d["signal_names"]]
    for k in range(len(signals) - 1, -1, -1):
        colour = main_colour if k == 0 else other_colour
        ax.plot(t, signals[k], color=colour, lw=1.2 if k == 0 else 0.9)
    ax.set_xlim(t[0], t[-1])
    ax.set_ylim(0, 1)
    for k, name in enumerate(names[:2]):
        ax.text(0.05, 0.93 - 0.15 * k, name, transform=ax.transAxes, va="top", fontsize=fk.SMALL,
                color=main_colour if k == 0 else "#777777")
    c.title(X(4.37), mid + 0.42, TEXT["signals"])
    c.text(X(4.37), mid - 0.67, TEXT["fork_note"], color=fk.MUTED, linespacing=1.15)

    c.fork((X(4.86), mid - 0.10), X(4.98), [(X(5.12), 1.73), (X(5.12), 0.56)])

    px, pw, ph = X(5.14), X(1.98), 0.74
    for y, key, output, threshold in (
        (1.35, "a", d["output_a"], float(d["threshold_a"])),
        (0.20, "b", d["output_b"], float(d["threshold_b"])),
    ):
        ax = c.panel(px, y, pw, ph)
        ax.set_xlim(t[0], t[-1])
        ax.set_ylim(-0.34, 1.0)
        ax.axhline(0, color="#BBBBBB", lw=0.5)
        ax.plot(t, signals[0], color=main_colour, lw=1.1)
        ax.axhline(threshold, color=fk.ACCENT, lw=1.0, ls=(0, (4, 2)))
        c.lane(ax, np.reshape(output, (-1, 2)), -0.16, main_colour)
        c.lane(ax, np.reshape(d["reference"], (-1, 2)), -0.31, fk.INK)
        c.title(px, y + ph + 0.075, TEXT[key], ha="left")
        c.text(px + pw, y + ph + 0.075, TEXT[key + "_note"], size=fk.SMALL, color=fk.ACCENT, ha="right")
    c.text(px + pw, 0.095, TEXT["legend"], size=fk.SMALL, color=fk.MUTED, ha="right")

    if placeholder:
        c.watermark()
    return c.save(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--data", type=Path, help=".npz of measured arrays")
    source.add_argument("--placeholder", action="store_true", help="watermarked layout preview")
    parser.add_argument("--out", type=Path, required=True, help="output path without extension")
    parser.add_argument("--width", type=float, default=fk.WIDTHS["ieee"][1])
    args = parser.parse_args(argv)
    if args.data:
        with np.load(args.data, allow_pickle=False) as z:
            data = {k: z[k] for k in z.files}
    else:
        data = placeholder_data()
    for path in draw(data, args.out, args.width, args.placeholder):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
