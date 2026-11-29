"""Small matplotlib toolkit for concept figures drawn at final print size.

All positions are in inches on a canvas that the paper includes at 1:1, so the
font sizes below are the printed sizes. Copy this file next to the figure script.

    c = Canvas(7.16, 2.4)
    c.encoder(1.0, 1.2, w=0.8, h_in=1.6, h_out=1.0, title="Encoder", note="frozen")
    c.arrow((1.85, 1.2), (2.1, 1.2))
    c.save("figures/fig_overview")
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

# (column, full text width) in inches. Confirm against the venue's template.
WIDTHS = {
    "ieee": (3.5, 7.16),
    "cvpr": (3.25, 6.87),
    "icml": (3.25, 6.75),
    "acl": (3.25, 6.75),
    "single-column": (5.5, 5.5),  # NeurIPS, ICLR
}

INK, MUTED = "#1A1A1A", "#6E6E6E"
ACCENT = "#D55E00"  # reserve for the place where a decision or threshold applies
# Data identity colours (Okabe-Ito, colour-blind safe). Orange family left to roles.
DATA = ["#0072B2", "#009E73", "#CC79A7", "#56B4E9", "#A8A8A8"]
ROLES = {  # (fill, edge)
    "frozen": ("#E9E9E9", "#7A7A7A"),
    "trained": ("#FCE9C4", "#B7791F"),
    "plain": ("#FFFFFF", INK),
}
TITLE, LABEL, SMALL = 8.2, 7.4, 6.8


class Canvas:
    def __init__(self, width: float, height: float, serif: bool = True):
        plt.rcParams.update({
            "font.family": "serif" if serif else "sans-serif",
            "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
            "mathtext.fontset": "stix" if serif else "dejavusans",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.linewidth": 0.6,
        })
        self.width, self.height = width, height
        self.fig = plt.figure(figsize=(width, height))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(0, height)
        self.ax.axis("off")

    # -- text ---------------------------------------------------------------
    def text(self, x, y, s, size=LABEL, color=INK, ha="center", va="center", **kw):
        return self.ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, **kw)

    def title(self, x, y, s, **kw):
        kw.setdefault("fontweight", "bold")
        return self.text(x, y, s, size=kw.pop("size", TITLE), **kw)

    # -- shapes -------------------------------------------------------------
    def block(self, x, y, w, h, label="", role="plain", size=LABEL):
        """Rounded box with its lower-left corner at (x, y)."""
        fill, edge = ROLES[role]
        self.ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05", fc=fill, ec=edge, lw=0.9))
        if label:
            self.text(x + w / 2, y + h / 2, label, size=size, linespacing=1.1)

    def group(self, x, y, w, h, title="", note="", role="trained"):
        """Dashed container with its title above it."""
        edge = ROLES[role][1]
        self.ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.07",
            fc="none", ec=edge, lw=0.8, ls=(0, (4, 2))))
        if title:
            self.title(x + w / 2, y + h + (0.22 if note else 0.1), title, color=edge)
        if note:
            self.text(x + w / 2, y + h + 0.09, note, size=SMALL, color=edge)

    def encoder(self, x, cy, w, h_in, h_out, title="", note="", role="frozen"):
        """Trapezoid from x to x+w; its size should reflect the module's weight."""
        fill, edge = ROLES[role]
        self.ax.add_patch(Polygon(
            [(x, cy - h_in / 2), (x + w, cy - h_out / 2), (x + w, cy + h_out / 2), (x, cy + h_in / 2)],
            closed=True, fc=fill, ec=edge, lw=0.9))
        mid = x + w / 2
        if title:
            self.title(mid, cy + (0.16 if note else 0), title, linespacing=1.05)
        if note:
            self.text(mid, cy - 0.2, note, size=SMALL, color="#444444", linespacing=1.15)

    def tiles(self, cx, y, n, highlight=None, side=0.062, gap=0.016):
        """A row of n small squares (queries, tokens); highlight maps index to colour."""
        highlight = highlight or {}
        x0 = cx - (n * side + (n - 1) * gap) / 2
        for k in range(n):
            self.ax.add_patch(Rectangle(
                (x0 + k * (side + gap), y), side, side, fc=highlight.get(k, "white"), ec=INK, lw=0.5))

    def dot(self, x, y, r=0.095):
        """Circle with a centre dot: an inner product or combination node."""
        self.ax.add_patch(Circle((x, y), r, fc="white", ec=INK, lw=0.9))
        self.ax.plot(x, y, marker="o", ms=1.8, color=INK)

    # -- connectors ---------------------------------------------------------
    def arrow(self, start, end, color=INK, lw=0.9):
        self.ax.add_patch(FancyArrowPatch(
            start, end, arrowstyle="-|>", mutation_scale=7, lw=lw, color=color, shrinkA=0, shrinkB=0))

    def fork(self, start, x_split, ends):
        """One source feeding several targets through a vertical rail at x_split."""
        ys = [start[1], *(e[1] for e in ends)]
        self.ax.plot([start[0], x_split], [start[1], start[1]], color=INK, lw=0.9)
        self.ax.plot([x_split, x_split], [min(ys), max(ys)], color=INK, lw=0.9)
        for end in ends:
            self.arrow((x_split, end[1]), end)

    # -- data panels --------------------------------------------------------
    def panel(self, x, y, w, h):
        """A tick-free data axes with its lower-left corner at (x, y)."""
        ax = self.fig.add_axes([x / self.width, y / self.height, w / self.width, h / self.height])
        ax.set_xticks([])
        ax.set_yticks([])
        return ax

    @staticmethod
    def lane(ax, intervals, y, color, height=0.11):
        """Detected or reference intervals as bars, in the panel's data units."""
        for start, end in intervals:
            ax.add_patch(Rectangle((start, y), end - start, height, fc=color, ec="none"))

    # -- output -------------------------------------------------------------
    def watermark(self, s="PLACEHOLDER DATA"):
        self.ax.text(self.width / 2, self.height / 2, s, fontsize=34, color="#CC0000", alpha=0.28,
                     ha="center", va="center", rotation=12, zorder=1000,
                     transform=self.ax.transData)

    def save(self, stem, dpi: int = 400):
        """Write <stem>.pdf and <stem>.png without cropping, so the width stays exact."""
        stem = Path(stem)
        stem.parent.mkdir(parents=True, exist_ok=True)
        paths = [stem.parent / (stem.name + ".pdf"), stem.parent / (stem.name + ".png")]
        for path in paths:
            self.fig.savefig(path, dpi=dpi)  # dpi also sets the resolution of images in the PDF
        plt.close(self.fig)
        return paths
