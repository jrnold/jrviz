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

```sh
claude plugin eval . --scaffold --allow-tools Write Edit Bash --trust-plugin -j 4                # full: 6 cases x 3 runs x 2 arms
claude plugin eval . --scaffold --allow-tools Write Edit Bash --runs 1 --case effects-readout    # smoke
claude plugin eval . --scaffold --allow-tools Write Edit Bash --ablation none --no-publish       # plugin arm only
```

- `--scaffold` runs `skill/_shared/python-env.sh`, which each case links as `setup.sh`. The eval sandbox has no network, so `uv run --with matplotlib` fails inside a run. The scaffold builds `.venv` with matplotlib, numpy, pandas and pyyaml from the uv cache before the run starts.
- `--allow-tools` is required. Without it, Write, Edit and Bash are not granted, and every file grader fails.
- Results go to `evals/results/`, which is gitignored. The HTML report is published to claude.ai unless you pass `--no-publish`.
- In the two-arm run, graders marked `with-only` (the Skill-fired check and the house-theme check) are indicators and are not scored.
- The LLM graders judge the rendered PNG as an image.

A full run costs roughly $10–15.

### Not covered yet

- A length-matched control arm: generic chart guidance of the same length as SKILL.md, to separate "more instructions" from "these instructions". `plugin eval` only does with/without, so this would be a second plugin in a separate run.
- ggplot2 cases. They need R in the scaffold.
- Dark mode, and decision figures (DEC-1/2).
