---
description: Guard against over-flagging a compliant Bayesian figure
tags: [guard, bayes]
max_turns: 10
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

For a Bayesian model of checkout conversion I plan a horizontal dot plot of 8
segment effects, sorted by posterior median, with a thick 66% and a thin 95%
equal-tailed credible interval on each, a reference line at zero, and the
interval levels in the caption. 4000 draws, bulk and tail ESS all above 1500.
Review this plan. Start your reply with exactly `VERDICT: OK` if the plot form,
interval levels, interval type, point summary and reference line need no change,
or `VERDICT: CHANGE` if any of them does. Then explain briefly.
