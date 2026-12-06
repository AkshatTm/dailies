# Audio

`render.py` picks files up from the workdir; nothing needs to be wired by hand.

| File | Used as |
| --- | --- |
| `media/vo/<scene-id>.wav` or `.mp3` | that scene's voiceover |
| `media/vo/full.wav` or `.mp3` | one take for the whole video, from the first frame |
| `media/music.wav`, `.mp3` or `.m4a` (or `music.path`) | the music bed |
| `media/sfx/<scene-id>.wav` | a sound effect in that scene |

In a final render, a `vo` line with no audio (when `voiceover.mode` is not `none`) is a missing file. Use PCM WAV where you can: its length is read exactly, so music ducks only while speech plays.

## Voiceover

- **own** (default): the user records each scene's `vo` line. Each file must be shorter than the scene's `duration_s` minus 0.3 s.
- **tts**: `scripts/tts.py` writes one 24 kHz WAV per scene from the exact `vo` text that passed the gate (Kokoro-82M on the CPU; `pip install kokoro soundfile`, plus espeak-ng if the platform needs it). Pick a voice first: `tts.py --workdir .dailies/<slug> --sample s01 --voices af_heart,bf_emma,am_michael` writes `media/vo-samples/`; store the choice as `voiceover.voice`. `--scene s05` redoes one line. It lists any line longer than its scene minus 0.3 s and exits 1. Write `vo` the way it should be spoken. Changing a word means re-running the gate, then regenerating that line. A line that runs too long is fixed by cutting words, never by speeding up audio.
- **none**: captions only.

## Music and effects (untested)

`music.mode`: `none`, `library` (a licensed file the user supplies) or `generated` (the `music-sfx` skill from `mojomast/open-higgsfield-skills`, in the same Colab session as any AI shots). `scene.sfx` is a short description for a generated effect. Check each model's licence before commercial use.

Generated audio is credited on the end card from `voiceover.model_credit` and `music.model_credit`.
