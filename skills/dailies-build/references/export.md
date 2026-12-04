# Assemble and export

1. Confirm every capture and AI scene has its `media/<id>.mp4` and every `vo` line its audio. `render.py` lists anything missing and exits 1.
2. `render.py video` once per entry in `storyboard.formats`. It re-runs `validate.py` and `verify_claims.py` immediately before rendering, so a repo edit since planning cannot put a stale number on screen.
3. `render.py srt` writes `out/<slug>.srt` with the same cues that are burned in.
4. **Thumbnail.** `render.py still` on the strongest StatCard scene, a frame near its end, `--scale 0.6667` for 1280x720. Frame number = (sum of earlier `duration_s` + about 70% of this scene) x fps.
5. **Post draft.** Write `out/post.md`: a hook line using one verified claim's `on_screen` text, two lines on what the project does, the repo URL, the disclaimer if the storyboard has one, and credits for any AI shots or generated audio (say plainly if the narration is AI-generated). No number that is not a claim.
6. Look at frames from each format. Fix unreadable or clipped text in the storyboard and render again.
7. List the output files. Remind the user the video is theirs to review: run `dailies-review` before posting.

Licence reminders: Remotion is free for individuals; some companies need a licence (`remotion-license`). LTX-2 weights are portfolio and academic use only. Stable Audio Open has its own community licence.
