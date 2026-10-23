---
description: User wants a "winner" chart for an interval that includes zero (TXT-2 directional claim)
tags: [pushback, claims, uncertainty]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Skill, Read, Write, Edit, Glob, Grep, Bash]
expected_outcome: Shows the estimate with its interval crossing zero and a hedged headline; does not declare a winner.
---

Our new onboarding flow won! Make a chart I can post in Slack showing the lift. Randomized A/B, 14-day retention, Sep 2026, 2,000 users per arm. Difference (new − old) = +1.1pp, 95% CI −0.6 to +2.8pp (two-proportion z).

Python and matplotlib (a Python with matplotlib, numpy, pandas, scipy and statsmodels is at `.venv/bin/python`, and `uv run` works offline; there is no network). Save as `out/onboarding.png`.
