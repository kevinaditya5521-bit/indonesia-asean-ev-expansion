"""Shared chart style so every figure in the project looks the same.

Colors follow the entity (country), never its rank: Indonesia is always blue,
Thailand always orange, etc. Palette = validated categorical order
(blue, orange, aqua, yellow, magenta); World is a neutral gray reference line.
Some hues are below 3:1 contrast on white, so lines are always direct-labeled
and values are written in text ink, not in the series color.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = PROJECT_ROOT / "reports" / "figures"

ASEAN5 = ["Indonesia", "Thailand", "Viet Nam", "Malaysia", "Singapore"]

COUNTRY_COLORS = {
    "Indonesia": "#257de0",   # slot 1 blue (focus market)
    "Thailand":  "#f47230",   # slot 2 orange
    "Viet Nam":  "#00b894",   # slot 3 aqua
    "Malaysia":  "#f2a600",   # slot 4 yellow
    "Singapore": "#ee7fac",   # slot 5 magenta
    "World":     "#8c8c8c",   # neutral reference
}

TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"
NEUTRAL_BAR = "#b3b3b3"

SOURCE_NOTE = "Data: Ember, Monthly EV Sales (CC BY 4.0), downloaded 2026-11-30"


def apply_style() -> None:
    plt.rcParams.update({
        "figure.figsize": (10, 5.2),
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#bdbdbd",
        "axes.labelcolor": TEXT_SECONDARY,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlecolor": TEXT_PRIMARY,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT_SECONDARY,
        "ytick.color": TEXT_SECONDARY,
        "lines.linewidth": 2,
        "legend.frameon": False,
        "font.size": 10,
    })


def add_source(fig, extra: str = "") -> None:
    note = SOURCE_NOTE + (f" · {extra}" if extra else "")
    fig.text(0.01, -0.02, note, fontsize=8, color=TEXT_SECONDARY, ha="left", va="top")


def label_line_end(ax, x, y, text, color=TEXT_PRIMARY, dx_points=6) -> None:
    """Direct label at the end of a line (text ink, small colored marker)."""
    ax.plot([x], [y], marker="o", markersize=5, color=color, zorder=5)
    ax.annotate(text, (x, y), xytext=(dx_points, 0), textcoords="offset points",
                va="center", fontsize=9, color=TEXT_PRIMARY)


def label_lines_end(ax, items, min_gap_frac: float = 0.055, dx_points: int = 8) -> None:
    """Direct-label several line ends without overlapping text.

    items: list of (x, y, text, color). Labels are sorted by y and pushed apart
    so that neighbours are at least `min_gap_frac` of the y-axis range apart;
    a thin leader line connects a moved label to its point.
    """
    if not items:
        return
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * min_gap_frac
    items = sorted(items, key=lambda t: t[1])
    placed = []
    for x, y, text, color in items:
        y_lab = y if not placed else max(y, placed[-1] + gap)
        placed.append(y_lab)
    # if the top label went past the axis, shift the whole stack down
    overflow = placed[-1] - (hi - gap * 0.3)
    if overflow > 0:
        placed = [p - overflow for p in placed]
    # vertical distance of one y-unit in points (axis limits must be final)
    p0 = ax.transData.transform((0, lo))[1]
    p1 = ax.transData.transform((0, hi))[1]
    pts_per_unit = (p1 - p0) / (hi - lo) * 72 / ax.figure.dpi
    for (x, y, text, color), y_lab in zip(items, placed):
        ax.plot([x], [y], marker="o", markersize=5, color=color, zorder=5)
        dy = (y_lab - y) * pts_per_unit
        moved = abs(dy) > 0.5
        ax.annotate(text, (x, y), xytext=(dx_points, dy), textcoords="offset points",
                    va="center", fontsize=9, color=TEXT_PRIMARY, annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color="#bdbdbd", linewidth=0.8,
                                    shrinkA=0, shrinkB=2) if moved else None)


def save_fig(fig, name: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = FIG_DIR / f"{name}.png"
    fig.savefig(path, facecolor="white")
    return path
