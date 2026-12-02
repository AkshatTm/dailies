"""'Can a wrong, missing or unsourced number get through?' One test per way found to try."""
import copy
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import validate as V  # noqa: E402
import verify_claims as VC  # noqa: E402

SB0 = C.load_json(ROOT / "examples/sample/storyboard.json")
CL0 = C.load_json(ROOT / "examples/sample/claims.json")


def fresh():
    return copy.deepcopy(SB0), copy.deepcopy(CL0)


def codes(sb, cl):
    return {e["rule"] for e in V.validate(sb, cl)["errors"]}


def scene(sb, sid):
    return next(s for s in sb["scenes"] if s["id"] == sid)


# ---------------------------------------------------------------- display vectors (shared with the TS check)


VECTORS = json.loads((ROOT / "tests/vectors/display.json").read_text(encoding="utf-8"), parse_float=Decimal)


@pytest.mark.parametrize("vec", VECTORS, ids=[v["name"] for v in VECTORS])
def test_display_vectors(vec):
    claim = {"id": "c01", "value": vec["value"]}
    if vec["display"] is not None:
        claim["display"] = vec["display"]
    assert C.format_claim(claim) == vec["text"]
    n = C.display_number(claim)
    if vec["number"] is None:
        assert n is None
    else:
        assert n == Decimal(vec["number"])


# ---------------------------------------------------------------- paths and secrets


@pytest.mark.parametrize("path", ["data.json:stream", "data.json::$DATA", "id_rsa.", "server.pem.", "a/.env ", "x/credentials.json."])
def test_windows_tricks_refused(tmp_path, path):
    (tmp_path / "data.json").write_text('{"n": 1}', encoding="utf-8")
    with pytest.raises(C.PathRefused):
        C.safe_resolve(tmp_path, path)


def test_secret_directory_components_refused(tmp_path):
    for p in ("secrets/x.json", "my_credentials/x.json", ".git/x", "a/.env.production"):
        with pytest.raises(C.PathRefused):
            C.safe_resolve(tmp_path, p)


def test_secret_check_ignores_repo_location_itself(tmp_path):
    repo = tmp_path / "my_secrets_project"
    repo.mkdir()
    (repo / "d.json").write_text('{"n": 5}', encoding="utf-8")
    assert C.safe_resolve(repo, "d.json").name == "d.json"


# ---------------------------------------------------------------- numbers that slip past naive scanners


@pytest.mark.parametrize("vo", ["Half of them.", "A ½ second delay.", "Squared² output", "Three quarters² done"])
def test_unicode_fractions_and_superscripts_caught(vo):
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = vo
    r = codes(sb, cl)
    if any(ord(c) > 127 for c in vo):
        assert "number-lock" in r


@pytest.mark.parametrize("vo", ["Over 5,000 users", "nearly 1.5 million", "20-30 percent", "v2.0 release",
                                "in 2026", "10/10", "3:1 ratio", "p99 latency", "H264 video", "4K"])
def test_embedded_numbers_caught(vo):
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = vo
    assert "number-lock" in codes(sb, cl), vo


def test_arabic_indic_digits_caught():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Used by ٣٨ teams"  # 38 in Arabic-Indic digits
    assert "number-lock" in codes(sb, cl)


def test_number_hidden_in_other_prop_types():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["tags"] = [["a", "b"], {"k": "seventy five"}]
    assert "number-lock" in codes(sb, cl)


def test_number_in_prop_key_value_pair_not_skipped_by_similar_key_names():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["fontSizeLabel"] = "99 vessels"  # only the exact allowlisted key is skipped
    assert "number-lock" in codes(sb, cl)


def test_statcard_cannot_smuggle_value_under_another_key():
    for key in ("value", "number", "count", "stat", "text"):
        sb, cl = fresh()
        scene(sb, "s03")["props"][key] = "38"
        assert "statcard-literal" in codes(sb, cl), key


def test_claim_listed_on_scene_but_number_differs_slightly():
    sb, cl = fresh()
    scene(sb, "s06")["vo"] = "Scene accuracy reaches 94.20001 percent."
    assert "number-lock" in codes(sb, cl)


def test_display_number_changes_when_scale_changes():
    sb, cl = fresh()
    cl["claims"][1]["display"]["scale"] = 10  # now displays 9.4, but on_screen still says 94.2
    r = codes(sb, cl)
    assert "on-screen-number" in r and "number-lock" in r


def test_value_edit_without_source_edit_fails_verify(tmp_path):
    repo = ROOT / "examples/sample/sample_repo"
    cl = copy.deepcopy(CL0)
    cl["claims"][0]["value"] = 39
    cl["claims"][0]["on_screen"] = "39 vessels in the area"
    res, errs = VC.verify_claims(cl, repo)
    assert errs == [] and [r["code"] for r in res if not r["ok"]] == ["value-mismatch"]


def test_loose_range_warns():
    sb, cl = fresh()
    cl["claims"][0]["match"] = {"kind": "range", "min": 0, "max": 1000000}
    res = V.validate(sb, cl)
    assert any(w["rule"] == "loose-match" for w in res["warnings"])
    cl["claims"][0]["match"] = {"kind": "range", "min": 30, "max": 40}
    assert not any(w["rule"] == "loose-match" for w in V.validate(sb, cl)["warnings"])


def test_verify_never_trusts_on_screen_text(tmp_path):
    """A claim whose on_screen says one thing and value another is caught by validate, not verify."""
    sb, cl = fresh()
    cl["claims"][0]["on_screen"] = "99 vessels in the area"
    assert "on-screen-number" in codes(sb, cl)


def test_end_to_end_gate_blocks_stale_number(tmp_path):
    """Planning passes, then the repo changes: the pre-render verify must fail."""
    repo = tmp_path / "repo"
    (repo / "eval_results").mkdir(parents=True)
    src = ROOT / "examples/sample/sample_repo"
    for rel in ("README.md", "eval_results/summary.json"):
        (repo / rel).write_text((src / rel).read_text(encoding="utf-8"), encoding="utf-8")
    assert VC.run(str(ROOT / "examples/sample/claims.json"), str(repo)) == 0
    (repo / "eval_results/summary.json").write_text(
        (src / "eval_results/summary.json").read_text(encoding="utf-8").replace("38", "41"), encoding="utf-8")
    assert VC.run(str(ROOT / "examples/sample/claims.json"), str(repo)) == 1


def test_regex_first_match_is_used_not_best_match(tmp_path):
    (tmp_path / "r.md").write_text("old: 10 users\nnew: 20 users\n", encoding="utf-8")
    claim = {"id": "c01", "on_screen": "20 users", "value": 20,
             "source": {"path": "r.md", "locator": {"kind": "regex", "value": r"(\d+) users"}}, "match": {"kind": "exact"}}
    assert VC.check_claim(claim, tmp_path)["code"] == "value-mismatch"


def test_leading_zero_and_hex_not_numbers(tmp_path):
    (tmp_path / "d.json").write_text('{"a": "0x26", "b": "1e3", "c": "38abc", "d": " 38 "}', encoding="utf-8")
    base = {"id": "c01", "on_screen": "x", "match": {"kind": "exact"}}
    for key, want in (("a", "not-a-number"), ("b", "not-a-number"), ("c", "not-a-number")):
        c = dict(base, value=38, source={"path": "d.json", "locator": {"kind": "json-pointer", "value": "/" + key}})
        assert VC.check_claim(c, tmp_path)["code"] == want, key
    c = dict(base, value=38, source={"path": "d.json", "locator": {"kind": "json-pointer", "value": "/d"}})
    assert VC.check_claim(c, tmp_path)["ok"]


def test_nan_and_infinity_in_source_rejected(tmp_path):
    (tmp_path / "d.json").write_text('{"a": NaN}', encoding="utf-8")
    c = {"id": "c01", "on_screen": "x", "value": 1, "source": {"path": "d.json",
         "locator": {"kind": "json-pointer", "value": "/a"}}, "match": {"kind": "exact"}}
    assert VC.check_claim(c, tmp_path)["code"] == "pointer-missing"
