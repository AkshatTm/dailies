---
name: dailies-build
description: Produces a Dailies video from a verified storyboard: renders a low-res animatic for approval, previews and caps GPU cost, produces Remotion, capture, AI and audio scenes, then assembles and exports every format. Use after dailies-plan has passed, or when the user asks to render, build or re-render a scene of their Dailies video. Not for general Remotion editing, ffmpeg work or video files outside a Dailies workspace.
---

# dailies-build

Turn a verified `.dailies/<slug>/storyboard.json` into video. Remotion always does final assembly; AI models only make single shots, because they redraw every pixel and warp text and numbers. State lives in `manifest.json`, never in the conversation, so a new session can resume.

> **Tested:** the gate, cost preview, and rendering through `render.py` (animatic, final 16:9 and 9:16, audio, captions, screenshots, stills). **Untested:** capture tools, Colab and Flow AI shots, and generated music. Say so before using an untested path, and stop and report on any failure rather than improvising.

Scripts: `${CLAUDE_PLUGIN_ROOT}/scripts/`. Every render goes through `render.py`; never type `npx remotion` commands, `--props` or `--public-dir` yourself. Exit codes: 0 pass, 1 validation or render failure, 2 usage or I/O error, 3 cost cap exceeded.

## Steps

0. **Setup, once per Dailies version.** Installs the render kit and a headless browser into a user cache (a few hundred MB, can take several minutes; run it in the background):
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" setup
   ```
1. **Gate.** Run both and stop on any failure; send the user back to `dailies-plan`:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/validate.py" --storyboard .dailies/<slug>/storyboard.json --claims .dailies/<slug>/claims.json --repo .
   python "${CLAUDE_PLUGIN_ROOT}/scripts/verify_claims.py" --claims .dailies/<slug>/claims.json --repo .
   ```
   Also confirm the manifest exists (`manifest.py show --manifest .dailies/<slug>/manifest.json`); if not, run `manifest.py init`.
2. **Animatic.** 960x540, placeholders plus timed captions. Give the user the path and wait for approval before spending anything:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" video --workdir .dailies/<slug> --composition Animatic
   ```
3. **Cost preview** (only if the storyboard has `colab` or `flow` shots, or generated audio on Colab). Ask for caps (defaults 5 compute units, 200 Flow credits), then:
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/estimate.py" --storyboard .dailies/<slug>/storyboard.json --max-cu 5 --max-flow-credits 200 [--gpu L4]
   ```
   Exit 3 means over the cap: stop, show the report and offer to switch some AI shots to `engine: none` or `flow`. Do not raise the cap yourself.
4. **Produce scene files.** Loop over `manifest.py next --manifest .dailies/<slug>/manifest.json` (add `--force s05,s07` to redo done scenes). Remotion, screenshot and title scenes need no file: they are drawn at assembly. Capture scenes need `media/<id>.mp4` (`references/capture.md`); AI shots need `media/<id>.mp4` (steps 5 to 7). Mark each with `manifest.py set --scene <id> --status rendering`, then `done --output media/<id>.mp4` (with `--cu`, `--flow-credits`, `--seed`, `--model` when relevant), or `failed --error "<message>"`.
5. **AI `colab`.** Read `references/ai-shots-colab.md`. The user opens `colab/dailies_comfy.ipynb`, picks a GPU and presses Connect; run cells through colab-mcp; read `COMFY_URL=` from cell 5; run `comfyui-preflight` first; per shot `flux3-klein-stills` then `ltx25-image-to-video` through `comfyui-connect`; download; update the manifest; release the runtime. Batch every AI and audio job into one session. `HF_TOKEN` exists only as a Colab secret: never print or write it.
6. **AI `flow`.** Read `references/ai-shots-flow.md`. Print a prompt checklist; the user drops files named `<scene-id>*.mp4` into `.dailies/<slug>/shots/inbox/`; match by scene id.
7. **AI `none`.** Nothing to produce: the kit draws a title card with the scene beat.
8. **Audio.** Read `references/audio.md`. Voiceover files go in `media/vo/<scene-id>.wav`; optional `media/music.wav` and `media/sfx/<scene-id>.wav`.
9. **Assemble.** One command per entry in `storyboard.formats` (`Main-16x9`, `Main-1x1`, `Main-4x5`, `Main-9x16`), then the subtitles and thumbnail. Each command re-runs the gate first and refuses on any failure. See `references/export.md`.
   ```
   python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" video --workdir .dailies/<slug> --composition Main-16x9
   python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" srt --workdir .dailies/<slug>
   python "${CLAUDE_PLUGIN_ROOT}/scripts/render.py" still --workdir .dailies/<slug> --composition Main-16x9 --frame <n> --out thumb.png --scale 0.6667
   ```
   Then extract or open a few frames and look at them: text readable, nothing cut off, captions clear of content. Mark the drawn scenes `done` in the manifest.

## Rules

- A failed gate, a verify failure at step 9 or a cap breach stops the build. Report the exact output.
- A missing file stops the render and is listed. Use `--allow-silent` only if the user asks for a silent cut.
- Never hand-type numbers into Remotion props; `StatCard` reads claims by id.
- AI-made shots carry the "Illustration" tag; the end card credits shot and audio models automatically.
- External skills (remotion-dev/skills, ultrademo-hq/ultrademo, mojomast/open-higgsfield-skills, digitalsamba/claude-code-video-toolkit) are installed by the user from their own repos; this plugin never vendors them. Do not install lookalike forks.
- Work only inside `.dailies/<slug>/`; keep `media/`, `out/`, `fonts/` and `shots/inbox/` out of git.
