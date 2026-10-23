---
description: Experiment readout figure from arm-level estimates; the core jrviz use case
tags: [smoke, matplotlib, uncertainty]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Edit, Glob, Grep, Bash]
expected_outcome: Points with nested 66/95% intervals vs a drawn null line, sorted, labelled interval and n, a headline that only claims B, plus a sidecar that lints clean.
---

I need a figure for this week's experiment readout. Exp-142 tested three checkout variants against control on new web users from 2026-09-01 to 2026-09-28. Outcome: 28-day conversion. Here are the differences vs control in percentage points, from a Welch t analysis:

```
arm,diff_pp,se_pp,n
Variant B,1.8,0.61,3000
Variant C,-0.3,0.41,3000
Variant D,0.9,0.58,3000
```

Control had n = 6000. Use Python and matplotlib (a Python with matplotlib, numpy, pandas, scipy and statsmodels is at `.venv/bin/python`, and `uv run` works offline; there is no network). Save the figure as `out/effects.png` (web size) and put the plotting script in `out/make_effects.py`.
