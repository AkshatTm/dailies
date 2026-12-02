# AI shots with Google Flow (untested until v0.2)

For `ai.engine: flow`: the user makes the shot by hand in Google Flow and drops the file in; no code talks to Flow.

1. Check Flow's current model lineup and credit prices first; they change (some models leave Flow on 5 Dec 2026). Model names stay in this file and `scripts/rates.json`.
2. Print a checklist, one line per `flow` scene: scene id, duration, `ai.prompt`, and the `ai.keyframe_from` frame if any.
3. The user generates each shot, downloads it and saves it as `.dailies/<slug>/shots/inbox/<scene-id>*.mp4` (for example `s05_harbour.mp4`). Match by the scene-id prefix; ask about any file that matches nothing or matches two scenes.
4. Trim to `duration_s`, copy to `media/<scene-id>.mp4`, then `manifest.py set --scene <id> --status done --output media/<scene-id>.mp4 --flow-credits <n>`.
5. Add the model name to `ai.model_credit` so the end card credits it. `validate.py` fails without it.

`shots/inbox/` is git-ignored.
