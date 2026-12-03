---
name: dailies-review
description: Reviews a rendered Dailies video before posting: runs automated checks for black frames, frozen frames and missing audio, then prepares a review prompt for a vision-capable chat and turns the reply into per-scene fix tasks. Use when the user asks to review, check or QA their Dailies video.
---

# dailies-review

Review a rendered video before it is posted, then fix only the scenes that need it. Reviews catch problems automated checks cannot (pacing, unreadable text, a wrong-looking shot); the scripts keep the numbers honest.

> **Status: untested until v0.2** (needs a real render). The gate and manifest steps are covered by tests.

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/`. Workspace: `.dailies/<slug>/`.

## Steps

1. **Automated checks.** Run the `shot-qc` skill (from `mojomast/open-higgsfield-skills`, installed separately) on the final cut in `.dailies/<slug>/out/`. It looks for black frames, frozen frames and missing audio. Record each finding with its timestamp. `still-qa` is optional and off by default.
2. **Review prompt.** Print `references/review-prompt.md` for the user to use with the MP4 in Gemini or Claude (attach `storyboard.json` too, so timestamps map to scene ids). If the user asks, run it in this session when the chat can view video.
3. **Parse the fix list.** Turn the numbered reply into tasks keyed by scene id. Map each timestamp to a scene using the storyboard: scene `sNN` covers the seconds from the sum of earlier `duration_s` to that sum plus its own. Show the task list and let the user accept or drop each item. Findings that touch several scenes become one task per scene.
4. **Apply accepted fixes.** For each accepted fix:
   - edit `storyboard.json` (`claims.json` changes only when a fact changes; see Rules),
   - re-run the gate, which must exit 0 before anything renders:
     ```
     python "${CLAUDE_PLUGIN_ROOT}/scripts/validate.py" --storyboard .dailies/<slug>/storyboard.json --claims .dailies/<slug>/claims.json --repo .
     python "${CLAUDE_PLUGIN_ROOT}/scripts/verify_claims.py" --claims .dailies/<slug>/claims.json --repo .
     ```
   - refresh the manifest (it keeps `done` scenes and records the new storyboard hash), then reset each changed scene:
     ```
     python "${CLAUDE_PLUGIN_ROOT}/scripts/manifest.py" init --storyboard .dailies/<slug>/storyboard.json --manifest .dailies/<slug>/manifest.json
     python "${CLAUDE_PLUGIN_ROOT}/scripts/manifest.py" reset --manifest .dailies/<slug>/manifest.json --scene <id>
     ```
   - hand back to `dailies-build`, which re-renders only scenes where `manifest.py next` lists them.
5. **Publish is the user's.** Never post, upload or share on their behalf.

## Rules

- A wording or timing fix (a label, title, voiceover line or duration) is a `storyboard.json` edit only. Leave `claims.json` untouched, even if a claim's `on_screen` sentence is worded differently from the new label: it records the evidence, and the label does not have to repeat it.
- A fix that changes a number is a claims change: it needs a repo source and passes `verify_claims.py`. Never edit a number to please a reviewer.
- If the review says a number looks wrong, check the claim against its source before changing anything; the lock is usually right.
- Changing only wording or timing needs no new claims, but the gate still runs.
