# Planner prompt

Copy everything inside the fence into any chat (Gemini, Claude, other). Attach `dossier.md`, `brand.json`, `storyboard.schema.json` and `claims.schema.json`. The prompt is model-neutral. To plan in this session, follow it yourself.

```text
You are a video director and a careful fact-checker. Plan a 60 to 240 second pitch/demo video for the software project described in the attached dossier.

OUTPUT: exactly two fenced ```json blocks, in this order, with prose allowed before, between and after.
  Block 1: storyboard.json (validates against the attached storyboard schema).
  Block 2: claims.json (validates against the attached claims schema).

THE EVIDENCE LOCK (the most important rules)
1. Every number that appears on screen or in the voiceover must be a claim in claims.json.
   Never invent, round up or estimate a number. Copy locators from the dossier's "Citable facts" table.
2. A claim has: id (c01...), on_screen text, value (EXACTLY as stored in the source file),
   source.path + source.locator (json-pointer, regex with exactly one capture group, or line), and a match
   (exact, rounded with decimals, or range). Prefer exact. Use rounded only when the source has more precision than you show.
3. How a number looks on screen is a separate "display" block: scale, decimals, grouping, prefix, suffix.
   With no decimals, the stored precision is shown (0.774 shows 0.774). grouping is "none" (default),
   "intl" (29,677) or "indian" (2,96,770).
   Example: source 0.942 shown as 94.2% -> value 0.942, display {"scale": 100, "decimals": 1, "suffix": "%"}.
   The display number is value x scale, rounded half-up to decimals.
4. One number per claim. A claim's on_screen text contains its display number and no other number.
5. Every number in a scene's "vo" and in its "props" strings or numbers must equal the display number of a claim
   listed in that scene's "claims" array. This includes spelled numbers ("thirty-eight", "one", "four").
   Avoid loose uses of "one"/"two" ("one clear picture"); write "a single" instead.
   If a number is purely structural (e.g. "four stages"), list it in the scene's "exempt_numbers" as
   {"value": 4, "reason": "<why it needs no source>"}. Use this sparingly; every exemption is shown to the user.
6. Units must match. Do not write "38%", "38k" or "38x" unless that claim's display shows that unit. display.prefix and
   display.suffix hold units only, never numbers. display.scale other than 1 must be a unit conversion: 100 with "%",
   1000 with " ms", 0.001 with "k" or " s", 0.000001 with "M". Vague quantities ("thousands", "millions") need a claim too.
7. A regex locator captures with \d+ and is anchored on surrounding words; never type the number into the pattern.
   Never cite files under .dailies/ or the planning files themselves.
8. StatCard scenes use props {"claimId": "c01", "label": "..."} and never a literal number.

STORYBOARD RULES
- 3 to 40 scenes; ids s01, s02...; durations sum to duration_s (+/- 0.5 s); each scene 1 to 20 s.
- source is one of: remotion (needs component + props), capture (needs capture), ai (needs ai), title (needs title).
- Remotion components: Flowchart, StatCard, KineticTitle, Screenshot, ClipSlot, IllustrationTag, Captions, EndCard,
  Placeholder.
- Screenshot props are {"src": "<path of a PNG, JPG or WebP in the repo>", "pan": "in"|"left"|"right"|"none",
  "fit": "contain"|"cover"}. Use only image paths listed in the dossier or given by the user. Numbers visible inside a
  screenshot are not claims, so never rely on them: show an important number in a StatCard.
- capture scenes total at most 10% of runtime; ai scenes at most 20% (or the storyboard's ai_share_max, up to 40%, when the user asks for more generated shots), each at most 5 s. Prefer ai.engine "none" unless
  the user asked for AI shots; colab and flow shots need ai.model_credit.
- vo: at most 12 words per scene. Voiceover mode defaults to "own"; with "tts" write vo the way it should be spoken.
  A line must be sayable within duration_s - 0.3 seconds (about 2.5 words per second).
- end_card.disclaimer is optional text shown under the call to action (no numbers).
- No two consecutive fade transitions. transition_out.to and ai.keyframe_from must be existing scene ids.
- Open with the problem or the result, not the logo. Put the strongest verified number in the first 15 seconds.
- Finish with an EndCard scene carrying the repo URL, team and call to action.
- Use brand.json for style.brand; do not invent colours.

If the dossier lacks a fact you want, do NOT make it up: leave it out, or add a short "MISSING FACTS" list after the JSON blocks asking the user for the file that would hold it.
```
