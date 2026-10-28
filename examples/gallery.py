# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "vl-convert-python>=1.6"]
# ///
"""Render the jrviz canonical figures with matplotlib and Vega-Lite, light and dark.

Usage: uv run examples/gallery.py [OUT_DIR]   (default examples/out)

Two figures:
  effects   experiment arms vs control: points with nested 66/95% CIs, null line, sorted
  series    weekly conversion by arm: direct-labelled lines, control in grey
The effects figure gets a sidecar, which lint_sidecar.py should pass.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import vl_convert as vlc

ROOT = Path(__file__).resolve().parent.parent
THEMES = ROOT / "skills" / "jrviz" / "assets" / "themes"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "out"
PALETTE = json.loads((THEMES / "palette.json").read_text())
Z66, Z95 = 0.954, 1.960  # normal quantiles for 66% and 95% two-sided
MINUS = "−"

# Effects: difference in conversion vs control (pp): estimate and SE
EFFECTS = sorted(
    [("Variant B", 1.8, 0.61), ("Variant D", 0.9, 0.58), ("Variant C", -0.3, 0.41)],
    key=lambda e: e[1],
)
N = {"control": 6000, "Variant B": 3000, "Variant C": 3000, "Variant D": 3000}

rng = np.random.default_rng(142)
WEEKS = np.arange(1, 13)
SERIES = {
    "Control": 4.0 + np.cumsum(rng.normal(0, 0.05, 12)),
    "Variant B": 4.0 + np.linspace(0, 1.8, 12) + rng.normal(0, 0.08, 12),
    "Variant C": 4.0 + np.linspace(0, -0.3, 12) + rng.normal(0, 0.08, 12),
}

HEADLINE = "Variant B raises conversion by 1.8pp"
SUBTITLE = "Difference in 28-day conversion vs control (pp), new web users, Sep 2026, n = 15,000"
CAPTION = (
    "Points: estimates. Thick and thin bars: 66% and 95% confidence intervals for the "
    "mean difference (Welch t). Source: experiment exp-142"
)
SERIES_TITLE = "Variant B pulled ahead from week 3"
SERIES_SUB = "Weekly conversion rate (%), new web users, Jul to Sep 2026"


def signed(v: float, fmt: str = "{:.0f}") -> str:
    if v == 0:
        return "0"
    return ("+" if v > 0 else MINUS) + fmt.format(abs(v))


def series_colors(mode: str) -> tuple[dict, dict]:
    p = PALETTE[mode]
    lines = {
        "Control": p["control"],
        "Variant B": p["categorical"][0],
        "Variant C": p["categorical"][1],
    }
    labels = {"Control": p["control_text"], "Variant B": p["text"][0], "Variant C": p["text"][1]}
    return lines, labels


def spread(values: list[float], min_gap: float) -> list[float]:
    """Nudge sorted label positions apart by at least min_gap, keeping their mean."""
    order = np.argsort(values)
    ys = np.array(values, dtype=float)[order]
    for _ in range(50):
        moved = False
        for i in range(1, len(ys)):
            gap = ys[i] - ys[i - 1]
            if gap < min_gap:
                shift = (min_gap - gap) / 2
                ys[i - 1] -= shift
                ys[i] += shift
                moved = True
        if not moved:
            break
    out = np.empty_like(ys)
    out[order] = ys
    return out.tolist()


def title_block(fig, headline: str, subtitle: str, caption: str | None = None) -> None:
    """Headline and subtitle flush left with the figure, caption at the bottom left."""
    base = plt.rcParams["font.size"]
    _w, h = fig.get_size_inches()
    line = lambda pt: pt / 72 / h  # noqa: E731  points to figure fraction
    top = 1 - line(base * 1.4 * 1.3 + base * 1.1 * 1.5 + base * 0.6)
    bottom = line(base * 0.85 * 1.8) if caption else 0
    fig.get_layout_engine().set(rect=(0, bottom, 1, top - bottom))
    fig.text(
        0,
        1,
        headline,
        ha="left",
        va="top",
        fontsize=base * 1.4,
        fontweight="semibold",
        color=plt.rcParams["text.color"],
    )
    fig.text(
        0,
        1 - line(base * 1.4 * 1.3),
        subtitle,
        ha="left",
        va="top",
        fontsize=base * 1.1,
        color=plt.rcParams["text.color"],
    )
    if caption:
        fig.text(
            0,
            0,
            caption,
            ha="left",
            va="bottom",
            fontsize=base * 0.85,
            color=plt.rcParams["axes.labelcolor"],
            wrap=True,
        )


def mpl_effects(mode: str, path: Path) -> None:
    plt.style.use([THEMES / f"jrviz-{mode}.mplstyle", THEMES / "jrviz-size-web.mplstyle"])
    p = PALETTE[mode]
    fig, ax = plt.subplots(figsize=(760 / 96, 330 / 96))
    ax.grid(axis="x")  # horizontal plot: the value axis is x
    ax.grid(axis="y", visible=False)
    ax.axvline(0, color=p["reference_line"], linewidth=1.1, zorder=0)
    for i, (label, est, se) in enumerate(EFFECTS):
        color = p["categorical"][0] if label == "Variant B" else p["control"]
        ax.hlines(i, est - Z95 * se, est + Z95 * se, color=color, linewidth=1, zorder=2)
        ax.hlines(i, est - Z66 * se, est + Z66 * se, color=color, linewidth=3.5, zorder=3)
        ax.plot(est, i, "o", color=color, markersize=7, zorder=4)
    ax.set_yticks(range(len(EFFECTS)), [e[0] for e in EFFECTS])
    ax.set_ylim(-0.6, len(EFFECTS) - 0.4)
    ax.set_xlabel("Difference vs control (pp)")
    ax.xaxis.set_major_formatter(lambda v, _: signed(v))
    title_block(fig, HEADLINE, SUBTITLE, CAPTION)
    fig.savefig(path)
    plt.close(fig)


def mpl_series(mode: str, path: Path) -> None:
    plt.style.use([THEMES / f"jrviz-{mode}.mplstyle", THEMES / "jrviz-size-web.mplstyle"])
    lines, labels = series_colors(mode)
    fig, ax = plt.subplots()
    for name, y in SERIES.items():
        ax.plot(WEEKS, y, color=lines[name], linewidth=2)
    ends = [float(y[-1]) for y in SERIES.values()]
    ylim = (3.4, 6.2)
    min_gap = (
        (ylim[1] - ylim[0])
        * plt.rcParams["font.size"]
        * 1.3
        / (fig.get_size_inches()[1] * 72 * 0.7)
    )
    for name, y_label in zip(SERIES, spread(ends, min_gap), strict=True):
        ax.annotate(
            name,
            (WEEKS[-1], y_label),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            color=labels[name],
            fontweight="semibold",
        )
    ax.set_xlim(1, 14.4)
    ax.set_ylim(*ylim)
    ax.set_xticks([1, 4, 8, 12])
    ax.set_xlabel("Week")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}%")
    title_block(fig, SERIES_TITLE, SERIES_SUB)
    fig.savefig(path)
    plt.close(fig)


def vl_config(mode: str) -> dict:
    return json.loads((THEMES / f"vegalite-{mode}.json").read_text())["config"]


def vl_effects(mode: str) -> dict:
    p = PALETTE[mode]
    rows = [
        {
            "arm": a,
            "est": e,
            "lo95": e - Z95 * s,
            "hi95": e + Z95 * s,
            "lo66": e - Z66 * s,
            "hi66": e + Z66 * s,
            "focus": a == "Variant B",
        }
        for a, e, s in EFFECTS
    ]
    order = [r["arm"] for r in reversed(rows)]
    color = {
        "condition": {"test": "datum.focus", "value": p["categorical"][0]},
        "value": p["control"],
    }
    y = {"field": "arm", "type": "nominal", "sort": order, "title": None}
    x_axis = {
        "title": "Difference vs control (pp)",
        "grid": True,
        "tickMinStep": 1,
        "format": "d",
        "labelExpr": "datum.value > 0 ? '+' + datum.label : datum.label",
    }
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "width": 600,
        "height": 150,
        "title": {
            "text": HEADLINE,
            "subtitle": [
                "Difference in 28-day conversion vs control (pp)",
                "New web users, Sep 2026, n = 15,000",
            ],
        },
        "data": {"values": rows},
        "layer": [
            {
                "mark": "rule",
                "encoding": {"x": {"datum": 0, "type": "quantitative", "axis": x_axis}},
            },
            {
                "mark": {"type": "rule", "strokeWidth": 1.5},
                "encoding": {
                    "y": y,
                    "x": {"field": "lo95", "type": "quantitative"},
                    "x2": {"field": "hi95"},
                    "color": color,
                },
            },
            {
                "mark": {"type": "rule", "strokeWidth": 5, "strokeCap": "round"},
                "encoding": {
                    "y": y,
                    "x": {"field": "lo66", "type": "quantitative"},
                    "x2": {"field": "hi66"},
                    "color": color,
                },
            },
            {
                "mark": {"type": "point", "size": 90},
                "encoding": {"y": y, "x": {"field": "est", "type": "quantitative"}, "color": color},
            },
        ],
        "config": vl_config(mode),
    }


def vl_series(mode: str) -> dict:
    lines, labels = series_colors(mode)
    rows = [
        {"week": int(w), "series": k, "rate": float(v)}
        for k, ys in SERIES.items()
        for w, v in zip(WEEKS, ys, strict=True)
    ]
    height, ylim = 260, (3.4, 6.2)
    min_gap = (ylim[1] - ylim[0]) * 14 * 1.3 / height
    label_rows = [
        {"series": k, "week": 12, "y": y, "color": labels[k]}
        for k, y in zip(
            SERIES, spread([float(v[-1]) for v in SERIES.values()], min_gap), strict=True
        )
    ]
    scale = {"domain": list(lines), "range": list(lines.values())}
    x = {
        "field": "week",
        "type": "quantitative",
        "title": "Week",
        "scale": {"domain": [1, 14]},
        "axis": {"values": [1, 4, 8, 12]},
    }
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "width": 600,
        "height": height,
        "title": {"text": SERIES_TITLE, "subtitle": SERIES_SUB},
        "layer": [
            {
                "data": {"values": rows},
                "mark": {"type": "line", "strokeWidth": 2},
                "encoding": {
                    "x": x,
                    "y": {
                        "field": "rate",
                        "type": "quantitative",
                        "title": None,
                        "scale": {"domain": list(ylim)},
                        "axis": {"format": ".1f", "labelExpr": "datum.label + '%'"},
                    },
                    "color": {"field": "series", "type": "nominal", "scale": scale, "legend": None},
                },
            },
            {
                "data": {"values": label_rows},
                "mark": {"type": "text", "align": "left", "dx": 6, "fontWeight": 600},
                "encoding": {
                    "x": {"field": "week", "type": "quantitative"},
                    "y": {"field": "y", "type": "quantitative"},
                    "text": {"field": "series"},
                    "color": {"field": "color", "type": "nominal", "scale": None},
                },
            },
        ],
        "config": vl_config(mode),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for d in (Path.home() / "Library" / "Fonts", Path("/Library/Fonts")):
        if d.is_dir():
            vlc.register_font_directory(str(d))
    for mode in ("light", "dark"):
        mpl_effects(mode, OUT / f"mpl-effects-{mode}.png")
        mpl_series(mode, OUT / f"mpl-series-{mode}.png")
        (OUT / f"vl-effects-{mode}.png").write_bytes(vlc.vegalite_to_png(vl_effects(mode), scale=2))
        (OUT / f"vl-series-{mode}.png").write_bytes(vlc.vegalite_to_png(vl_series(mode), scale=2))
    sidecar = {
        "figure": "mpl-effects-light.png",
        "scope": "static",
        "marks": ["point", "interval"],
        "estimand": "difference in 28-day conversion rate, variant minus control (pp)",
        "design": "randomized",
        "population": "new web users",
        "period": "2026-09",
        "unit": "user",
        "n": {"total": sum(N.values()), "per_group": N},
        "interval": {
            "type": "CI",
            "levels": [0.66, 0.95],
            "method": "Welch t",
            "quantity": "mean_difference",
        },
        "null_value": 0,
        "estimates": [
            {
                "label": a,
                "value": e,
                "lower": round(e - Z95 * s, 2),
                "upper": round(e + Z95 * s, 2),
                "headline": a == "Variant B",
            }
            for a, e, s in EFFECTS
        ],
        "headline": HEADLINE,
        "alt": (
            "Dot plot of conversion lift vs control with 66% and 95% CIs. "
            "B: +1.8pp (95% CI 0.6 to 3.0); C and D intervals include zero."
        ),
        "source": "experiment exp-142",
    }
    (OUT / "mpl-effects-light.json").write_text(json.dumps(sidecar, indent=2))
    print(f"wrote {len(list(OUT.glob('*.png')))} figures to {OUT}")


if __name__ == "__main__":
    main()
