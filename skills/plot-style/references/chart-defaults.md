# Chart-type defaults

From Decision 13 of the style guide research report. Pick the form from the
task, then check the rule IDs in brackets.

  | Need                                      | Default                                                                                                                                                      | Avoid / exception                                  |
  | ---                                       | ---                                                                                                                                                          | ---                                                |
  | Compare estimates across arms or segments | Horizontal dot + nested 66/95 intervals, sorted (ENC-1, UNC-3, ENC-7)                                                                                        | Bars with error bars (UNC-5, strict)               |
  | Magnitudes / counts                       | Bars from zero, horizontal when labels are long; gap = bar width (ENC-2)                                                                                     | Stacked bars except total + one baseline segment   |
  | Part-to-whole                             | Single stacked bar or sorted bars on a % scale                                                                                                               | Pie/donut except ≤3 parts, direct-labelled (ENC-6) |
  | Time series                               | Lines, direct-labelled, no markers unless sparse (TXT-3)                                                                                                     | Dual axes → aligned panels or index to 100 (ENC-5) |
  | Distributions                             | Histogram, quantile dotplot, half-eye                                                                                                                        | Boxplot only, for lay audiences                    |
  | Observational association                 | Scatter with raw points and a smoother; binned dots only with ≥8 bins and points behind                                                                      | Two bars from a dichotomized exposure (ENC-8)      |
  | 2×2 counts                                | Labelled table of counts and proportions with n per cell                                                                                                     | Icon arrays or bars expected to do better          |
  | Rollout decision                          | Estimate strip + effect by week or segment, partially pooled (HET-1); decision panel: 20-dot quantile dotplot of net value with the threshold (DEC-1, DEC-2) | ATE-only bar or point                              |
  | Two quantitative variables                | Scatter with hollow, separable symbols; alpha for large n                                                                                                    | Raw points at huge n → hexbin or density (INT-8)   |
  | Model checking                            | Lineups, posterior predictive overlays                                                                                                                       | A single "looks fine" residual plot                |
  | Many categories                           | Small multiples, ≤5 facet columns, shared scales (ENC-8)                                                                                                     | More than 6 hues (COL-2)                           |
  | Precise look-up                           | A table                                                                                                                                                      | A chart with every value labelled                  |

## Uncertainty displays (Decision 8)

  | Display                                   | Use when                                                                          |
  | ---                                       | ---                                                                               |
  | Point + nested 66/95 intervals (default)  | Effect sizes, coefficient plots, A/B lifts for analysts                           |
  | Half-eye                                  | Posterior or bootstrap distributions, one per row                                 |
  | Quantile dotplot (50 dots; 20 when small) | Decision audiences, predictive distributions, "how likely is B better?"           |
  | HOPs, about 400 ms per frame              | Web and slides only, ordering and trend questions, with a static fallback (INT-6) |
  | Gradient interval                         | Talks, to counter p = .05 cliff thinking                                          |

For posterior summaries (quantile levels, equal-tailed vs HDI), see
`bayes-estimation.md`.

Caption grammar: "Points: \[estimate\]. Thick and thin bars: 66% and 95%
\[confidence / credible\] intervals for the \[mean difference / individual-unit
outcome\]." Decision-maker summaries add a predictive panel (UNC-4).

## Titles (Decision 4)

Two levels. The descriptive subtitle is always present (what, unit, population,
n, period, interval type). A takeaway headline appears only when it passes the
TXT-2 claim check; otherwise promote the descriptive line to the title.
Headlines: present tense, numbers with units, hedged when the interval crosses
the null ("No detectable difference in retention (−0.3pp, 95% CI −1.1 to 0.5)").

Placement comes from the target's `title_mode` in tokens: `document` puts
headline and subtitle in the caption, `image` puts a left-aligned title block
and bottom-left source in the image.

## Numbers (Decision 11)

Tabular figures, thousands separators, true minus (−), K/M/B at ≥10,000. Always
say pp or %. Signed effects (+1.8pp). Intervals at the estimate's precision.
p-values only in captions or tables.
