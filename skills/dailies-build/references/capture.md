# Capture scenes (untested until v0.2)

Capture scenes are a short live walkthrough of the real app: at most 10% of runtime. Each carries `capture.tool`, `capture.url` and `capture.actions` (plain steps).

## Ultrademo (preferred)

Install from `ultrademo-hq/ultrademo` only (not `new-xp/ultrademo`). It needs macOS or Linux; on Windows run it inside WSL2. Hand it the URL and the `actions` list, export 1080p MP4 into `.dailies/<slug>/media/<scene-id>.mp4`.

## Playwright fallback

Install `playwright-recording` from `digitalsamba/claude-code-video-toolkit` (not the calesthio/OpenMontage copy). Record the same URL and actions in a 1920x1080 viewport with video on, then trim to the scene duration.

## Rules

- Record a deployed demo or a local run the user controls; never log in with real credentials on camera.
- Trim to exactly `duration_s`; Remotion places the clip with `ClipSlot`.
- A capture that shows a number on screen does not make it a claim. If the number matters, add a claim and a `StatCard`.
- Update the manifest after each clip: `manifest.py set --scene <id> --status done --output media/<id>.mp4`.
