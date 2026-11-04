import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import resolve as r

PLUGIN_RULES = yaml.safe_load((r.SKILL_DIR / "assets" / "rules.yaml").read_text())["rules"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A git project with an empty .plot-style/ and an isolated user config dir."""
    monkeypatch.setenv("PLOT_STYLE_USER_DIR", str(tmp_path / "user"))
    (tmp_path / "user").mkdir()
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    (tmp_path / "repo" / ".plot-style").mkdir()
    return tmp_path


def write(path, data):
    path.write_text(yaml.safe_dump(data))


def test_plugin_rules_are_well_formed():
    ids = [x["id"] for x in PLUGIN_RULES]
    assert len(ids) == 49
    assert len(set(ids)) == 49
    for rule in PLUGIN_RULES:
        assert rule["scope"] in r.SCOPES
        assert rule["check"] in r.CHECKS
        assert r.base_level(rule["level"]) in r.LEVELS
        assert set(rule["grade"]) <= set("ECOU")
        assert rule["grade"]


def test_no_overrides_gives_plugin_rules(project):
    rules = r.resolve_rules(project / "repo")
    assert len(rules) == 49
    assert all(x["enabled"] and x["source"] == "plugin" for x in rules.values())


def test_project_overrides_user(project):
    write(project / "user" / "rules.yaml", {"modify": [{"id": "ENC-7", "level": "Advisory"}]})
    write(
        project / "repo" / ".plot-style" / "rules.yaml",
        {"modify": [{"id": "ENC-7", "level": "Strict"}]},
    )
    rule = r.resolve_rules(project / "repo")["ENC-7"]
    assert rule["level"] == "Strict"
    assert [o["source"].split()[0] for o in rule["overrides"]] == ["user", "project"]


def test_project_found_from_subdirectory(project):
    write(project / "repo" / ".plot-style" / "rules.yaml", {"disable": [{"id": "ENC-7"}]})
    sub = project / "repo" / "figures" / "exp142"
    sub.mkdir(parents=True)
    assert r.resolve_rules(sub)["ENC-7"]["enabled"] is False


def test_add_house_rule(project):
    house = {
        "id": "HOUSE-1",
        "rule": "Treatment is vermillion",
        "level": "Strict",
        "scope": "Both",
        "check": "auto",
    }
    write(project / "repo" / ".plot-style" / "rules.yaml", {"add": [house]})
    rule = r.resolve_rules(project / "repo")["HOUSE-1"]
    assert rule["source"].startswith("project")
    assert rule["base_level"] == "Strict"


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"disable": [{"id": "COL-3"}]}, "a reason is required"),  # Strict [C]
        ({"disable": [{"id": "ENC-1"}]}, "a reason is required"),  # Default [E]
        (
            {"disable": [{"id": "UNC-5", "reason": "journal"}]},
            "allow_integrity_override",
        ),  # Strict [E]
        (
            {"modify": [{"id": "ENC-2", "level": "Default", "reason": "x"}]},
            "allow_integrity_override",
        ),
        ({"modify": [{"id": "ENC-7", "level": "Sometimes"}]}, "level must be one of"),
        ({"modify": [{"id": "ENC-7"}]}, "nothing to change"),
        ({"disable": [{"id": "NOPE-1"}]}, "unknown rule"),
        (
            {
                "add": [
                    {
                        "id": "ENC-1",
                        "rule": "x",
                        "level": "Strict",
                        "scope": "Both",
                        "check": "auto",
                    }
                ]
            },
            "already exists",
        ),
        (
            {
                "add": [
                    {"id": "H-1", "rule": "x", "level": "Strict", "scope": "Print", "check": "auto"}
                ]
            },
            "invalid scope",
        ),
    ],
)
def test_invalid_overrides(project, override, message):
    write(project / "repo" / ".plot-style" / "rules.yaml", override)
    with pytest.raises(r.OverrideError, match=message):
        r.resolve_rules(project / "repo")


def test_integrity_override_allowed_with_flag(project):
    write(
        project / "repo" / ".plot-style" / "rules.yaml",
        {
            "allow_integrity_override": True,
            "disable": [{"id": "UNC-5", "reason": "journal template"}],
        },
    )
    assert r.resolve_rules(project / "repo")["UNC-5"]["enabled"] is False


def test_extends_none(project):
    write(
        project / "repo" / ".plot-style" / "rules.yaml",
        {
            "extends": "none",
            "add": [
                {"id": "H-1", "rule": "x", "level": "Default", "scope": "Both", "check": "judgment"}
            ],
        },
    )
    assert list(r.resolve_rules(project / "repo")) == ["H-1"]


def test_tokens_deep_merge(project):
    write(
        project / "repo" / ".plot-style" / "tokens.yaml",
        {
            "color": {"roles": {"control": "#666666"}},
            "uncertainty": {"interval_widths": [0.5, 0.95]},
        },
    )
    tokens = r.resolve_tokens(project / "repo")
    assert tokens["color"]["roles"]["control"] == "#666666"
    assert tokens["color"]["roles"]["accent"] == "#0072B2"  # untouched sibling kept
    assert tokens["uncertainty"]["interval_widths"] == [0.5, 0.95]
    assert tokens["_sources"][0] == "plugin"
    assert tokens["_sources"][1].startswith("project")


def test_cli_invalid_override_exits_2(project, capsys):
    write(project / "repo" / ".plot-style" / "rules.yaml", {"disable": [{"id": "NOPE-1"}]})
    assert r.main(["rules", "--project", str(project / "repo")]) == 2
    assert "unknown rule" in capsys.readouterr().err


BAYES_RULES = ["UNC-8", "UNC-9", "UNC-10"]


def test_bayes_rules_are_opinion_graded():
    by_id = {x["id"]: x for x in PLUGIN_RULES}
    for rid in BAYES_RULES:
        assert by_id[rid]["group"] == "UNC"
        assert by_id[rid]["grade"] == ["O"]


def test_bayes_rules_are_documented():
    text = (r.SKILL_DIR / "references" / "bayes-estimation.md").read_text()
    for needle in ("credible", "equal-tailed", "HDI", "tail ESS"):
        assert needle in text
