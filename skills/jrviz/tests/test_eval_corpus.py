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
