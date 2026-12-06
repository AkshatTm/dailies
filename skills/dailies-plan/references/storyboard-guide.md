# Storyboard guide

Field-by-field guide to `storyboard.json` (schema: `schemas/storyboard.schema.json`). Rules in the last section are enforced by `validate.py`.

## Top level

| Field | Notes |
| --- | --- |
| `version` | Always `"1"`. |
| `project` | Display name, 1 to 80 characters. |
| `duration_s` | 60 to 240. Scene durations must add up to this within 0.5 s. |
| `ai_share_max` | Optional, 0.2 to 0.4 (default 0.2): the share of runtime AI shots may take. Raise it only when the user asks for more generated shots. |
| `fps` | Optional, default 30. |
| `formats` | Any of `16:9`, `1:1`, `4:5`, `9:16`. LinkedIn feeds favour `1:1` or `4:5`; shorts favour `9:16`. |
| `style` | `mood` (a few words) and `brand` (path to `brand.json`, relative to the workspace). |
| `voiceover` | `mode`: `own` (default), `tts` or `none`; optional `voice`, `model_credit` (default `Kokoro-82M` for `tts`). |
| `music` | Optional: `none`, `library` or `generated`; `path` relative to the workdir (default `media/music.wav`), `model_credit`. |
| `end_card` | `repo_url`, `team` (names), `cta`, optional `disclaimer`. These strings may not contain numbers. |
| `scenes` | 3 to 40 scenes. |

## Scene

`id` (`s01`...), `beat` (at most 120 characters; what the viewer should understand), `duration_s`, `source`, then the field that source requires:

- `remotion`: `component` plus `props`. Components: Flowchart (`nodes`, optional `edges`, `focus`), StatCard (`claimId`, `label`, optional `showSource`), KineticTitle (`text`, optional `style`), Screenshot (`src`, optional `pan`, `fit`; leave `fit` out so 9:16 sweeps across a wide page), ClipSlot (`src` relative to the workdir, `fit`, `illustration`), IllustrationTag, Captions (`srt`), EndCard (`repoUrl`, `team`, `cta`, `credits`), Placeholder.
- `capture`: `tool` (`ultrademo` or `playwright-recording`), `url`, `actions` (plain steps like "click Alerts tab").
- `ai`: `engine` (`colab`, `flow`, `none`), `prompt`, `keyframe_from` (scene id or null), optional `seed`, `model_credit` (required for `colab` and `flow`). With `none` the build shows a KineticTitle card with the scene's beat, so the beat is number-checked.
- `title`: `text` and `style` (`type`, `scramble` or `fade-up`).

Always: `claims` (ids used in this scene, may be empty), `transition_out` (`cut`, `match-cut`, `zoom-into`, `whip-pan`, `wipe`, `fade`; optional `to`, `target`). Optional: `vo`, `exempt_numbers`, `sfx` (a short description for a generated sound effect).

## Audio files

`render.py` picks these up from the workdir: `media/vo/<scene-id>.wav` or `.mp3` (or one take as `media/vo/full.wav`),
`media/music.wav|mp3|m4a`, and `media/sfx/<scene-id>.wav`. Music ducks under speech and fades out at the end.

## Craft

- **Hook first.** Scene 1 is the problem or the strongest verified result, not a logo.
- **Length.** 3 to 8 seconds per scene; a StatCard needs about 6 s to count up and be read. A 90 s video is roughly 12 to 15 scenes.
- **Rhythm.** Alternate abstract scenes (Flowchart, KineticTitle) with proof scenes (StatCard, capture). Never three stat cards in a row.
- **Transitions.** `cut` is the default. `zoom-into` suits Flowchart then detail. `match-cut` needs a `to` scene with a similar shape. Use `fade` sparingly, and never twice in a row.
- **Capture** is live proof of the real app. Keep it to 10% of runtime (6 s of 60 s).
- **AI shots** are context and mood only; they warp text and numbers. 20% of runtime at most (raise it with `ai_share_max`, up to 0.4, only when the user asks), 5 s each, tagged "Illustration", credited on the end card.
- **Voiceover.** One idea per line, 12 words at most. Spell nothing that is a number; either use the digits of a claim's display number or restructure the sentence.

## Rules `validate.py` enforces

Schema; unique ids; every referenced claim exists; durations sum; capture at most 10%, ai at most 20% (or `ai_share_max`, at most 40%) and 5 s per ai scene; no consecutive fades; `to` and `keyframe_from` point at real scenes; `vo` at most 12 words; known components; StatCard by `claimId` only; a Screenshot `src` is an image that exists in the repo, outside `.dailies/`, and not a secret file; number lock on `vo`, string and numeric `props`, `title.text`, an `ai` + `none` scene's `beat` and `end_card` text; each claim's `on_screen` has its display number and no other; model credit for colab and flow.

Skipped by the number lock: numeric values of `delay_s`, `stagger`, `fontSize`, `index`; `claimId` and `src` when they have no spaces; `repoUrl` only when it equals `end_card.repo_url` (which must be a URL); Flowchart `edges` index pairs; EndCard `credits` that are existing `ai.model_credit` names; Screenshot `src`, `pan`, `fit` (numbers inside a screenshot are not claims, as with captures).
