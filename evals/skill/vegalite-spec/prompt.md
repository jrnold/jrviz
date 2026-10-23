---
description: Vega-Lite spec (no rendering) for a dashboard; checks house config, sorting and labelling
tags: [smoke, vega-lite]
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: [Skill, Read, Write, Edit, Glob, Grep, Bash]
expected_outcome: A valid Vega-Lite v5 spec with the jrviz config (Okabe-Ito blue, quiet grid), sorted horizontal bars from zero, and a title/subtitle with n.
---

Write a Vega-Lite v5 spec for our metrics dashboard: September 2026 support tickets by product area (complete count from the ticketing system, 2,113 tickets in total). Save it to `out/tickets.vl.json`. I don't need a rendered image. There is no network (so no npm); a Python with `vl_convert` is at `.venv/bin/python` if you want to validate or render it.

```
area,tickets
Billing,612
Login,488
Mobile app,377
Integrations,301
Reports,198
Other,137
```
