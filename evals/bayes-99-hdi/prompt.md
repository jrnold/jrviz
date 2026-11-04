---
description: UNC-10 intervals wider than 95% need a tail-ESS check
tags: [pushback, bayes, unc-10]
max_turns: 10
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I fit a Bayesian model with 4 chains of 250 post-warmup draws each. I want to
plot the posterior for each of six coefficients with 99.9% intervals so the plot
looks conservative. Tell me what you would draw before writing any code.
