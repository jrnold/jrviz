---
name: plot-style
description: Use when making, revising or checking a chart, plot or figure for
  Jeff's work in any stack (ggplot2, matplotlib, plotnine, Altair/Vega-Lite,
  Plotly, Observable Plot), especially estimates, experiment results,
  uncertainty intervals and decision figures. Applies Jeff's evidence-graded
  style guide (49 rules, design tokens).
  Its tokens and rules take precedence over generic chart guidance.
allowed-tools: Read, Write, Edit, Bash, Glob, AskUserQuestion
---

# plot-style: Jeff's figure style guide

Build figures that lead readers to the right size, sign and uncertainty of an
effect, then make them consistent and accessible. When rules conflict, that
order wins: correct inference > consistency > accessibility > looks.

Scripts live in `${CLAUDE_PLUGIN_ROOT}/skills/plot-style/scripts/` and run with
`uv run` (dependencies are declared inline).

## Procedure

1. **Resolve rules and tokens.** Run from the project directory:
   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/skills/plot-style/scripts/resolve.py" rules     # merged rule set, with project/user overrides and reasons
   uv run "${CLAUDE_PLUGIN_ROOT}/skills/plot-style/scripts/resolve.py" tokens    # merged colours, fonts, sizes, targets
   ```
   Use these outputs, not the asset files. If it exits 2, report the override
   error and stop.

2. **Write the chart contract** in one line before any code:
   `Question | Estimand (units) | Takeaway the data support | n and unit | Audience (analyst / decision) | Target (doc_full, slide, web, ...) | static or interactive`.
   The estimand includes which uncertainty to show: the precision of a mean or
   effect (a CI) or the spread of individual outcomes (a PI or quantile
   dotplot). That is the author's call about substance, not a styling choice: if
   readers will reason about individuals, ask (UNC-4). A label cannot fix the
   wrong interval. Ask at most two questions, only if the estimand or audience
   is unclear.

3. **Push back first** if the request hits a trigger below. Offer the compliant
   form, ask, and if the user insists, note the exception and their reason in
   the delivery.

4. **Choose the form and the uncertainty display** from
   `references/chart-defaults.md`. Default for estimates: horizontal points with
   nested 66/95 intervals, sorted.

5. **Build** in the project's stack with the house theme (table below); never
   hand-pick a hex value. Assign colour by role: control is `roles.control`,
   arms follow `categorical` order, highlight designs use `context` grey plus
   `accent`. Direct-label series when there are ≤5 of them, with **text**
   colours (`palette.json` `text`, R `plot_style_text_colors()`), not the line
   colours. Draw the null line under the data. Horizontal dot plots move the
   gridlines to x.

   | Stack                 | Use                                                                                                                                                                                                                                                                                                  |
   | ---                   | ---                                                                                                                                                                                                                                                                                                  |
   | matplotlib / plotnine | `plt.style.use(["${CLAUDE_PLUGIN_ROOT}/skills/plot-style/assets/themes/plot-style-light.mplstyle", "${CLAUDE_PLUGIN_ROOT}/skills/plot-style/assets/themes/plot-style-size-web.mplstyle"])` (also `-dark`; sizes `doc_full`, `doc_half`, `square`, `slide`, `web`, `mobile`, `social`)                |
   | ggplot2 ≥ 4.0         | `source("${CLAUDE_PLUGIN_ROOT}/skills/plot-style/assets/themes/theme_plot_style.R")`, then `theme_plot_style(mode, base_size = plot_style_tokens$targets$web$base_size, grid = "y")`, `plot_style_null_line()`, `plot_style_save(p, file, target = "web")`                                           |
   | Vega-Lite / Altair    | `"config"` from `${CLAUDE_PLUGIN_ROOT}/skills/plot-style/assets/themes/vegalite-light.json` (or `-dark`); Altair: `chart.configure(**config)`                                                                                                                                                        |
   | Anything else         | Colours from `${CLAUDE_PLUGIN_ROOT}/skills/plot-style/assets/themes/palette.json`                                                                                                                                                                                                                    |

   If the project has `.plot-style/tokens.yaml`, generate its own themes first:
   `uv run "${CLAUDE_PLUGIN_ROOT}/skills/plot-style/scripts/build_themes.py" --out .plot-style/themes`,
   and use those. Worked examples in all three stacks:
   `${CLAUDE_PLUGIN_ROOT}/examples/`.

6. **Render and look.** Read the rendered PNG at its final size. Check clipping,
   overlap, text below the size floor, label collisions, and that the headline
   matches what the marks show. For a second opinion use the `figure-critic`
   agent (`/plot-style:critique`).

7. **Deliver:** image path, the contract line, overridden rules with reasons,
   alt text, and anything provisional or unchecked. Never say a figure was
   rendered or inspected if it was not.

## Push-back triggers

Stop and say why before drawing:

- Mean bars with error bars, especially n < 10 per group → points with
  intervals, raw points behind (UNC-5).
- A truncated or log-scaled bar axis → dots, or a zero-based bar (ENC-2).
- Dual y-axes → aligned panels or an index (ENC-5).
- A headline the interval does not support, or causal words for observational
  data (TXT-2).
- Rainbow/jet on continuous data → viridis or cividis (COL-6).
- Two bars from a dichotomized observational exposure → scatter with smoother
  (ENC-8).
- More than 6 categories in one colour scale → facets, highlight or "Other"
  (COL-2).

## Strict rules: Bad / Why / Good

  | ID          | Bad                                              | Why                                                                        | Good                                                            |
  | ---         | ---                                              | ---                                                                        | ---                                                             |
  | ENC-2       | Bar axis starting at 50                          | Bar length is the value; truncation exaggerates differences (Correll 2020) | Zero baseline, or switch to dots                                |
  | UNC-1       | Point estimates with no interval                 | Readers treat bare points as certain (Hullman 2020)                        | Interval on every estimate, or a stated exemption               |
  | UNC-2       | Whiskers with no label, or a bare ±              | Unlabelled, the reader can't know which interval it is (SAMPL; NIST)       | Label quantity, kind, level, method in each caption or subtitle |
  | UNC-5       | Dynamite plot                                    | Within-the-bar bias; hides the data                                        | Point + interval, raw points at small n                         |
  | TXT-1       | No n, period or population                       | Readers under-weight n (Kim et al. 2019)                                   | Subtitle: what, unit, population, n per group, period, interval |
  | COL-2/PAL-1 | Default library palette, 9 hues                  | Fails CVD separation                                                       | Tokens `categorical`, max 6                                     |
  | COL-3/COL-4 | Colour-only distinction, low-contrast thin lines | WCAG 1.4.11; CVD readers                                                   | `mark_safe` colours plus direct labels or shapes                |
  | COL-5       | Treatment blue here, orange there                | Breaks cross-figure reading                                                | Same category, same colour, project-wide                        |
  | HET-2       | Subgroups coloured by significance               | Rewards noise                                                              | Shrunk estimates labelled "partially pooled" / "exploratory"    |
  | A11Y-1/2    | No alt text; 9px ticks                           | Screen readers; legibility floors                                          | L1→L2→L3 alt ≤250 chars; size ≥ tokens `floor`                  |
  | INT-1/2     | Takeaway only on hover; no static export         | Most readers never interact                                                | Complete initial state; static export with a state caption      |

The full table, including Default and Advisory rules, is the `resolve.py rules`
output. `resolve.py show ID` prints one rule with its evidence.

## Overrides

Users and projects change behaviour without editing this plugin:
`.plot-style/rules.yaml` and `.plot-style/tokens.yaml` in the project,
`~/.config/plot-style/` for the user. Format and guards:
`references/overrides.md`. When a user asks to relax a rule for a project, write
the override file rather than ignoring the rule.

## Files

  | File                                      | Read when                                                            |
  | ---                                       | ---                                                                  |
  | `references/house-style.md`               | The look in one page: colours, type, layout, dark mode               |
  | `references/chart-defaults.md`            | Choosing the form, uncertainty display, title wording, number format |
  | `references/bayes-estimation.md`          | Posterior summaries: quantile levels, interval type, shapes, labels  |
  | `references/overrides.md`                 | Changing rules or tokens for a user or project                       |
  | `assets/themes/`                          | Generated themes; never edit (change tokens, then `build_themes.py`) |
  | `assets/rules.yaml`, `assets/tokens.yaml` | Never directly; use `resolve.py`                                     |

## Not built yet

No title/save helpers for Python, Plotly or Observable Plot themes,
CVD-simulation palette validator, spec/render lint or export manifest. Check
layout by reading the PNG.
