"""Token guarantees (contrast, lightness, separation) and generated-theme freshness."""

import itertools
import json
import sys
import warnings
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_themes as bt
from colormath import cielab_lightness, contrast, ok_chroma, ok_lightness, oklab

SKILL = Path(__file__).resolve().parents[1]
TOKENS = yaml.safe_load((SKILL / "assets" / "tokens.yaml").read_text())
COL = TOKENS["color"]
CATS = COL["categorical"]


def delta_e(a: str, b: str) -> float:
    """OKLab distance x 100 (the scale of the dataviz validator's thresholds)."""
    return 100 * float(sum((x - y) ** 2 for x, y in zip(oklab(a), oklab(b), strict=True)) ** 0.5)


def test_colormath_matches_report():
    # Values computed in the style guide report (Decision 6)
    assert contrast("#0072B2", "#FFFFFF") == pytest.approx(5.19, abs=0.01)
    assert contrast("#CC79A7", "#FFFFFF") == pytest.approx(3.06, abs=0.01)
    assert contrast("#0072B2", "#121212") == pytest.approx(3.61, abs=0.01)
    assert ok_lightness("#CC79A7") == pytest.approx(0.679, abs=0.001)
    assert ok_lightness("#F0E442") == pytest.approx(0.902, abs=0.002)
    # CIELAB L* (R colorspace 2.1.3), used for the PAL-1 ceiling
    assert cielab_lightness("#F0E442") == pytest.approx(89.1, abs=0.1)
    assert cielab_lightness("#CCBB44") == pytest.approx(75.3, abs=0.1)
    assert cielab_lightness("#871A5B") == pytest.approx(31.0, abs=0.1)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_text_tokens_meet_wcag_text_contrast(mode):
    paper = COL[mode]["paper"]
    for key in ("ink", "ink_secondary"):
        assert contrast(COL[mode][key], paper) >= 4.5, key
    assert contrast(COL["roles"]["control_text"][mode], paper) >= 4.5


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_reference_line_and_control_meet_mark_contrast(mode):
    paper = COL[mode]["paper"]
    assert contrast(COL[mode]["reference_line"], paper) >= 3
    assert contrast(COL["roles"]["control"], paper) >= 3


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_gridlines_and_context_stay_quiet(mode):
    paper = COL[mode]["paper"]
    assert contrast(COL[mode]["gridline"], paper) < 2
    assert (
        contrast(COL[mode]["context"], paper) < 3
    )  # context grey is deliberately low; needs labels


def test_categorical_contrast_on_both_papers():
    for c in CATS:
        assert contrast(c["mark_safe"], "#FFFFFF") >= 3, c["name"]
        assert contrast(c["text_safe"], "#FFFFFF") >= 4.5, c["name"]
        assert contrast(c["dark"], COL["dark"]["paper"]) >= 3, c["name"]
        assert contrast(c["dark_text_safe"], COL["dark"]["paper"]) >= 4.5, c["name"]
    # positions 1-3 are usable as marks on white without a mark-safe swap
    for c in CATS[:3]:
        assert contrast(c["base"], "#FFFFFF") >= 3, c["name"]


@pytest.mark.parametrize("key", ["base", "dark"])
def test_categorical_separation_and_chroma(key):
    hexes = [c[key] for c in CATS]
    assert len(hexes) == COL["categorical_max"] == 6
    for a, b in itertools.combinations(hexes, 2):
        assert delta_e(a, b) >= 15, (a, b)  # normal-vision floor (PAL-1, validator design)


def test_light_lightness_ceiling():
    # PAL-1: shape judgements slow above L* 84.6 for small markers on white
    # (Smart & Szafir 2019, reanalysed by Petroff 2021)
    for c in CATS:
        assert cielab_lightness(c["base"]) <= 85, c["name"]
    for c in COL["highlight_only"]:
        assert cielab_lightness(c["base"]) > 85, c["name"]  # why yellow is highlight-only


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_advisory_lightness_band_and_chroma(mode):
    # PAL-1 advisory checks: the dataviz validator's band and chroma floor are unreferenced,
    # so a token outside them warns instead of failing.
    lo, hi = (0.43, 0.77) if mode == "light" else (0.48, 0.67)
    key = "base" if mode == "light" else "dark"
    for c in CATS:
        h = c[key]
        if not lo <= ok_lightness(h) <= hi:
            warnings.warn(
                f"{c['name']} {h}: OKLab L {ok_lightness(h):.3f} outside {lo}-{hi}", stacklevel=2
            )
        if ok_chroma(h) < 0.10:
            warnings.warn(
                f"{c['name']} {h}: OKLab chroma {ok_chroma(h):.3f} below 0.10", stacklevel=2
            )


def test_good_bad_is_not_red_green():
    assert COL["roles"]["good_bad"] == ["#0072B2", "#D55E00"]


def test_committed_themes_are_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setenv("PLOT_STYLE_USER_DIR", str(tmp_path / "none"))
    (tmp_path / ".git").mkdir()
    assert (
        bt.main(["--project", str(tmp_path), "--out", str(SKILL / "assets" / "themes"), "--check"])
        == 0
    )


def test_generated_files_reflect_tokens():
    files = bt.build({**TOKENS, "_sources": ["plugin"]})
    light = files["plot-style-light.mplstyle"]
    assert (
        "axes.prop_cycle: cycler('color', "
        "['0072B2', 'D55E00', '009E73', 'CC79A7', '56B4E9', 'E69F00'])" in light
    )
    assert (
        "#" not in light.split("\n", 2)[2]
    )  # '#' starts a comment in mplstyle; only header lines use it
    vl = json.loads(files["vegalite-dark.json"])["config"]
    assert vl["background"] == "#121212"
    assert vl["range"]["category"][3] == "#C2709E"
    pal = json.loads(files["palette.json"])
    assert pal["dark"]["text"][0] == "#2484C6"
    assert 'control_text = list(light = "#767676", dark = "#7F7F7F")' in files["theme_plot_style.R"]


def test_project_token_override_changes_themes(tmp_path, monkeypatch):
    monkeypatch.setenv("PLOT_STYLE_USER_DIR", str(tmp_path / "none"))
    (tmp_path / ".git").mkdir()
    (tmp_path / ".plot-style").mkdir()
    (tmp_path / ".plot-style" / "tokens.yaml").write_text(
        yaml.safe_dump({"color": {"light": {"paper": "#FAFAFA"}}})
    )
    out = tmp_path / ".plot-style" / "themes"
    assert bt.main(["--project", str(tmp_path), "--out", str(out)]) == 0
    assert "axes.facecolor: FAFAFA" in (out / "plot-style-light.mplstyle").read_text()
    assert bt.main(["--project", str(tmp_path), "--out", str(out), "--check"]) == 0


def test_mplstyles_load_in_matplotlib():
    plt = pytest.importorskip("matplotlib.pyplot")
    for f in sorted((SKILL / "assets" / "themes").glob("*.mplstyle")):
        plt.style.use(f)


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"font": {"family": 'x"); system("touch /tmp/pwned"); ("'}}, "font.family"),
        ({"font": {"fallback": ["Arial\nsavefig.directory: /tmp"]}}, "font.fallback"),
        ({"color": {"light": {"paper": "#FFF\naxes.facecolor: red"}}}, "color.light.paper"),
        ({"color": {"roles": {"control": "red"}}}, "color.roles.control"),
        ({"color": {"light": {'x = 1; system("id"); y': "#FFFFFF"}}}, "invalid key"),
        ({"type_scale": {"title": {"ratio": "1.4); system('id'"}}}, "type_scale.title.ratio"),
        (
            {
                "targets": {
                    'web"; system("id"); "': {"width_px": 1, "height_px": 1, "base": "web_px"}
                }
            },
            "invalid target name",
        ),
    ],
)
def test_untrusted_project_tokens_are_rejected(tmp_path, monkeypatch, capsys, override, message):
    monkeypatch.setenv("PLOT_STYLE_USER_DIR", str(tmp_path / "none"))
    (tmp_path / ".git").mkdir()
    (tmp_path / ".plot-style").mkdir()
    (tmp_path / ".plot-style" / "tokens.yaml").write_text(yaml.safe_dump(override))
    out = tmp_path / "themes"
    assert bt.main(["--project", str(tmp_path), "--out", str(out)]) == 2
    assert message in capsys.readouterr().err
    assert not out.exists()  # nothing written


def test_r_str_escapes():
    assert bt.r_str('a"b\\c') == '"a\\"b\\\\c"'
    with pytest.raises(bt.TokenError):
        bt.r_str("a\nb")


@pytest.mark.parametrize(
    ("override", "message"),
    [
        (
            {
                "color": {
                    "roles": {
                        "control_text": {
                            "light": "#767676",
                            "dark": "#7F7F7F",
                            'x = system("id"); y': "#000000",
                        }
                    }
                }
            },
            "control_text",
        ),
        ({"color": {"light": {"paper": "#FFFFFF\n"}}}, "color.light.paper"),
        ({"font": {"family": "IBM Plex Sans\n"}}, "font.family"),
        ({"color": {"dark": {"ink\n": "#E6E6E6"}}}, "invalid key"),
    ],
)
def test_trailing_newlines_and_extra_role_keys_rejected(
    tmp_path, monkeypatch, capsys, override, message
):
    test_untrusted_project_tokens_are_rejected(tmp_path, monkeypatch, capsys, override, message)


def test_r_list_rejects_bad_names():
    with pytest.raises(bt.TokenError):
        bt.r_list({'x = system("id"); y': "#000000"})
    with pytest.raises(bt.TokenError):
        bt.r_list({"ink\n": "#000000"})
    assert bt.r_list({"light": "#767676"}) == 'list(light = "#767676")'
