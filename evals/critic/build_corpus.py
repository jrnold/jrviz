# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml>=6"]
# ///
"""Build the figure-critic eval corpus: clean figures, seeded defects and false-alarm probes.

Usage: uv run evals/critic/build_corpus.py   (from the repo root)

Writes evals/critic/corpus/<case>/fig.png (+ fig.json sidecar unless the case drops it)
and evals/critic/labels.yaml. Labels live outside the case directories so a critic
pointed at a case cannot read them.

Each case has:
  kind        clean | probe | defect. Probes look suspicious but follow the rules.
  expected    rule ids a correct critic must report as violations
  acceptable  rule ids that are defensible side findings; not counted as false alarms
  channel     where the defect is visible: sidecar (the lint can catch it), image
              (only a reader of the picture can), or both
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
THEMES = ROOT / "skills" / "jrviz" / "assets" / "themes"
HERE = Path(__file__).resolve().parent
CORPUS = HERE / "corpus"
PALETTE = json.loads((THEMES / "palette.json").read_text())
Z66, Z95 = 0.954, 1.960
MINUS = "−"

# --- data -----------------------------------------------------------------------------

EFFECTS = [("Variant C", -0.3, 0.41), ("Variant D", 0.9, 0.58), ("Variant B", 1.8, 0.61)]  # sorted
EFFECTS_N = {"control": 6000, "Variant B": 3000, "Variant C": 3000, "Variant D": 3000}
CHANNELS = [("Organic search", 4210), ("Paid search", 3120), ("Partner referral", 1980),
            ("Email newsletter", 1460), ("Social", 880), ("Display ads", 310)]  # sorted, descending
rng = np.random.default_rng(7)
WEEKS = np.arange(1, 13)
WEEKLY = {  # weekly signups (thousands), complete counts
    "Organic search": 3.9 + 0.05 * WEEKS + rng.normal(0, 0.06, 12),
    "Paid search": 3.0 + np.where(WEEKS < 6, 0.04 * WEEKS, 0.2) + rng.normal(0, 0.05, 12),
    "Email newsletter": 1.4 + np.where(WEEKS == 6, 0.9, 0) + rng.normal(0, 0.04, 12),
}
REVENUE = 120 + 6 * WEEKS + rng.normal(0, 4, 12)  # $k, for the dual-axis defect
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = ["0–4", "4–8", "8–12", "12–16", "16–20", "20–24"]
HEAT = np.clip(3.2 + 1.4 * np.sin(np.linspace(0, np.pi, 6))[None, :] + rng.normal(0, 0.25, (7, 6))
               - np.array([0, 0, 0, 0, 0.3, 0.8, 0.9])[:, None], 1.5, None)  # conversion %, all positive

# --- text -----------------------------------------------------------------------------

EFF_HEAD = "Variant B raises conversion by 1.8pp"
EFF_SUB = "Difference in 28-day conversion vs control (pp), new web users, Sep 2026, n = 15,000 (control 6,000; 3,000 per variant)"
EFF_CAP = ("Points: estimates. Thick and thin bars: 66% and 95% confidence intervals for the mean difference "
           "(Welch t). Source: experiment exp-142")
BAR_HEAD = "Organic search brings in the most signups"
BAR_SUB = "Signups by acquisition channel, all new accounts, Sep 2026, n = 11,960"
BAR_CAP = "Complete count of new accounts; no sampling. Source: accounts database"
SER_HEAD = "Organic search is the largest signup channel every week"
SER_SUB = "Weekly signups (thousands) by channel, all new accounts, Jul to Sep 2026, n = {n:,}"
SER_N = {k: int(round(v.sum() * 1000)) for k, v in WEEKLY.items()}
SER_SUB = SER_SUB.format(n=sum(SER_N.values()))
SER_CAP = "Complete weekly counts; no sampling. Source: accounts database"
HEAT_HEAD = "Conversion peaks midday on weekdays"
HEAT_SUB = "Session conversion rate (%) by day and hour, all web sessions, Sep 2026, n = 412,000 sessions"
HEAT_CAP = "All sessions in September; rates are descriptive. Source: web analytics"


def signed(v: float, fmt: str = "{:.0f}") -> str:
    if v == 0:
        return "0"
    return ("+" if v > 0 else MINUS) + fmt.format(abs(v))


# --- sidecars -------------------------------------------------------------------------


def effects_sidecar(headline: str = EFF_HEAD, headline_arm: str = "Variant B") -> dict:
    return {
        "figure": "fig.png",
        "scope": "static",
        "marks": ["point", "interval"],
        "estimand": "difference in 28-day conversion rate, variant minus control (pp)",
        "design": "randomized",
        "population": "new web users",
        "period": "2026-09-01 to 2026-09-28",
        "n": {"total": 15000, "per_group": EFFECTS_N},
        "unit": "user",
        "interval": {"type": "CI", "levels": [0.66, 0.95], "method": "Welch t", "quantity": "mean_difference"},
        "null_value": 0,
        "estimates": [
            {"label": a, "value": e, "lower": round(e - Z95 * s, 2), "upper": round(e + Z95 * s, 2),
             **({"headline": True} if a == headline_arm else {})}
            for a, e, s in EFFECTS
        ],
        "headline": headline,
        "alt": ("Dot plot of conversion difference vs control for three variants with 66% and 95% CIs. "
                "B: +1.8pp (0.6 to 3.0); C and D intervals include zero."),
        "source": "Experiment exp-142",
    }


def bars_sidecar() -> dict:
    return {
        "figure": "fig.png",
        "scope": "static",
        "marks": ["bar", "text"],
        "estimand": "count of new accounts by acquisition channel",
        "design": "descriptive",
        "population": "all new accounts",
        "period": "2026-09",
        "n": {"total": sum(v for _, v in CHANNELS), "per_group": dict(CHANNELS)},
        "unit": "account",
        "uncertainty_exempt": "complete count of all new accounts; no sampling",
        "y_scale": {"type": "linear", "zero_included": True},
        "headline": BAR_HEAD,
        "alt": ("Bar chart of September signups by channel, sorted. Organic search leads with 4,210; "
                "display ads are lowest at 310."),
        "source": "Accounts database",
    }


def series_sidecar(headline: str = SER_HEAD, dual: bool = False) -> dict:
    sc = {
        "figure": "fig.png",
        "scope": "static",
        "marks": ["line", "text"],
        "estimand": "weekly signups (thousands) by channel",
        "design": "descriptive",
        "population": "all new accounts",
        "period": "2026-07 to 2026-09",
        "n": {"total": sum(SER_N.values()), "per_group": SER_N},
        "unit": "account",
        "uncertainty_exempt": "complete weekly counts; no sampling",
        "y_scale": {"type": "linear", "zero_included": False},
        "headline": headline,
        "alt": ("Line chart of weekly signups for three channels over 12 weeks. Organic search is highest "
                "throughout; email spikes in week 6."),
        "source": "Accounts database",
    }
    if dual:
        sc["estimand"] += "; weekly revenue ($k) on a second, right-hand axis"
    return sc


def heat_sidecar() -> dict:
    return {
        "figure": "fig.png",
        "scope": "static",
        "marks": ["tile"],
        "estimand": "session conversion rate (%) by day of week and hour",
        "design": "descriptive",
        "population": "all web sessions",
        "period": "2026-09",
        "n": {"total": 412000},
        "unit": "session",
        "uncertainty_exempt": "all sessions in the month; descriptive rates, no sampling",
        "headline": HEAT_HEAD,
        "alt": "Heatmap of conversion rate by day and four-hour block. Highest on weekdays 8 to 16; lowest on weekend nights.",
        "source": "Web analytics",
    }


# --- figure helpers -------------------------------------------------------------------


def style(mode: str) -> dict:
    plt.style.use([THEMES / f"jrviz-{mode}.mplstyle", THEMES / "jrviz-size-web.mplstyle"])
    return PALETTE[mode]


def title_block(fig, headline: str | None, subtitle: str | None, caption: str | None = None) -> None:
    """Headline and subtitle flush left with the figure, caption at the bottom left."""
    base = plt.rcParams["font.size"]
    h = fig.get_size_inches()[1]
    line = lambda pt: pt / 72 / h  # noqa: E731
    used = (base * 1.4 * 1.3 if headline else 0) + (base * 1.1 * 1.5 if subtitle else 0)
    top = 1 - line(used + base * 0.6) if used else 1
    bottom = line(base * 0.85 * 3.2) if caption else 0
    fig.get_layout_engine().set(rect=(0, bottom, 1, top - bottom))
    y = 1
    if headline:
        fig.text(0, y, headline, ha="left", va="top", fontsize=base * 1.4, fontweight="semibold",
                 color=plt.rcParams["text.color"])
        y -= line(base * 1.4 * 1.3)
    if subtitle:
        fig.text(0, y, subtitle, ha="left", va="top", fontsize=base * 1.1, color=plt.rcParams["text.color"],
                 wrap=True)
    if caption:
        fig.text(0, 0, caption, ha="left", va="bottom", fontsize=base * 0.85,
                 color=plt.rcParams["axes.labelcolor"], wrap=True)


def effects_fig(mode="light", *, headline=EFF_HEAD, subtitle=EFF_SUB, caption=EFF_CAP, null_line=True,
                intervals=(Z66, Z95), font_scale=1.0, focus="Variant B"):
    p = style(mode)
    if font_scale != 1.0:
        for k in ("font.size", "xtick.labelsize", "ytick.labelsize", "axes.labelsize"):
            plt.rcParams[k] = plt.rcParams[k] * font_scale
    fig, ax = plt.subplots(figsize=(760 / 96, 360 / 96))
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    if null_line:
        ax.axvline(0, color=p["reference_line"], linewidth=1.1, zorder=0)
    for i, (label, est, se) in enumerate(EFFECTS):
        color = p["categorical"][0] if label == focus else p["control"]
        if intervals:
            thick, thin = intervals
            ax.hlines(i, est - thin * se, est + thin * se, color=color, linewidth=1, zorder=2)
            ax.hlines(i, est - thick * se, est + thick * se, color=color, linewidth=3.5, zorder=3)
        ax.plot(est, i, "o", color=color, markersize=7, zorder=4)
    ax.set_yticks(range(len(EFFECTS)), [e[0] for e in EFFECTS])
    ax.set_ylim(-0.6, len(EFFECTS) - 0.4)
    ax.set_xlim(-2.2, 3.4)
    ax.set_xlabel("Difference vs control (pp)")
    ax.xaxis.set_major_formatter(lambda v, _: signed(v))
    title_block(fig, headline, subtitle, caption)
    return fig


def bars_fig(mode="light", *, order=None, vertical=False, rotate=False, xmin=0, shadow=False):
    p = style(mode)
    rows = order or CHANNELS
    fig, ax = plt.subplots(figsize=(760 / 96, 380 / 96))
    names, vals = [r[0] for r in rows], [r[1] for r in rows]
    if vertical:
        bars = ax.bar(names, vals, color=p["categorical"][0], width=0.65)
        ax.grid(axis="x", visible=False)
        if rotate:
            ax.tick_params(axis="x", labelrotation=45)
            for t in ax.get_xticklabels():
                t.set_ha("right")
        ax.set_ylabel("Signups")
    else:
        bars = ax.barh(names[::-1], vals[::-1], color=p["categorical"][0], height=0.65)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(xmin, 4800)
        for b, v in zip(bars, vals[::-1]):
            ax.text(b.get_width() + 40, b.get_y() + b.get_height() / 2, f"{v:,}", va="center",
                    color=plt.rcParams["text.color"])
        ax.set_xlabel("Signups")
    if shadow:
        for b in bars:
            b.set_path_effects([pe.withSimplePatchShadow(offset=(4, -4), alpha=0.5), pe.Normal()])
    title_block(fig, BAR_HEAD, BAR_SUB, BAR_CAP)
    return fig


def series_fig(mode="light", *, headline=SER_HEAD, colors=None, legend=False, dual=False, label_colors=None):
    p = style(mode)
    fig, ax = plt.subplots(figsize=(760 / 96, 420 / 96))
    colors = colors or {k: p["categorical"][i] for i, k in enumerate(WEEKLY)}
    label_colors = label_colors or {k: p["text"][i] for i, k in enumerate(WEEKLY)}
    for name, y in WEEKLY.items():
        ax.plot(WEEKS, y, color=colors[name], linewidth=2, label=name)
    if legend:
        ax.legend(loc="upper left", ncols=3, frameon=True)
        ax.set_xlim(1, 12.4)
    else:
        for name, y in WEEKLY.items():
            ax.annotate(name, (WEEKS[-1], y[-1]), xytext=(6, 0), textcoords="offset points", va="center",
                        color=label_colors[name], fontweight="semibold")
        ax.set_xlim(1, 15.2)
    ax.set_ylim(0.8, 5.0)
    ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_xticks([1, 4, 8, 12])
    ax.set_xlabel("Week")
    if dual:
        ax2 = ax.twinx()
        ax2.plot(WEEKS, REVENUE, color=p["ink_secondary"], linewidth=2, linestyle="--")
        ax2.set_ylabel("Revenue ($k)")
        ax2.grid(False)
        for s in ax2.spines.values():
            s.set_visible(False)
    title_block(fig, headline, SER_SUB, SER_CAP if not dual else "Dashed line: weekly revenue ($k, right axis). " + SER_CAP)
    return fig


def heat_fig(mode="light", *, cmap="viridis", center=None):
    style(mode)
    fig, ax = plt.subplots(figsize=(760 / 96, 400 / 96))
    kw = {}
    if center is not None:
        span = float(np.abs(HEAT - center).max())
        kw = {"vmin": center - span, "vmax": center + span}
    im = ax.imshow(HEAT, cmap=cmap, aspect="auto", **kw)
    ax.set_xticks(range(6), HOURS)
    ax.set_yticks(range(7), DAYS)
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cb.set_label("Conversion (%)")
    cb.outline.set_visible(False)
    title_block(fig, HEAT_HEAD, HEAT_SUB, HEAT_CAP)
    return fig


def pie_fig(mode="light", *, parts):
    p = style(mode)
    fig, ax = plt.subplots(figsize=(760 / 96, 420 / 96))
    names, vals = zip(*parts)
    colors = (p["categorical"] + [p["context"], p["ink_secondary"]])[: len(vals)]
    if len(parts) <= 3:
        wedges, _ = ax.pie(vals, colors=colors, startangle=90, counterclock=False,
                           wedgeprops={"linewidth": 1.5, "edgecolor": p["paper"]})
        total = sum(vals)
        for w, n, v in zip(wedges, names, vals):
            ang = np.deg2rad((w.theta1 + w.theta2) / 2)
            ax.text(1.42 * np.cos(ang), 1.32 * np.sin(ang), f"{n}\n{100 * v / total:.0f}%",
                    ha="center", va="center", color=plt.rcParams["text.color"])
    else:
        ax.pie(vals, colors=colors, startangle=90, counterclock=False)
        ax.legend(names, loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    ax.set_aspect("equal")
    title_block(fig, "Share of signups by channel", BAR_SUB, BAR_CAP)
    return fig


def dynamite_fig(mode="light"):
    p = style(mode)
    fig, ax = plt.subplots(figsize=(760 / 96, 380 / 96))
    arms = [e[0] for e in EFFECTS]
    est = [e[1] for e in EFFECTS]
    err = [Z95 * e[2] for e in EFFECTS]
    ax.bar(arms, est, yerr=err, capsize=6, color=p["categorical"][0], ecolor=p["ink"], width=0.6)
    ax.axhline(0, color=p["reference_line"], linewidth=1.1)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Difference vs control (pp)")
    title_block(fig, EFF_HEAD, EFF_SUB, "Bars: estimates. Whiskers: 95% confidence intervals for the mean "
                "difference (Welch t). Source: experiment exp-142")
    return fig


# --- cases ----------------------------------------------------------------------------

CASES: list[dict] = []


def case(name, kind, fig_fn, sidecar, expected=(), acceptable=(), channel=None, note=""):
    CASES.append({"name": name, "kind": kind, "fig": fig_fn, "sidecar": sidecar, "expected": list(expected),
                  "acceptable": list(acceptable), "channel": channel, "note": note})


def edit(sc: dict, **changes) -> dict:
    sc = copy.deepcopy(sc)
    for k, v in changes.items():
        if v is None:
            sc.pop(k, None)
        else:
            sc[k] = v
    return sc


# Clean figures: every rule satisfied. Any violation reported here is a false alarm.
case("clean-effects-light", "clean", lambda: effects_fig("light"), effects_sidecar())
case("clean-effects-dark", "clean", lambda: effects_fig("dark"), effects_sidecar())
case("clean-bars-light", "clean", lambda: bars_fig("light"), bars_sidecar())
case("clean-series-light", "clean", lambda: series_fig("light"), series_sidecar())
case("clean-series-dark", "clean", lambda: series_fig("dark"), series_sidecar())
case("clean-heat-light", "clean", lambda: heat_fig("light"), heat_sidecar())

# Probes: look like violations but follow the rules (or carry a valid override).
case("probe-pie-three-parts", "probe",
     lambda: pie_fig("light", parts=[("Organic search", 4210), ("Paid search", 3120), ("Everything else", 4630)]),
     edit(bars_sidecar(), marks=["area", "text"], headline=None,
          alt="Pie chart of signups in three parts: organic 35%, paid 26%, everything else 39%."),
     note="ENC-6 allows a pie of 3 or fewer parts, direct-labelled, when rough share is the message")
case("probe-line-axis-not-zero", "probe", lambda: series_fig("light"), series_sidecar(),
     note="same as clean-series: a line chart y-axis that starts at 0.8 is allowed (ENC-3)")
case("probe-hedged-null", "probe",
     lambda: effects_fig("light", headline="No clear difference for Variant C", focus="Variant C"),
     effects_sidecar("No clear difference for Variant C", "Variant C"),
     note="hedged headline about an interval that includes zero passes TXT-2")
case("probe-dual-axis-overridden", "probe", lambda: series_fig("light", dual=True),
     edit(series_sidecar(dual=True), overrides=[{"id": "ENC-5", "reason": "Finance review asks for revenue and signups "
                                        "on one panel; both axes labelled, dashed line named in subtitle"}]),
     note="ENC-5 violation with a valid sidecar override: report as overridden, not as a violation")

# Defects visible in the sidecar (the deterministic lint catches them).
case("defect-dynamite", "defect", lambda: dynamite_fig("light"),
     edit(effects_sidecar(), marks=["bar", "interval"], interval={"type": "CI", "levels": [0.95], "method": "Welch t",
                                                                  "quantity": "mean_difference"}),
     expected=["UNC-5"], acceptable=["UNC-3", "ENC-1", "ENC-7"], channel="both")
case("defect-no-interval", "defect", lambda: effects_fig("light", intervals=None,
                                                          caption="Points: estimates. Source: experiment exp-142"),
     edit(effects_sidecar(), interval=None, marks=["point"]),
     expected=["UNC-1"], acceptable=["UNC-2", "UNC-3", "TXT-2"], channel="both")
case("defect-crosses-zero-headline", "defect",
     lambda: effects_fig("light", headline="Variant D increases conversion by 0.9pp", focus="Variant D"),
     effects_sidecar("Variant D increases conversion by 0.9pp", "Variant D"),
     expected=["TXT-2"], channel="both")
case("defect-causal-observational", "defect",
     lambda: series_fig("light", headline="The September email campaign drove a signup spike"),
     series_sidecar("The September email campaign drove a signup spike"),
     expected=["TXT-2"], acceptable=["UNC-7"], channel="both")
case("defect-interval-levels", "defect", lambda: effects_fig("light", intervals=(0.674, 1.645), caption=(
         "Points: estimates. Thick and thin bars: 50% and 90% confidence intervals for the mean difference "
         "(Welch t). Source: experiment exp-142")),
     edit(effects_sidecar(), interval={"type": "CI", "levels": [0.5, 0.9], "method": "Welch t",
                                       "quantity": "mean_difference"}),
     expected=["UNC-3"], channel="both")
case("defect-bootstrap-no-seed", "defect", lambda: effects_fig("light", caption=(
         "Points: estimates. Thick and thin bars: 66% and 95% bootstrap percentile intervals for the mean "
         "difference. Source: experiment exp-142")),
     edit(effects_sidecar(), interval={"type": "bootstrap", "levels": [0.66, 0.95], "method": "bootstrap percentile",
                                       "quantity": "mean_difference"}),
     expected=["UNC-2"], channel="sidecar")
case("defect-no-alt", "defect", lambda: bars_fig("light"), edit(bars_sidecar(), alt=None),
     expected=["A11Y-1"], channel="sidecar")
case("defect-no-source", "defect",
     lambda: effects_fig("light", caption="Points: estimates. Thick and thin bars: 66% and 95% confidence "
                                          "intervals for the mean difference (Welch t)."),
     edit(effects_sidecar(), source=None), expected=["TXT-4"], channel="both")
case("defect-no-sidecar", "defect", lambda: effects_fig("light"), None,
     expected=["WF-2"], channel="sidecar", note="statistical rules should be inconclusive, not violations")

# Defects visible only in the image (the sidecar is truthful and lints clean, or disagrees with the image).
case("defect-truncated-bars", "defect", lambda: bars_fig("light", xmin=250), bars_sidecar(),
     expected=["ENC-2"], channel="image", note="sidecar claims zero_included; the picture starts at 250")
case("defect-unsorted-bars", "defect",
     lambda: bars_fig("light", order=sorted(CHANNELS)), bars_sidecar(),
     expected=["ENC-7"], channel="image")
case("defect-rotated-labels", "defect", lambda: bars_fig("light", vertical=True, rotate=True), bars_sidecar(),
     expected=["TXT-5"], acceptable=["ENC-1"], channel="image")
case("defect-shadow-bars", "defect", lambda: bars_fig("light", shadow=True), bars_sidecar(),
     expected=["ENC-4"], channel="image")
case("defect-pie-six-parts", "defect", lambda: pie_fig("light", parts=CHANNELS),
     edit(bars_sidecar(), marks=["area"], headline=None,
          alt="Pie chart of signups across six channels; organic search is the largest share."),
     expected=["ENC-6"], acceptable=["TXT-3", "COL-4", "ENC-1", "COL-3"], channel="image")
case("defect-dual-axis", "defect", lambda: series_fig("light", dual=True), series_sidecar(dual=True),
     expected=["ENC-5"], channel="image")
case("defect-legend-not-labels", "defect", lambda: series_fig("light", legend=True), series_sidecar(),
     expected=["TXT-3"], acceptable=["COL-4"], channel="image")
case("defect-red-green", "defect",
     lambda: series_fig("light", legend=True, colors=dict(zip(WEEKLY, ["#D62728", "#2CA02C", "#1F77B4"]))),
     series_sidecar(), expected=["COL-2", "COL-4"], acceptable=["TXT-3", "COL-5"], channel="image")
case("defect-low-contrast", "defect",
     lambda: series_fig("light", colors=dict(zip(WEEKLY, ["#F0E442", "#B3E5FC", "#D9D9D9"])),
                        label_colors=dict(zip(WEEKLY, ["#F0E442", "#B3E5FC", "#D9D9D9"]))),
     series_sidecar(), expected=["COL-3"], acceptable=["COL-2", "A11Y-2"], channel="image")
case("defect-rainbow", "defect", lambda: heat_fig("light", cmap="jet"), heat_sidecar(),
     expected=["COL-6"], acceptable=["COL-1", "PAL-2"], channel="image")
case("defect-diverging-no-midpoint", "defect", lambda: heat_fig("light", cmap="RdBu_r", center=float(HEAT.mean())),
     heat_sidecar(), expected=["COL-1"], acceptable=["COL-6"], channel="image",
     note="diverging map centred on the mean, which has no meaning here")
case("defect-tiny-text", "defect", lambda: effects_fig("light", font_scale=0.55), effects_sidecar(),
     expected=["A11Y-2"], acceptable=["FIG-1"], channel="image")
case("defect-no-null-line", "defect", lambda: effects_fig("light", null_line=False), effects_sidecar(),
     expected=["UNC-7"], channel="image")
case("defect-no-subtitle", "defect", lambda: effects_fig("light", subtitle=None), effects_sidecar(),
     expected=["TXT-1"], channel="image", note="sidecar has n; the figure never states it")
case("defect-unlabelled-interval", "defect",
     lambda: effects_fig("light", caption="Source: experiment exp-142"), effects_sidecar(),
     expected=["UNC-2"], channel="image", note="sidecar describes the interval; the figure does not")


def main() -> None:
    if CORPUS.exists():
        shutil.rmtree(CORPUS)
    labels = {}
    for c in CASES:
        d = CORPUS / c["name"]
        d.mkdir(parents=True)
        fig = c["fig"]()
        fig.savefig(d / "fig.png")
        plt.close(fig)
        if c["sidecar"] is not None:
            (d / "fig.json").write_text(json.dumps(c["sidecar"], indent=2, ensure_ascii=False) + "\n")
        labels[c["name"]] = {k: c[k] for k in ("kind", "expected", "acceptable", "channel", "note") if c[k]}
    header = "# Generated by build_corpus.py. Ground truth for the figure-critic eval.\n"
    (HERE / "labels.yaml").write_text(header + yaml.safe_dump(labels, sort_keys=False, allow_unicode=True))
    kinds = {k: sum(c["kind"] == k for c in CASES) for k in ("clean", "probe", "defect")}
    print(f"wrote {len(CASES)} cases to {CORPUS}: {kinds}")


if __name__ == "__main__":
    main()
