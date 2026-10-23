# /// script
# requires-python = ">=3.11"
# ///
"""Run the skill suite with a preflight, infra-error accounting and run metadata.

Usage (from the repo root):
  uv run evals/skill/run_skill.py                      # preflight, then the full suite (3 runs x 2 arms)
  uv run evals/skill/run_skill.py --runs 1 -j 3        # cheaper baseline
  uv run evals/skill/run_skill.py --case effects-readout --model claude-sonnet-5-5
  uv run evals/skill/run_skill.py --report evals/skill/results/<run>   # re-report a saved run

Steps:
1. Preflight (evals/preflight): one run of the `sandbox` case. Its graders (deps, write,
   skill-loads, skill-scripts: the skill's own `uv run` scripts work offline) must all
   pass or nothing else runs.
2. The suite: `claude plugin eval` with --scaffold and Write/Edit/Bash granted; extra
   arguments pass through. Raw results go to evals/skill/results/<timestamp>/.
3. Report: a run is an infra error if the CLI recorded an error for it or its infra-ok
   grader failed (sandbox denial or missing dependency in the trace). Infra runs are
   dropped, and the infra-ok grader is left out of the adjusted scores, so they measure
   only the quality graders. Δ over all runs is printed too: if one arm hits denials more
   often, dropping its runs biases Δ, so read both. Infra rows quote the trace text that
   matched (runs use --keep-temp; the kept directories are deleted after scanning).
meta.json records the plugin commit, Claude Code version, model and arguments.
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ["claude", "plugin", "eval", str(ROOT), "--scaffold", "--allow-tools", "Write", "Edit", "Bash",
        "--trust-plugin", "--no-publish"]
INFRA_GRADER = "infra-ok"
INFRA_PATTERN = re.compile(re.search(r"^pattern: '(.*)'$", (HERE / "effects-readout" / "graders" / f"{INFRA_GRADER}.md")
                                     .read_text(), re.M).group(1))  # one source of truth: the grader
PREFLIGHT_REQUIRED = {"deps", "write", "skill-loads", "skill-scripts"}


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def eval_json(args: list[str], out: Path) -> dict:
    subprocess.run(BASE + args + ["--output-dir", str(out), "--json", str(out / "result.json")], check=False)
    path = out / "result.json"
    if not path.exists():
        raise SystemExit(f"plugin eval wrote no result ({path}); see its output above")
    return json.loads(path.read_text())


def preflight(out: Path, model: str | None) -> bool:
    args = ["--eval-dir", "evals/preflight", "--ablation", "none", "--runs", "1"] + (["--model", model] if model else [])
    result = eval_json(args, out / "preflight")
    run = result["cases"][0]["arms"]["with"][0]
    passed = {g["name"]: g["passed"] for g in run["graders"]}
    failed = sorted(n for n in PREFLIGHT_REQUIRED if not passed.get(n))
    if run.get("error") or failed:
        print(f"\npreflight FAILED: {run.get('error') or 'graders ' + ', '.join(failed)}; suite not run", file=sys.stderr)
        return False
    return True


def run_score(run: dict) -> float | None:
    """Weighted pass rate over scored graders, excluding the infra grader."""
    graders = [g for g in run.get("graders", []) if g.get("scored", True) and g["name"] != INFRA_GRADER]
    total = sum(g.get("weight", 1) for g in graders)
    return sum(g.get("weight", 1) for g in graders if g["passed"]) / total if total else None


def is_infra(run: dict) -> str | None:
    if run.get("error"):
        return str(run["error"])[:200]
    for g in run.get("graders", []):
        if g["name"] == INFRA_GRADER and not g["passed"]:
            return f"trace: {run.get('infraEvidence') or 'sandbox denial or missing dependency (trace not kept)'}"
    return None


def collect_evidence(result: dict) -> None:
    """Quote the trace text that tripped the infra grader, then delete the kept run directories.

    plugin eval deletes traces unless --keep-temp, and its grader verdict does not say what
    matched; the snippet is what tells a harness failure from a model mistake (e.g. the agent
    running a bare python3 instead of .venv/bin/python).
    """
    for case in result["cases"]:
        for runs in case["arms"].values():
            for r in runs:
                trace = Path(r.get("tracePath") or "/nonexistent")
                if trace.exists():
                    text = trace.read_text(errors="replace")
                    if m := INFRA_PATTERN.search(text):
                        r["infraEvidence"] = text[max(0, m.start() - 160):m.end() + 80].replace("\\n", " ")
                run_dir = trace.parents[1] if trace.exists() else None
                if run_dir and run_dir.name.startswith("e-") and run_dir.parent.resolve() == Path("/private/tmp"):
                    subprocess.run(["chmod", "-R", "u+rwx", str(run_dir)], capture_output=True)
                    shutil.rmtree(run_dir, ignore_errors=True)


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def report(result: dict) -> dict:
    rows, infra = [], []
    for case in result["cases"]:
        row = {"case": case["name"], "builtin": case.get("aggregates", {})}
        for arm, runs in case["arms"].items():
            kept, every = [], []
            for i, r in enumerate(runs):
                why = is_infra(r)
                s = None if r.get("error") else run_score(r)
                if s is not None:
                    every.append(s)
                if why:
                    infra.append({"case": case["name"], "arm": arm, "run": i, "why": why, "score": s})
                elif s is not None:
                    kept.append(s)
            row[arm], row[f"{arm}_all"] = mean(kept), mean(every)
            row[f"{arm}_n"] = len(kept)
        if row.get("with") is not None and row.get("without") is not None:
            row["delta"] = row["with"] - row["without"]
        if row.get("with_all") is not None and row.get("without_all") is not None:
            row["delta_all"] = row["with_all"] - row["without_all"]
        rows.append(row)
    deltas = [r["delta"] for r in rows if "delta" in r]
    return {"cases": rows, "infra_errors": infra, "mean_delta": mean(deltas),
            "mean_delta_all": mean([r["delta_all"] for r in rows if "delta_all" in r]),
            "cost_usd": result.get("costUsd"), "claude_version": result.get("claudeVersion")}


def fmt(x: float | None) -> str:
    return "  -  " if x is None else f"{x:5.2f}"


def print_report(rep: dict) -> None:
    sign = lambda x: "" if x is None else f"{x:+.2f}"  # noqa: E731
    print(f"\n{'case':22} {'with':>5} {'w/out':>5} {'Δ':>6}   kept (w/wo)   Δ all runs   built-in Δ")
    for r in rep["cases"]:
        print(f"{r['case']:22} {fmt(r.get('with'))} {fmt(r.get('without'))} {sign(r.get('delta')):>6}"
              f"   {r.get('with_n', 0)}/{r.get('without_n', 0):<9}   {sign(r.get('delta_all')):>10}"
              f"   {sign(r['builtin'].get('delta')):>10}")
    print(f"\nmean Δ: infra runs excluded {sign(rep['mean_delta']) or '-'}, all runs {sign(rep['mean_delta_all']) or '-'}"
          f"   infra errors {len(rep['infra_errors'])}   cost ${rep['cost_usd']:.2f}")
    for e in rep["infra_errors"]:
        print(f"  INFRA {e['case']} [{e['arm']}] #{e['run']} (score {fmt(e['score']).strip()}): {e['why'][:300]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=None, help="pin the model under test (recommended for comparisons)")
    ap.add_argument("--no-preflight", action="store_true")
    ap.add_argument("--report", type=Path, default=None, help="re-report a saved results directory")
    args, passthrough = ap.parse_known_args(argv)

    if args.report:
        print_report(report(json.loads((args.report / "result.json").read_text())))
        return 0

    out = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    meta = {
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "args": passthrough + (["--model", args.model] if args.model else []),
        "model": args.model or "default (not pinned)",
        "plugin_version": plugin.get("version"),
        "plugin_commit": _git("rev-parse", "HEAD"),
        "plugin_dirty": bool(_git("status", "--porcelain", "--", "skills", "agents", "commands", ".claude-plugin",
                                  "evals/skill", "evals/preflight")),
        "claude_cli": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip(),
        "platform": platform.platform(),
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    if not args.no_preflight and not preflight(out, args.model):
        return 2
    result = eval_json(passthrough + ["--keep-temp"] + (["--model", args.model] if args.model else []), out)
    collect_evidence(result)
    (out / "result.json").write_text(json.dumps(result, indent=2))
    rep = report(result)
    meta["claude_version"] = result.get("claudeVersion")
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    (out / "report.json").write_text(json.dumps({"meta": meta, **rep}, indent=2))
    print_report(rep)
    print(f"plugin {meta['plugin_commit'][:8]}{' (dirty)' if meta['plugin_dirty'] else ''}  model {meta['model']}"
          f"  results {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
