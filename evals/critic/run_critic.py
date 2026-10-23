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

Each critic run copies one case's fig.png/fig.json into a fresh, neutrally named
temporary directory, so the reviewer never sees labels, case names, other cases or the
plotting code. Raw outputs, scores and run metadata (plugin commit, Claude Code
version, model, corpus hash) go to evals/critic/results/<timestamp>-<reviewer>/.

Before a critic batch, a preflight checks the CLI, the lint and one critic run on a
clean case, and aborts if the environment is broken. Every run is classified:
  ok      scored
  format  the reply had no parseable JSON block; scored as reporting nothing (model failure)
  infra   the harness failed: CLI error or timeout, a permission denial, a sandbox
          violation, the plugin not loaded, or the lint invoked but erroring. Retried
          (--retries), then excluded from the scores and reported
A critic that never invokes the lint is a model failure (procedure step 2), not infra.

Scoring per run: predicted = rule ids reported as violations (overridden excluded).
  TP = expected & predicted
  FN = expected - predicted
  FP = predicted - expected - acceptable
Reported: rule recall overall and by channel (sidecar/both/image), precision, the
false-alarm rate on clean and probe cases (share of runs with any FP), and per-rule
recall. Exit 0 when scored, 2 when the preflight fails.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import platform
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
LINT_OUTPUT = re.compile(r'"findings"|\d+ fail, \d+ warn')
SANDBOX_DENIAL = re.compile(r"sandbox_violations|deny (network|file)-", re.I)
PREFLIGHT_CASE = "clean-effects-light"

CRITIC_PROMPT = "Critique the figure {png}. Follow your procedure and end with the JSON block."


def load_labels() -> dict:
    return yaml.safe_load((HERE / "labels.yaml").read_text())


def stage(case: str, tmp_root: Path) -> Path:
    """Copy one case into an isolated, neutrally named directory (.git stops rule resolution there)."""
    d = Path(tempfile.mkdtemp(dir=tmp_root))  # never put the case name in the path: it gives away the answer
    for f in (CORPUS / case).iterdir():
        shutil.copy(f, d / f.name)
    (d / ".git").mkdir()
    return d


def review_lint(case: str, tmp_root: Path) -> dict:
    d = stage(case, tmp_root)
    sc = d / "fig.json"
    if not sc.exists():
        return {"status": "ok", "findings": [{"rule": "WF-2", "verdict": "violation", "source": "lint"}],
                "raw": "no sidecar"}
    p = subprocess.run(["uv", "run", "-q", str(LINT), str(sc), "--json"], capture_output=True, text=True)
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"status": "infra", "infra": [f"lint failed (exit {p.returncode}): {p.stderr[-300:]}"], "findings": []}
    findings = [{"rule": f["rule"], "verdict": "overridden" if f["severity"] == "overridden" else "violation",
                 "severity": f["severity"], "source": "lint"} for f in out["findings"]]
    return {"status": "ok", "findings": findings, "raw": p.stdout}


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


def parse_stream(stdout: str) -> dict:
    """Pull the init event, tool calls with their results, and the final result from stream-json output."""
    init, final, calls, results = {}, None, {}, {}
    for line in stdout.splitlines():
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            continue
        if m.get("type") == "system" and m.get("subtype") == "init":
            init = m
        elif m.get("type") == "result":
            final = m
        elif m.get("type") in ("assistant", "user"):
            for b in m.get("message", {}).get("content", []):
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    calls[b["id"]] = b
                elif b.get("type") == "tool_result":
                    content = b.get("content")
                    if isinstance(content, list):
                        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
                    results[b.get("tool_use_id")] = (str(content or ""), bool(b.get("is_error")))
    return {"init": init, "final": final, "calls": calls, "results": results}


def infra_problems(s: dict, has_sidecar: bool) -> tuple[list[str], bool]:
    """Harness failures in one critic run, and whether the critic tried to run the lint at all."""
    problems = []
    final = s["final"]
    if final is None:
        return ["no result event from the CLI"], False
    if final.get("is_error") or final.get("subtype") != "success":
        problems.append(f"CLI result {final.get('subtype')} (api_error_status {final.get('api_error_status')})")
    if final.get("permission_denials"):
        tools = sorted({d.get("tool_name", "?") for d in final["permission_denials"]})
        problems.append(f"permission denied: {', '.join(tools)}")
    if not any(p.get("name") == "jrviz" for p in s["init"].get("plugins", [])):
        problems.append("jrviz plugin not loaded")
    for content, _ in s["results"].values():
        if SANDBOX_DENIAL.search(content):
            problems.append("sandbox violation in a tool result")
            break
    lint_calls = [i for i, c in s["calls"].items()
                  if c.get("name") == "Bash" and "lint_sidecar" in str(c.get("input", {}).get("command", ""))]
    if has_sidecar and lint_calls:
        # Judge by output, not exit status: the lint exits 1 when it finds a failure.
        ran = any(i in s["results"] and LINT_OUTPUT.search(s["results"][i][0]) for i in lint_calls)
        if not ran:
            problems.append("lint was invoked but did not produce output")
    return problems, bool(lint_calls)


def review_critic(case: str, tmp_root: Path, model: str | None, timeout: int) -> dict:
    d = stage(case, tmp_root)
    cmd = ["claude", "-p", CRITIC_PROMPT.format(png=d / "fig.png"),
           "--plugin-dir", str(ROOT), "--agent", "jrviz:figure-critic",
           "--setting-sources", "project",  # no user plugins, hooks or permissions from ~/.claude
           "--allowedTools", "Read", "Glob", "Bash",  # the agent definition limits it to these
           "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose",
           "--no-session-persistence"]
    if model:
        cmd += ["--model", model]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=d, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "infra", "infra": ["timeout"], "findings": [], "seconds": timeout}
    s = parse_stream(p.stdout)
    problems, lint_invoked = infra_problems(s, (d / "fig.json").exists())
    if s["final"] is None:
        problems.append(f"exit {p.returncode}: {p.stderr[-300:]}")
    final = s["final"] or {}
    text = final.get("result") or ""
    result = {"raw": text, "cost_usd": final.get("total_cost_usd"), "seconds": round(time.time() - t0, 1),
              "model": s["init"].get("model"), "claude_version": s["init"].get("claude_code_version"),
              "lint_invoked": lint_invoked, "tools": [c.get("name") for c in s["calls"].values()]}
    if problems:
        return result | {"status": "infra", "infra": problems, "findings": []}
    parsed = extract_json(text)
    if parsed is None:
        return result | {"status": "format", "error": "no JSON block in reply", "findings": []}
    result["status"] = "ok"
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
    rows = []
    infra = [r for r in runs if r.get("status") == "infra"]
    scored = [r for r in runs if r.get("status") != "infra"]
    for r in scored:
        lab = labels[r["case"]]
        pred = predicted(r)
        exp = set(lab.get("expected", []))
        ok = set(lab.get("acceptable", []))
        tp, fn, fp = exp & pred, exp - pred, pred - exp - ok
        tot["tp"] += len(tp)
        tot["fn"] += len(fn)
        tot["fp"] += len(fp)
        for rule in exp:
            by_rule[rule][1] += 1
            by_rule[rule][0] += rule in pred
            by_channel[lab["channel"]][1] += 1
            by_channel[lab["channel"]][0] += rule in pred
        if lab["kind"] in ("clean", "probe"):
            fa_total += 1
            fa_runs += bool(fp)
        rows.append({"case": r["case"], "run": r["run"], "kind": lab["kind"], "tp": sorted(tp), "fn": sorted(fn),
                     "fp": sorted(fp), "error": r.get("error"),
                     "lint_skipped": r.get("lint_invoked") is False and lab.get("channel") != "image"
                     and (CORPUS / r["case"] / "fig.json").exists()})
    recall = tot["tp"] / max(1, tot["tp"] + tot["fn"])
    precision = tot["tp"] / max(1, tot["tp"] + tot["fp"])
    return {
        "runs": len(runs),
        "scored": len(scored),
        "infra_errors": [{"case": r["case"], "run": r["run"], "problems": r.get("infra", [])} for r in infra],
        "format_errors": sum(r.get("status") == "format" for r in scored),
        "lint_skipped": sum(row["lint_skipped"] for row in rows),
        "recall": round(recall, 3),
        "precision": round(precision, 3),
        "false_alarm_rate": round(fa_runs / max(1, fa_total), 3),
        "recall_by_channel": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_channel.items())},
        "recall_by_rule": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_rule.items())},
        "cost_usd": round(sum(r.get("cost_usd") or 0 for r in runs), 2),
        "cases": rows,
    }


def print_report(s: dict) -> None:
    print(f"runs {s['runs']}  scored {s['scored']}  infra errors {len(s['infra_errors'])}  "
          f"format errors {s['format_errors']}  lint skipped {s['lint_skipped']}  cost ${s['cost_usd']}")
    print(f"recall {s['recall']}  precision {s['precision']}  false-alarm rate (clean+probe) {s['false_alarm_rate']}")
    print("recall by channel:", ", ".join(f"{k} {v}" for k, v in s["recall_by_channel"].items()))
    for r in s["cases"]:
        if r["fn"] or r["fp"] or r["error"]:
            bits = [f"missed {','.join(r['fn'])}" if r["fn"] else "", f"false {','.join(r['fp'])}" if r["fp"] else "",
                    f"error: {r['error']}" if r["error"] else ""]
            print(f"  {r['case']:34} #{r['run']}  " + "  ".join(b for b in bits if b))
    for e in s["infra_errors"]:
        print(f"  INFRA {e['case']} #{e['run']}: {'; '.join(e['problems'])}")


# --- run metadata ---------------------------------------------------------------------


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


def corpus_hash() -> str:
    h = hashlib.sha256()
    for f in [HERE / "labels.yaml", *sorted(CORPUS.rglob("*"))]:
        if f.is_file():
            h.update(str(f.relative_to(HERE)).encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def run_meta(args: argparse.Namespace) -> dict:
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True)
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    return {
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "args": {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
        "plugin_version": plugin.get("version"),
        "plugin_commit": _git("rev-parse", "HEAD"),
        "plugin_dirty": bool(_git("status", "--porcelain", "--", "skills", "agents", "commands", ".claude-plugin")),
        "corpus_sha256": corpus_hash(),
        "claude_cli": cli.stdout.strip(),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def preflight(tmp_root: Path, args: argparse.Namespace) -> list[str]:
    """Check the CLI, the lint and one critic run before spending on a batch. Returns problems."""
    if shutil.which("claude") is None:
        return ["claude CLI not on PATH"]
    lint = review_lint(PREFLIGHT_CASE, tmp_root)
    if lint["status"] != "ok":
        return [f"lint baseline: {'; '.join(lint['infra'])}"]
    r = review_critic(PREFLIGHT_CASE, tmp_root, args.model, args.timeout)
    problems = list(r.get("infra", []))
    if r["status"] != "infra" and not r.get("lint_invoked"):
        problems.append("critic did not invoke the lint on a case with a sidecar")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reviewer", choices=["lint", "critic"], default="lint")
    ap.add_argument("--case", default="*", help="glob over case names")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("-j", "--concurrency", type=int, default=1)
    ap.add_argument("--model", default=None, help="override the critic's model")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--retries", type=int, default=1, help="retries for runs that hit an infra error")
    ap.add_argument("--no-preflight", action="store_true")
    ap.add_argument("--score", type=Path, default=None, help="rescore a saved results directory")
    args = ap.parse_args(argv)
    labels = load_labels()

    if args.score:
        runs = [json.loads(f.read_text()) for f in sorted(args.score.glob("runs/*.json"))]
        print_report(score(runs, labels))
        return 0

    cases = [c for c in labels if fnmatch.fnmatch(c, args.case)]
    out = HERE / "results" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.reviewer}"
    (out / "runs").mkdir(parents=True)
    meta = run_meta(args)
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    jobs = [(c, i) for c in cases for i in range(args.runs)]
    with tempfile.TemporaryDirectory(prefix="jrviz-critic-") as tmp:
        tmp_root = Path(tmp)
        if args.reviewer == "critic" and not args.no_preflight:
            problems = preflight(tmp_root, args)
            if problems:
                print("preflight failed; nothing was run:\n  " + "\n  ".join(problems), file=sys.stderr)
                return 2
            print("preflight ok", file=sys.stderr)

        def one(job):
            c, i = job
            for attempt in range(args.retries + 1):
                r = review_lint(c, tmp_root) if args.reviewer == "lint" else review_critic(c, tmp_root, args.model,
                                                                                          args.timeout)
                if r["status"] != "infra":
                    break
            r |= {"case": c, "run": i, "attempts": attempt + 1}
            (out / "runs" / f"{c}.{i}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False))
            flag = {"infra": f"  INFRA {'; '.join(r.get('infra', []))}", "format": "  FORMAT"}.get(r["status"], "")
            print(f"  {c} #{i}: {sorted(predicted(r)) or '-'}{flag}", file=sys.stderr)
            return r

        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            runs = list(pool.map(one, jobs))
    meta["models_seen"] = sorted({r["model"] for r in runs if r.get("model")})
    meta["claude_versions_seen"] = sorted({r["claude_version"] for r in runs if r.get("claude_version")})
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    s = score(runs, labels)
    (out / "score.json").write_text(json.dumps({"meta": meta, **s}, indent=2))
    print_report(s)
    print(f"model {', '.join(meta['models_seen']) or '-'}  plugin {meta['plugin_commit'][:8]}"
          f"{' (dirty)' if meta['plugin_dirty'] else ''}  corpus {meta['corpus_sha256']}")
    print(f"results: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
