import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import lint_sidecar as ls
from resolve import resolve_rules, resolve_tokens

CLEAN = {
    "figure": "lift.png",
    "scope": "static",
    "marks": ["point", "interval"],
    "estimand": "difference in conversion rate, treatment minus control (pp)",
    "design": "randomized",
    "population": "new web users",
    "period": "2026-09-01 to 2026-09-28",
    "n": {"total": 12000, "per_group": {"control": 6000, "B": 3000, "C": 3000}},
    "unit": "user",
    "interval": {
        "type": "CI",
        "levels": [0.66, 0.95],
        "method": "Welch t",
        "quantity": "mean_difference",
    },
    "y_scale": {"type": "linear", "zero_included": True},
    "null_value": 0,
    "estimates": [
        {"label": "B vs control", "value": 1.8, "lower": 0.6, "upper": 3.0, "headline": True},
        {"label": "C vs control", "value": -0.3, "lower": -1.1, "upper": 0.5},
    ],
    "headline": "Variant B raises conversion by 1.8pp",
    "alt": (
        "Dot plot of conversion lift by variant with 66% and 95% CIs. "
        "B: +1.8pp (0.6 to 3.0); C's interval includes zero."
    ),
    "source": "Experiment exp-142",
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("JRVIZ_USER_DIR", str(tmp_path / "no-user-config"))
    (tmp_path / ".git").mkdir()
    return resolve_rules(tmp_path), resolve_tokens(tmp_path)


def fired(sc, env):
    rules, tokens = env
    return {(f["rule"], f["severity"]) for f in ls.lint(sc, rules, tokens)}


def variant(**changes):
    sc = copy.deepcopy(CLEAN)
    for k, v in changes.items():
        if v is None:
            sc.pop(k, None)
        else:
            sc[k] = v
    return sc


def test_clean_twin_has_no_findings(env):
    assert fired(CLEAN, env) == set()


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"estimand": None}, {("WF-2", "fail")}),
        ({"n": {"per_group": {"a": 1}}}, {("TXT-1", "fail")}),
        ({"interval": None}, {("UNC-1", "fail")}),
        ({"interval": {"type": "CI", "levels": [0.66, 0.95]}}, {("UNC-2", "fail")}),
        (
            {
                "interval": {
                    "type": "whiskers",
                    "levels": [0.66, 0.95],
                    "method": "?",
                    "quantity": "mean",
                }
            },
            {("UNC-2", "fail")},
        ),
        (
            {
                "interval": {
                    "type": "CI",
                    "levels": [0.5, 0.95],
                    "method": "Welch t",
                    "quantity": "mean_difference",
                }
            },
            {("UNC-3", "warn")},
        ),
        ({"marks": ["bar", "interval"]}, {("UNC-5", "fail")}),
        (
            {"marks": ["bar", "point"], "y_scale": {"type": "linear", "zero_included": False}},
            {("ENC-2", "fail")},
        ),
        ({"alt": None}, {("A11Y-1", "fail")}),
        ({"alt": "x" * 251}, {("A11Y-1", "fail")}),
        ({"source": None}, {("TXT-4", "warn")}),
    ],
)
def test_seeded_defects_fire_exactly(env, changes, expected):
    assert fired(variant(**changes), env) == expected


def test_directional_headline_with_null_interval(env):
    est = [{"label": "C vs control", "value": -0.3, "lower": -1.1, "upper": 0.5}]
    sc = variant(estimates=est, headline="Variant C lowers conversion", n={"total": 6000})
    assert fired(sc, env) == {("TXT-2", "warn")}
    hedged = variant(estimates=est, headline="No clear difference for variant C", n={"total": 6000})
    assert fired(hedged, env) == set()


def test_causal_wording_needs_randomized_design(env):
    sc = variant(design="observational", headline="Email reminders drive higher conversion")
    assert fired(sc, env) == {("TXT-2", "warn")}
    assert (
        fired(
            variant(design="observational", headline="Ride-share drivers convert more often"), env
        )
        == set()
    )


def test_individual_wording_and_post_hoc(env):
    assert fired(variant(headline="Every user converts 1.8pp more with B"), env) == {
        ("TXT-2", "warn")
    }
    sub = variant(claim={"subgroup": True})
    assert fired(sub, env) == {("TXT-2", "warn")}
    sub["headline"] = "Exploratory: variant B raises conversion by 1.8pp"
    assert fired(sub, env) == set()


def test_decision_figures(env):
    bare = variant(decision={"threshold": 0.5})
    assert fired(bare, env) == {("DEC-1", "warn"), ("DEC-2", "warn")}
    full = variant(
        decision={
            "threshold": 0.5,
            "baseline": "keep control",
            "display": ["quantile_dotplot"],
            "plain_language": "B beats the threshold in about 9 of 10 scenarios",
        }
    )
    assert fired(full, env) == set()


def test_individual_effects_need_label(env):
    assert fired(variant(individual_effects={"label": ""}), env) == {("HET-2", "fail")}
    assert fired(variant(individual_effects={"label": "model-based"}), env) == set()


def test_interactive_scope(env):
    sc = variant(scope="interactive", source=None)
    assert fired(sc, env) == {("INT-2", "fail")}  # TXT-4 is Static-only
    sc["static_export"] = "lift_initial.png"
    assert fired(sc, env) == set()


def test_sidecar_override_needs_reason(env):
    sc = variant(
        marks=["bar", "interval"], overrides=[{"id": "UNC-5", "reason": "journal template"}]
    )
    assert fired(sc, env) == {("UNC-5", "overridden")}
    sc["overrides"] = [{"id": "UNC-5"}]
    assert fired(sc, env) == {("UNC-5", "fail")}


def test_cli_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JRVIZ_USER_DIR", str(tmp_path / "none"))
    (tmp_path / ".git").mkdir()
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps(CLEAN))
    bad.write_text(json.dumps(variant(marks=["bar", "interval"])))
    assert ls.main([str(good)]) == 0
    capsys.readouterr()
    assert ls.main([str(bad), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert [(f["rule"], f["severity"]) for f in report["findings"]] == [("UNC-5", "fail")]
    (tmp_path / "junk.json").write_text("[1]")
    assert ls.main([str(tmp_path / "junk.json")]) == 2
