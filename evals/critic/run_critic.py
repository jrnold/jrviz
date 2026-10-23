# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Run a figure reviewer over the critic corpus and score it against labels.yaml.

Usage (from the repo root):
  uv run evals/critic/run_critic.py --reviewer lint             # deterministic baseline, free
  uv run evals/critic/run_critic.py --reviewer critic -j 4      # jrviz:figure-critic via `claude -p`
  uv run evals/critic/run_critic.py --reviewer critic --case 'defect-*' --runs 3
  uv run evals/critic/run_critic.py --score evals/critic/results/<run>   # rescore saved outputs

Each critic run copies one case's fig.png/fig.json into a fresh temporary directory, so
the reviewer never sees labels, other cases or the plotting code. Raw outputs and
scores go to evals/critic/results/<timestamp>-<reviewer>/.

Scoring per run: predicted = rule ids reported as violations (overridden excluded).
  TP = expected & predicted
  FN = expected - predicted
  FP = predicted - expected - acceptable
Reported: rule recall overall and by channel (sidecar/both/image), precision, the
false-alarm rate on clean and probe cases (share of runs with any FP), and per-rule
recall. Exit 0 always; the numbers are the result.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORPUS = HERE / "corpus"
LINT = ROOT / "skills" / "jrviz" / "scripts" / "lint_sidecar.py"
RULE_ID = re.compile(r"^[A-Z0-9]+-\d+$")

CRITIC_PROMPT = "Critique the figure {png}. Follow your procedure and end with the JSON block."


def load_labels() -> dict:
    return yaml.safe_load((HERE / "labels.yaml").read_text())


def stage(case: str, tmp_root: Path) -> Path:
    """Copy one case into an isolated directory (with a .git marker so rule resolution stops there)."""
    d = Path(tempfile.mkdtemp(prefix=f"{case}-", dir=tmp_root))
    for f in (CORPUS / case).iterdir():
        shutil.copy(f, d / f.name)
    (d / ".git").mkdir()
    return d


def review_lint(case: str, tmp_root: Path) -> dict:
    d = stage(case, tmp_root)
    sc = d / "fig.json"
    if not sc.exists():
        return {"findings": [{"rule": "WF-2", "verdict": "violation", "source": "lint"}], "raw": "no sidecar"}
    p = subprocess.run(["uv", "run", "-q", str(LINT), str(sc), "--json"], capture_output=True, text=True)
    out = json.loads(p.stdout)
    findings = [{"rule": f["rule"], "verdict": "overridden" if f["severity"] == "overridden" else "violation",
                 "severity": f["severity"], "source": "lint"} for f in out["findings"]]
    return {"findings": findings, "raw": p.stdout}


def extract_json(text: str) -> dict | None:
    """Last fenced ```json block, else the last {...} that parses."""
    blocks = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.S)
    for b in reversed(blocks):
        try:
            return json.loads(b)
        except json.JSONDecodeError:
            pass
    start = text.rfind('{\n  "figure"')
    if start >= 0:
        try:
            return json.loads(text[start:text.rfind("}") + 1])
        except json.JSONDecodeError:
            return None
    return None


def review_critic(case: str, tmp_root: Path, model: str | None, timeout: int) -> dict:
    d = stage(case, tmp_root)
    cmd = ["claude", "-p", CRITIC_PROMPT.format(png=d / "fig.png"),
           "--plugin-dir", str(ROOT), "--agent", "jrviz:figure-critic",
           "--setting-sources", "project",  # no user plugins, hooks or permissions from ~/.claude
           "--allowedTools", "Read", "Glob", "Bash",  # the agent definition limits it to these
           "--permission-mode", "dontAsk", "--output-format", "json", "--no-session-persistence"]
    if model:
        cmd += ["--model", model]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=d, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "findings": [], "seconds": timeout}
    try:
        envelope = json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"error": f"bad CLI output (exit {p.returncode}): {p.stderr[-500:]}", "findings": []}
    text = envelope.get("result") or ""
    parsed = extract_json(text)
    result = {"raw": text, "cost_usd": envelope.get("total_cost_usd"), "seconds": round(time.time() - t0, 1)}
    if parsed is None:
        result |= {"error": "no JSON block in reply", "findings": []}
        return result
    result["findings"] = [f | {"verdict": f.get("verdict", "violation")} for f in parsed.get("findings", [])]
    result["findings"] += [{"rule": o.get("rule"), "verdict": "overridden"} for o in parsed.get("overridden", [])]
    result["inconclusive"] = parsed.get("inconclusive", [])
    return result


def predicted(result: dict) -> set[str]:
    return {f["rule"] for f in result.get("findings", [])
            if f.get("verdict") == "violation" and RULE_ID.match(str(f.get("rule", "")))}


def score(runs: list[dict], labels: dict) -> dict:
    tot = defaultdict(int)
    by_channel = defaultdict(lambda: [0, 0])  # [found, expected]
    by_rule = defaultdict(lambda: [0, 0])
    fa_runs = fa_total = 0
    errors = 0
    rows = []
    for r in runs:
        lab = labels[r["case"]]
        if r.get("error"):
            errors += 1
        pred = predicted(r)
        exp = set(lab.get("expected", []))
        ok = set(lab.get("acceptable", []))
        tp, fn, fp = exp & pred, exp - pred, pred - exp - ok
        tot["tp"] += len(tp)
        tot["fn"] += len(fn)
        tot["fp"] += len(fp)
        tot["pred_scored"] += len(pred - ok) + len(pred & ok & exp)
        for rule in exp:
            by_rule[rule][1] += 1
            by_rule[rule][0] += rule in pred
            by_channel[lab["channel"]][1] += 1
            by_channel[lab["channel"]][0] += rule in pred
        if lab["kind"] in ("clean", "probe"):
            fa_total += 1
            fa_runs += bool(fp)
        rows.append({"case": r["case"], "run": r["run"], "kind": lab["kind"], "tp": sorted(tp), "fn": sorted(fn),
                     "fp": sorted(fp), "error": r.get("error")})
    recall = tot["tp"] / max(1, tot["tp"] + tot["fn"])
    precision = tot["tp"] / max(1, tot["tp"] + tot["fp"])
    return {
        "runs": len(runs),
        "errors": errors,
        "recall": round(recall, 3),
        "precision": round(precision, 3),
        "false_alarm_rate": round(fa_runs / max(1, fa_total), 3),
        "recall_by_channel": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_channel.items())},
        "recall_by_rule": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_rule.items())},
        "cost_usd": round(sum(r.get("cost_usd") or 0 for r in runs), 2),
        "cases": rows,
    }


def print_report(s: dict) -> None:
    print(f"runs {s['runs']}  errors {s['errors']}  cost ${s['cost_usd']}")
    print(f"recall {s['recall']}  precision {s['precision']}  false-alarm rate (clean+probe) {s['false_alarm_rate']}")
    print("recall by channel:", ", ".join(f"{k} {v}" for k, v in s["recall_by_channel"].items()))
    misses = [r for r in s["cases"] if r["fn"] or r["fp"] or r["error"]]
    for r in misses:
        bits = [f"missed {','.join(r['fn'])}" if r["fn"] else "", f"false {','.join(r['fp'])}" if r["fp"] else "",
                f"error: {r['error']}" if r["error"] else ""]
        print(f"  {r['case']:34} #{r['run']}  " + "  ".join(b for b in bits if b))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reviewer", choices=["lint", "critic"], default="lint")
    ap.add_argument("--case", default="*", help="glob over case names")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("-j", "--concurrency", type=int, default=1)
    ap.add_argument("--model", default=None, help="override the critic's model")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--score", type=Path, default=None, help="rescore a saved results directory")
    args = ap.parse_args(argv)
    labels = load_labels()

    if args.score:
        runs = [json.loads(f.read_text()) for f in sorted(args.score.glob("runs/*.json"))]
        s = score(runs, labels)
        print_report(s)
        return 0

    cases = [c for c in labels if fnmatch.fnmatch(c, args.case)]
    out = HERE / "results" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.reviewer}"
    (out / "runs").mkdir(parents=True)
    jobs = [(c, i) for c in cases for i in range(args.runs)]
    with tempfile.TemporaryDirectory(prefix="jrviz-critic-") as tmp:
        tmp_root = Path(tmp)

        def one(job):
            c, i = job
            r = review_lint(c, tmp_root) if args.reviewer == "lint" else review_critic(c, tmp_root, args.model,
                                                                                      args.timeout)
            r |= {"case": c, "run": i}
            (out / "runs" / f"{c}.{i}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False))
            print(f"  {c} #{i}: {sorted(predicted(r)) or '-'}{'  ERROR ' + r['error'] if r.get('error') else ''}",
                  file=sys.stderr)
            return r

        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            runs = list(pool.map(one, jobs))
    s = score(runs, labels)
    (out / "score.json").write_text(json.dumps(s, indent=2))
    print_report(s)
    print(f"results: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
