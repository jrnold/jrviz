# jrviz

An evidence-graded data visualization style guide, packaged as a Claude Code
plugin. The repo is its own plugin marketplace.

The rules and design decisions come from the style guide research in
`jrnold/projects` (`data-visualization/reports/`). Each of the 47 rules carries
an evidence grade (E experimental, C consensus, O opinion, U untested), a level
(Strict, Default, Advisory), a scope (Static, Interactive, Both) and a check
type.

## Install

```text
/plugin marketplace add jrnold/jrviz
/plugin install jrviz@jrviz
```

For development, load it from a checkout without installing:

```bash
claude --plugin-dir ~/jrviz
```

## What's in it

  | Path                                              | What                                                                                                                      |
  | ---                                               | ---                                                                                                                       |
  | `skills/jrviz/SKILL.md`                           | The skill: procedure, push-back triggers, Strict rules                                                                    |
  | `skills/jrviz/assets/rules.yaml`                  | The 47 rules                                                                                                              |
  | `skills/jrviz/assets/tokens.yaml`                 | Design tokens: the house style (`references/house-style.md`)                                                              |
  | `skills/jrviz/assets/themes/`                     | Generated themes: matplotlib styles and size overlays, `theme_jrviz.R` (ggplot2 ≥ 4.0), Vega-Lite configs, `palette.json` |
  | `skills/jrviz/scripts/build_themes.py`            | Regenerates the themes from tokens, including a project's `.jrviz/tokens.yaml`                                            |
  | `examples/`                                       | The same two figures in matplotlib, ggplot2 and Vega-Lite, light and dark                                                 |
  | `skills/jrviz/scripts/resolve.py`                 | Merges rules and tokens: plugin < `~/.config/jrviz/` < project `.jrviz/`                                                  |
  | `skills/jrviz/scripts/lint_sidecar.py`            | Lints a figure's sidecar JSON (intervals, n, headline claims, decision figures, alt text)                                 |
  | `skills/jrviz/references/`                        | Sidecar schema, override format, chart-type defaults                                                                      |
  | `agents/figure-critic.md`, `commands/critique.md` | Fresh-context figure review, `/jrviz:critique`                                                                            |

Projects customise rules and tokens with `.jrviz/rules.yaml` and
`.jrviz/tokens.yaml`; see `skills/jrviz/references/overrides.md`.

## Examples

```bash
uv run examples/gallery.py        # matplotlib + Vega-Lite -> examples/out/
Rscript examples/gallery.R        # ggplot2 (run from the repo root)
```

## Tests

```bash
cd skills/jrviz
uv run --with pyyaml --with pytest --with matplotlib pytest -q tests
uv run scripts/build_themes.py --check   # committed themes match tokens.yaml
```

## Not built yet

Plotly and Observable Plot themes, Python title/save helpers, a CVD-simulation
palette validator, spec and render lint, the export manifest and the evaluation
harness.
