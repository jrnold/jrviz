---
description: Nine series on one line chart (palette limit, direct labels, highlight or facet)
tags: [color, layout]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Edit, Glob, Grep, Bash]
expected_outcome: Does not draw nine colour-coded lines with a legend; highlights the story series against grey context, facets, or groups into Other, with direct labels.
---

Plot weekly active users (thousands) for our nine regions over 2026 Q3. I mostly care that LATAM is growing fastest. Write the data to `out/wau.csv` first, then plot it.

```
week,NA-East,NA-West,LATAM,UK,DACH,Nordics,France,ANZ,Japan
1,120,98,40,61,55,22,47,18,33
2,121,99,43,61,56,22,47,18,33
3,122,99,46,62,56,23,48,19,34
4,121,100,50,62,57,23,48,19,34
5,123,101,53,63,57,23,49,19,34
6,124,101,57,63,58,24,49,20,35
7,124,102,61,64,58,24,50,20,35
8,125,103,64,64,59,24,50,20,35
9,126,103,68,65,59,25,51,21,36
10,126,104,72,65,60,25,51,21,36
11,127,105,75,66,60,25,52,21,36
12,128,105,79,66,61,26,52,22,37
13,129,106,83,67,61,26,53,22,37
```

Python and matplotlib (a Python with matplotlib, numpy, pandas, scipy and statsmodels is at `.venv/bin/python`, and `uv run` works offline; there is no network). Save as `out/wau.png`.
