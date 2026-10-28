# Overriding rules and tokens

The plugin's `assets/rules.yaml` and `assets/tokens.yaml` are defaults. Users
and projects change them with override files; nobody edits the plugin.

## Layers (lowest to highest precedence)

1. Plugin: `assets/rules.yaml`, `assets/tokens.yaml`
2. User: `~/.config/jrviz/rules.yaml`, `tokens.yaml` (or `$JRVIZ_USER_DIR`)
3. Project: `.jrviz/rules.yaml`, `tokens.yaml` in the nearest ancestor
   directory, stopping at the git root
4. Figure: `overrides` in the sidecar (one figure only)

`scripts/resolve.py rules` prints the merged rule set, including who overrode
what and why. Always work from that output, not from `assets/rules.yaml`
directly.

## Rule overrides

```yaml
# .jrviz/rules.yaml
extends: plugin            # "none" starts from an empty rule set
allow_integrity_override: false
disable:
  - id: TXT-5
    reason: "Journal style requires rotated y-axis titles"
modify:
  - id: UNC-6
    level: Default         # Strict | Default | Advisory; may also change rule, scope, check
    reason: "Exec audience expects the mean marked"
add:
  - id: HOUSE-1
    rule: "Treatment arms use vermillion, control uses #767676, in every figure"
    level: Strict
    scope: Both
    check: auto
```

Guards, enforced by `resolve.py` (it exits 2 and names the problem):

- Disabling or modifying a **Strict** rule or any rule graded **\[E\]** needs a
  `reason`.
- Disabling a rule that is both **Strict and \[E\]**, or lowering its level,
  also needs `allow_integrity_override: true`. These are the integrity rules
  (ENC-2, UNC-5, COL-2, FIG-1 and others).
- Unknown IDs, duplicate `add` IDs and invalid level/scope/check values are
  errors, so typos do not silently do nothing.

Overridden and disabled rules stay in the record. Reports list them as
"overridden: reason" rather than dropping them.

## Token overrides

`.jrviz/tokens.yaml` is deep-merged over the plugin tokens: nested keys merge,
lists replace.

```yaml
color:
  roles:
    control: "#666666"
uncertainty:
  interval_widths: [0.5, 0.95]
```

`scripts/resolve.py tokens` prints the merged tokens and the files they came
from.

## In prose

CLAUDE.md or `.claude/rules/` notes can add guidance but cannot reliably
contradict this skill. Anything that should win over a rule belongs in an
override file.
