---
name: dailies-plan
description: Plans a 60 to 240 second pitch or demo video for a code repository. Extracts a fact dossier and brand, produces a storyboard and claims file, and verifies every number against the repo. Use when the user asks to make a video of this project, plan a demo video, or storyboard a repo. Not for slide decks, tutorials or editing an existing video.
---

# dailies-plan

Turn a repo into a verified storyboard. The point of this skill is the evidence lock: every number that will appear on screen or in the voiceover must be a claim that points at a file in the repo, and scripts (not you) decide whether it is true. Never type a number from memory into a storyboard.

All scripts live in the plugin: `${CLAUDE_PLUGIN_ROOT}/scripts/`. They need Python 3.10+ and `jsonschema` (`pip install -r "${CLAUDE_PLUGIN_ROOT}/requirements.txt"` once). Exit codes: 0 pass, 1 validation failure, 2 usage or I/O error. If a script exits 2 with a missing-`jsonschema` hint, install it and retry.

## Steps

1. **Workspace.** Pick a slug (lowercase, hyphens) for the video. Create `.dailies/<slug>/` in the target repo. Add `.dailies/*/media/`, `.dailies/*/out/`, `.dailies/*/fonts/` and `.dailies/*/shots/inbox/` to the repo's `.gitignore` if absent. If the user asks for a different work folder, use it in every command instead.
2. **Gather facts.** Run:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/dossier.py" --repo . --out .dailies/<slug>/dossier.md
   python "${CLAUDE_PLUGIN_ROOT}/scripts/brand.py" --repo . --out .dailies/<slug>/brand.json
   ```
   If the Citable facts table looks thin, ask which result files matter and re-run with `--focus <path>` (repeatable). If the colours are wrong, re-run `brand.py` with `--css <file>` and `--map accent=--variable`; it reads a dark theme when there is one (`--theme light` otherwise).
   Show the user a 5-line summary: project name, one-line pitch, demo URL, how many citable facts, and which brand fields fell back to defaults.
3. **Plan.** By default, print the planner prompt from `references/planner-prompt.md` for the user to paste into Gemini or any chat, and tell them to attach `dossier.md` plus the schemas in `${CLAUDE_PLUGIN_ROOT}/schemas/storyboard.schema.json` and `claims.schema.json`. If that is too long to copy from the terminal, also save it all as one file, `.dailies/<slug>/planner-paste.md`. If the user says "plan here", follow the same prompt in this session instead. Before planning, read `references/storyboard-guide.md` (field rules, transition craft, timing) and `references/claims-guide.md` (how to choose locators and match kinds from the Citable facts table).
4. **Collect the reply.** Either two JSON files, or the pasted reply saved as `.dailies/<slug>/chat.md`. For a chat reply run:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/validate.py" --extract .dailies/<slug>/chat.md --outdir .dailies/<slug> --repo .
   ```
   If it exits 1 with `extract-missing`, tell the user exactly what to ask the chat for (the message says so).
5. **Evidence lock.** Run both, in this order:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/validate.py" --storyboard .dailies/<slug>/storyboard.json --claims .dailies/<slug>/claims.json --repo .
   python "${CLAUDE_PLUGIN_ROOT}/scripts/verify_claims.py" --claims .dailies/<slug>/claims.json --repo .
   ```
   On exit 1, show each error with its fix hint. Fix with the user, or send the error list back to the chat, then loop until both exit 0. Do not weaken the lock to get a pass: never widen a `range`, never add an `exempt_numbers` entry for a number that is really a measurement, never edit a claim `value` to match a wrong storyboard. If the repo is wrong, say so. Every exemption is printed in the report; show them to the user.
6. **Hand off.** Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/manifest.py" init --storyboard .dailies/<slug>/storyboard.json --manifest .dailies/<slug>/manifest.json`, then tell the user the plan is verified and `dailies-build` is next. Commit `storyboard.json`, `claims.json`, `manifest.json`, `brand.json` and `dossier.md`.

## Rules worth knowing before you plan

- One number per claim; the claim's `on_screen` text holds its display number and no other number.
- Spelled numbers count too ("thirty-eight", "one"). Words like "one" used loosely trip the lock; rephrase ("a single") or exempt with a written reason.
- `StatCard` takes `claimId`, never a literal value.
- AI shots (at most 20% of runtime, or `ai_share_max` up to 40% when the user asks; 5 s each) are mood only, carry an Illustration tag and need `ai.model_credit` for `colab` and `flow`.
- The default voiceover is the user's own (`own`). Each `vo` line is at most 12 words.

## Failure codes you will see

`number-lock` (a number with no claim), `on-screen-number`, `duration-sum`, `capture-share`, `ai-share`, `unknown-claim`, `statcard-literal`, `value-mismatch` (the repo disagrees with the claim), `pointer-missing`, `regex-no-match`. Each error line ends with `Fix:`; follow it.
