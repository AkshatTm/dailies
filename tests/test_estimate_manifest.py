import copy
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import estimate as E  # noqa: E402
import manifest as M  # noqa: E402

SB0 = C.load_json(ROOT / "examples/sample/storyboard.json")


def sb_with_ai(engines):
    """Sample storyboard whose first len(engines) non-ai scenes become 4 s ai scenes with these engines."""
    sb = copy.deepcopy(SB0)
    for sc, eng in zip([s for s in sb["scenes"] if s["source"] == "remotion"], engines):
        sc["source"] = "ai"
        sc.pop("component"), sc.pop("props"), sc.pop("vo", None)
        sc["ai"] = {"engine": eng, "prompt": "p", "keyframe_from": None, "model_credit": "Model X"}
        sc["claims"] = []
    return sb


def write(tmp, name, data):
    p = tmp / name
    p.write_text(C.dumps_json(data), encoding="utf-8")
    return str(p)


# ---------------------------------------------------------------- estimate


def test_all_none_costs_zero():
    est = E.estimate(sb_with_ai(["none"] * 3), E.load_rates(None))
    assert est["total_cu"] == 0 and est["total_flow_credits"] == 0 and est["download_cu"] == 0


def test_sample_costs_zero(tmp_path, capsys):
    assert E.main(["--storyboard", str(ROOT / "examples/sample/storyboard.json")]) == 0
    assert "TOTAL: 0.00 CU" in capsys.readouterr().out


def test_colab_on_l4_matches_hand_calculation():
    rates = E.load_rates(None)
    est = E.estimate(sb_with_ai(["colab"] * 4), rates, "L4")
    # 4 shots x 6 min / 60 x 1.71  +  15 min download / 60 x 1.71
    expected = Decimal(4) * Decimal(6) / 60 * Decimal("1.71") + Decimal(15) / 60 * Decimal("1.71")
    assert est["total_cu"] == expected == Decimal("1.1115")
    assert est["colab_shots"] == 4


def test_other_gpus_use_their_rate():
    est = E.estimate(sb_with_ai(["colab"]), E.load_rates(None), "T4")
    assert est["total_cu"] == (Decimal(6) + 15) / 60 * Decimal("1.19")


def test_flow_credits_counted():
    est = E.estimate(sb_with_ai(["flow", "flow", "none"]), E.load_rates(None))
    assert est["total_flow_credits"] == 40 and est["total_cu"] == 0


def test_claude_sessions_formula():
    est = E.estimate(copy.deepcopy(SB0), E.load_rates(None))
    assert est["claude_sessions"] == 2  # 9 scenes -> ceil(9/12) + 1
    big = copy.deepcopy(SB0)
    big["scenes"] = big["scenes"] * 2  # 18 scenes (ids repeat; fine for the estimate)
    assert E.estimate(big, E.load_rates(None))["claude_sessions"] == 3


def test_exit_3_over_cu_cap(tmp_path):
    p = write(tmp_path, "sb.json", sb_with_ai(["colab"] * 4))
    assert E.main(["--storyboard", p, "--max-cu", "1"]) == 3
    assert E.main(["--storyboard", p, "--max-cu", "1.12"]) == 0
    assert E.main(["--storyboard", p, "--max-cu", "1.1115"]) == 0  # cap is inclusive


def test_exit_3_over_flow_cap(tmp_path):
    p = write(tmp_path, "sb.json", sb_with_ai(["flow", "flow"]))
    assert E.main(["--storyboard", p, "--max-flow-credits", "30"]) == 3
    assert E.main(["--storyboard", p, "--max-flow-credits", "40"]) == 0


def test_json_output_and_cap_error(tmp_path, capsys):
    p = write(tmp_path, "sb.json", sb_with_ai(["colab"] * 4))
    assert E.main(["--storyboard", p, "--max-cu", "1", "--json"]) == 3
    body = json.loads(capsys.readouterr().out)
    assert body["ok"] is False and body["errors"][0]["rule"] == "cap-exceeded" and "estimate" in body


def test_custom_rates_and_bad_inputs(tmp_path):
    rates = C.load_json(ROOT / "scripts/rates.json")
    rates["colab"]["units_per_hour"]["L4"] = 10
    r = write(tmp_path, "r.json", rates)
    p = write(tmp_path, "sb.json", sb_with_ai(["colab"]))
    assert E.main(["--storyboard", p, "--rates", r, "--max-cu", "2"]) == 3
    assert E.main(["--storyboard", p, "--gpu", "H100"]) == 2
    assert E.main(["--storyboard", str(tmp_path / "none.json")]) == 2
    assert E.main(["--storyboard", p, "--max-cu", "lots"]) == 2
    bad = write(tmp_path, "bad.json", {"colab": {}})
    assert E.main(["--storyboard", p, "--rates", bad]) == 2


def test_invalid_storyboard_exit_1(tmp_path):
    assert E.main(["--storyboard", write(tmp_path, "s.json", {"version": "1"})]) == 1


def test_rates_json_has_checked_on_and_known_gpus():
    rates = C.load_json(ROOT / "scripts/rates.json")
    assert rates["checked_on"] == "2026-03"
    assert set(rates["colab"]["units_per_hour"]) == {"T4", "L4", "A100", "G4"}


# ---------------------------------------------------------------- manifest


@pytest.fixture()
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "now", lambda: "2026-01-01T00:00:00Z")
    sb = write(tmp_path, "storyboard.json", sb_with_ai(["colab", "flow"]))
    return tmp_path, sb, str(tmp_path / "manifest.json")


def run(*a):
    return M.main(list(a))


def test_init_creates_planned_entries(ws):
    tmp, sb, mf = ws
    assert run("init", "--storyboard", sb, "--manifest", mf) == 0
    m = C.load_json(mf)
    assert list(m["scenes"]) == [s["id"] for s in C.load_json(sb)["scenes"]]
    assert all(e["status"] == "planned" and e["attempts"] == 0 for e in m["scenes"].values())
    assert m["scenes"]["s02"]["engine"] == "colab" and m["scenes"]["s03"]["engine"] == "flow"
    assert m["scenes"]["s01"]["engine"] == "remotion"  # title scenes render in Remotion
    assert m["storyboard_sha256"] == hashlib.sha256(Path(sb).read_bytes()).hexdigest()
    assert m["totals"] == {"cu": 0, "flow_credits": 0}
    assert not list(tmp.glob("*.tmp"))


def test_init_keeps_done_entries_and_drops_removed_scenes(ws):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s01", "--status", "done", "--output", "media/s01.mp4")
    run("set", "--manifest", mf, "--scene", "s04", "--status", "failed", "--error", "boom")
    data = C.load_json(sb)
    data["scenes"] = [s for s in data["scenes"] if s["id"] != "s09"]
    data["scenes"][-1]["duration_s"] += 10
    Path(sb).write_text(C.dumps_json(data), encoding="utf-8")
    run("init", "--storyboard", sb, "--manifest", mf)
    m = C.load_json(mf)
    assert m["scenes"]["s01"]["status"] == "done" and m["scenes"]["s01"]["output"] == "media/s01.mp4"
    assert m["scenes"]["s04"]["status"] == "planned"  # failed entries start over
    assert "s09" not in m["scenes"]


def test_init_resets_done_scene_whose_engine_changed(ws):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s02", "--status", "done", "--output", "media/s02.mp4")
    data = C.load_json(sb)
    data["scenes"][1]["ai"]["engine"] = "flow"
    Path(sb).write_text(C.dumps_json(data), encoding="utf-8")
    run("init", "--storyboard", sb, "--manifest", mf)
    assert C.load_json(mf)["scenes"]["s02"]["status"] == "planned"


def test_set_rendering_increments_attempts_and_stamps_time(ws):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s02", "--status", "rendering")
    run("set", "--manifest", mf, "--scene", "s02", "--status", "failed", "--error", "gpu lost")
    run("set", "--manifest", mf, "--scene", "s02", "--status", "rendering")
    e = C.load_json(mf)["scenes"]["s02"]
    assert e["attempts"] == 2 and e["status"] == "rendering" and e["error"] is None
    assert e["updated_at"] == "2026-01-01T00:00:00Z"


def test_set_fields_and_totals_recomputed(ws):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s02", "--status", "done", "--output", "media/s02.mp4", "--seed", "42",
        "--model", "ltx", "--cu", "0.5")
    run("set", "--manifest", mf, "--scene", "s03", "--status", "done", "--flow-credits", "20", "--cu", "0.25")
    m = C.load_json(mf)
    e = m["scenes"]["s02"]
    assert (e["seed"], e["model"], e["output"]) == (42, "ltx", "media/s02.mp4")
    assert m["totals"] == {"cu": Decimal("0.75"), "flow_credits": 20}
    run("set", "--manifest", mf, "--scene", "s02", "--cu", "0.1")  # setting again replaces, not adds
    assert C.load_json(mf)["totals"]["cu"] == Decimal("0.35")


def test_set_rejects_unknown_scene_bad_status_negative_cost(ws, capsys):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    assert run("set", "--manifest", mf, "--scene", "s99", "--status", "done") == 1
    assert run("set", "--manifest", mf, "--scene", "s01", "--status", "finished") == 1
    assert run("set", "--manifest", mf, "--scene", "s01", "--cu", "-1") == 1
    assert run("set", "--manifest", mf, "--scene", "s01", "--cu", "abc") == 2
    assert C.load_json(mf)["scenes"]["s01"]["status"] == "planned"


def test_next_skips_done_and_force_includes(ws, capsys):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    for sid in ("s01", "s02", "s05"):
        run("set", "--manifest", mf, "--scene", sid, "--status", "done")
    capsys.readouterr()
    run("next", "--manifest", mf)
    assert capsys.readouterr().out.split() == ["s03", "s04", "s06", "s07", "s08", "s09"]
    run("next", "--manifest", mf, "--force", "s05,s01")
    assert capsys.readouterr().out.split() == ["s01", "s03", "s04", "s05", "s06", "s07", "s08", "s09"]
    assert run("next", "--manifest", mf, "--force", "s77") == 1


def test_next_includes_failed_and_interrupted(ws, capsys):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s01", "--status", "rendering")
    run("set", "--manifest", mf, "--scene", "s02", "--status", "failed", "--error", "x")
    capsys.readouterr()
    run("next", "--manifest", mf)
    out = capsys.readouterr().out.split()
    assert "s01" in out and "s02" in out


def test_reset_returns_scene_to_planned(ws):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    run("set", "--manifest", mf, "--scene", "s01", "--status", "done", "--output", "media/s01.mp4")
    assert run("reset", "--manifest", mf, "--scene", "s01") == 0
    e = C.load_json(mf)["scenes"]["s01"]
    assert e["status"] == "planned" and e["output"] is None
    assert run("reset", "--manifest", mf, "--scene", "s99") == 1


def test_show_prints_table(ws, capsys):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    capsys.readouterr()
    assert run("show", "--manifest", mf) == 0
    out = capsys.readouterr().out
    assert "s01" in out and "planned" in out and "totals:" in out


def test_storyboard_change_warns(ws, capsys):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    Path(sb).write_text(Path(sb).read_text(encoding="utf-8") + " ", encoding="utf-8")
    capsys.readouterr()
    run("show", "--manifest", mf, "--storyboard", sb)
    assert "storyboard.json changed" in capsys.readouterr().err


def test_write_is_atomic(ws, monkeypatch):
    tmp, sb, mf = ws
    run("init", "--storyboard", sb, "--manifest", mf)
    before = Path(mf).read_text(encoding="utf-8")

    def boom(self, target):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", boom)
    with pytest.raises(OSError):
        run("set", "--manifest", mf, "--scene", "s01", "--status", "done")
    assert Path(mf).read_text(encoding="utf-8") == before  # original untouched, never half-written


def test_missing_or_corrupt_manifest_exit_2(ws):
    tmp, sb, mf = ws
    assert run("show", "--manifest", mf) == 2
    Path(mf).write_text("{broken", encoding="utf-8")
    assert run("show", "--manifest", mf) == 2
    Path(mf).write_text('{"version": "1"}', encoding="utf-8")
    assert run("show", "--manifest", mf) == 2


def test_sample_manifest_matches_sample_storyboard():
    m = C.load_json(ROOT / "examples/sample/manifest.json")
    sha = hashlib.sha256((ROOT / "examples/sample/storyboard.json").read_bytes()).hexdigest()
    assert m["storyboard_sha256"] == sha
    assert list(m["scenes"]) == [s["id"] for s in SB0["scenes"]]
