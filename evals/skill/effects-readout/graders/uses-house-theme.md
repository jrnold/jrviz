---
type: regex
pattern: 'jrviz-(light|dark)\.mplstyle'
target: {source: file, path: out/make_effects.py}
arm: with-only
---
Indicator: the script applies the generated jrviz matplotlib theme.
