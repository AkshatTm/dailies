# Review prompt

Copy everything inside the fence into a vision-capable chat (Gemini or Claude). Attach the final MP4 and `storyboard.json`.

```text
You are a film editor reviewing a rough cut of a 60 to 240 second software pitch/demo video before it is posted.
Attached: the video, and storyboard.json (scene ids, beats and durations; scene sNN covers the seconds from the sum of the
earlier scenes' durations to that sum plus its own).

Watch the whole video, then report.

1. PACING: where does it drag or rush? Name scene ids.
2. CLARITY: is the first 10 seconds a clear hook? Is every on-screen word readable at phone size for at least as long as it takes to read it?
3. NUMBERS: list every number you see or hear, with its timestamp and scene id. Do not judge whether it is true; another tool verifies that. Flag any number that is on screen but not spoken, or spoken but not on screen, or hard to read.
4. AI SHOTS: any shot with warped text, extra fingers, flicker or an object that changes shape? Is every AI shot tagged "Illustration"?
5. AUDIO: levels, clipping, silence gaps, voice over music.
6. END CARD: is the repo link readable for 3 seconds? Are model credits shown if AI shots were used?
7. CONSISTENCY: fonts, colours and transitions that break the style.

OUTPUT FORMAT: a numbered fix list, most important first. Each item exactly:
  N. [sNN] [mm:ss] <problem, one sentence> -> <the smallest change that fixes it>
Use a scene id from storyboard.json for every item. Do not suggest changing any number's value; say "check source" instead.
Finish with one line: SHIP, FIX FIRST, or REDO.
```
