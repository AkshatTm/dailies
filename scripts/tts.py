#!/usr/bin/env python3
"""tts.py: write one narrator WAV per scene from the storyboard's `vo` text (Kokoro-82M, runs on the CPU).

    tts.py --workdir .dailies/<slug> [--scene s01,s02] [--voice af_heart]
    tts.py --workdir .dailies/<slug> --sample s01 --voices af_heart,bf_emma,am_michael

The gate (validate.py and verify_claims.py) runs first, so the narrator reads exactly the `vo` text that
passed. Each file is `media/vo/<scene-id>.wav`, 24 kHz mono 16-bit. A line longer than the scene's
`duration_s` minus 0.3 s is a failure: the fix is to cut words, never to speed the audio up (there is no
speed option). Voice samples go to `media/vo-samples/` and never replace a real file.

Kokoro is an optional dependency: pip install kokoro soundfile, plus espeak-ng if your platform needs it.
Exit codes: 0 pass, 1 gate failure or a line that does not fit, 2 usage, I/O or a missing dependency.
"""
from __future__ import annotations

import argparse
import sys
import wave
from array import array
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import render as R  # noqa: E402

SAMPLE_RATE = 24000
FIT_MARGIN_S = 0.3
INSTALL_HINT = (
    "Kokoro is not installed. Run: pip install kokoro soundfile "
    "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl "
    "(it also needs espeak-ng: https://github.com/espeak-ng/espeak-ng/releases on Windows, "
    "apt install espeak-ng on Linux, brew install espeak-ng on macOS)."
)

Synth = Callable[[str], Sequence[float]]
MakeSynth = Callable[[str], Synth]


def kokoro_synth(voice: str) -> Synth:
    """Load Kokoro once for one voice. The voice prefix picks the accent: a* American, b* British."""
    try:
        import numpy as np
        from kokoro import KPipeline
    except ImportError as e:
        raise C.DailiesError(INSTALL_HINT) from e
    pipeline = KPipeline(lang_code=voice[:1] or "a")

    def synth(text: str) -> Sequence[float]:
        parts = []
        for _graphemes, _phonemes, audio in pipeline(text, voice=voice):
            parts.append(np.asarray(audio.numpy() if hasattr(audio, "numpy") else audio, dtype=np.float32))
        if not parts:
            raise C.DailiesError(f"Kokoro returned no audio for: {text!r}")
        return np.concatenate(parts)

    return synth


def write_wav(path: Path, samples: Sequence[float]) -> float:
    """Write 24 kHz mono 16-bit PCM atomically-ish and return the length in seconds."""
    pcm = array("h", (max(-32768, min(32767, int(round(float(x) * 32767)))) for x in samples))
    if sys.byteorder == "big":
        pcm.byteswap()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    tmp.replace(path)
    return len(pcm) / SAMPLE_RATE


def _workspace(workdir: str | Path, repo: str | Path | None) -> R.Workspace:
    ws = R.Workspace(workdir, repo)
    mode = ws.storyboard.get("voiceover", {}).get("mode")
    if mode != "tts":
        raise C.DailiesError(f'voiceover.mode is "{mode}"; set it to "tts" to generate a narrator')
    return ws


def run(workdir: str | Path, scene_ids: Sequence[str] | None = None, voice: str | None = None,
        repo: str | Path | None = None, make_synth: MakeSynth = kokoro_synth) -> int:
    ws = _workspace(workdir, repo)
    try:
        ws.gate()
    except R.RenderFailed as e:
        C.emit_report(False, e.findings, [], False, stream=sys.stdout)
        return C.EXIT_FAIL
    voice = voice or ws.storyboard["voiceover"].get("voice")
    if not voice:
        raise C.DailiesError("no voice chosen: run --sample <scene> --voices a,b,c, listen, then set voiceover.voice")
    scenes = [s for s in ws.storyboard["scenes"] if s.get("vo")]
    if scene_ids:
        unknown = sorted(set(scene_ids) - {s["id"] for s in scenes})
        if unknown:
            raise C.DailiesError(f"no vo line for scene(s): {', '.join(unknown)}")
        scenes = [s for s in scenes if s["id"] in set(scene_ids)]
    synth = make_synth(voice)
    too_long = []
    for s in scenes:
        seconds = write_wav(ws.dir / "media" / "vo" / f"{s['id']}.wav", synth(s["vo"]))
        limit = float(s["duration_s"]) - FIT_MARGIN_S
        print(f"{s['id']}  {seconds:5.2f} s of {limit:4.1f} s  {'OK' if seconds <= limit else 'TOO LONG'}")
        if seconds > limit:
            too_long.append((s["id"], seconds, limit, len(s["vo"].split())))
    if too_long:
        print("\nThese lines are too long for their scene (audio longer than duration_s minus 0.3 s):")
        for sid, seconds, limit, words in too_long:
            print(f"  {sid}: {seconds:.2f} s against {limit:.1f} s ({words} words, over by {seconds - limit:.2f} s)")
        print("Fix: shorten the words, re-run the gate, then tts.py --scene <id>. Never speed the audio up.")
        return C.EXIT_FAIL
    print(f"wrote {len(scenes)} file(s) to {ws.dir / 'media' / 'vo'} (voice {voice})")
    return C.EXIT_OK


def sample(workdir: str | Path, scene_id: str, voices: Sequence[str], repo: str | Path | None = None,
           make_synth: MakeSynth = kokoro_synth) -> int:
    """One file per voice for one scene's exact `vo` text, in media/vo-samples/."""
    ws = _workspace(workdir, repo)
    try:
        ws.gate()
    except R.RenderFailed as e:
        C.emit_report(False, e.findings, [], False, stream=sys.stdout)
        return C.EXIT_FAIL
    scene = next((s for s in ws.storyboard["scenes"] if s["id"] == scene_id and s.get("vo")), None)
    if scene is None:
        raise C.DailiesError(f"scene {scene_id} has no vo line")
    for voice in voices:
        path = ws.dir / "media" / "vo-samples" / f"{scene_id}-{voice}.wav"
        seconds = write_wav(path, make_synth(voice)(scene["vo"]))
        print(f"{voice}: {seconds:.2f} s  {path}")
    return C.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the narrator voiceover (Kokoro-82M, CPU).")
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--repo", help="repo the claims cite (default: the folder holding .dailies/)")
    ap.add_argument("--scene", help="comma-separated scene ids to redo")
    ap.add_argument("--voice", help="Kokoro voice name (default: voiceover.voice in the storyboard)")
    ap.add_argument("--sample", metavar="SCENE", help="make voice samples of this scene instead")
    ap.add_argument("--voices", help="comma-separated voices for --sample")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    try:
        if args.sample:
            if not args.voices:
                raise C.DailiesError("--sample needs --voices a,b,c")
            return sample(args.workdir, args.sample, [v for v in args.voices.split(",") if v], args.repo)
        ids = [i for i in (args.scene or "").split(",") if i] or None
        return run(args.workdir, ids, args.voice, args.repo)
    except C.DailiesError as e:
        print(f"ERROR {e}", file=sys.stderr)
        return C.EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
