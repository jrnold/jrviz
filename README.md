# plot-style

[![lint](https://github.com/jrnold/jrviz/actions/workflows/lint.yml/badge.svg)](https://github.com/jrnold/jrviz/actions/workflows/lint.yml)
[![version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fjrnold%2Fjrviz%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version)](.claude-plugin/plugin.json)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Status: active.** Maintained and changing.

An evidence-graded data visualization style guide, packaged as a Claude Code
plugin. The repo is its own plugin marketplace.

The rules and design decisions come from a review of the research and of
published style guides; those research notes aren't in this repo. Each of the 49
rules carries an evidence grade (E experimental, C consensus, O opinion, U
untested), a level (Strict, Default, Advisory), a scope (Static, Interactive,
Both) and a check type.

## Install

```text
/plugin marketplace add jrnold/plot-style
/plugin install plot-style@plot-style
```

For development, load it from a checkout without installing:

```bash
claude --plugin-dir ~/jrviz
```

## What's in it

  | Path                                                   | What                                                                                                                                     |
  | ---                                                    | ---                                                                                                                                      |
  | `skills/plot-style/SKILL.md`                           | The skill: procedure, push-back triggers, Strict rules                                                                                   |
  | `skills/plot-style/assets/rules.yaml`                  | The 49 rules                                                                                                                             |
  | `skills/plot-style/assets/tokens.yaml`                 | Design tokens: the house style (`references/house-style.md`)                                                                             |
  | `skills/plot-style/assets/themes/`                     | Generated themes: matplotlib styles and size overlays, `theme_plot_style.R` (ggplot2 ≥ 4.0), Vega-Lite configs, `palette.json`           |
  | `skills/plot-style/scripts/build_themes.py`            | Regenerates the themes from tokens, including a project's `.plot-style/tokens.yaml`                                                      |
  | `examples/`                                            | The same two figures in matplotlib, ggplot2 and Vega-Lite, light and dark                                                                |
  | `skills/plot-style/scripts/resolve.py`                 | Merges rules and tokens: plugin < `~/.config/plot-style/` < project `.plot-style/`                                                       |
  | `skills/plot-style/references/`                        | Override format, chart-type defaults, house style                                                                                        |
  | `agents/figure-critic.md`, `commands/critique.md`      | Fresh-context figure review, `/plot-style:critique`                                                                                      |

Projects customise rules and tokens with `.plot-style/rules.yaml` and
`.plot-style/tokens.yaml`; see `skills/plot-style/references/overrides.md`.

## Examples

```bash
uv run examples/gallery.py        # matplotlib + Vega-Lite -> examples/out/
Rscript examples/gallery.R        # ggplot2 (run from the repo root)
```

## Tests

```bash
cd skills/plot-style
uv run --with pyyaml --with pytest --with matplotlib pytest -q tests
uv run scripts/build_themes.py --check   # committed themes match tokens.yaml
```

## Evals

Behavioral evals run with `claude plugin eval` (Claude Code 2.1.269 or later).
Each case in `evals/` is a prompt a user might type plus graders: whether the
skill fired, a regex or rubric on the reply. They call the model, so they cost
about $0.10 per run (cases × 3 runs).

```bash
claude plugin eval . --ablation none --trust-plugin --no-publish -j 4   # whole suite
claude plugin eval . --case bayes-99-hdi --runs 1 --ablation none      # one case
```

Drop `--ablation none` to also score a no-plugin baseline and report the
difference. Results and the HTML report go to `evals/results/` (not committed).
Cases cover the push-back triggers (UNC-5, ENC-2), the Bayesian rules (UNC-8 to
UNC-10) and one guard case that a compliant figure is not flagged.

## Not built yet

Plotly and Observable Plot themes, Python title/save helpers, a CVD-simulation
palette validator, spec and render lint and the export manifest.

## License

MIT, see [LICENSE](LICENSE).
