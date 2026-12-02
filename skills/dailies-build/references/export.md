# Assemble and export (untested until v0.2)

1. Re-run the gate: `verify_claims.py --claims .dailies/<slug>/claims.json --repo .` must exit 0 immediately before assembling.
2. Confirm every scene is `done` (`manifest.py show`) and every output file exists.
3. Render one MP4 per entry in `storyboard.formats`: `Main-16x9`, `Main-1x1`, `Main-4x5`, `Main-9x16` (see `remotion-kit.md`). Outputs go to `.dailies/<slug>/out/`.
4. **Captions and `.srt`.** Build an SRT from the `vo` lines: each cue starts at the scene's start time (sum of earlier durations) and ends at start plus `duration_s` minus 0.2 s. Pass the same SRT to the `Captions` component for burned-in captions and save it as `out/<slug>.srt`.
5. **Thumbnail.** Render a still of the strongest StatCard scene at its final frame (`npx remotion still ... --frame=<n>`), 1280x720.
6. **Post draft.** Write `out/post.md`: a hook line using one verified claim's `on_screen` text, two lines on what the project does, the repo URL and the model credits for any AI shots. Do not add numbers that are not claims.
7. List the output files and the model credits to the user. Remind them the video is theirs to review: run `dailies-review` before posting.

Licence reminders: Remotion is free for individuals; some companies need a licence (`remotion-license`). LTX-2 weights are portfolio and academic use only.
