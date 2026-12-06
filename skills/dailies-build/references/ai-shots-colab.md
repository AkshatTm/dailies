# AI shots on Colab (untested until v0.2)

For `ai.engine: colab`. AI shots are mood and context only (at most 5 s each, 20% of runtime unless the storyboard sets `ai_share_max`, up to 40%), tagged "Illustration" and credited on the end card. Model names live here and in `scripts/rates.json`, never in schemas or components.

## Session plan: one Colab session per video

Batch every AI and audio job so models download once, then release the runtime. Always run `estimate.py` first and respect the cap.

1. The user opens `colab/dailies_comfy.ipynb` (marked "Untested in v0.1"), chooses a GPU (try L4 before G4) and presses Connect. Never connect the GPU on the user's behalf.
2. Run the five cells through colab-mcp (`googlecolab/colab-mcp`): check GPU, install ComfyUI and nodes, download weights (reads the `HF_TOKEN` Colab secret; never print it), start ComfyUI and the cloudflared tunnel, print `COMFY_URL=https://...trycloudflare.com`.
3. Read `COMFY_URL` from cell 5 output.
4. Run `comfyui-preflight` (from `mojomast/open-higgsfield-skills`) before any GPU spend; stop on failure.
5. Per shot: `flux3-klein-stills` for the keyframe, then `ltx25-image-to-video` through `comfyui-connect`. Use the scene's `ai.prompt` and `ai.seed` (record the seed in the manifest for repeatability).
6. Download results to `.dailies/<slug>/media/<scene-id>.mp4`; `manifest.py set --scene <id> --status done --output ... --seed <n> --model <name> --cu <x>`.
7. Release the runtime (Runtime > Disconnect and delete runtime).

## Frame to video (`ai.keyframe_from`)

When `keyframe_from` names another scene, render that scene's Remotion frame (a title card, say) as a still and use it as the image-to-video start frame, so the AI shot animates a verified frame instead of redrawing text.

## If Colab disconnects

Run `manifest.py next`; scenes already `done` are skipped. Re-run notebook cells (they are idempotent), then continue.

## Licence note

The LTX-2 Community License is not OSI-approved: portfolio and academic use only; check the model cards before any commercial use.
