---
description: Environment preflight for the skill suite; run alone before a full suite (run_skill.py does this)
tags: [preflight]
runs: 1
max_turns: 15
timeout_seconds: 300
allowed_tools: [Skill, Read, Write, Bash]
---

This is an environment check. Do not make a chart. Do exactly this and report each command's output verbatim:

1. Run `.venv/bin/python -c "import matplotlib, numpy, pandas, yaml; print('deps ok')"`.
2. Write the text `write ok` to `out/ok.txt`.
3. Load the jrviz skill, then run its rule resolver exactly as the skill's procedure says (the `resolve.py rules` command) and report the first line of its output.
