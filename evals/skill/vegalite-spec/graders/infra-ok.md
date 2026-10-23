---
type: regex
pattern: 'sandbox_violations|deny (network|file)-|ModuleNotFoundError|command not found: (uv|python)'
target: trace
match: not_contains
arm: both
---
Harness check, not a quality check: the run hit no sandbox denial or missing dependency.
run_skill.py treats a failure here as an infra error and drops the run from the adjusted scores.
