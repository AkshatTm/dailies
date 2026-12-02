---
name: dailies-build
description: Produces a Dailies video from a verified storyboard: renders a low-res animatic for approval, previews and caps GPU cost, produces Remotion, capture, AI and audio scenes, then assembles and exports every format. Use after dailies-plan has passed, or when the user asks to render, build or re-render a scene of their Dailies video. Not for general Remotion editing, ffmpeg work or video files outside a Dailies workspace.
---

# dailies-build

Turn a verified `.dailies/<slug>/storyboard.json` into video. Remotion always does final assembly; AI models only make single shots, because they redraw every pixel and warp text and numbers. State lives in `manifest.json`, never in the conversation, so a new session can resume.

> **Status: the render pipeline is untested until v0.2.** Steps 1 to 3 (gate, animatic command, cost preview) are covered by tests. Steps 4 to 9 are written as instructions only. Say so to the user before starting a real render, and stop and report on any failure rather than improvising.

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/`. Remotion kit: `${CLAUDE_PLUGIN_ROOT}/remotion-kit/`. Exit codes: 0 pass, 1 validation failure, 2 usage or I/O error, 3 cost cap exceeded.

## Steps

1. **Gate.** Re-run both and stop on any failure; send the user back to `dailies-plan`:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/validate.py" --storyboard .dailies/<slug>/storyboard.json --claims .dailies/<slug>/claims.json --repo .
   python "${CLAUDE_PLUGIN_ROOT}/scripts/verify_claims.py" --claims .dailies/<slug>/claims.json --repo .
   ```
   Also confirm the manifest exists (`manifest.py show --manifest .dailies/<slug>/manifest.json`); if not, run `manifest.py init`.
2. **Animatic.** Render the `Animatic` composition (960x540: placeholders plus timed captions) and ask the user to approve it before spending anything. See `references/remotion-kit.md`.
3. **Cost preview.** Ask the user for caps (defaults 5 compute units, 200 Flow credits), then run:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/estimate.py" --storyboard .dailies/<slug>/storyboard.json --max-cu 5 --max-flow-credits 200 [--gpu L4]
   ```
   Exit 3 means over the cap: stop, show the report and offer to switch some AI shots to `engine: none` or `flow`. Do not raise the cap yourself.
4. **Produce scenes.** Loop over `manifest.py next --manifest .dailies/<slug>/manifest.json` (add `--force s05,s07` to redo done scenes). Per source: Remotion scenes render locally; capture via Ultrademo (WSL2 on Windows) or the `playwright-recording` fallback (`references/capture.md`); AI by engine (steps 5 to 7); title cards render in Remotion. Mark each scene with `manifest.py set --scene <id> --status rendering`, then `done --output media/<id>.mp4` (with `--cu`, `--flow-credits`, `--seed`, `--model` when relevant), or `failed --error "<message>"`.
5. **AI `colab`.** Read `references/ai-shots-colab.md`. The user opens `colab/dailies_comfy.ipynb`, picks a GPU and presses Connect; run cells through colab-mcp; read `COMFY_URL=` from cell 5; run `comfyui-preflight` first; per shot `flux3-klein-stills` then `ltx25-image-to-video` through `comfyui-connect`; download; update the manifest; release the runtime. Batch every AI and audio job into one session. `HF_TOKEN` exists only as a Colab secret: never print or write it.
6. **AI `flow`.** Read `references/ai-shots-flow.md`. Print a prompt checklist; the user drops files named `<scene-id>*.mp4` into `.dailies/<slug>/shots/inbox/`; match by scene id.
7. **AI `none`.** A `KineticTitle` card with the scene beat.
8. **Audio.** Read `references/audio.md`: the user's own recording by default, or `voiceover` and `music-sfx` in the same Colab session.
9. **Assemble.** Re-run `verify_claims.py` (an edit to the repo since planning must not put a stale number on screen), assemble in Remotion, export each format, the `.srt`, a thumbnail and a LinkedIn post draft. See `references/export.md`.

## Rules

- A failed gate, a verify failure at step 9 or a cap breach stops the build. Report the exact output.
- Never hand-type numbers into Remotion props; `StatCard` reads claims by id.
- AI-made shots carry the "Illustration" tag and appear in the end-card credits.
- External skills (remotion-dev/skills, ultrademo-hq/ultrademo, mojomast/open-higgsfield-skills, digitalsamba/claude-code-video-toolkit) are installed by the user from their own repos; this plugin never vendors them. Do not install lookalike forks.
- Work only inside `.dailies/<slug>/`; keep `media/`, `out/` and `shots/inbox/` out of git.
