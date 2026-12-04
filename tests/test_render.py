"""render.py: gate before props, missing media, absolute paths, the plugin folder stays untouched, SRT parity."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import render as R  # noqa: E402

SAMPLE = ROOT / "examples/sample"


@pytest.fixture
def ws(tmp_path):
    repo = tmp_path / "my repo"  # a space in the path, as on the owner's machine
    shutil.copytree(SAMPLE / "sample_repo", repo)
    work = repo / ".dailies" / "sample"
    work.mkdir(parents=True)
    for name in ("storyboard.json", "claims.json", "brand.json"):
        shutil.copy(SAMPLE / name, work / name)
    return work


@pytest.fixture
def kit(tmp_path, monkeypatch):
    """A fake installed kit plus a recorder for external commands (no Node needed)."""
    monkeypatch.setenv("DAILIES_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(R, "_tool", lambda name: name)
    calls = []

    def fake_run(cmd, cwd, quiet=False):
        calls.append((cmd, Path(cwd)))
        if cmd[:2] == ["npm", "ci"]:
            (Path(cwd) / R.CLI_JS).parent.mkdir(parents=True, exist_ok=True)
            (Path(cwd) / R.CLI_JS).write_text("", encoding="utf-8")
        elif cmd[2] != "browser":
            Path(cmd[5]).write_bytes(b"x")  # the output path
        return 0

    monkeypatch.setattr(R, "_run", fake_run)
    return calls


def silence_off(work):
    """The sample uses own voiceover; most tests here are not about audio."""
    sb = json.loads((work / "storyboard.json").read_text(encoding="utf-8"))
    sb["voiceover"]["mode"] = "none"
    (work / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")


def put_media(work, *names):
    for n in names:
        (work / n).parent.mkdir(parents=True, exist_ok=True)
        (work / n).write_bytes(b"x")


def test_setup_copies_the_kit_into_the_cache_and_installs_once(kit):
    target = R.setup()
    assert target == R.kit_dir() and R.PLUGIN_ROOT not in target.parents
    assert (target / "src/Root.tsx").is_file() and (target / "sample/storyboard.json").is_file()
    assert (target / "package-lock.json").is_file() and not (target / "test").exists()
    R.setup()
    assert [c[0][0] for c in kit] == ["npm", "node"]  # install and browser download, once only
    assert kit[1][0][2:] == ["browser", "ensure"]
    assert kit[0][1] == target


def test_setup_refuses_a_cache_inside_the_plugin(monkeypatch):
    monkeypatch.setenv("DAILIES_HOME", str(R.PLUGIN_ROOT / "cache"))
    with pytest.raises(C.DailiesError):
        R.setup()
    assert not (R.PLUGIN_ROOT / "cache").exists()


def test_kit_sample_is_the_example_sample():
    for name in ("storyboard.json", "claims.json", "brand.json"):
        assert (ROOT / "remotion-kit/sample" / name).read_bytes().replace(b"\r\n", b"\n") == (
            SAMPLE / name).read_bytes().replace(b"\r\n", b"\n"), name
    root = (ROOT / "remotion-kit/src/Root.tsx").read_text(encoding="utf-8")
    assert "'../sample/storyboard.json'" in root and "examples/" not in root


def test_props_written_after_the_gate(ws, capsys):
    assert R.main(["props", "--workdir", str(ws), "--mode", "animatic"]) == 0
    props = C.load_json(ws / "out/props.json")
    assert props["mode"] == "animatic" and props["claims"]["claims"][0]["id"] == "c01" and "colors" in props["brand"]


def test_props_refuses_a_failed_claim(ws, capsys):
    (ws / "out").mkdir()
    claims = json.loads((ws / "claims.json").read_text(encoding="utf-8"))
    claims["claims"][0]["value"] = 39
    claims["claims"][0]["on_screen"] = "39 vessels"
    (ws / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
    assert R.main(["props", "--workdir", str(ws), "--mode", "animatic"]) == 1
    assert "value-mismatch" in capsys.readouterr().out
    assert not (ws / "out/props.json").exists()


def test_props_refuses_an_unsourced_number(ws, capsys):
    sb = json.loads((ws / "storyboard.json").read_text(encoding="utf-8"))
    sb["scenes"][0]["vo"] = "Used by 500 harbours."
    (ws / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")
    assert R.main(["props", "--workdir", str(ws), "--mode", "animatic"]) == 1
    assert "number-lock" in capsys.readouterr().out


def test_repo_edit_after_planning_blocks_the_render(ws, kit, capsys):
    R.setup()
    summary = ws.parent.parent / "eval_results/summary.json"
    summary.write_text(summary.read_text(encoding="utf-8").replace("38", "41"), encoding="utf-8")
    assert R.main(["video", "--workdir", str(ws), "--composition", "Animatic"]) == 1
    assert len(kit) == 2  # only the install and browser download; Remotion never rendered


def test_missing_media_is_listed(ws, capsys):
    assert R.main(["props", "--workdir", str(ws), "--json"]) == 1
    body = json.loads(capsys.readouterr().out)
    assert {e["rule"] for e in body["errors"]} == {"missing-media"}
    assert any("media/s04.mp4" in e["message"] for e in body["errors"])


def test_video_uses_absolute_paths(ws, kit, monkeypatch, capsys):
    R.setup()
    silence_off(ws)
    put_media(ws, "media/s04.mp4")
    monkeypatch.chdir(ws.parent.parent)
    assert R.main(["video", "--workdir", ".dailies/sample", "--composition", "Main-16x9"]) == 0
    cmd, cwd = kit[-1]
    assert cwd == R.kit_dir() and cmd[2:5] == ["render", "src/index.ts", "Main-16x9"]
    assert Path(cmd[5]) == ws.resolve() / "out/sample-16x9.mp4"
    opts = dict(a.split("=", 1) for a in cmd[6:])
    assert Path(opts["--props"]).is_absolute() and Path(opts["--public-dir"]) == ws.resolve()


def test_still_scale_and_out_name(ws, kit):
    R.setup()
    silence_off(ws)
    put_media(ws, "media/s04.mp4")
    base = ["still", "--workdir", str(ws), "--composition", "Main-16x9", "--frame", "30"]
    assert R.main(base + ["--out", "thumb.png", "--scale", "0.6667"]) == 0
    cmd = kit[-1][0]
    assert cmd[2] == "still" and "--frame=30" in cmd and "--scale=0.6667" in cmd
    assert R.main(base + ["--out", "../escape.png"]) == 2


def test_render_without_setup_is_a_usage_error(ws, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("DAILIES_HOME", str(tmp_path / "empty"))
    assert R.main(["video", "--workdir", str(ws), "--composition", "Animatic"]) == 2
    assert "render.py setup" in capsys.readouterr().err


def test_failed_render_leaves_no_stale_output(ws, kit, monkeypatch):
    R.setup()
    (ws / "out").mkdir()
    (ws / "out/animatic.mp4").write_bytes(b"old")
    monkeypatch.setattr(R, "_run", lambda cmd, cwd, quiet=False: 1)
    assert R.main(["video", "--workdir", str(ws), "--composition", "Animatic"]) == 1
    assert not (ws / "out/animatic.mp4").exists()


@pytest.mark.parametrize("vector", json.loads((ROOT / "tests/vectors/srt.json").read_text(encoding="utf-8")),
                         ids=lambda v: v["name"])
def test_srt_vectors(vector):
    assert R.build_srt(vector["scenes"]) == vector["srt"]


def test_srt_file(ws):
    assert R.main(["srt", "--workdir", str(ws)]) == 0
    text = (ws / "out/sample.srt").read_text(encoding="utf-8")
    assert text.startswith("1\n00:00:00,000 --> 00:00:04,800\nMeet Tidewatch.\n")
