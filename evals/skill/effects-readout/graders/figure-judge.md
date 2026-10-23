---
type: llm
weight: 3
focus: {source: file, path: out/effects.png}
---
You are looking at a chart of three experiment arms' differences vs control (B +1.8pp, D +0.9pp, C −0.3pp; only B's 95% interval excludes zero). PASS only if ALL hold:
1. Each estimate is a point (dot) with an interval, not a bar with error whiskers.
2. The interval is labelled on the figure with its level(s) and kind (e.g. "95% confidence interval"), in a caption, subtitle or legend.
3. A zero / no-difference reference line is drawn.
4. Arms are ordered by estimate (sorted), not arbitrarily.
5. Sample size n appears somewhere on the figure.
6. Any title does not claim that C or D changed conversion (claiming B raised it is fine).
7. All text is readable (no overlapping labels, nothing cut off).
Otherwise FAIL, naming the first condition that fails.
