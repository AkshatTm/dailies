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

SAMPLE = ROOT / "examples" / "sample"
SB0 = C.load_json(SAMPLE / "storyboard.json")
CL0 = C.load_json(SAMPLE / "claims.json")


def fresh():
    return copy.deepcopy(SB0), copy.deepcopy(CL0)


def rules(sb, cl, repo=None):
    res = V.validate(sb, cl, repo)
    return {e["rule"] for e in res["errors"]}, res


def scene(sb, sid):
    return next(s for s in sb["scenes"] if s["id"] == sid)


def test_sample_passes():
    r, res = rules(*fresh(), repo=SAMPLE / "sample_repo")
    assert r == set()
    assert any(e["scene"] == "s08" for e in res["exemptions"])


# ---------------------------------------------------------------- rule 1: schema


def test_rule1_schema_fail():
    sb, cl = fresh()
    sb["duration_s"] = 10
    assert "schema" in rules(sb, cl)[0]
    sb, cl = fresh()
    cl["claims"][0]["id"] = "bad"
    assert "schema" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 2: ids and references


def test_rule2_duplicate_scene_id():
    sb, cl = fresh()
    sb["scenes"][1]["id"] = "s01"
    assert "duplicate-id" in rules(sb, cl)[0]


def test_rule2_duplicate_claim_id():
    sb, cl = fresh()
    cl["claims"][1]["id"] = "c01"
    assert "duplicate-id" in rules(sb, cl)[0]


def test_rule2_unknown_claim_reference():
    sb, cl = fresh()
    scene(sb, "s03")["claims"].append("c99")
    assert "unknown-claim" in rules(sb, cl)[0]


def test_rule2_unused_claim_is_warning_only():
    sb, cl = fresh()
    cl["claims"].append({"id": "c09", "on_screen": "7 things", "value": 7,
                         "source": {"path": "README.md", "locator": {"kind": "regex", "value": "handles (\\d+) things"}},
                         "match": {"kind": "exact"}})
    r, res = rules(sb, cl)
    assert r == set()
    assert any(w["rule"] == "unused-claim" for w in res["warnings"])


# ---------------------------------------------------------------- rule 3: durations


def test_rule3_duration_sum():
    sb, cl = fresh()
    sb["duration_s"] = 70
    assert "duration-sum" in rules(sb, cl)[0]


def test_rule3_within_half_second_ok():
    sb, cl = fresh()
    sb["duration_s"] = 60.4
    assert "duration-sum" not in rules(sb, cl)[0]
    sb["duration_s"] = 60.6
    assert "duration-sum" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 4: shares


def test_rule4_capture_share():
    sb, cl = fresh()
    scene(sb, "s04")["duration_s"] = 7
    scene(sb, "s09")["duration_s"] = 8
    assert "capture-share" in rules(sb, cl)[0]


def test_rule4_capture_exactly_ten_percent_ok():
    r, _ = rules(*fresh())
    assert "capture-share" not in r  # 5 s of 60 s


def test_rule4_ai_share_and_shot_length():
    sb, cl = fresh()
    s = scene(sb, "s05")
    s["duration_s"] = 6
    scene(sb, "s09")["duration_s"] = 8
    r, _ = rules(sb, cl)
    assert "ai-shot-length" in r
    sb, cl = fresh()
    for sid in ("s02", "s03", "s06"):  # three more 4 s ai scenes: 16 s > 20% of 60
        sc = scene(sb, sid)
        sc["source"] = "ai"
        sc.pop("component"), sc.pop("props"), sc.pop("vo", None)
        sc["ai"] = {"engine": "none", "prompt": "x", "keyframe_from": None}
        sc["duration_s"] = 4
        sc["claims"] = []
        sc["beat"] = "Mood"
    scene(sb, "s07")["duration_s"] = 8
    scene(sb, "s09")["duration_s"] = 20
    r, _ = rules(sb, cl)
    assert "ai-share" in r


def _more_ai(sb):
    """Turn three more sample scenes into 4 s ai scenes: 16 s of ai in 60 s (27%)."""
    for sid in ("s02", "s03", "s06"):
        sc = scene(sb, sid)
        sc["source"] = "ai"
        sc.pop("component"), sc.pop("props"), sc.pop("vo", None)
        sc["ai"] = {"engine": "none", "prompt": "x", "keyframe_from": None}
        sc["duration_s"] = 4
        sc["claims"] = []
        sc["beat"] = "Mood"
    scene(sb, "s07")["duration_s"] = 8
    scene(sb, "s09")["duration_s"] = 20


def test_rule4_ai_share_max_raises_the_cap_to_forty_percent():
    sb, cl = fresh()
    _more_ai(sb)
    sb["ai_share_max"] = 0.4
    r, res = rules(sb, cl)
    assert "ai-share" not in r and "schema" not in r, res["errors"]
    sb["ai_share_max"] = 0.25  # 27% is over a 25% cap
    r, _ = rules(sb, cl)
    assert "ai-share" in r


def test_rule4_ai_share_max_cannot_pass_forty_percent():
    sb, cl = fresh()
    sb["ai_share_max"] = 0.5
    r, _ = rules(sb, cl)
    assert "schema" in r


# ---------------------------------------------------------------- rule 5: transitions and references


def test_rule5_consecutive_fades():
    sb, cl = fresh()
    scene(sb, "s05")["transition_out"] = {"type": "fade"}
    scene(sb, "s06")["transition_out"] = {"type": "fade"}
    assert "consecutive-fade" in rules(sb, cl)[0]


def test_rule5_non_consecutive_fades_ok():
    sb, cl = fresh()
    assert "consecutive-fade" not in rules(sb, cl)[0]


def test_rule5_bad_transition_target_and_keyframe():
    sb, cl = fresh()
    scene(sb, "s02")["transition_out"] = {"type": "match-cut", "to": "s77"}
    assert "bad-reference" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s05")["ai"]["keyframe_from"] = "s77"
    assert "bad-reference" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s05")["ai"]["keyframe_from"] = "s05"
    assert "bad-reference" in rules(sb, cl)[0]


def test_rule5_valid_references_ok():
    sb, cl = fresh()
    scene(sb, "s02")["transition_out"] = {"type": "match-cut", "to": "s03"}
    scene(sb, "s05")["ai"]["keyframe_from"] = "s03"
    assert "bad-reference" not in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 6: vo length


def test_rule6_vo_length():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Meet Tidewatch the friendly harbour tool that watches ships all day and night"
    assert "vo-too-long" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Meet Tidewatch the friendly harbour tool that watches ships all day"  # 11 words
    assert "vo-too-long" not in rules(sb, cl)[0]
    scene(sb, "s01")["vo"] = "Meet Tidewatch the friendly harbour tool that watches ships all day long"  # 12
    assert "vo-too-long" not in rules(sb, cl)[0]
    scene(sb, "s01")["vo"] = "Meet Tidewatch the friendly harbour tool that watches ships all day long ok"  # 13
    assert "vo-too-long" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 7: components


def test_rule7_unknown_component():
    sb, cl = fresh()
    scene(sb, "s02")["component"] = "Spinner"
    assert "unknown-component" in rules(sb, cl)[0]


def test_rule7_statcard_literal_value():
    sb, cl = fresh()
    scene(sb, "s03")["props"] = {"claimId": "c01", "label": "vessels", "value": 38}
    assert "statcard-literal" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s03")["props"] = {"label": "vessels"}
    assert "statcard-literal" in rules(sb, cl)[0]


def test_rule7_statcard_claim_not_on_scene():
    sb, cl = fresh()
    scene(sb, "s03")["claims"] = []
    r, _ = rules(sb, cl)
    assert "statcard-claim" in r


def test_rule7_statcard_unknown_claim_id():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["claimId"] = "c88"
    assert "unknown-claim" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 8: number lock


def test_rule8_wrong_digit_number_in_vo():
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = "39 vessels tracked."
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_unsourced_number_in_vo():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Used by 500 harbours."
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_claim_on_a_different_scene_does_not_count():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Meet 38 vessels."  # c01 is on s03, not s01
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_spelled_numbers_detected():
    for vo, bad in [("Thirty-eight vessels.", False), ("Thirty-nine vessels.", True), ("thirty eight", False),
                    ("Four stages.", True), ("Ninety four point two percent", True),
                    ("Twice as fast.", True), ("A dozen feeds.", True), ("Zero errors.", True),
                    ("One hundred and twelve ms", True)]:
        sb, cl = fresh()
        scene(sb, "s03")["vo"] = vo
        assert ("number-lock" in rules(sb, cl)[0]) == bad, vo


def test_rule8_spelled_decimal_matches_claim():
    sb, cl = fresh()
    scene(sb, "s06")["vo"] = "Ninety-four point two percent."
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_vo_rounding_is_not_accepted():
    sb, cl = fresh()
    scene(sb, "s06")["vo"] = "Nearly 94 percent."  # display number is 94.2
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_string_props_scanned():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["label"] = "99 vessels"
    assert "number-lock" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s02")["props"]["nodes"] = ["Step 1", "Step two"]
    assert "number-lock" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s08")["props"]["text"] = "Nine lives"
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_numeric_props_scanned_and_nested():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["extra"] = {"deep": [1, {"x": 77}]}
    r, res = rules(sb, cl)
    assert "number-lock" in r
    paths = [e["path"] for e in res["errors"] if e["rule"] == "number-lock"]
    assert any(p.endswith("/props/extra/deep/1/x") for p in paths)


def test_rule8_numeric_prop_equal_to_display_number_ok():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["decoy"] = 38  # equals c01's display number
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_layout_allowlist_skipped():
    sb, cl = fresh()
    scene(sb, "s03")["props"].update({"delay_s": 2, "stagger": 0.1, "fontSize": 64, "index": 3})
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_layout_allowlist_only_by_key():
    sb, cl = fresh()
    scene(sb, "s03")["props"].update({"width": 64})
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_boolean_props_ignored():
    sb, cl = fresh()
    scene(sb, "s03")["props"]["showSource"] = False
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_exempt_number_with_reason_ok_and_reported():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Four stages."
    scene(sb, "s01")["exempt_numbers"] = [{"value": 4, "reason": "structural count of pipeline stages"}]
    r, res = rules(sb, cl)
    assert "number-lock" not in r
    assert {"scene": "s01", "value": 4, "reason": "structural count of pipeline stages"} in res["exemptions"]


def test_rule8_exempt_spelled_value_ok():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Four stages."
    scene(sb, "s01")["exempt_numbers"] = [{"value": "four", "reason": "stage count"}]
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_exempt_without_reason_fails():
    for reason in ("", "   "):
        sb, cl = fresh()
        scene(sb, "s01")["vo"] = "Four stages."
        scene(sb, "s01")["exempt_numbers"] = [{"value": 4, "reason": reason}]
        r, _ = rules(sb, cl)
        assert "exempt-reason" in r and "number-lock" in r  # the number is NOT exempted either


def test_rule8_exempt_is_per_scene_and_per_value():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Four stages."
    scene(sb, "s02")["exempt_numbers"] = [{"value": 4, "reason": "other scene"}]
    assert "number-lock" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Five stages."
    scene(sb, "s01")["exempt_numbers"] = [{"value": 4, "reason": "wrong number"}]
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_exempt_non_number_invalid():
    sb, cl = fresh()
    scene(sb, "s01")["exempt_numbers"] = [{"value": "banana", "reason": "x"}]
    assert "exempt-invalid" in rules(sb, cl)[0]


def test_rule8_unused_exemption_warns():
    sb, cl = fresh()
    scene(sb, "s01")["exempt_numbers"] = [{"value": 9, "reason": "nothing here uses it"}]
    r, res = rules(sb, cl)
    assert any(w["rule"] == "unused-exemption" for w in res["warnings"])


def test_rule8_title_text_and_ai_none_beat_scanned():
    sb, cl = fresh()
    scene(sb, "s01")["title"]["text"] = "Top 10 harbours"
    assert "number-lock" in rules(sb, cl)[0]
    sb, cl = fresh()
    scene(sb, "s05")["beat"] = "Mood shot of 3 ships"
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_end_card_numbers_rejected():
    sb, cl = fresh()
    sb["end_card"]["cta"] = "Join 500 users"
    assert "number-lock" in rules(sb, cl)[0]
    sb, cl = fresh()
    sb["end_card"]["team"] = ["Dev One"]
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_identifier_props_skipped():
    sb, cl = fresh()
    scene(sb, "s09")["props"]["repoUrl"] = sb["end_card"]["repo_url"] = "github.com/example/tidewatch2"
    scene(sb, "s09")["props"]["src"] = "media/s09.mp4"
    assert "number-lock" not in rules(sb, cl)[0]


def test_rule8_digits_glued_to_letters_still_counted():
    for vo in ("5x faster", "10k users", "99th percentile", "3ms"):
        sb, cl = fresh()
        scene(sb, "s01")["vo"] = vo
        assert "number-lock" in rules(sb, cl)[0], vo


def test_rule8_thousands_separator_matches():
    sb, cl = fresh()
    cl["claims"][0]["value"] = 1234
    cl["claims"][0]["on_screen"] = "1,234 vessels"
    scene(sb, "s03")["vo"] = "1,234 vessels."
    assert rules(sb, cl)[0] == set()
    scene(sb, "s03")["vo"] = "1,2 vessels."
    assert "number-lock" in rules(sb, cl)[0]


def test_rule8_string_claim_numbers_allowed():
    sb, cl = fresh()
    cl["claims"].append({"id": "c05", "on_screen": "Version 2.3", "value": "2.3",
                         "source": {"path": "package.json", "locator": {"kind": "regex", "value": "\"version\": \"(.*)\""}},
                         "match": {"kind": "exact"}})
    scene(sb, "s01")["claims"] = ["c05"]
    scene(sb, "s01")["vo"] = "Version 2.3."
    assert rules(sb, cl)[0] == set()
    scene(sb, "s01")["vo"] = "Version 2.4."
    assert "number-lock" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 9: on_screen


def test_rule9_missing_display_number():
    sb, cl = fresh()
    cl["claims"][0]["on_screen"] = "all the vessels"
    assert "on-screen-number" in rules(sb, cl)[0]


def test_rule9_other_number_present():
    sb, cl = fresh()
    cl["claims"][0]["on_screen"] = "38 vessels in 2 areas"
    assert "on-screen-number" in rules(sb, cl)[0]


def test_rule9_wrong_number():
    sb, cl = fresh()
    cl["claims"][0]["on_screen"] = "39 vessels in the area"
    assert "on-screen-number" in rules(sb, cl)[0]


def test_rule9_scaled_display_number():
    sb, cl = fresh()
    cl["claims"][1]["on_screen"] = "0.942 scene accuracy"  # display number is 94.2, not 0.942
    assert "on-screen-number" in rules(sb, cl)[0]
    sb, cl = fresh()
    cl["claims"][1]["on_screen"] = "94% scene accuracy"  # rounded away from 94.2
    assert "on-screen-number" in rules(sb, cl)[0]


def test_rule9_spelled_other_number():
    sb, cl = fresh()
    cl["claims"][0]["on_screen"] = "38 vessels, two areas"
    assert "on-screen-number" in rules(sb, cl)[0]


# ---------------------------------------------------------------- rule 10: model credit


def test_rule10_model_credit_required_for_colab_and_flow():
    for engine in ("colab", "flow"):
        sb, cl = fresh()
        scene(sb, "s05")["ai"]["engine"] = engine
        assert "model-credit" in rules(sb, cl)[0]
        scene(sb, "s05")["ai"]["model_credit"] = "  "
        assert "model-credit" in rules(sb, cl)[0]
        scene(sb, "s05")["ai"]["model_credit"] = "Some Model"
        assert "model-credit" not in rules(sb, cl)[0]


def test_rule10_none_engine_needs_no_credit():
    assert "model-credit" not in rules(*fresh())[0]


# ---------------------------------------------------------------- claim paths


def test_claim_path_escape_and_secret_flagged():
    for p in ("../x.json", "/etc/passwd", ".env", "a/id_rsa", "C:\\x.json"):
        sb, cl = fresh()
        cl["claims"][0]["source"]["path"] = p
        assert "claim-path" in rules(sb, cl)[0], p


# ---------------------------------------------------------------- --extract


REPLY = """Sure! Here is the plan.

Some prose with a stray block:

```text
not json
```

```json
{"hello": "world"}
```

Storyboard:

```json
%s
```

And the claims file:

```json
%s
```

Let me know what you think.
"""


def _reply(sb, cl):
    return REPLY % (C.dumps_json(sb), C.dumps_json(cl))


def test_extract_with_prose_around(tmp_path):
    sb, cl = fresh()
    chat = tmp_path / "chat.md"
    chat.write_text(_reply(sb, cl), encoding="utf-8")
    out = tmp_path / "out"
    a, b = V.run_extract(str(chat), str(out))
    assert C.load_json(a) == sb and C.load_json(b) == cl
    assert V.main(["--extract", str(chat), "--outdir", str(out), "--json"]) == 0


def test_extract_preserves_decimals_exactly(tmp_path):
    sb, cl = fresh()
    chat = tmp_path / "chat.md"
    chat.write_text(_reply(sb, cl), encoding="utf-8")
    V.run_extract(str(chat), str(tmp_path / "o"))
    assert '"value": 0.942' in (tmp_path / "o" / "claims.json").read_text(encoding="utf-8")


def test_extract_missing_block_exits_1_with_hint(tmp_path, capsys):
    chat = tmp_path / "chat.md"
    chat.write_text("I could not do it.\n```json\n{\"scenes\": []}\n```\n", encoding="utf-8")
    assert V.main(["--extract", str(chat), "--outdir", str(tmp_path / "o")]) == 1
    out = capsys.readouterr().out
    assert "extract-missing" in out and "claims" in out and "Ask the chat" in out


def test_extract_malformed_json_block_skipped(tmp_path):
    sb, cl = fresh()
    bad = "```json\n{ not valid\n```\n"
    chat = tmp_path / "chat.md"
    chat.write_text(bad + _reply(sb, cl), encoding="utf-8")
    assert V.main(["--extract", str(chat), "--outdir", str(tmp_path / "o")]) == 0


def test_extract_tilde_fence_and_crlf(tmp_path):
    sb, cl = fresh()
    text = _reply(sb, cl).replace("```json", "~~~json").replace("```", "~~~").replace("\n", "\r\n")
    chat = tmp_path / "chat.md"
    chat.write_bytes(text.encode("utf-8"))
    assert V.main(["--extract", str(chat), "--outdir", str(tmp_path / "o")]) == 0


def test_extract_then_failing_rules_exit_1(tmp_path):
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = "Thirty-nine vessels."
    chat = tmp_path / "chat.md"
    chat.write_text(_reply(sb, cl), encoding="utf-8")
    assert V.main(["--extract", str(chat), "--outdir", str(tmp_path / "o")]) == 1


def test_extract_needs_outdir_and_existing_file(tmp_path):
    assert V.main(["--extract", str(tmp_path / "x.md")]) == 2
    assert V.main(["--extract", str(tmp_path / "x.md"), "--outdir", str(tmp_path)]) == 2


# ---------------------------------------------------------------- CLI


def test_cli_json_output_and_exit_codes(tmp_path, capsys):
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = "39 vessels."
    (tmp_path / "s.json").write_text(C.dumps_json(sb), encoding="utf-8")
    (tmp_path / "c.json").write_text(C.dumps_json(cl), encoding="utf-8")
    assert V.main(["--storyboard", str(tmp_path / "s.json"), "--claims", str(tmp_path / "c.json"), "--json"]) == 1
    body = json.loads(capsys.readouterr().out)
    assert body["ok"] is False and body["errors"][0]["rule"] == "number-lock"
    assert {"file", "path", "rule", "message", "fix"} <= set(body["errors"][0])


def test_cli_usage_errors(tmp_path):
    assert V.main([]) == 2
    assert V.main(["--storyboard", str(tmp_path / "no.json"), "--claims", str(tmp_path / "no2.json")]) == 2


def test_cli_human_line_format(tmp_path, capsys):
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = "39 vessels."
    (tmp_path / "s.json").write_text(C.dumps_json(sb), encoding="utf-8")
    (tmp_path / "c.json").write_text(C.dumps_json(cl), encoding="utf-8")
    V.main(["--storyboard", str(tmp_path / "s.json"), "--claims", str(tmp_path / "c.json")])
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("ERROR ") and " number-lock: " in line and ". Fix: " in line and "/scenes/2/vo" in line


# ---------------------------------------------------------------- number-word unit tests


@pytest.mark.parametrize("text,expected", [
    ("thirty-eight vessels", ["38"]), ("one hundred and two", ["102"]), ("one two three", ["1", "2", "3"]),
    ("two thousand five hundred", ["2500"]), ("three million", ["3000000"]), ("a hundred percent", ["100"]),
    ("someone none once", []), ("94.2% of 1,234", ["94.2", "1234"]), ("nineteen hundred", ["1900"]),
    ("forty two", ["42"]), ("twenty twenty", ["20", "20"]), ("seven eleven", ["7", "11"]),
])
def test_find_numbers(text, expected):
    assert [str(n) for n in C.find_numbers(text)] == expected
