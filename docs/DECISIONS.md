# Decisions not covered by the PRD

1. **Plugin script paths.** The plugin docs say `${CLAUDE_PLUGIN_ROOT}` is substituted inside plugin SKILL.md bodies (but is not set in the Bash tool environment). Skills therefore write `python "${CLAUDE_PLUGIN_ROOT}/scripts/x.py"`; the substitution happens before Claude sees the text. This replaces the PRD's relative `../../scripts` fallback.
2. **plugin.json.** Only `name` is required by the docs; the PRD's extra fields (`author`, `homepage`, `repository`, `license`, `keywords`) are all allowed and kept.
3. **Planner and review prompts.** The PRD cites "brief sections 11.1 and 11.2", which are not in the repo, so both prompts were written fresh from the PRD rules.
4. **Extra reason codes.** verify_claims adds `path-unsafe`, `secret-file`, `file-unreadable`, `partial-number` (a capture or line match that is only part of a longer number) and `duplicate-id`. A regex/line locator that selects part of a longer number would otherwise let `13` pass for `138`.
5. **Line locator.** The claim value is the first number inside `expected` (sign-aware), not the first number in the whole line.
6. **Git remote in dossier.py** comes from `git remote get-url`, not by opening `.git/`; it is reported only when the repo folder is itself a git top level.
7. **Number lock scope.** Besides `vo` and `props`, it also scans `title.text`, the `beat` of `ai`+`none` scenes (shown as a card) and `end_card` text. Identifier keys `claimId`, `src`, `repoUrl` are skipped along with the layout keys.
8. **Skill description rewording.** `dailies-plan` and `dailies-build` got a short "Not for ..." clause after trigger tuning (round 1 had one false trigger of build on "edit in Remotion Studio"; round 2 was 15/15 on-target and 0 false triggers for each skill, 3 runs per query, Sonnet).
9. **Trigger eval harness.** skill-creator's run_eval.py uses select() on pipes and does not work on Windows, so `evals/skills/run_trigger_eval.py` replaces it. It calls the `claude` CLI and is not part of pytest or CI.
10. **Voiceover word limit** is enforced by `validate.py` (rule 6), not the JSON Schema, so it reports its own rule code.
11. **Stricter than the PRD (correctness review).** Each closes a way to get a wrong or unsourced number past the gate:
    `display-affix`, `display-scale` (a scale other than 1 must be a recognised unit conversion), `display-rounding` (over 5%),
    `weak-locator`, `self-citation`, unit/multiplier matching (`38k`, `38%`), vague plurals, StatCard labels that start with a unit,
    short `model_credit`, URL check on `end_card.repo_url`, token redaction in reports and the dossier, and `.netrc`, `.npmrc`,
    `.pypirc` added to the refused files. Warnings: `loose-match`, `coarse-rounding`.
12. **Skip list narrowed.** Layout and identifier prop keys are skipped only when the value has the expected kind. Flowchart `edges`
    and generated EndCard `credits` are skipped to avoid false failures.
13. **Numbers use half-away-from-zero rounding** in both Python and TypeScript, with no thousands separators in displayed text.
14. **Clips** are read from `<public-dir>/media/<scene-id>.mp4`; render with `--public-dir=.dailies/<slug>`.
15. **Workspace override.** There is no global `--workdir` flag; every script takes explicit paths, so another folder is used by passing it.
16. **zod** is pinned to 4.6.7, the version `@remotion/studio` 4.0.548 depends on.
17. **Plugin icon** is not added (the PRD puts a logo in Phase 2); `claude plugin validate` passes with that one warning.
18. **StatCard count-up** lasts at most 1.5 s and at most 40% of the scene, so the true number is on screen before the scene ends.
19. **`manifest.py init` keeps cost and attempt counts** of earlier entries, so spend totals never shrink after a re-init.
20. **Colab notebook** custom-node repos and model ids are unverified until Phase 2 (`comfyui-preflight` is the check); ComfyUI is cloned from `Comfy-Org/ComfyUI`.

## Phase 2

21. **render.py re-runs validate.py as well as verify_claims.py**, so a storyboard edited after the gate cannot put an unchecked number on screen.
22. **`video` and `still` always rewrite props.json first**, so verification happens immediately before every render.
23. **The sample lives in `remotion-kit/sample/` too** (a test keeps it byte-identical to `examples/sample/`), so Root.tsx has one import path in both layouts.
24. **`DAILIES_HOME` overrides the kit cache base folder**, for tests and CI.
25. **ClipSlot `props.src` is relative to the workdir** and is checked and wrapped in `staticFile` before use.
26. **System ffmpeg is not required for rendering**; test tones come from Python's `wave` module and probing uses Remotion's bundled ffprobe.
27. **brand.py prefers a CSS dark theme** when one exists (`--theme light` opts out): videos use dark backgrounds, and Vidura's Charcoal values exist only in its dark block.
28. **dossier.py lists files with `git ls-files -co --exclude-standard`** in a git repo: Vidura's ignored `data/` folder alone exceeded the 6,000-file cap and hid `eval_results/`.
29. **The 8-rows-per-file cap applies to data files; the README gets up to 24 rows**, one per distinct value, so both 13 and 29,677 survive.
30. **The dossier gained an Images section** (screenshots, `final/` first) so a planner never guesses a Screenshot path.
31. **README capture group is `\d[\d,]*(?:\.\d+)?`** with `\W+` between anchor words, so bold marks, brackets and table pipes do not break a pattern.
32. **Inter is bundled as the variable font from rsms/inter v4.1** (`remotion-kit/public/fonts/inter.woff2`, sha256 693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3, OFL): renders must not depend on the network.
33. **Default decimals are the exact decimals of `value x scale`**, so a claim never shows more or less precision than the repo holds.
34. **Indian digit grouping parses, and lakh and crore are number words**, so `1,50,000` and "29 crore" cannot slip past the lock.
35. **`render.py setup` also runs `remotion browser ensure`**: the first render failed on a stalled browser download after 14 minutes.
36. **Audio and clips are listed in props** (clip length read from the mp4 header), clips are muted and music loops: no system ffprobe is needed.
37. **The font is copied to `<workdir>/fonts/`** because the workdir is Remotion's public folder; skills keep it out of git.
38. **Stills may render without audio**: a thumbnail has no sound.
39. **A Screenshot with no `fit` sweeps across the page in portrait frames**: a wide page shrunk into 9:16 was unreadable.
40. **Components read the scene length from `SceneFramesContext`**: `useVideoConfig()` reports the whole video inside a Sequence, so the v0.1.0 Flowchart zoom never ran.
41. **The Flowchart fades the other nodes while it zooms**, so a box cut by the frame edge is not read as broken text.
42. **`docs/REVIEW-v0.1.0.md` was not available**: findings were taken from PHASE2.md's own descriptions; R14 is unaddressed because it is not described there.
43. **Storyboards may run up to 240 s** (was 180): a portfolio pitch that covers the product, the method and the results needs three to four minutes; the evidence rules are unchanged.
44. **`ai_share_max` lets a storyboard give AI shots up to 40% of runtime** (default 20%): a portfolio video whose owner pays for GPU time may want more illustration; AI shots still carry no numbers and their narration stays number-locked.
45. **`tts.py` writes WAVs with the standard library and does not need `soundfile`**: Kokoro only returns float samples, so the extra dependency bought nothing. Samples go to `media/vo-samples/`, never over a real file.
46. **Kokoro has no Indian-English voice**: PHASE2 asked for one "if available"; the choice is between American (`a*`) and British (`b*`) voices, picked by listening (STOP 3).
47. **Kokoro runs in a separate Python 3.12 environment** (`%LOCALAPPDATA%\dailies\tts-venv`): its PyTorch dependency has no wheel for the owner's Python 3.14, and the plugin folder and the repos stay free of it.
48. **The Colab notebook installs the Chatterbox node and ACE-Step weights behind `AUDIO = True`** (on by default): narrator, music and shots share one session, so models download once. Node requirements install with a constraints file that keeps Colab's torch build.
49. **The Vidura narrator is Chatterbox cloning a Kokoro `af_heart` reference**: the owner chose af_heart's character but found Kokoro too synthetic; a synthetic reference needs no one's consent.
50. **The notebook defaults to `WEIGHTS = "open"`: FLUX.2 klein 4B and Wan 2.2 I2V 14B, both Apache-2.0 and ungated**, with two bundled core-node workflows in `colab/workflows/`. The PHASE2 set (FLUX.3 klein, LTX-2.5) stays as `WEIGHTS = "ltx"`: both repos are gated, so a first run stalls until the owner accepts terms, and the LTX licence is portfolio-only. Found on the Vidura run, where neither gate had been accepted.
