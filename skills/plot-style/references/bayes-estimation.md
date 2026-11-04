# Bayesian estimates

How to display posterior summaries. These refine the defaults in
`chart-defaults.md` (UNC-1 to UNC-5). The formal rules are UNC-8
(credible-interval labelling), UNC-9 (equal-tailed by default) and UNC-10 (no
intervals wider than 95% without a tail-ESS check), all graded O (opinion). None
of this comes from a controlled experiment on Bayesian displays specifically.

## Quantiles

  | Choice                  | Default                                                          | Why                                                                                       |
  | ---                     | ---                                                              | ---                                                                                       |
  | Levels                  | Nested 66% (thick) and 95% (thin), the UNC-3 default             | Inherited from the `ggdist` default; untested (see Background). 50/90 is acceptable.      |
  | A single level          | 90% or 95%, never implied to be special                          | 95% has no Bayesian justification; say the level in the caption.                          |
  | Tail-heavy posteriors   | Check tail ESS ≥ ~1000 before showing a 95% (or 99%) interval    | Tail quantiles need more effective draws than the median (Vehtari et al. 2021).           |
  | Point summary           | Median; mean only for roughly symmetric posteriors. Say which.   | Median is invariant to monotone transforms.                                               |

Do not use 99% or 99.9% intervals to look rigorous. They rest on the prior and
likelihood tails and are the noisiest part of the posterior.

## Interval type

- **Equal-tailed (quantile) interval is the default.** It survives log and logit
  transforms, is cheap and stable to compute, and is easy to explain.
- **HDI only** for a strongly skewed, unimodal posterior against a boundary, and
  label it "highest density interval". It is not transform-invariant and is
  noisier.
- **Multimodal posterior:** show the density (half-eye or histogram); do not
  reduce it to one interval.
- **Transform the draws, then take quantiles.** Never transform interval
  endpoints computed on another scale (except for monotone transforms of an
  equal-tailed interval).

## Shapes

  | Goal                                           | Shape                                                                          |
  | ---                                            | ---                                                                            |
  | Compare many estimates (analysts)              | Point (median) + nested 66/95 intervals, sorted (default)                      |
  | Shape matters: skew, bound, multimodality      | Half-eye (slab + interval); one per row                                        |
  | Decision audience, "how likely is B better?"   | 20- or 50-dot quantile dotplot with the threshold (DEC-1, DEC-2)               |
  | Trend or prediction                            | Ribbon with nested bands; add a few draws as thin lines when shape matters     |
  | Web or slides, ordering/trend questions        | HOPs with a static fallback (INT-6)                                            |
  | Model checking                                 | Posterior predictive overlays (draws behind observed data)                     |

Avoid a bare point with symmetric whiskers when the posterior is skewed; it
implies a normal. Avoid gradient intervals except in talks.

## Labelling (UNC-2)

Say **credible interval**, the level, the type, and the summary:

> Points: posterior medians. Thick and thin bars: 66% and 95% equal-tailed
> credible intervals for the mean difference.

Add the model's prior only if it is informative enough to matter to the reader;
otherwise put it in the methods. A probability statement ("P(lift > 0) = 0.93")
is a posterior statement and may be printed directly; say which quantity it
refers to and the threshold.

## Tools

R: `ggdist` (`stat_pointinterval`, `stat_halfeye`, `stat_dotsinterval`,
`stat_lineribbon`), `bayesplot`. Python: `arviz` (`plot_forest`,
`plot_posterior`); or compute quantiles from draws with DuckDB and plot with the
house theme. Whatever the tool, set colours and widths from the tokens, not the
library defaults.

## Background

**Where 66/95 comes from.** The basis recorded for UNC-3 in `assets/rules.yaml`
is "ggdist default; Fernandes hybrid; Helske \[E/O\]; nested 66/95 never tested
\[U\]".

- The specific pair is the `ggdist` default (`.width = c(0.66, 0.95)`). That is
  the main origin of the number.
- Fernandes et al. and Helske et al. are cited as experimental support for
  showing interval displays that combine several levels. They do not test 66%
  against other inner levels. (Cited from the rule's basis line; not re-read.)
- No experiment compares 66/95 with 50/90 or 80/95. The grade for the exact pair
  is U (untested).
- The usual arguments for an inner 66% are that it is close to ±1 SD for a
  normal posterior, is estimated more stably than a tail interval, and stays
  visibly narrower than the 95% bar. These are reasoning, not evidence.

**Why 50/90 is allowed.** McElreath and Gelman both prefer a 50% interval plus
one of 80 to 95%, mainly to discourage treating 95% as a threshold. Treat 50/90
and 66/95 as equally defensible; pick one per project and keep it (COL-5 logic:
same quantity, same display).

**Not in the rules file.** The full justification may be in the research report
in `jrnold/projects` (`data-visualization/reports/`); it was not available when
this note was written.
