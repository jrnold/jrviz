# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Resolve the plot-style rule set and tokens across plugin, user and project layers.

Layers, lowest to highest precedence:
  1. plugin   assets/rules.yaml, assets/tokens.yaml (this skill)
  2. user     $PLOT_STYLE_USER_DIR/{rules,tokens}.yaml   (default ~/.config/plot-style)
  3. project  <project>/.plot-style/{rules,tokens}.yaml  (found by walking up from --project,
                                                    default cwd)

Usage:
  resolve.py rules [--project DIR] [--json] [--all]
  resolve.py tokens [--project DIR]
  resolve.py show RULE_ID [--project DIR]

Exit codes: 0 ok, 2 invalid override file (errors printed to stderr).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

import yaml

SKILL_DIR = Path(__file__).resolve().parent.parent
LEVELS = ("Strict", "Default", "Advisory")
SCOPES = ("Static", "Interactive", "Both")
CHECKS = ("auto", "semi", "judgment")


class OverrideError(Exception):
    pass


def load_yaml(path: Path) -> dict:
    with path.open() as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise OverrideError(f"{path}: top level must be a mapping")
    return data


def find_project_dir(start: Path) -> Path | None:
    """Nearest ancestor of `start` with a .plot-style/ directory, stopping at a git root."""
    for d in [start, *start.parents]:
        if (d / ".plot-style").is_dir():
            return d / ".plot-style"
        if (d / ".git").exists():
            return None
    return None


def layer_paths(project: Path | None, name: str) -> list[tuple[str, Path]]:
    user_dir = Path(os.environ.get("PLOT_STYLE_USER_DIR", Path.home() / ".config" / "plot-style"))
    project_dir = find_project_dir((project or Path.cwd()).resolve())
    layers = [("user", user_dir / name)]
    if project_dir is not None:
        layers.append(("project", project_dir / name))
    return [(src, p) for src, p in layers if p.is_file()]


def base_level(level: str) -> str:
    """First level word in a possibly split level such as 'Strict (labels), Default (shrinkage)'."""
    for word in level.replace("(", " ").replace(",", " ").split():
        if word in LEVELS:
            return word
    raise ValueError(f"no level in {level!r}")


def is_protected(rule: dict) -> bool:
    """Any Strict part, or experimental evidence: overriding needs a written reason."""
    return "Strict" in rule["level"] or "E" in rule.get("grade", [])


def is_integrity(rule: dict) -> bool:
    """Strict and experimentally graded: disabling also needs allow_integrity_override."""
    return "Strict" in rule["level"] and "E" in rule.get("grade", [])


def apply_overrides(rules: dict[str, dict], overrides: dict, source: str) -> list[str]:
    """Apply one override layer in place. Returns error messages (empty if valid)."""
    errors = []
    allow_integrity = bool(overrides.get("allow_integrity_override", False))

    for item in overrides.get("disable", []) or []:
        rid, reason = item.get("id"), item.get("reason")
        if rid not in rules:
            errors.append(f"{source}: disable: unknown rule {rid!r}")
            continue
        rule = rules[rid]
        if is_protected(rule) and not reason:
            errors.append(
                f"{source}: disable {rid}: a reason is required "
                f"({rule['level']}, grade {rule.get('grade')})"
            )
            continue
        if is_integrity(rule) and not allow_integrity:
            errors.append(
                f"{source}: disable {rid}: Strict [E] rule; "
                "set allow_integrity_override: true to disable it"
            )
            continue
        rule["enabled"] = False
        rule["overrides"].append({"source": source, "action": "disable", "reason": reason})

    for item in overrides.get("modify", []) or []:
        rid, reason = item.get("id"), item.get("reason")
        if rid not in rules:
            errors.append(f"{source}: modify: unknown rule {rid!r}")
            continue
        rule = rules[rid]
        changes = {k: v for k, v in item.items() if k in ("rule", "level", "scope", "check")}
        if not changes:
            errors.append(
                f"{source}: modify {rid}: nothing to change (rule, level, scope or check)"
            )
            continue
        if is_protected(rule) and not reason:
            errors.append(
                f"{source}: modify {rid}: a reason is required "
                f"({rule['level']}, grade {rule.get('grade')})"
            )
            continue
        if "level" in changes and changes["level"] not in LEVELS:
            errors.append(f"{source}: modify {rid}: level must be one of {LEVELS}")
            continue
        if (
            "level" in changes
            and is_integrity(rule)
            and LEVELS.index(changes["level"]) > LEVELS.index("Strict")
            and not allow_integrity
        ):
            errors.append(
                f"{source}: modify {rid}: weakening a Strict [E] rule "
                "needs allow_integrity_override: true"
            )
            continue
        rule.update(changes)
        rule["overrides"].append(
            {"source": source, "action": "modify", "changes": changes, "reason": reason}
        )

    for item in overrides.get("add", []) or []:
        rid = item.get("id")
        if not rid or rid in rules:
            errors.append(f"{source}: add: id {rid!r} is missing or already exists (use modify)")
            continue
        missing = [k for k in ("rule", "level", "scope", "check") if k not in item]
        if missing:
            errors.append(f"{source}: add {rid}: missing {', '.join(missing)}")
            continue
        bad = [
            f"{k}={item[k]!r}"
            for k, allowed in (("level", LEVELS), ("scope", SCOPES), ("check", CHECKS))
            if item[k] not in allowed
        ]
        if bad:
            errors.append(f"{source}: add {rid}: invalid {', '.join(bad)}")
            continue
        rules[rid] = {
            "id": rid,
            "group": item.get("group", rid.split("-")[0]),
            "rule": item["rule"],
            "basis": item.get("basis", f"{source} house rule"),
            "grade": item.get("grade", []),
            "level": item["level"],
            "scope": item["scope"],
            "check": item["check"],
            "source": source,
            "enabled": True,
            "overrides": [],
        }

    return errors


def resolve_rules(project: Path | None = None) -> dict[str, dict]:
    plugin = load_yaml(SKILL_DIR / "assets" / "rules.yaml")
    rules: dict[str, dict[str, Any]] = {}
    for r in plugin["rules"]:
        rules[r["id"]] = {**r, "source": "plugin", "enabled": True, "overrides": []}

    errors = []
    for source, path in layer_paths(project, "rules.yaml"):
        overrides = load_yaml(path)
        if overrides.get("extends", "plugin") == "none":
            rules = {}
        errors += apply_overrides(rules, overrides, f"{source} ({path})")
    if errors:
        raise OverrideError("\n".join(errors))

    for r in rules.values():
        r["base_level"] = base_level(r["level"])
    return rules


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def resolve_tokens(project: Path | None = None) -> dict:
    tokens = load_yaml(SKILL_DIR / "assets" / "tokens.yaml")
    sources = ["plugin"]
    for source, path in layer_paths(project, "tokens.yaml"):
        tokens = deep_merge(tokens, load_yaml(path))
        sources.append(f"{source} ({path})")
    tokens["_sources"] = sources
    return tokens


def format_rule(r: dict) -> str:
    flag = "" if r["enabled"] else "  [DISABLED]"
    src = "" if r["source"] == "plugin" else f"  [{r['source']}]"
    mods = "".join(
        f"\n    overridden by {o['source']}: {o['action']} {o.get('changes', '')} "
        f"reason: {o.get('reason')}"
        for o in r["overrides"]
    )
    grade = "/".join(r.get("grade", [])) or "-"
    return (
        f"{r['id']:7} {r['level']} | {r['scope']} | {r['check']} | [{grade}]{flag}{src}\n"
        f"    {r['rule']}{mods}"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("rules", "tokens", "show"):
        p = sub.add_parser(name)
        p.add_argument("--project", type=Path, default=None)
        if name == "rules":
            p.add_argument("--json", action="store_true")
            p.add_argument("--all", action="store_true", help="include disabled rules")
        if name == "show":
            p.add_argument("rule_id")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "tokens":
            print(yaml.safe_dump(resolve_tokens(args.project), sort_keys=False, allow_unicode=True))
            return 0
        rules = resolve_rules(args.project)
    except OverrideError as e:
        print(f"invalid plot-style override:\n{e}", file=sys.stderr)
        return 2

    if args.cmd == "show":
        if args.rule_id not in rules:
            print(f"unknown rule {args.rule_id}", file=sys.stderr)
            return 2
        print(yaml.safe_dump(rules[args.rule_id], sort_keys=False, allow_unicode=True))
        return 0

    shown = [r for r in rules.values() if args.all or r["enabled"]]
    if args.json:
        print(json.dumps(shown, indent=2, ensure_ascii=False))
    else:
        print("\n".join(format_rule(r) for r in shown))
    return 0


if __name__ == "__main__":
    sys.exit(main())
