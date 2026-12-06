# Dailies

Turn a repo into a verified pitch video. Every on-screen number is checked against the code.

**Status: v0.1: code complete, video pipeline untested.** The scripts, schemas and skills are tested. Nothing has been
rendered yet, the Remotion kit has only been typechecked, and the Colab notebook has never been run.

Dailies is a Claude Code plugin (three skills, six Python scripts, four JSON Schemas and a Remotion component kit) for
making a 60 to 240 second pitch or demo video from a code repository. In filmmaking, dailies are the raw footage a
director reviews before the final cut. Dailies plans, shows a rough cut (the animatic) and a fix list, and only then
renders.

## The evidence lock

- Every number or factual claim on screen is an entry in `claims.json`, pointing at a file in your repo and a locator
  inside it.
- `verify_claims.py` re-reads every source before rendering and fails the build on a missing or mismatched value.
- A number in a scene's voiceover or Remotion props that maps to no claim fails `validate.py`.
- `StatCard` reads its value from `claims.json` by id, never from a typed number.
- AI shots are for context and mood only, carry an "Illustration" tag, and the end card credits the models used.

What it does **not** prove: that the number in your file is itself correct, that the words around it are fair, or
anything inside captured footage or AI-made clips. Read the claims and any exemptions before you publish.

## Pipeline

```text
dailies-plan:    Read repo (dossier.py, brand.py) -> Plan in any chat (storyboard + claims) -> EVIDENCE LOCK (validate.py, verify_claims.py)
                                                         ^------------------- fail: fix and re-run ---------------|
                                                                                                                   | pass
dailies-build:   Animatic (540p, approve) -> Cost preview (estimate.py, cap) -> Produce scenes (manifest) -> Assemble (re-verify claims, 4 formats)
                                                                                     ^                              |
dailies-review:                                     fixes: re-render changed scenes -+------ Review (shot-qc + chat) <+ -> Publish (you)
```

Each video lives in `<your-repo>/.dailies/<slug>/`.

## Install

In Claude Code:

```
/plugin marketplace add AkshatTm/dailies
/plugin install dailies@dailies
```

Then, once, install the only Python dependency (`jsonschema`) from a clone of this repo:

```
pip install -r requirements.txt
```

You need Python 3.10+. Rendering (untested in v0.1) also needs Node 20 and ffmpeg.

## Use

| Ask Claude to | Skill |
| --- | --- |
| "Make a demo video of this project" | `dailies-plan` reads the repo, prepares a planner prompt for any chat, and verifies the plan that comes back |
| "Build my Dailies video" | `dailies-build` renders an animatic, previews cost, then produces and assembles scenes |
| "QA my Dailies video before I post it" | `dailies-review` checks the cut, turns a fix list into tasks and re-renders changed scenes |

To see the lock work without installing the plugin:

```
python scripts/validate.py --storyboard examples/sample/storyboard.json --claims examples/sample/claims.json --repo examples/sample/sample_repo
python scripts/verify_claims.py --claims examples/sample/claims.json --repo examples/sample/sample_repo
python scripts/verify_claims.py --claims evals/01-claims-fail/claims.json --repo evals/01-claims-fail/repo   # fails: value-mismatch
```

## Dependencies

Used only at video time. Dailies copies no code from them; install each one from the exact repo below, because several
skill names clash across repos.

| Layer | Skill or tool | Install from | Used for |
| --- | --- | --- | --- |
| Motion graphics | `remotion-best-practices`, `remotion-create`, `remotion-render`, `remotion-captions`, `remotion-license` | [remotion-dev/skills](https://github.com/remotion-dev/skills) | Scenes, assembly, captions, render, licence check |
| UI capture | `ultrademo` | [ultrademo-hq/ultrademo](https://github.com/ultrademo-hq/ultrademo) | Short live-app walkthrough clip (WSL2 on Windows) |
| Capture fallback | `playwright-recording` | [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | Raw browser recording |
| AI stills, motion, plumbing | `flux3-klein-stills`, `ltx25-image-to-video`, `comfyui-connect`, `comfyui-preflight` | [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills) | Keyframes, 5 s shots, ComfyUI on Colab |
| Audio (optional) | `voiceover`, `music-sfx` | [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills) | Narration, music bed |
| QC | `shot-qc` (default), `still-qa` (optional, off) | [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills) | Final-cut checks |
| Authoring | `skill-creator` | [anthropics/skills](https://github.com/anthropics/skills) | Skill evals |
| MCP | colab-mcp | [googlecolab/colab-mcp](https://github.com/googlecolab/colab-mcp) | Running notebook cells |

**Do not use:** new-xp/ultrademo; any `video-director` skill; digitalsamba's `remotion` copies or `ltx2`; the
calesthio/OpenMontage `playwright-recording` copy; forks of open-higgsfield-skills; "Open Higgsfield" web apps.

None of these are needed for a zero-GPU plan, or to run the tests.

## Licences

- Dailies code is [MIT](LICENSE).
- **Remotion** has its own licence: it is free for individuals, but some companies need a paid licence. Run the
  `remotion-license` skill and read [Remotion's terms](https://www.remotion.dev/license) before a company uses the
  output.
- The **LTX-2 Community License** is not OSI-approved: use it for portfolio and academic work only, and check the model
  cards before any commercial use.

## Development

```
pip install -r requirements.txt pytest
pytest -q
cd remotion-kit && npm ci && npm run typecheck && npm run test:format
```

Skill evals call a model and are run by hand: see [evals/skills/README.md](evals/skills/README.md). Choices made beyond
the spec are in [docs/DECISIONS.md](docs/DECISIONS.md); the spec is [docs/PRD.md](docs/PRD.md). See also
[CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).
