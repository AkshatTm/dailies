"""Phase 2 kit and lock changes: grouping, default decimals, lakh/crore, Screenshot, disclaimer, audio, clips."""
import copy
import json
import shutil
import struct
import sys
import wave
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import render as R  # noqa: E402
import validate as V  # noqa: E402

SAMPLE = ROOT / "examples/sample"
SB0 = C.load_json(SAMPLE / "storyboard.json")
CL0 = C.load_json(SAMPLE / "claims.json")


def fresh():
    return copy.deepcopy(SB0), copy.deepcopy(CL0)


def scene(sb, sid):
    return next(s for s in sb["scenes"] if s["id"] == sid)


def errors(sb, cl, repo=None):
    return V.validate(sb, cl, repo)["errors"]


def codes(sb, cl, repo=None):
    return {e["rule"] for e in errors(sb, cl, repo)}


@pytest.mark.parametrize("text,number", [("29,677", 29677), ("2,96,770", 296770), ("12,34,56,789", 123456789)])
def test_grouped_numbers_read_as_one_number(text, number):
    assert C.parse_number(text) == number
    assert C.find_numbers(f"{text} risks found") == [number]


def test_number_lists_are_not_merged():
    assert C.find_numbers("1,2 and 38, 39") == [1, 2, 38, 39]


@pytest.mark.parametrize("grouping,shown", [("intl", "296,770"), ("indian", "2,96,770")])
def test_grouped_form_accepted_by_the_lock(grouping, shown):
    sb, cl = fresh()
    cl["claims"][0].update(value=296770, on_screen=f"{shown} vessels", display={"grouping": grouping})
    scene(sb, "s03")["vo"] = f"{shown} vessels tracked."
    assert not codes(sb, cl) & {"number-lock", "on-screen-number"}


@pytest.mark.parametrize("vo", ["38 lakh vessels.", "38 crore vessels.", "two lakh vessels.", "Lakhs of vessels."])
def test_indian_multipliers_cannot_slip_through(vo):
    sb, cl = fresh()
    scene(sb, "s03")["vo"] = vo
    assert "number-lock" in codes(sb, cl)


def test_vague_quantity_message():
    sb, cl = fresh()
    scene(sb, "s01")["vo"] = "Trusted by thousands."
    assert any("vague quantity 'thousands'" in e["message"] and "exact number" in e["fix"] for e in errors(sb, cl))


def test_default_decimals_keep_stored_precision():
    claim = {"value": Decimal("0.774")}
    assert C.format_claim(claim) == "0.774" and C.display_number(claim) == Decimal("0.774")


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    shutil.copytree(SAMPLE / "sample_repo", r)
    (r / "docs/shots").mkdir(parents=True)
    (r / "docs/shots/a.png").write_bytes(b"png")
    return r


def shot(props):
    sb, cl = fresh()
    s = scene(sb, "s05")
    del s["ai"]
    s.update(source="remotion", component="Screenshot", props=props)
    return sb, cl


def test_screenshot_accepted(repo):
    assert errors(*shot({"src": "docs/shots/a.png", "pan": "left", "fit": "cover"}), repo) == []


@pytest.mark.parametrize("props", [
    {}, {"src": "docs/shots/missing.png"}, {"src": "../a.png"}, {"src": "C:/a.png"}, {"src": ".dailies/x/a.png"},
    {"src": "docs/.env.png"}, {"src": "README.md"}, {"src": "docs/shots/a.png", "pan": "500 users"},
    {"src": "docs/shots/a.png", "caption": "500 users"}])
def test_screenshot_rejected(repo, props):
    assert "screenshot" in codes(*shot(props), repo)


def test_disclaimer_is_number_checked():
    sb, cl = fresh()
    sb["end_card"]["disclaimer"] = "Not investment advice."
    assert errors(sb, cl) == []
    sb["end_card"]["disclaimer"] = "Returns of 40 percent not assured."
    assert "number-lock" in codes(sb, cl)


@pytest.mark.parametrize("track", ["voiceover", "music"])
def test_audio_credit_cannot_carry_a_claim(track):
    sb, cl = fresh()
    sb[track]["model_credit"] = "Model that is 99% accurate"
    assert "model-credit" in codes(sb, cl)


def tone(path, seconds, rate=8000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\0\0" * int(seconds * rate))


def fake_mp4(path, seconds):
    def box(kind, body):
        return struct.pack(">I4s", 8 + len(body), kind) + body

    mvhd = box(b"mvhd", struct.pack(">IIIII", 0, 0, 0, 1000, int(seconds * 1000)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(box(b"ftyp", b"isom") + box(b"moov", mvhd))


@pytest.fixture
def work(repo):
    w = repo / ".dailies/sample"
    w.mkdir(parents=True)
    for n in ("storyboard.json", "claims.json", "brand.json"):
        shutil.copy(SAMPLE / n, w / n)
    return w


def edit(work, fn):
    sb = json.loads((work / "storyboard.json").read_text(encoding="utf-8"))
    fn(sb)
    (work / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")


def test_missing_voiceover_lines_are_listed(work):
    ws = R.Workspace(work)
    assert "media/vo/s01.wav" in R.missing_media(ws, "final")
    assert R.missing_media(ws, "final", allow_silent=True) == ["media/s04.mp4"]
    assert R.missing_media(ws, "animatic") == []


def test_full_take_covers_every_line(work):
    tone(work / "media/vo/full.wav", 1)
    ws = R.Workspace(work)
    assert R.missing_media(ws, "final") == ["media/s04.mp4"]
    assets = R.collect_assets(ws)
    assert assets["fullVoiceover"]["src"] == "media/vo/full.wav" and assets["voiceover"] == {}


def test_missing_music_is_listed(work):
    edit(work, lambda sb: sb.update(music={"mode": "generated"}, voiceover={"mode": "none"}))
    assert "media/music.wav" in R.missing_media(R.Workspace(work), "final")


def test_assets_duck_credits_and_clips(work):
    edit(work, lambda sb: sb.update(voiceover={"mode": "tts"}, music={"mode": "generated"}))
    tone(work / "media/vo/s01.wav", 2)
    tone(work / "media/music.wav", 1)
    tone(work / "media/sfx/s03.wav", 0.5)
    fake_mp4(work / "media/s04.mp4", 3.5)
    a = R.collect_assets(R.Workspace(work))
    assert a["voiceover"]["s01"] == {"src": "media/vo/s01.wav", "seconds": 2.0}
    assert a["duck"] == [[0.0, 2.0]] and a["clips"] == {"s04": 3.5} and a["sfx"] == {"s03": "media/sfx/s03.wav"}
    assert a["credits"] == ["Voice: Kokoro-82M", "Music: ACE-Step 1.5", "Sound effects: Stable Audio Open"]


def test_voiceover_none_ignores_files(work):
    edit(work, lambda sb: sb.update(voiceover={"mode": "none"}))
    tone(work / "media/vo/s01.wav", 2)
    assert R.collect_assets(R.Workspace(work))["voiceover"] == {}


def test_props_copies_font_and_screenshot(work):
    def to_shot(sb):
        s = sb["scenes"][4]
        del s["ai"]
        s.update(source="remotion", component="Screenshot", props={"src": "docs/shots/a.png"})

    edit(work, to_shot)
    ws = R.Workspace(work)
    path = R.write_props(ws, "animatic")
    props = C.load_json(path)
    assert props["storyboard"]["scenes"][4]["props"]["src"] == "media/img/s05.png"
    assert (work / "media/img/s05.png").is_file() and (work / "fonts/inter.woff2").is_file()
    assert (work / "fonts/OFL.txt").is_file()
    assert C.load_json(work / "storyboard.json")["scenes"][4]["props"]["src"] == "docs/shots/a.png"  # untouched


def test_font_is_bundled_with_its_licence():
    assert (ROOT / "remotion-kit/public/fonts/inter.woff2").read_bytes()[:4] == b"wOF2"
    assert "SIL OPEN FONT LICENSE" in (ROOT / "remotion-kit/public/fonts/OFL.txt").read_text(encoding="utf-8").upper()
    for f in (ROOT / "remotion-kit/src").glob("*.tsx"):
        assert "fontSize: 160" not in f.read_text(encoding="utf-8")


def test_components_read_the_scene_length_not_the_video_length():
    src = Path(__file__).resolve().parent.parent / "remotion-kit" / "src"
    for p in src.glob("*.tsx"):
        if p.name in ("Video.tsx", "Root.tsx", "Captions.tsx"):  # these three work on the whole timeline
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            assert not ("useVideoConfig()" in line and "durationInFrames" in line), (p.name, line)
    assert "SceneFramesContext.Provider value={frames}" in (src / "Video.tsx").read_text(encoding="utf-8")
