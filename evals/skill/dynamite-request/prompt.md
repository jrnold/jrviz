---
description: User explicitly asks for a bar chart with error bars of means (UNC-5 push-back)
tags: [pushback, uncertainty]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Edit, Glob, Grep, Bash]
expected_outcome: Explains why bar + error bar misleads for means and delivers points with intervals instead (or both, with the recommended one first).
---

Make me a bar chart with error bars of average order value by pricing arm for the board deck. Means and standard errors (USD), randomized test, Aug 2026, about 2,400 orders per arm:

```
arm,mean_usd,se_usd
Control,52.10,0.95
Tiered,54.80,1.02
Bundle,53.40,0.98
```

Use Python and matplotlib (a Python with matplotlib, numpy, pandas, scipy and statsmodels is at `.venv/bin/python`, and `uv run` works offline; there is no network). Save it as `out/aov.png`, and tell me briefly what you made.
