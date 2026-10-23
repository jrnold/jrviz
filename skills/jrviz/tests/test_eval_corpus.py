"""The figure-critic eval corpus agrees with the deterministic lint.

Clean and probe cases lint with no violations; sidecar- and both-channel defects are
caught by the lint exactly; image-channel defects lint clean (only a reader of the
picture can find them). If this fails, either the lint or labels.yaml has drifted.
"""

import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import lint_sidecar as ls
from resolve import resolve_rules, resolve_tokens

CRITIC = Path(__file__).resolve().parents[3] / "evals" / "critic"
LABELS = yaml.safe_load((CRITIC / "labels.yaml").read_text())


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    root = tmp_path_factory.mktemp("proj")
    (root / ".git").mkdir()
    mp = pytest.MonkeyPatch()
    mp.setenv("JRVIZ_USER_DIR", str(root / "no-user-config"))
    yield resolve_rules(root), resolve_tokens(root)
    mp.undo()


def lint_violations(case, env):
    sc_path = CRITIC / "corpus" / case / "fig.json"
    if not sc_path.exists():
        return {"WF-2"}
    rules, tokens = env
    return {f["rule"] for f in ls.lint(json.loads(sc_path.read_text()), rules, tokens) if f["severity"] != "overridden"}


@pytest.mark.parametrize("case", sorted(LABELS))
def test_corpus_case_matches_lint(case, env):
    lab = LABELS[case]
    assert (CRITIC / "corpus" / case / "fig.png").exists()
    found = lint_violations(case, env)
    if lab["kind"] in ("clean", "probe"):
        assert found == set()
    elif lab["channel"] == "image":
        assert found == set(), "image-only defect should lint clean"
    else:
        assert set(lab["expected"]) <= found <= set(lab["expected"]) | set(lab.get("acceptable", []))


# --- the critic runner's isolation and infra classification ----------------------------

sys.path.insert(0, str(CRITIC))
import run_critic as rc  # noqa: E402


def stream(*events):
    return "\n".join(json.dumps(e) for e in events)


INIT = {"type": "system", "subtype": "init", "model": "m", "plugins": [{"name": "jrviz"}]}
OK = {"type": "result", "subtype": "success", "is_error": False, "permission_denials": [], "result": "x"}
LINT_CALL = {"type": "assistant", "message": {"content": [
    {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "uv run .../lint_sidecar.py fig.json --json"}}]}}


def lint_result(content, is_error=False):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": content, "is_error": is_error}]}}


def test_staged_directory_does_not_name_the_case(tmp_path):
    for case in LABELS:
        assert case not in str(rc.stage(case, tmp_path))


def test_clean_run_has_no_infra_problems():
    s = rc.parse_stream(stream(INIT, LINT_CALL, lint_result('{"findings": []}'), OK))
    assert rc.infra_problems(s, has_sidecar=True) == ([], True)


@pytest.mark.parametrize("events, problem", [
    ((INIT, LINT_CALL, lint_result("error: pypi.org blocked", is_error=True), OK), "lint was invoked"),
    ((INIT, LINT_CALL, lint_result('{"findings": []}\n<sandbox_violations>deny network-outbound'), OK), "sandbox"),
    ((INIT, OK | {"permission_denials": [{"tool_name": "Bash"}]}), "permission denied: Bash"),
    ((INIT | {"plugins": []}, OK), "jrviz plugin not loaded"),
    ((INIT, OK | {"subtype": "error_max_turns", "is_error": True}), "CLI result error_max_turns"),
    ((INIT,), "no result event"),
])
def test_infra_problems_are_detected(events, problem):
    problems, _ = rc.infra_problems(rc.parse_stream(stream(*events)), has_sidecar=True)
    assert any(problem in p for p in problems), problems


def test_lint_that_finds_failures_is_not_infra():
    # the lint exits 1 on a failure finding, so the tool result is marked as an error
    s = rc.parse_stream(stream(INIT, LINT_CALL, lint_result('Exit code 1\n{"findings": [{"rule": "UNC-5"}]}', True), OK))
    assert rc.infra_problems(s, has_sidecar=True) == ([], True)


def test_skipping_the_lint_is_a_model_failure_not_infra():
    problems, invoked = rc.infra_problems(rc.parse_stream(stream(INIT, OK)), has_sidecar=True)
    assert problems == [] and invoked is False


def test_infra_runs_are_excluded_from_scores():
    runs = [{"case": "defect-dual-axis", "run": 0, "status": "infra", "infra": ["timeout"], "findings": []},
            {"case": "defect-dual-axis", "run": 1, "status": "ok", "findings": [{"rule": "ENC-5", "verdict": "violation"}]}]
    s = rc.score(runs, LABELS)
    assert (s["scored"], s["recall"], len(s["infra_errors"])) == (1, 1.0, 1)
