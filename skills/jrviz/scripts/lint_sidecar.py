# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Lint a figure sidecar JSON against the resolved jrviz rules.

The sidecar describes what a figure claims (estimand, interval, n, design, headline),
so the lint works the same for ggplot2, matplotlib and Vega-Lite figures. Schema:
references/sidecar.md.

Usage:
  lint_sidecar.py FIGURE.json [--project DIR] [--json]

Severity comes from the rule's level: Strict -> fail, Default -> warn, Advisory -> note.
Disabled rules and rules out of scope (Static vs Interactive) are skipped. A sidecar
"overrides" entry with a reason turns a finding into "overridden".

Exit codes: 0 no failures, 1 at least one failure, 2 bad input or invalid overrides.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve import OverrideError, resolve_rules, resolve_tokens  # ty: ignore[unresolved-import]  # PEP 723 scripts get no extra-paths

SEVERITY = {"Strict": "fail", "Default": "warn", "Advisory": "note"}
INTERVAL_TYPES = {"CI", "credible", "PI", "SE", "coverage_set", "bootstrap"}
REQUIRED = ("scope", "marks", "estimand", "design", "n")

DIRECTIONAL = re.compile(
    r"\b(increas\w*|decreas\w*|rais\w*|lower\w*|higher|lift\w*|boost\w*|improv\w*|hurt\w*|"
    r"reduc\w*|grew|grow\w*|fell|fall\w*|drop\w*|beat\w*|better|worse|outperform\w*|gain\w*|"
    r"declin\w*|rose|rise\w*|up|down)\b",
    re.IGNORECASE,
)
HEDGED = re.compile(
    r"\b(no (clear|detectable|evidence|significant)|unclear|inconclusive|probability|"
    r"chance|likely|may|might|could|consistent with)\b",
    re.IGNORECASE,
)
CAUSAL = re.compile(
    r"\b(causes?|caused|causing|drive|drives|driven|driving|drove|"
    r"leads? to|led to|results? in|resulted in|"
    r"because of|due to|effect of|impact of|boost(s|ed|ing)?)\b",
    re.IGNORECASE,
)
INDIVIDUAL = re.compile(
    r"\b(each|every|any) (user|customer|person|patient|student|member)s?\b|\byou will\b",
    re.IGNORECASE,
)
EXPLORATORY = re.compile(
    r"\b(exploratory|post[- ]hoc|not pre-?registered|subgroup)\b", re.IGNORECASE
)


def finding(rule_id: str, message: str) -> dict:
    return {"rule": rule_id, "message": message}


def check(sc: dict, tokens: dict) -> list[dict]:
    out = []
    marks = set(sc.get("marks") or [])
    interval = sc.get("interval") or {}
    estimates = sc.get("estimates") or []
    n = sc.get("n") or {}

    missing = [k for k in REQUIRED if sc.get(k) in (None, "", [], {})]
    if missing:
        out.append(finding("WF-2", f"sidecar is missing {', '.join(missing)}"))

    # TXT-1: n total, and per group when more than one group is compared
    if "total" not in n:
        out.append(finding("TXT-1", "n.total is missing; the subtitle must state n"))
    if (len(estimates) > 1 or sc.get("groups")) and not n.get("per_group"):
        out.append(finding("TXT-1", "n.per_group is missing for a figure comparing groups"))

    # UNC-1: every shown estimate has uncertainty, unless exempt with a reason
    shows_estimates = bool(estimates) or bool(marks & {"point", "bar"} and sc.get("estimand"))
    has_interval = interval.get("type") not in (None, "none")
    if shows_estimates and not has_interval and not sc.get("uncertainty_exempt"):
        out.append(
            finding(
                "UNC-1", "estimates are shown without an interval and no uncertainty_exempt reason"
            )
        )

    # UNC-2: interval is fully labelled
    if has_interval:
        if interval["type"] not in INTERVAL_TYPES:
            out.append(
                finding(
                    "UNC-2",
                    f"interval.type {interval['type']!r} is not one of {sorted(INTERVAL_TYPES)}",
                )
            )
        absent = [k for k in ("levels", "method", "quantity") if not interval.get(k)]
        if absent:
            out.append(finding("UNC-2", f"interval is missing {', '.join(absent)}"))
        if interval.get("method", "").lower().startswith("bootstrap") and "seed" not in interval:
            out.append(finding("UNC-2", "bootstrap interval has no seed"))

    # UNC-3: default nested widths from tokens
    widths = (tokens.get("uncertainty") or {}).get("interval_widths")
    levels = interval.get("levels")
    if (
        has_interval
        and "interval" in marks
        and widths
        and levels
        and sorted(levels) != sorted(widths)
    ):
        out.append(finding("UNC-3", f"interval levels {levels} differ from the default {widths}"))

    # UNC-5: no bar + error bar
    if "bar" in marks and "interval" in marks:
        out.append(
            finding(
                "UNC-5", "bars with interval whiskers (dynamite plot); use points with intervals"
            )
        )

    # ENC-2: bars and areas start at zero on a linear scale
    y = sc.get("y_scale") or {}
    if marks & {"bar", "area"}:
        if y.get("type") == "log":
            out.append(finding("ENC-2", "bars or areas on a log scale"))
        if y.get("zero_included") is False:
            out.append(finding("ENC-2", "bar or area axis does not start at zero"))

    # TXT-2: claim lint on the headline
    headline = sc.get("headline") or ""
    if headline:
        null = sc.get("null_value", 0)
        cited = [e for e in estimates if e.get("headline")] or estimates
        crosses = [
            e.get("label", "?")
            for e in cited
            if e.get("lower") is not None
            and e.get("upper") is not None
            and e["lower"] <= null <= e["upper"]
        ]
        if DIRECTIONAL.search(headline) and not HEDGED.search(headline):
            if crosses and len(crosses) == len(cited):
                out.append(
                    finding(
                        "TXT-2",
                        f"directional headline but the interval includes {null} "
                        f"({', '.join(crosses)})",
                    )
                )
            elif not cited:
                out.append(
                    finding(
                        "TXT-2",
                        "directional headline with no estimates in the sidecar to support it",
                    )
                )
        if CAUSAL.search(headline) and sc.get("design") != "randomized":
            out.append(finding("TXT-2", f"causal wording with design {sc.get('design')!r}"))
        if INDIVIDUAL.search(headline):
            out.append(finding("TXT-2", "individual-level wording for an average effect"))
        claim = sc.get("claim") or {}
        if (claim.get("subgroup") or claim.get("post_hoc")) and not EXPLORATORY.search(headline):
            out.append(finding("TXT-2", "subgroup or post hoc claim not labelled as such"))

    # DEC-1 / DEC-2: decision figures
    dec = sc.get("decision")
    if dec:
        display = set(dec.get("display") or [])
        if not display & {"quantile_dotplot", "probability", "predictive_interval", "ensemble"}:
            out.append(finding("DEC-1", "decision figure shows only a point and interval"))
        absent = [
            k for k in ("threshold", "baseline", "plain_language") if dec.get(k) in (None, "")
        ]
        if absent:
            out.append(finding("DEC-2", f"decision figure is missing {', '.join(absent)}"))

    # HET-2: individual effects are labelled
    ind = sc.get("individual_effects")
    if ind and (ind.get("label") or "").lower() not in ("model-based", "illustrative"):
        out.append(
            finding(
                "HET-2", "individual effects shown without a 'model-based' or 'illustrative' label"
            )
        )

    # A11Y-1: alt text
    alt = sc.get("alt") or ""
    if not alt:
        out.append(finding("A11Y-1", "alt text is missing"))
    elif len(alt) > 250:
        out.append(finding("A11Y-1", f"short alt text is {len(alt)} characters (limit 250)"))

    # TXT-4: source line on static exports
    if sc.get("scope") == "static" and not sc.get("source"):
        out.append(finding("TXT-4", "no source line"))

    # INT-2: interactive figures have a static export
    if sc.get("scope") == "interactive" and not sc.get("static_export"):
        out.append(finding("INT-2", "interactive figure has no static_export"))

    return out


def in_scope(rule: dict, scope: str | None) -> bool:
    if rule["scope"] == "Both" or scope is None:
        return True
    return rule["scope"].lower() == scope.lower()


def lint(sc: dict, rules: dict, tokens: dict) -> list[dict]:
    overrides = {o.get("id"): o.get("reason") for o in sc.get("overrides") or []}
    results = []
    for f in check(sc, tokens):
        rule = rules.get(f["rule"])
        if rule is None or not rule["enabled"] or not in_scope(rule, sc.get("scope")):
            continue
        f["severity"] = SEVERITY[rule["base_level"]]
        f["level"] = rule["level"]
        if f["rule"] in overrides:
            if overrides[f["rule"]]:
                f["severity"] = "overridden"
                f["reason"] = overrides[f["rule"]]
            else:
                f["message"] += " (sidecar override ignored: no reason given)"
        results.append(f)
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("sidecar", type=Path)
    ap.add_argument("--project", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        sc = json.loads(args.sidecar.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read sidecar: {e}", file=sys.stderr)
        return 2
    if not isinstance(sc, dict):
        print("sidecar must be a JSON object", file=sys.stderr)
        return 2
    project = args.project or args.sidecar.resolve().parent
    try:
        rules = resolve_rules(project)
        tokens = resolve_tokens(project)
    except OverrideError as e:
        print(f"invalid jrviz override:\n{e}", file=sys.stderr)
        return 2

    results = lint(sc, rules, tokens)
    if args.json:
        print(
            json.dumps(
                {"sidecar": str(args.sidecar), "findings": results}, indent=2, ensure_ascii=False
            )
        )
    else:
        for f in results:
            extra = f"  (reason: {f['reason']})" if "reason" in f else ""
            print(f"{f['severity'].upper():10} {f['rule']:7} {f['message']}{extra}")
        counts = {
            s: sum(f["severity"] == s for f in results)
            for s in ("fail", "warn", "note", "overridden")
        }
        print(", ".join(f"{v} {k}" for k, v in counts.items()))
    return 1 if any(f["severity"] == "fail" for f in results) else 0


if __name__ == "__main__":
    sys.exit(main())
