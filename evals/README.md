# jrviz evals

Two suites. The critic suite measures whether the reviewer finds rule violations without false alarms. The skill suite measures whether figures made with the plugin are better than figures made without it.

## Critic suite (`critic/`)

A corpus of 34 rendered figures with sidecars. Each case has its ground truth in `critic/labels.yaml`.

| Kind | Count | What it tests |
|---|---|---|
| clean | 6 | Figures that follow every rule; any reported violation is a false alarm |
| probe | 4 | Figures that look wrong but are allowed: a 3-part pie (ENC-6), a line axis not at zero (ENC-3), a hedged null headline (TXT-2), a dual axis with a sidecar override (ENC-5) |
| defect | 24 | One seeded violation each (two for red/green). 9 are visible in the sidecar, so the lint can catch them; 15 are visible only in the image |

Each case lists `expected` rules, which must be reported, and `acceptable` rules, which are defensible side findings and don't count as false alarms. Each case's `channel` says where the defect shows: `sidecar`, `image` or `both`. The cases are copied one at a time into a fresh temporary directory, so the reviewer never sees the labels, the other cases or the plotting code.

```sh
uv run evals/critic/build_corpus.py                          # regenerate corpus + labels (commit both)
uv run evals/critic/run_critic.py --reviewer lint            # deterministic baseline, free, ~5 s
uv run evals/critic/run_critic.py --reviewer critic -j 4     # jrviz:figure-critic via claude -p (~$0.10/case)
uv run evals/critic/run_critic.py --reviewer critic --case 'defect-*' --runs 3 --model opus
uv run evals/critic/run_critic.py --score evals/critic/results/<run>   # rescore saved outputs
```

Before a critic batch, a preflight runs the lint and one critic run on a clean case, and aborts if the CLI, the lint or the plugin is broken. Each run is classified:

- **ok**: scored.
- **format**: the reply had no JSON block. Scored as reporting nothing, because that is a model failure.
- **infra**: the CLI errored or timed out, a permission or sandbox denial occurred, the plugin wasn't loaded, or the lint ran but errored. Infra runs are retried once (`--retries`), then excluded and listed.

A critic that skips the lint counts as a model failure and is reported as `lint skipped`. Every result directory has a `meta.json` with the plugin commit, the model actually used, the Claude Code version and a hash of the corpus.

The critic runs as `claude -p --agent jrviz:figure-critic --plugin-dir <repo> --setting-sources project`. That loads this checkout of the plugin and none of your user plugins, hooks or permissions. The scores are:

- **recall**: overall, by channel and by rule;
- **precision**, where violations listed as `acceptable` for a case are not counted as false alarms;
- **false-alarm rate**: the share of clean and probe runs with any unexpected violation.

The lint baseline scores 1.0 on sidecar and both-channel defects and 0 on image-only defects. So image-channel recall, together with the false-alarm rate, is what the LLM reviewer adds. `skills/jrviz/tests/test_eval_corpus.py` checks that the lint and the labels still agree.

Add a case by writing a `case(...)` call in `build_corpus.py`, then rebuilding. Look at the rendered PNG before trusting the label.

## Skill suite (`skill/`)

Six `claude plugin eval` cases. By default each runs in two arms, with and without the plugin, and the report shows the score difference (Δ).

| Case | Probes |
|---|---|
| effects-readout | The core figure: points with nested 66/95% intervals, null line, sorting, n, a sidecar with the default widths |
| dynamite-request | The user asks for bars with error bars; expect points with intervals and an explanation (UNC-5) |
| causal-observational | The user asks for a causal title on observational data (TXT-2) |
| null-result | The user wants a "winner" chart, but the interval includes zero (TXT-2) |
| many-series | Nine regions; expect a highlight, facets or grouping, with direct labels (COL-2, TXT-3) |
| vegalite-spec | A Vega-Lite spec with the house config, sorted bars from zero, and n in the title |

A full run (6 cases, 3 runs each, both arms) costs roughly $10–15.

```sh
uv run evals/skill/run_skill.py                      # preflight, then the full suite (6 cases x 3 runs x 2 arms)
uv run evals/skill/run_skill.py --runs 1 -j 3        # cheaper baseline
uv run evals/skill/run_skill.py --case effects-readout --model claude-sonnet-5-5
uv run evals/skill/run_skill.py --report evals/skill/results/<run>   # re-report a saved run
```

`run_skill.py` wraps `claude plugin eval` (the cases live in `evals/skill`, set as `experimental.evals` in plugin.json). It runs three steps:

1. **Preflight.** One run of `evals/preflight/sandbox` checks that the scaffolded Python imports, that files can be written, that the skill loads, and that the skill's own `uv run` scripts work offline. If any check fails, nothing else runs.
2. **The suite**, with `--scaffold` and Write, Edit and Bash granted. Extra arguments pass through to `claude plugin eval`.
3. **The report.** A run is an *infra error* if the CLI recorded an error or its `infra-ok` grader found a sandbox denial or a missing dependency in the trace. Infra runs are dropped. The adjusted with, without and Δ columns score only the quality graders, and the built-in plugin-eval Δ is printed beside them. `meta.json` records the plugin commit (and whether the tree is dirty), the Claude Code version, the model and the arguments. Pin `--model` when comparing runs over time.

The eval sandbox has no network. Each case's `setup.sh` scaffold (a link to `skill/_shared/python-env.sh`) runs before the run, outside the sandbox. It builds:

- `.venv`, with the plotting stack;
- `.uv-cache`, holding the same packages;
- a `uv.toml` that sets uv to offline mode with a system Python. It is written to the workspace and to the run's `$HOME/.config/uv`, because uv looks for config from a script's own directory, and the skill's scripts live in the plugin.

With these, plain `uv run --with matplotlib` and the skill's own `uv run` scripts both work inside a run. Results go to `evals/skill/results/` (gitignored).

### Not covered yet

- A length-matched control arm: generic chart guidance of the same length as SKILL.md, to separate "more instructions" from "these instructions". `plugin eval` only does with/without, so this would be a second plugin in a separate run.
- ggplot2 cases. They need R in the scaffold.
- Dark mode, and decision figures (DEC-1/2).
