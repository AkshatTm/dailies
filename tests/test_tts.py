"""tts.py: one 24 kHz WAV per scene from the gated `vo` text, fit checks, samples, no model needed (mocked)."""
import json
import shutil
import sys
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import tts as T  # noqa: E402

SAMPLE = ROOT / "examples/sample"
RATE = 24000


@pytest.fixture
def ws(tmp_path):
    repo = tmp_path / "my repo"
    shutil.copytree(SAMPLE / "sample_repo", repo)
    work = repo / ".dailies" / "sample"
    work.mkdir(parents=True)
    for name in ("storyboard.json", "claims.json", "brand.json"):
        shutil.copy(SAMPLE / name, work / name)
    sb = json.loads((work / "storyboard.json").read_text(encoding="utf-8"))
    sb["voiceover"] = {"mode": "tts", "voice": "af_test", "model_credit": "Kokoro-82M"}
    (work / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")
    return work


class FakeSynth:
    """Stands in for Kokoro: `seconds_per_word` of audio per word, and a record of every call."""

    def __init__(self, seconds_per_word=0.3):
        self.seconds_per_word = seconds_per_word
        self.calls = []

    def __call__(self, text):
        self.calls.append(text)
        n = int(len(text.split()) * self.seconds_per_word * RATE)
        return [0.1] * n


def factory(fake):
    seen = []

    def make(voice):
        seen.append(voice)
        return fake

    make.seen = seen
    return make


def wav_info(path):
    with wave.open(str(path), "rb") as w:
        return w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes() / w.getframerate()


def scenes_with_vo(work):
    sb = json.loads((work / "storyboard.json").read_text(encoding="utf-8"))
    return [s for s in sb["scenes"] if s.get("vo")]


def test_writes_one_24khz_mono_wav_per_vo_scene(ws):
    fake = FakeSynth()
    code = T.run(ws, make_synth=factory(fake))
    assert code == C.EXIT_OK
    for s in scenes_with_vo(ws):
        rate, channels, width, _ = wav_info(ws / "media" / "vo" / f"{s['id']}.wav")
        assert (rate, channels, width) == (RATE, 1, 2)
    # exactly the vo text that passed the gate is spoken
    assert fake.calls == [s["vo"] for s in scenes_with_vo(ws)]


def test_scene_flag_redoes_only_that_scene(ws):
    T.run(ws, make_synth=factory(FakeSynth()))
    first = scenes_with_vo(ws)[0]["id"]
    other = scenes_with_vo(ws)[1]["id"]
    before = (ws / "media" / "vo" / f"{other}.wav").read_bytes()
    fake = FakeSynth(0.2)
    assert T.run(ws, scene_ids=[first], make_synth=factory(fake)) == C.EXIT_OK
    assert len(fake.calls) == 1
    assert (ws / "media" / "vo" / f"{other}.wav").read_bytes() == before


def test_a_line_longer_than_its_scene_minus_0_3_s_fails_and_is_listed(ws, capsys):
    scene = scenes_with_vo(ws)[0]
    limit = scene["duration_s"] - 0.3
    words = len(scene["vo"].split())
    fake = FakeSynth(seconds_per_word=(limit + 0.5) / words)  # 0.5 s too long
    code = T.run(ws, make_synth=factory(fake))
    out = capsys.readouterr().out
    assert code == C.EXIT_FAIL
    assert scene["id"] in out and "too long" in out
    assert "shorten the words" in out and "Never speed" in out


def test_exactly_at_the_limit_passes(ws):
    scene = scenes_with_vo(ws)[0]
    words = len(scene["vo"].split())
    fake = FakeSynth(seconds_per_word=(scene["duration_s"] - 0.3) / words)
    assert T.run(ws, scene_ids=[scene["id"]], make_synth=factory(fake)) == C.EXIT_OK


def test_gate_failure_stops_before_the_model_is_loaded(ws, capsys):
    sb = json.loads((ws / "storyboard.json").read_text(encoding="utf-8"))
    next(s for s in sb["scenes"] if s.get("vo"))["vo"] = "Revenue grew 99 percent."  # a number with no claim
    (ws / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")
    loaded = []
    code = T.run(ws, make_synth=lambda voice: loaded.append(voice) or FakeSynth())
    assert code == C.EXIT_FAIL
    assert loaded == []
    assert not (ws / "media" / "vo").exists()


def test_voiceover_mode_must_be_tts(ws):
    sb = json.loads((ws / "storyboard.json").read_text(encoding="utf-8"))
    sb["voiceover"] = {"mode": "own"}
    (ws / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")
    with pytest.raises(C.DailiesError, match="tts"):
        T.run(ws, make_synth=factory(FakeSynth()))


def test_no_voice_chosen_asks_for_a_sample(ws):
    sb = json.loads((ws / "storyboard.json").read_text(encoding="utf-8"))
    del sb["voiceover"]["voice"]
    (ws / "storyboard.json").write_text(json.dumps(sb), encoding="utf-8")
    with pytest.raises(C.DailiesError, match="--sample"):
        T.run(ws, make_synth=factory(FakeSynth()))


def test_voice_flag_overrides_the_stored_voice(ws):
    make = factory(FakeSynth())
    T.run(ws, voice="bf_other", make_synth=make)
    assert make.seen == ["bf_other"]


def test_samples_make_one_file_per_voice_without_touching_the_real_files(ws):
    first = scenes_with_vo(ws)[0]
    fake = FakeSynth()
    make = factory(fake)
    code = T.sample(ws, first["id"], ["af_a", "bf_b", "am_c"], make_synth=make)
    assert code == C.EXIT_OK
    assert make.seen == ["af_a", "bf_b", "am_c"]
    for v in ("af_a", "bf_b", "am_c"):
        assert (ws / "media" / "vo-samples" / f"{first['id']}-{v}.wav").is_file()
    assert not (ws / "media" / "vo" / f"{first['id']}.wav").exists()
    assert fake.calls == [first["vo"]] * 3


def test_missing_kokoro_exits_2_with_the_install_hint(ws, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "kokoro", None)  # makes `import kokoro` raise ImportError
    code = T.main(["--workdir", str(ws)])
    err = capsys.readouterr().err
    assert code == C.EXIT_USAGE
    assert "pip install kokoro" in err and "espeak" in err.lower()


def test_audio_is_never_sped_up(ws):
    # the synth is called with the text only: there is no speed argument anywhere in the interface
    import inspect

    assert list(inspect.signature(T.run).parameters).count("speed") == 0
    fake = FakeSynth()
    T.run(ws, make_synth=factory(fake))
    assert all(isinstance(c, str) for c in fake.calls)
