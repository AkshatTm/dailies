# Dailies Phase 2 spec: render pipeline and first video (v0.2.0)

4 Dec 2026 · v1.0 · replaces PRD section 11 "Phase 2", the notebook part of section 8, and the build references marked "untested until v0.2". Copy it into the repo as `docs/PHASE2.md` and keep the PRD as the source for everything else.

Findings referred to as R1 to R14 are in `review-v0.1.0.md`.

## 1. Goal and order of work

Phase 2 makes Dailies produce a real, postable video, starting with **Vidura** (github.com/AkshatTm/Vidura-IPO-X-Ray), not UDGAM. It is done when the Vidura video renders in 16:9 and 9:16 with voiceover, captions, `.srt`, thumbnail and post draft, and every on-screen number passes `verify_claims.py` immediately before render.

The order is chosen so the zero-GPU path is finished and proven before any Colab spend:

| Step | What | Needs GPU | Exit check |
| --- | --- | --- | --- |
| 2A | Kit and script fixes (sections 2, 3, 5) | No | pytest and typecheck green; sample renders through `render.py` with audio |
| 2B | Vidura plan and animatic | No | Gate passes; 540p animatic approved by Akshat |
| 2C | Vidura final, zero-GPU (`engine: none`, screenshots, own voice) | No | 16:9 and 9:16 MP4s, `.srt`, thumbnail, post draft |
| 2D | Review loop (section 6) | No | One fix list applied, only changed scenes re-rendered |
| 2E | Colab notebook rewrite and one AI shot (section 4) | Yes, about 2 to 4 units | Preflight `ready: true`; one 5 s Illustration shot in the cut |
| 2F | Eval 02, CI render job, README, tag v0.2.0 | No | CI green with the animatic job |

2E is optional for the Vidura video. If Colab is not available, ship Vidura with `engine: none` and do 2E on the next video.

## 2. Rendering: `scripts/render.py` (new)

All Remotion calls go through one script, so paths, Chrome and `--public-dir` are never typed by Claude.

```
python render.py setup                                   # once per Dailies version
python render.py props   --workdir .dailies/<slug> [--mode animatic|final]
python render.py video   --workdir .dailies/<slug> --composition Animatic|Main-16x9|Main-1x1|Main-4x5|Main-9x16
python render.py still   --workdir .dailies/<slug> --composition Main-16x9 --frame <n> --out thumb.png [--scale 0.6667]
python render.py srt     --workdir .dailies/<slug>
```

- **setup** copies `remotion-kit/` and `examples/sample/` to a user cache, `~/.dailies/kit/<version>/` (Windows: `%LOCALAPPDATA%\dailies\kit\<version>\`), and runs `npm ci` there. The plugin cache is never written to (R5). `Root.tsx` imports the sample from a path that exists in both layouts (copy `examples/sample/*.json` to `kit/sample/` and import from `../sample/`).
- **props** writes `.dailies/<slug>/out/props.json` from `storyboard.json`, `claims.json` and `brand.json`, after re-running `verify_claims.py` in-process. It refuses (exit 1) if verification fails.
- **video** and **still** always pass absolute `--props`, absolute `--public-dir=<workdir>` and an absolute output path in `<workdir>/out/`. Output names: `animatic.mp4`, `<slug>-16x9.mp4` and so on. Before rendering, check every file the storyboard needs (section 3) exists and list the missing ones with exit 1.
- **srt** writes `out/<slug>.srt` using the same cue rule as `buildSrt` in `Video.tsx`. Share one test vector file so both produce identical SRT.
- Exit codes as the PRD: 0, 1, 2. `--json` supported. Chrome: let Remotion download its headless shell; `--browser-executable` passes through if given.
- Thumbnail: `still --composition Main-16x9 --scale 0.6667` gives 1280x720.

## 3. Remotion kit changes

| Change | Detail |
| --- | --- |
| Voiceover (R1) | `voiceover.mode: own` or `tts`: per scene, if `media/vo/<scene-id>.wav` (or `.mp3`) exists, play it with `<Audio>` inside that scene's `Sequence`. `render.py` fails in final mode if a scene has `vo` and no file, unless `--allow-silent`. A single take is supported as `media/vo/full.wav` placed at frame 0. |
| Music (R1) | `music.mode` `library` or `generated`: `media/music.<ext>` under the whole video, volume 0.25, ducked to 0.08 while any voiceover plays, 1 s fade out at the end. |
| Fonts (R6) | **Akshat's choice: one family everywhere, Inter (variable, with its optical-size axis so big text uses the Display cut). Headings, body, captions and the source chip all use it; hierarchy comes from size and weight only.** Weights: titles and StatCard numbers 700 with letter-spacing -0.025em to -0.03em; labels and captions 500; small text 400. Bundle the font file in the kit (`kit/public/fonts/inter.woff2`, SIL OFL, licence file next to it) and load it with `FontFace` plus `delayRender`, so a render never needs the network (fetching from Google Fonts at render time timed out in testing behind a proxy). `render.py setup` copies it into each workdir's public folder. Fallback stack: `Inter, system-ui, -apple-system, sans-serif`. `brand.json` fonts still exist, but the kit ignores them unless `brand.fonts_override: true`. Not SF Pro: Apple's licence only allows it for mock-ups of apps running on Apple platforms, so it can't be used in a Vidura promo video. |
| Scaling (R7) | One `useScale()` hook returning `min(width, height) / 1080`; all font sizes, paddings and box sizes multiply by it. Captions at least 44 px at 1080 short side. |
| Screenshot (R10) | New component `Screenshot`, props `{ src: string, pan?: "none" or "in" or "left" or "right", fit?: "contain" or "cover" }`. `src` is a repo-relative path to a PNG, JPG or WebP. `render.py props` copies it into `<workdir>/media/img/` and rewrites `src` to the `staticFile` path. Slow pan: scale 1.0 to 1.06 over the scene. Validator: `src` must exist, must not be inside `.dailies/`, and must not be a secret file; numbers in a screenshot are not claims (same rule as capture). Add it to the component list in schema, validator, planner prompt and storyboard guide. |
| Grouping (R11) | `display.grouping`: `none` (default, current behaviour), `intl` (29,677) or `indian` (2,96,770). Same rule in `_common.py` and `format.ts`, with new cases in `tests/vectors/display.json`. The number lock must accept the grouped form in `vo` and `on_screen`. |
| Default decimals (R8) | With no `display.decimals`, use the number of decimals in the stored value (0.774 shows 0.774). Update both implementations and the vectors. |
| Clip timing | AI clips from LTX are 24 fps; `ClipSlot` plays them with `OffthreadVideo` at native speed and holds the last frame if the clip is shorter than the scene. |
| Disclaimer | Optional `end_card.disclaimer` string shown under the CTA. Vidura needs "Not investment advice." It is text, so the number lock scans it. |

## 3a. Generated audio: narrator, music and sound effects

Akshat wants all audio generated, so `voiceover.mode` defaults to `tts` for the Vidura video.

| Track | Model | Runs where | Licence | How |
| --- | --- | --- | --- | --- |
| Narrator (default) | Kokoro-82M (`hexgrad/Kokoro-82M`) | Locally on CPU, no GPU or Colab | Apache-2.0 | New `scripts/tts.py`: one WAV per scene to `media/vo/<scene-id>.wav` from the scene's `vo` text, a fixed voice (start with an Indian-English or neutral English voice, chosen once and stored as `voiceover.voice`), 24 kHz. Optional dependency: `pip install kokoro soundfile` (it also needs `espeak-ng`); if missing, exit 2 with the install hint. |
| Narrator (alternative) | Chatterbox Multilingual, via the `voiceover` skill (open-higgsfield) | Colab GPU, same session as AI shots | MIT | For a cloned voice from a 5 to 15 s clip of Akshat's own voice (only with his consent), or Hindi lines. |
| Music bed | ACE-Step 1.5, via `music-sfx` (`music_ace_step15.api.json`, `[instrumental]`) | Colab GPU | check the model card | One bed for the whole video, length `duration_s + 1`, sparse, no vocals, to `media/music.wav`. About 20 GB extra download. |
| Sound effects | Stable Audio Open, via `music-sfx` (`sfx_stable_audio_open.api.json`) | Colab GPU | Stability AI Community License: check before commercial use | Short UI whooshes and a soft tick for StatCard count-ups, to `media/sfx/<scene-id>.wav`. Optional. |

Rules:

- The narrator reads exactly the `vo` text that passed the gate. Changing a word means re-running the gate, then `tts.py --scene <id>`.
- Each line must fit its scene: `tts.py` measures each WAV and exits 1 listing any line longer than `duration_s - 0.3`. Fix by cutting words, never by speeding up audio.
- Numbers: write `vo` the way it should be spoken ("seventy-seven point four percent"); the number lock already reads spelled numbers.
- Mix in `Video.tsx`: voiceover at 1.0, music 0.25 ducked to 0.08 under speech, SFX 0.5. Add `scene.sfx?: string` (a short description for the SFX prompt) to the schema.
- Credits: any generated audio adds its model to the end-card credits ("Voice: Kokoro-82M", "Music: ACE-Step 1.5"), and the post draft says the narration is AI-generated.
- Music and SFX need a Colab session. If Colab is skipped, ship with narrator only, which still needs no GPU.

## 4. Colab notebook rewrite (R2)

Keep five cells and their idempotence. Change cells 2 and 3 to install exactly what the two open-higgsfield workflows Dailies uses need, on an L4 (24 GB). Take every filename, folder, repo, revision and URL from `mojomast/open-higgsfield-skills` at `skills/google-colab-runner/references/models.json` and `custom-nodes.lock.json` (read 2026-10-30). Copy the values into the notebook as data with a "source and read date" comment; do not copy code.

**Workflows**

- Stills: `flux3-klein-stills/workflows/flux3_klein_distilled_t2i.api.json` (about 12 GB VRAM).
- Motion: `ltx25-image-to-video/workflows/ltx25_i2v_two_pass.api.json` (GGUF; on an L4 run at 640x352 as that skill says). Not `ltx25_start_frame_i2v`, whose bf16 transformer is 42 GB.

**Cell 2: ComfyUI and nodes**

- Clone `https://github.com/comfyanonymous/ComfyUI` and check out `b5a432157de6b8884f81104cd02926adf4d597e4`.
- Custom nodes, each at its pinned commit from the lock file: `city96/ComfyUI-GGUF` (needed for `UnetLoaderGGUF`). `Kosinkadink/ComfyUI-VideoHelperSuite` is optional. `Lightricks/ComfyUI-LTXVideo` is not needed: every other node in both graphs is ComfyUI core at that commit.

**Cell 3: weights.** Download single files with `hf_hub_download(repo_id, filename=path, revision=..., local_dir=...)` into the folder each loader reads, keeping the exact filename (never a repo subfolder).

| File | Folder | Repo | Gated | Size |
| --- | --- | --- | --- | --- |
| `flux3-image-klein-int8-convrot.safetensors` | `diffusion_models` | black-forest-labs/flux-3-image-klein-comfy | yes | 5.8 GB |
| `qwen3vl_4b_int8_convrot.safetensors` | `text_encoders` | black-forest-labs/flux-3-image-klein-comfy | yes | 4.9 GB |
| `flux2-vae.safetensors` | `vae` | Comfy-Org/Flux-2-Klein-4B | no | 0.3 GB |
| `ltx-2.5-22b-distilled-UD-Q4_K_XL.gguf` | `diffusion_models` | unsloth/LTX-2.5-GGUF | no | 14.0 GB |
| `gemma4-12b-with-proj-ltx-2.5-bf16.safetensors` | `text_encoders` | Lightricks/LTX-2.5 | yes | 26.3 GB |
| `ltx-2.5-video-vae-conv-bf16.safetensors` | `vae` | Lightricks/LTX-2.5 | yes | 1.5 GB |
| `ltx-2.5-audio-vae-bf16.safetensors` | `vae` | Lightricks/LTX-2.5 | yes | 0.4 GB |
| `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` | `latent_upscale_models` | Lightricks/LTX-2.5 | yes | 1.0 GB |

About 54 GB in total. The user must accept the terms on both gated repos with the same Hugging Face account as `HF_TOKEN` before the session. Before writing the notebook, open both workflow JSON files and confirm each filename above appears in a loader input; if the skill repo has changed, follow the skill repo and note the change in `DECISIONS.md`.

**Other changes**

- Cell 1 also prints free disk (`shutil.disk_usage("/content")`) and stops if under 80 GB.
- Cell 3 prints each file's name and size only. The token is never printed; delete it after the loop, as now.
- Cell 4: download a pinned `cloudflared` release (not `latest`) and check its SHA-256.
- `rates.json` `model_download_minutes` becomes 20, and `units_per_hour` gets the live values read from the Colab Resources panel in step 2E, with a new `checked_on` date (R13).
- Clip length: LTX needs `8n+1` frames at 24 fps, so a scene of `d` seconds asks for `8 * ceil((d * 24 - 1) / 8) + 1` frames (121 for 5 s); trim to `duration_s` after download.
- `keyframe_from`: render that scene's frame with `render.py still`, upload it with `comfy_client.py upload`, and set it as node `395.image`.

## 5. Dossier and brand fixes (R3, R4, R12)

**dossier.py**

- Rank candidate facts before applying `MAX_FACTS`: (1) numbers in the README's own results or metrics table and in bold, (2) files the README links to, (3) files under a `final/`, `summary`, `scorecard` or `latest` path, (4) everything else. Inside a JSON file, skip keys named `seed`, `epoch`, `n`, `step`, `run_at`, any `per_epoch` or `clips` array, and timestamps.
- At most 8 rows per file, so one file cannot fill the table.
- Read README tables. Strip `**` and `_` before matching, and accept comma-grouped numbers (`29,677`) with a regex that captures `\d[\d,]*`.
- New `--focus <path>` (repeatable): rows from these paths come first. The plan skill asks the user which result files matter when the table looks thin.
- The `Intro` line skips "Formerly ..." and badge-only lines.

**brand.py**

- Also search one level of app folders: `frontend/`, `web/`, `client/`, `site/`, `apps/*/`, `packages/*/`, with the same file limits.
- More CSS names: bg `background`, `bg`, `surface`; fg `foreground`, `text`, `fg`; accent `primary`, `accent`, `brand`; muted `muted`, `text-muted`, `muted-foreground`.
- `--css <path>` and `--map accent=--stamp` (repeatable) for anything else. Record overrides in `sources`.
- `next/font/google` imports found under the app folder count as fonts.

**validate.py:** for `hundreds`, `thousands`, `dozens` and similar, the message says "vague quantity '<word>': rephrase, or add a claim for the exact number".

## 6. Review and QC (R9)

- Run `shot-qc` (open-higgsfield) on each AI clip on its own, with `--duration` and `--ratio`. Keep its pass rule there.
- On the final cut, run `shot-qc --json --audio --ratio <r> --duration <d>` and use only the duration, aspect, audio and black-frame results. Ignore freeze and hard-cut flags on the final cut, and say so in the report. Map any black frame to a scene id with the storyboard timing.
- Add `scripts/qc.py` only if `shot-qc` cannot be made to fit; prefer the external skill.

## 7. Vidura video brief

- Repo: AkshatTm/Vidura-IPO-X-Ray, a local web app (FastAPI and Next.js) that turns an Indian IPO offer document into a cited report and chat. Course project, v1.1 final.
- 60 to 90 s, 16:9 and 9:16, generated narrator (Kokoro, section 3a), music bed and light SFX if Colab is used, zero-GPU first. Inter everywhere.
- Visuals: Screenshot scenes from `docs/screenshots/final/` (landing, report overview, red flags, risks, financials, compare, library); StatCards for verified results; one Flowchart for the pipeline (README "How it works"); no capture unless Akshat runs the app locally.
- Numbers worth citing, all checked with `verify_claims.py` on 4 Dec 2026: key-fact value match `eval_results/final/e14_today.json` `/summary/nvm` = 0.774; 13 red-flag checks (README); 29,677 risks from 440 past IPOs (README); 591-page Jio Platforms RHP; red-flag accuracy in `eval_results/final/e15_today.json`; 264 s upload to report on an RTX 2050 (README). The planner must still cite each one from the repo.
- Must show "Not investment advice." on the end card. Never say or imply the app tells you whether to apply.
- Honesty notes from the README: gold sets are small and checked by one person; say "on 10 showcase IPOs" next to accuracy numbers.
- Brand: Charcoal and Saffron (`frontend/app/globals.css`: bg `#17161a` band, text `#f5f1ea`, accent `--stamp` `#e2591b`, muted `#a9a399`), Inter. With the brand fixes, `brand.py --css frontend/app/globals.css --map accent=--stamp` should produce it.

## 8. Phase 2 exit check

1. CI green, with a job that renders the sample animatic at 540p.
2. Eval 02 (all `engine: none`) renders without a GPU.
3. Vidura: `out/vidura-16x9.mp4` and `out/vidura-9x16.mp4` with a voiceover track, burned-in captions, `vidura.srt`, `thumb.png` (1280x720) and `post.md`; `verify_claims.py` exit 0 on the final claims.
4. `dailies-review` run once; fixes applied by re-rendering only changed scenes.
5. If 2E ran: preflight `ready: true` on both workflows; actual units within 30% of `estimate.py`; the AI shot carries the Illustration tag and the end card credits the model.
6. README status changes to "v0.2: renders verified videos"; CHANGELOG and tag v0.2.0.

Decided 4 Dec 2026: one font everywhere (Inter proposed in place of SF Pro, for licence reasons; awaiting OK); generated narrator (Kokoro locally), generated music and SFX in Colab.

Open questions for Akshat (none block 2A): keep the StatCard source chip? (it reads well in the test render). Mascot?
