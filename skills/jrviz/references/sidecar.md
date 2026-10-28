# Figure sidecar (WF-2)

Every exported figure gets a sidecar JSON next to it, named after the image
(`lift.png` → `lift.json`). It records what the figure claims, so
`scripts/lint_sidecar.py` can check the statistics without parsing plot code.
Write it when you build the figure, from the same variables the plot uses; never
fill it in from the rendered image.

## Fields

  | Field                  | Required     | Meaning                                                                                                                                                                                                       |
  | ---                    | ---          | ---                                                                                                                                                                                                           |
  | `figure`               | yes          | Image path, relative to the sidecar                                                                                                                                                                           |
  | `scope`                | yes          | `static` or `interactive`                                                                                                                                                                                     |
  | `marks`                | yes          | Mark types drawn: any of `point`, `interval`, `bar`, `line`, `area`, `dots`, `density`, `text`                                                                                                                |
  | `estimand`             | yes          | What is estimated, in words, with units ("difference in conversion, treatment − control (pp)")                                                                                                                |
  | `design`               | yes          | `randomized`, `observational` or `descriptive`                                                                                                                                                                |
  | `n`                    | yes          | `{"total": int, "per_group": {name: int}}`; `per_group` whenever groups are compared                                                                                                                          |
  | `unit`                 |              | Unit of replication ("user", "session", "store-week")                                                                                                                                                         |
  | `population`, `period` |              | Who and when                                                                                                                                                                                                  |
  | `interval`             | if estimates | `{"type", "levels", "method", "quantity", "seed"}`. `type`: `CI`, `credible`, `PI`, `SE`, `coverage_set`, `bootstrap`. `quantity`: e.g. `mean_difference`, `individual_outcome`. `seed` for bootstrap methods |
  | `uncertainty_exempt`   |              | Reason no interval is shown (complete population, no sampling). Never "interval too wide"                                                                                                                     |
  | `y_scale`              |              | `{"type": "linear" or "log", "zero_included": bool}`                                                                                                                                                          |
  | `null_value`           |              | Reference value for effects (0 for differences, 1 for ratios); default 0                                                                                                                                      |
  | `estimates`            |              | `[{"label", "value", "lower", "upper", "headline": bool}]`; mark the estimates the headline is about                                                                                                          |
  | `headline`             |              | Takeaway title, if any (TXT-2 claim lint)                                                                                                                                                                     |
  | `claim`                |              | `{"subgroup": bool, "post_hoc": bool}`                                                                                                                                                                        |
  | `decision`             |              | For decision figures: `{"threshold", "baseline", "display": [...], "plain_language"}`; `display` includes `quantile_dotplot`, `probability`, `predictive_interval` or `ensemble`                              |
  | `individual_effects`   |              | `{"label": "model-based" or "illustrative"}` when individual-level effects are drawn                                                                                                                          |
  | `alt`                  | yes          | Short alt text, ≤250 characters, L1→L2→L3 order                                                                                                                                                               |
  | `source`               | static       | Source line                                                                                                                                                                                                   |
  | `static_export`        | interactive  | Path to the initial-state static export                                                                                                                                                                       |
  | `overrides`            |              | `[{"id": "ENC-5", "reason": "..."}]`; per-figure exceptions. No reason, no override                                                                                                                           |

## Example

```json
{
  "figure": "lift.png",
  "scope": "static",
  "marks": ["point", "interval"],
  "estimand": "difference in conversion rate, treatment minus control (pp)",
  "design": "randomized",
  "population": "new web users",
  "period": "2026-09-01 to 2026-09-28",
  "n": {"total": 12000, "per_group": {"control": 6000, "B": 3000, "C": 3000}},
  "unit": "user",
  "interval": {"type": "CI", "levels": [0.66, 0.95], "method": "Welch t", "quantity": "mean_difference"},
  "null_value": 0,
  "estimates": [
    {"label": "B vs control", "value": 1.8, "lower": 0.6, "upper": 3.0, "headline": true},
    {"label": "C vs control", "value": -0.3, "lower": -1.1, "upper": 0.5}
  ],
  "headline": "Variant B raises conversion by 1.8pp",
  "alt": "Dot plot of conversion lift by variant with 66% and 95% CIs. B: +1.8pp (0.6 to 3.0); C's interval includes zero.",
  "source": "Experiment exp-142"
}
```

## What the lint checks

WF-2 required fields; TXT-1 n; UNC-1 interval present; UNC-2 interval labelled;
UNC-3 default widths; UNC-5 no bar + whiskers; ENC-2 bars from zero, no log
bars; TXT-2 headline claim (directional claim vs interval, causal words vs
design, individual wording, unlabelled subgroup claims); DEC-1/DEC-2 decision
figures; HET-2 individual-effect labels; A11Y-1 alt text; TXT-4 source; INT-2
static export.

The headline checks are word lists. They catch the common cases and miss
paraphrases, so the review step still reads the headline against the estimates.
