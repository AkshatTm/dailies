"""One test per finding of the v0.1.0 correctness review: each was a way past the gate before it was fixed."""
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import dossier as D  # noqa: E402
import manifest as M  # noqa: E402
import validate as V  # noqa: E402
import verify_claims as VC  # noqa: E402

SB0 = C.load_json(ROOT / "examples/sample/storyboard.json")
CL0 = C.load_json(ROOT / "examples/sample/claims.json")
FAKE_TOKEN = "hf_" + "A1b2C3d4" * 4  # built at run time so no token-like literal is committed


def fresh():
    return copy.deepcopy(SB0), copy.deepcopy(CL0)


def scene(sb, sid):
    return next(s for s in sb["scenes"] if s["id"] == sid)


def codes(sb, cl):
    return {e["rule"] for e in V.validate(sb, cl)["errors"]}


# 1. display.prefix / suffix were drawn on screen but never checked
@pytest.mark.parametrize("display", [{"suffix": " of 5000 users"}, {"prefix": "top 1 "}, {"suffix": " of thousands"}])
def test_numbers_in_display_affixes_rejected(display):
    sb, cl = fresh()
    cl["claims"][0]["display"] = display
    assert "display-affix" in codes(sb, cl)


def test_area_units_allowed_in_suffix():
    sb, cl = fresh()
    cl["claims"][0]["display"] = {"suffix": " m²"}
    assert "display-affix" not in codes(sb, cl)


# 2. any display.scale could turn 38 into 38000
@pytest.mark.parametrize("scale,suffix,ok", [
    (1000, "", False), (1000, " ms", True), (100, "", False), (100, "%", True), (10, "%", False), (0, "", False),
    (-1, "", False), (0.001, "k", True), (0.001, "", False), (0.000001, "M", True), (0.000001, "Mx", False)])
def test_scale_must_be_a_unit_conversion(scale, suffix, ok):
    sb, cl = fresh()
    cl["claims"][0]["display"] = {"scale": scale, "suffix": suffix}
    assert ("display-scale" not in codes(sb, cl)) == ok


def test_display_rounding_cannot_distort():
    sb, cl = fresh()
    cl["claims"][1]["display"] = {"decimals": 0}  # 0.942 would be shown as 1
    assert "display-rounding" in codes(sb, cl)


# 3. repoUrl is drawn on the end card but was skipped by the number lock
def test_repo_url_prop_cannot_carry_text():
    sb, cl = fresh()
    scene(sb, "s09")["props"]["repoUrl"] = "50000 stars"
    assert "number-lock" in codes(sb, cl)


def test_end_card_repo_url_must_be_a_url():
    sb, cl = fresh()
    sb["end_card"]["repo_url"] = scene(sb, "s09")["props"]["repoUrl"] = "50000 stars"
    assert "end-card-url" in codes(sb, cl)


def test_skipped_keys_only_skip_the_right_kind_of_value():
    for key, val in (("index", "500 users"), ("fontSize", ["500 users"]), ("src", "500 happy users"),
                     ("claimId", "500 users")):
        sb, cl = fresh()
        scene(sb, "s02")["props"][key] = val
        assert "number-lock" in codes(sb, cl), key


# 4. a unit or multiplier changed the meaning of a sourced number
@pytest.mark.parametrize("vo", ["38k vessels.", "38K vessels.", "38x faster.", "38 percent better.", "38% better.",
                                "38 times faster.", "38M vessels.", "38 million vessels."])
def test_unit_or_multiplier_must_match_the_claim(vo):
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = vo
    assert "number-lock" in codes(sb, cl), vo


@pytest.mark.parametrize("vo", ["94.2% accuracy.", "94.2 percent accuracy.", "94.2 accuracy."])
def test_matching_unit_accepted(vo):
    sb, cl = fresh()
    scene(sb, "s06")["vo"] = vo
    assert "number-lock" not in codes(sb, cl), vo


def test_scale_word_matching_the_display_suffix_accepted():
    sb, cl = fresh()
    cl["claims"][0].update(value=1500000, on_screen="1.5M vessels",
                           display={"scale": 0.000001, "decimals": 1, "suffix": "M"})
    scene(sb, "s03")["vo"] = "1.5 million vessels."
    assert "number-lock" not in codes(sb, cl)


# 5. vague plural quantities
@pytest.mark.parametrize("vo", ["Trusted by thousands.", "Used by millions.", "Hundreds of harbours.", "Dozens of feeds."])
def test_vague_plural_quantities_caught(vo):
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = vo
    assert "number-lock" in codes(sb, cl)


# 6. a regex that types the number itself proves nothing
@pytest.mark.parametrize("pattern,weak", [("(12)", True), (r"\b(12)\b", True), (r"(?m)^.*(12)", True),
                                          (r"(\d+)", False), ("merges (12) data feeds", False),
                                          (r"merges (\d+) data feeds", False)])
def test_tautological_regex(pattern, weak):
    sb, cl = fresh()
    cl["claims"][3]["source"]["locator"]["value"] = pattern
    assert ("weak-locator" in codes(sb, cl)) == weak


# 7. a claim could cite Dailies' own planning files
def test_workspace_files_are_not_evidence(tmp_path):
    ws = tmp_path / "video"
    ws.mkdir()
    (ws / "dossier.md").write_text("999 users\n", encoding="utf-8")
    (tmp_path / ".dailies/x").mkdir(parents=True)
    (tmp_path / ".dailies/x/n.json").write_text('{"n": 999}', encoding="utf-8")
    base = {"id": "c01", "on_screen": "999 users", "value": 999, "match": {"kind": "exact"}}
    inside = dict(base, source={"path": ".dailies/x/n.json", "locator": {"kind": "json-pointer", "value": "/n"}})
    assert VC.check_claim(inside, tmp_path)["code"] == "self-citation"
    sibling = dict(base, source={"path": "video/dossier.md", "locator": {"kind": "regex", "value": r"(\d+) users"}})
    claims = ws / "claims.json"
    claims.write_text(json.dumps({"version": "1", "claims": [sibling]}), encoding="utf-8")
    assert VC.run(str(claims), str(tmp_path)) == 1
    sb, cl = fresh()
    cl["claims"][0]["source"]["path"] = ".dailies/x/n.json"
    assert "self-citation" in codes(sb, cl)


# 8. failure messages echoed whatever string they found
def test_token_like_source_values_are_redacted(tmp_path, capsys):
    (tmp_path / "config.json").write_text(json.dumps({"k": FAKE_TOKEN}), encoding="utf-8")
    for value in (38, "something"):
        claim = {"id": "c01", "on_screen": "x", "value": value, "match": {"kind": "exact"},
                 "source": {"path": "config.json", "locator": {"kind": "json-pointer", "value": "/k"}}}
        claims = tmp_path / "c.json"
        claims.write_text(json.dumps({"version": "1", "claims": [claim]}), encoding="utf-8")
        VC.run(str(claims), str(tmp_path))
        VC.run(str(claims), str(tmp_path), as_json=True)
        out = capsys.readouterr().out
        assert "A1b2C3d4" not in out and "redacted" in out


def test_dossier_redacts_tokens_pasted_into_a_readme(tmp_path):
    (tmp_path / "README.md").write_text(f"# T\n\nSet your token to {FAKE_TOKEN} first.\n", encoding="utf-8")
    assert "A1b2C3d4" not in D.build_dossier(tmp_path)


@pytest.mark.parametrize("name", [".netrc", ".npmrc", ".pypirc"])
def test_more_credential_files_refused(tmp_path, name):
    with pytest.raises(C.PathRefused):
        C.safe_resolve(tmp_path, name)


# 9. coarse rounded matches pass but are reported
def test_coarse_rounded_match_warns(tmp_path, capsys):
    (tmp_path / "d.json").write_text('{"n": 0.4}', encoding="utf-8")
    claim = {"id": "c01", "on_screen": "0", "value": 0, "match": {"kind": "rounded", "decimals": 0},
             "source": {"path": "d.json", "locator": {"kind": "json-pointer", "value": "/n"}}}
    claims = tmp_path / "c.json"
    claims.write_text(json.dumps({"version": "1", "claims": [claim]}), encoding="utf-8")
    assert VC.run(str(claims), str(tmp_path), as_json=True) == 0
    assert json.loads(capsys.readouterr().out)["warnings"][0]["rule"] == "coarse-rounding"


# 10. model_credit is drawn on the end card
@pytest.mark.parametrize("credit", ["Model that is 99% accurate", "x" * 61])
def test_model_credit_must_be_a_short_name(credit):
    sb, cl = fresh()
    scene(sb, "s05")["ai"].update(engine="flow", model_credit=credit)
    assert "model-credit" in codes(sb, cl)


# 11. false positives that would push planners to over-exempt
def test_structural_flowchart_edges_and_generated_credits_not_flagged():
    sb, cl = fresh()
    scene(sb, "s02")["props"]["edges"] = [[0, 1], [1, 2], [2, 3]]
    scene(sb, "s05")["ai"].update(engine="flow", model_credit="Veo 3.1")
    scene(sb, "s09")["props"]["credits"] = ["Veo 3.1"]
    assert "number-lock" not in codes(sb, cl)


def test_edges_and_credits_cannot_smuggle_text():
    sb, cl = fresh()
    scene(sb, "s02")["props"]["edges"] = [["500 users", "x"]]
    assert "number-lock" in codes(sb, cl)
    sb, cl = fresh()
    scene(sb, "s09")["props"]["credits"] = ["500 users"]
    assert "number-lock" in codes(sb, cl)


# 12. manifest.py lacked --json
def test_manifest_json_output(tmp_path, capsys):
    mf = str(tmp_path / "m.json")
    sb = str(ROOT / "examples/sample/storyboard.json")
    assert M.main(["init", "--storyboard", sb, "--manifest", mf, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert M.main(["next", "--manifest", mf, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["next"][0] == "s01"
    assert M.main(["set", "--manifest", mf, "--scene", "s99", "--status", "done", "--json"]) == 1
    body = json.loads(capsys.readouterr().out)
    assert body["ok"] is False and "s99" in body["errors"][0]["message"]
    for cmd in (["show"], ["reset", "--scene", "s01"], ["set", "--scene", "s01", "--status", "done"]):
        assert M.main(cmd + ["--manifest", mf, "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["ok"] is True


# 13. a StatCard label could append a unit to the big number
@pytest.mark.parametrize("label,bad", [("% accuracy", True), ("x faster", True), ("million users", True),
                                       ("vessels in the area", False), ("xenon tanks", False)])
def test_statcard_label_cannot_add_a_unit(label, bad):
    sb, cl = fresh()
    scene(sb, "s03")["props"]["label"] = label
    assert ("number-lock" in codes(sb, cl)) == bad


# 14. a short scene could end while StatCard was still counting up, leaving a wrong number on screen
def test_statcard_count_up_is_bounded_by_scene_length():
    src = (ROOT / "remotion-kit/src/StatCard.tsx").read_text(encoding="utf-8")
    assert "countUpFrames(fps, durationInFrames)" in src  # the bound itself is tested by `npm run test:format`


# 15. re-running `manifest.py init` forgot money already spent on unfinished scenes
def test_manifest_init_keeps_spend(tmp_path):
    mf = tmp_path / "m.json"
    sb = ROOT / "examples/sample/storyboard.json"
    m = M.init(sb, mf)
    M.set_scene(m, "s05", "failed", None, None, None, C.to_decimal(2), None, "boom")
    M.save(mf, m)
    again = M.init(sb, mf)
    assert again["scenes"]["s05"]["status"] == "planned"
    assert again["scenes"]["s05"]["cost"]["cu"] == 2 and again["totals"]["cu"] == 2
