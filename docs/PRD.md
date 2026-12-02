# Dailies: Master PRD and Build Spec

Dec 2, 2026 · @Akshat · v1.0 · Source: Dailies Project Brief v1.0

## 1. Overview

Dailies is an MIT-licensed Claude Code plugin (three skills, six Python scripts, four JSON Schemas and a Remotion component kit) that turns a code repository into a 60 to 180 second pitch or demo video in which every on-screen number is verified against the repo before rendering. This document is the single source of truth for building it: Phase 1 ships the repo as v0.1.0 with no GPU, render or Colab work.

**The name.** In filmmaking, dailies are the raw footage a director reviews before the final cut. Dailies plans, shows a rough cut (the animatic) and a fix list, and only then renders.

### Problem

Developers and students who want a project video for GitHub, LinkedIn or a portfolio choose between a dull screen recording and an AI video that looks good but invents results. Neither is credible to a recruiter or a reviewer.

### The differentiator: the evidence lock

- Every number or factual claim on screen is an entry in `claims.json`, pointing at a file in the repo and a locator inside it.
- `verify_claims.py` re-reads every source before rendering and fails the build on any missing or mismatched value.
- Any number appearing in a scene's voiceover or Remotion props must map to a claim, or `validate.py` fails.
- `StatCard` reads its value from `claims.json` by id, never from a typed number.
- AI shots are context and mood only, carry an "Illustration" tag, and the end card credits the models used.

### Users

| User | Need | How Dailies serves it |
| --- | --- | --- |
| Student or junior developer | A credible portfolio or LinkedIn video for a project | Zero-GPU path, guided planning prompt, verified numbers |
| Open-source maintainer | A launch or release video | Brand pulled from the repo, 4 aspect ratios, post draft |
| The owner (Akshat) | Videos for UDGAM, Vidura and Dailies itself | Runs on Claude Pro (Sonnet) plus Google AI Pro |

### Deliverables per video run (Phase 2)

- Final video in 16:9, 1:1, 4:5 and 9:16
- Burned-in captions plus an `.srt` file
- A thumbnail
- A draft LinkedIn post
- A `claims.json` proving every on-screen number

### Goals

1. One flow, repo to storyboard to animatic to final video, in at most 2 Claude Code sessions per video on Claude Pro (Sonnet).
2. A zero-GPU path: a full video with no AI shots.
3. AI shots optional, cheap and hard-capped (Colab compute units or Google Flow credits).
4. Installable in 2 commands as a Claude Code plugin; MIT licensed.
5. Good enough to post: Dailies makes its own launch video.

### Non-goals

- Not a general film generator (use a film orchestrator for that).
- Not a video editor UI (Remotion Studio exists).
- No paid API required; every paid service is optional.
- No new MCP server; Dailies uses the existing `colab-mcp`.
- No external skill code copied into the repo; users install dependencies from their source repos.

### Success metrics

| Metric | Target | Measured by |
| --- | --- | --- |
| Plugin install | 2 commands, passes `claude plugin validate` | CI and manual install |
| Evidence lock | 0 wrong or unsourced numbers pass | Eval 01, unit tests |
| Phase 1 build cost | 1 Claude Code session, about 1.5 to 3 hours | Build log |
| Per-video cost (Phase 2) | at most 2 Claude Pro windows; at most 5 Colab units | `estimate.py` and manifest |
| Zero-GPU video | Renders with every AI shot `engine: none` | Eval 02 (Phase 2) |

## 2. Decisions and assumptions

None of the brief's four open decisions blocks Phase 1, so this spec settles each with a default that is cheap to change later. Every ambiguity found while writing the spec is resolved below; the builder follows these and does not re-ask.

### Open decisions from the brief

| Decision | v0.1 default | Why | Revisit |
| --- | --- | --- | --- |
| First showcase project | UDGAM | Stronger visuals; the brief's examples already use it | Phase 2 start |
| Voiceover | Schema supports `own`, `tts` and `none`; default `own` | Most authentic; Chatterbox stays optional | Phase 2 |
| StatCard source chip | `showSource` prop, default `true` (small chip with file path) | Makes the evidence lock visible on screen; one prop to turn off | After first real render |
| Mascot or logo | Not in Phase 1 | No visual work in Phase 1 | Phase 2D |

### Ambiguities resolved in this spec

1. **Claim value units.** `value` is the number exactly as stored in the source file. How it looks on screen is a separate `display` block (`scale`, `decimals`, `prefix`, `suffix`). This replaces the brief's c02 example, which mixed the two.
2. **One number per claim.** A claim's `on_screen` text must contain its display number and no other number.
3. **Numbers in voiceover and props.** `validate.py` detects digit numbers and spelled cardinals ("thirty-eight"). Each must equal the display number of a claim listed on that scene, or appear in the scene's `exempt_numbers` with a written `reason` (for structural counts like "four stages"). Exemptions are printed in every report.
4. **Per-video workspace.** Dailies writes into `.dailies/<video-slug>/` inside the target repo (overridable with `--workdir`). Commit `storyboard.json`, `claims.json`, `manifest.json`, `brand.json` and `dossier.md`; git-ignore `media/`, `out/` and `shots/inbox/`.
5. **Planner output in any chat (F15).** `validate.py --extract chat.md` pulls the two fenced JSON blocks out of a pasted chat reply and writes `storyboard.json` and `claims.json`. This is also how Eval 03 runs without a live model.
6. **Stack.** Python 3.10+ with only `jsonschema` (4.18+) and `pytest`. Remotion 4.x, React 18, TypeScript strict, Node 20. Remotion runs at 30 fps.
7. **Exit codes for every script.** 0 pass, 1 validation or verification failure, 2 usage or I/O error, 3 cost cap exceeded. Every script also supports `--json` for machine-readable output.
8. **Colab tunnel.** `cloudflared` quick tunnel (no account needed). `HF_TOKEN` is read with `google.colab.userdata` and never printed.
9. **Cost rates.** Default Colab rates and Flow credit assumptions live in `scripts/rates.json`, not in schemas, and carry a `checked_on` date. `estimate.py --rates` overrides them.
10. **Model names** live only in `skills/*/references/*.md` and `rates.json`, never in schemas or component code.
11. **`claude plugin validate`** runs locally in Phase 1. CI checks the plugin manifests with a pytest that validates their JSON shape, because the CLI may need auth on a runner.

## 3. Functional requirements

Fifteen features: Phase 1 delivers the code and tests for all of them that can run without a render or GPU; Phase 2 proves the rest on a real video. Acceptance criteria are written so a test or a reviewer can check them.

| # | Feature | Priority | Phase 1 acceptance | Phase 2 acceptance |
| --- | --- | --- | --- | --- |
| F1 | Evidence lock: `claims.json` + `verify_claims.py` | Must | All three locator kinds and three match kinds unit-tested; a wrong value, a missing file, a missing pointer and a regex with no match each exit 1 with the claim id and reason | Every on-screen number in UDGAM and launch videos passes |
| F2 | Repo dossier (`dossier.py`) | Must | On a fixture repo, emits `dossier.md` under 8,000 characters with README summary, metrics, decision records, demo URL and a Citable facts table of path, locator and value; never reads secret files | Used to plan UDGAM |
| F3 | Brand from repo (`brand.py`) | Must | Extracts colours and fonts from a Tailwind config fixture and a CSS-variables fixture; falls back to the neutral dark theme; output validates | Real repo brand looks right in render |
| F4 | Animatic first | Must | `Placeholder` component and an `Animatic` composition (960x540) typecheck | 540p animatic renders and is approved |
| F5 | Remotion kit | Must | 8 components + `Root.tsx`, typed props, `npm run typecheck` passes | Components polished against real renders |
| F6 | Storyboard schema + validator | Must | `validate.py` reports every error with JSON path, rule and fix hint; all rules in section 6 tested | Planner output validates first or second try |
| F7 | Swappable AI engine per shot | Must | Schema accepts `colab`, `flow`, `none`; build skill documents all three | All three paths used once |
| F8 | Cost preview + hard cap | Must | `estimate.py` prints sessions, units and credits; exits 3 above `--max-cu` or `--max-flow-credits` | Estimate within 30% of actual |
| F9 | Resumable manifest | Must | `manifest.py init`, `set`, `show`, `next`, `reset` tested; `done` scenes skipped unless forced | Resume after a Colab disconnect |
| F10 | Illustration tag + model credits | Must | `IllustrationTag` and `EndCard` credits typed; validator requires `ai.model_credit` for `colab` and `flow` shots | Visible in final cut |
| F11 | Multi-format export, captions, .srt, thumbnail, post draft | Should | 4 compositions defined; `Captions` parses SRT; export reference written | All outputs produced |
| F12 | Remotion frame to LTX image-to-video | Should | `ai.keyframe_from` field in schema; documented in `ai-shots-colab.md` | One title card animated |
| F13 | Review skill + `shot-qc` | Should | `dailies-review` SKILL.md and review prompt written | Fix list applied to one cut |
| F14 | Evals + CI | Should | Evals 01 and 03 pass in CI; CI green | Eval 02 and animatic render in CI |
| F15 | Planner works in any chat | Must | Planner prompt is model-neutral; `validate.py --extract` parses a pasted reply | Used with Gemini and Claude |

## 4. System design

Dailies is a file-driven pipeline: three skills orchestrate six deterministic scripts, every step reads and writes plain JSON or Markdown in `.dailies/<slug>/`, and the evidence lock sits between planning and any render. Only AI shots ever touch a GPU, and only on Colab.

```text
dailies-plan:    Read repo (dossier.py, brand.py) -> Plan in any chat (storyboard + claims) -> EVIDENCE LOCK (validate.py, verify_claims.py)
                                                         ^------------------- fail: fix and re-run ---------------|
                                                                                                                   | pass
dailies-build:   Animatic (540p, approve) -> Cost preview (estimate.py, cap) -> Produce scenes (manifest) -> Assemble (re-verify claims, 4 formats)
                                                                                     ^                              |
dailies-review:                                     fixes: re-render changed scenes -+------ Review (shot-qc + chat) <+ -> Publish (you)
```

A failed lock loops back to planning; review fixes loop back to producing only the changed scenes. Claims are verified again right before assembly, so an edit to the repo after planning cannot slip a stale number onto the screen.

### Components

| Layer | Parts | Runs where | Deterministic? |
| --- | --- | --- | --- |
| Orchestration | 3 skills (`dailies-plan`, `dailies-build`, `dailies-review`) | Claude Code on the laptop | No (Claude follows SKILL.md) |
| Logic | 6 Python scripts + `_common.py` | Laptop, CI | Yes |
| Contracts | 4 JSON Schemas | Everywhere | Yes |
| Rendering | Remotion kit (8 components, 5 compositions) | Laptop (Phase 2), CI typecheck | Yes, given inputs |
| Planning and review | Planner and review prompts | Gemini app or any chat, or in-session | No |
| AI shots | Colab notebook + ComfyUI + open-higgsfield skills, via colab-mcp; or Google Flow by hand | Colab GPU or Flow web app | No (seeded) |
| Capture | Ultrademo (WSL2) or `playwright-recording` | Laptop | Mostly |

### Per-video workspace

```text
<target-repo>/.dailies/<slug>/
  dossier.md  brand.json  storyboard.json  claims.json  manifest.json   (committed)
  chat.md                                                             (optional, committed)
  media/  shots/inbox/  out/                                          (git-ignored)
```

### Design rules

- Remotion always does final assembly; AI models only make individual shots, because they redraw every pixel and warp text and numbers.
- State lives in files, never in the conversation, so a new Claude session can resume from `manifest.json`.
- Every external call (Colab, Flow, chat) is human-gated: the user connects the GPU, drops Flow files, and pastes chat replies.
- One Colab session per video: batch all AI and audio jobs so models download once, then release the runtime.
- No secrets in files Dailies writes; `HF_TOKEN` exists only as a Colab secret.

## 5. Data contracts

Four JSON Schemas (draft 2020-12) in `schemas/` define every file Dailies reads or writes; all objects use `additionalProperties: false` so typos fail fast. Every file carries `"version": "1"`.

### 5.1 storyboard.json

Top level:

| Field | Type | Rules |
| --- | --- | --- |
| `version` | const "1" | required |
| `project` | string | required, 1 to 80 chars |
| `duration_s` | number | required, 60 to 180 |
| `fps` | integer | optional, default 30 |
| `formats` | array of `16:9`, `1:1`, `4:5`, `9:16` | required, unique, at least 1 |
| `style` | object: `mood` string, `brand` path | required |
| `voiceover` | object: `mode` = `own`, `tts` or `none`; optional `voice` string | required |
| `music` | object: `mode` = `none`, `library` or `generated`; optional `path` | optional, default none |
| `end_card` | object: `repo_url`, `team` array, `cta` string | required |
| `scenes` | array of Scene | required, 3 to 40 |

Scene:

| Field | Type | Rules |
| --- | --- | --- |
| `id` | string `^s[0-9]{2,3}$` | required, unique |
| `beat` | string | required, at most 120 chars |
| `duration_s` | number | required, 1 to 20 |
| `source` | `remotion`, `capture`, `ai`, `title` | required |
| `component` + `props` | string + object | required when `source` is `remotion`; `component` must be one of the kit's 8 names |
| `capture` | object: `tool` (`ultrademo` or `playwright-recording`), `url`, `actions` | required when `source` is `capture` |
| `ai` | object: `engine` (`colab`, `flow`, `none`), `prompt`, `keyframe_from` (scene id or null), `seed` (integer, optional), `model_credit` (string) | required when `source` is `ai`; `model_credit` required unless engine is `none` |
| `title` | object: `text`, `style` | required when `source` is `title` |
| `vo` | string | optional, at most 12 words |
| `claims` | array of claim ids | required, may be empty |
| `exempt_numbers` | array of `{value, reason}` | optional |
| `transition_out` | object: `type` (`cut`, `match-cut`, `zoom-into`, `whip-pan`, `wipe`, `fade`), optional `to`, `target` | required |

Cross-field rules that JSON Schema cannot express are enforced by `validate.py` (section 6).

### 5.2 claims.json

| Field | Type | Rules |
| --- | --- | --- |
| `version` | const "1" | required |
| `claims[].id` | string `^c[0-9]{2,3}$` | required, unique |
| `claims[].on_screen` | string | required; contains the display number and no other number |
| `claims[].value` | number or string | required; the value exactly as stored in the source |
| `claims[].source.path` | string | required; repo-relative, no `..`, no absolute paths |
| `claims[].source.locator` | one of three shapes below | required |
| `claims[].match` | one of three shapes below | required |
| `claims[].display` | object: `scale` (default 1), `decimals` (default 0), `prefix`, `suffix` | optional |

Locators: `{"kind":"json-pointer","value":"/a/b/0"}` (RFC 6901) · `{"kind":"regex","value":"..."}` (first capture group of the first match; must have exactly one group) · `{"kind":"line","line":42,"expected":"..."}` (1-based line must contain `expected`, and the claim value is the first number in that text).

Matches: `{"kind":"exact"}` (numbers compared as decimals, strings byte-equal after trim) · `{"kind":"rounded","decimals":n}` (source rounded half-up to n places equals value rounded to n places) · `{"kind":"range","min":a,"max":b}` (source in the closed interval and value in the same interval).

The display number is `value x scale`, rounded to `decimals`. Example pair:

```json
{
  "version": "1",
  "claims": [
    {
      "id": "c01",
      "on_screen": "38 vessels in the area",
      "value": 38,
      "source": { "path": "eval_results/case_florida.json", "locator": { "kind": "json-pointer", "value": "/ais/vessels_in_window" } },
      "match": { "kind": "exact" }
    },
    {
      "id": "c02",
      "on_screen": "94.2% scene accuracy",
      "value": 0.942,
      "source": { "path": "eval_results/summary.json", "locator": { "kind": "json-pointer", "value": "/scene_accuracy" } },
      "match": { "kind": "rounded", "decimals": 3 },
      "display": { "scale": 100, "decimals": 1, "suffix": "%" }
    }
  ]
}
```

### 5.3 manifest.json

| Field | Type | Rules |
| --- | --- | --- |
| `version` | const "1" | required |
| `storyboard_sha256` | string | hash of storyboard.json at init; mismatch prints a warning |
| `scenes` | object keyed by scene id | one entry per storyboard scene |
| `scenes.<id>.status` | `planned`, `rendering`, `done`, `failed` | required |
| `scenes.<id>.engine` | `remotion`, `capture`, `colab`, `flow`, `none` | required |
| `scenes.<id>.seed`, `model`, `output` | integer or null, string or null, path or null | required (nullable) |
| `scenes.<id>.cost` | object: `cu` number, `flow_credits` number | required, default 0 |
| `scenes.<id>.attempts` | integer | required, default 0 |
| `scenes.<id>.error` | string or null | last failure message |
| `scenes.<id>.updated_at` | ISO 8601 UTC string | required |
| `totals` | object: `cu`, `flow_credits` | recomputed on every write |

### 5.4 brand.json

| Field | Type | Rules |
| --- | --- | --- |
| `version` | const "1" | required |
| `colors` | object: `bg`, `fg`, `accent`, `muted` | required, each `#RRGGBB` |
| `fonts` | object: `heading`, `body`, `mono` | required, font family names |
| `radius` | number (px) | required, 0 to 48 |
| `logo` | repo-relative path or null | required |
| `sources` | object mapping each field to where it came from, or `fallback` | required |

Neutral dark fallback: bg `#0B0D10`, fg `#E6E8EB`, accent `#4F8CFF`, muted `#8A94A6`, fonts Inter / Inter / JetBrains Mono, radius 12, logo null.

## 6. Scripts tech spec

Six small, standalone Python CLIs in `scripts/`, each importable as a module (logic in functions, `main()` only parses args) so pytest calls them directly. Shared helpers (JSON loading, number parsing, path safety, error formatting) live in `scripts/_common.py`. No network calls, no GPU, standard library plus `jsonschema` only.

### Shared conventions

- Exit codes: 0 pass, 1 validation or verification failure, 2 usage or I/O error, 3 cost cap exceeded.
- Human output by default: one line per finding, `ERROR <file>:<json-path> <rule>: <message>. Fix: <hint>`. `--json` prints a single JSON object `{"ok": bool, "errors": [...], "warnings": [...]}`.
- Path safety: every repo path is resolved and must stay inside `--repo`; `..` escapes and symlinks out of the repo fail with exit 1.
- Secret safety: never open files matching `.env*`, `*.pem`, `*.key`, `id_*`, `*secret*`, `*credentials*`, or anything under `.git/`; never print environment variables.

### Script reference

| Script | Command | Reads | Writes | Fails when |
| --- | --- | --- | --- | --- |
| `dossier.py` | `dossier.py --repo . --out .dailies/<slug>/dossier.md [--max-chars 8000]` | README, metrics files, decision records, package metadata | `dossier.md` | repo path missing (exit 2) |
| `brand.py` | `brand.py --repo . --out .dailies/<slug>/brand.json` | Tailwind config, CSS, package.json, logo files | `brand.json` | never fails on missing brand; falls back |
| `validate.py` | `validate.py --storyboard S --claims C [--repo .]` or `validate.py --extract chat.md --outdir D` | storyboard, claims, schemas | report; with `--extract`, the two JSON files | any rule below breaks |
| `verify_claims.py` | `verify_claims.py --claims C --repo .` | claims plus every source file | report | any claim missing or mismatched |
| `estimate.py` | `estimate.py --storyboard S [--max-cu 5] [--max-flow-credits 200] [--rates R] [--gpu L4]` | storyboard, `rates.json` | report | estimate above a cap (exit 3) |
| `manifest.py` | `manifest.py init/show/set/next/reset ...` | storyboard, manifest | `manifest.json` | unknown scene id, bad status |

### dossier.py

Produces about 2 pages of facts so Claude never reads the whole repo. Sections in order:

1. **Project:** name (from package.json, pyproject.toml or folder), one-line description, primary languages by file count, licence, git remote URL if present.
2. **README summary:** title, first paragraph, and every heading with its first sentence, truncated.
3. **Demo URL:** first README link whose text or URL contains demo, live, app or try, else `homepage` from package metadata, else "none found".
4. **Metrics:** files matching `eval_results/**`, `**/*metrics*.json`, `**/*results*.json`, `**/benchmark*.*`, `**/*.csv` under 200 KB.
5. **Decision records:** titles of `docs/adr/**`, `docs/decisions/**`, `**/ADR*.md`.
6. **Citable facts:** a table of up to 60 rows, each `path | locator kind | locator | value`. JSON numbers become json-pointer rows; README numbers become regex rows with a ready-made pattern. This is what the planner copies into `claims.json`.

Skips `node_modules`, `.git`, `dist`, `build`, `.venv`, `__pycache__`, binary files and files over 1 MB. Output is capped at `--max-chars`; lower-priority sections are trimmed first, citable facts last.

### brand.py

In priority order: Tailwind config (`tailwind.config.{js,ts,cjs,mjs}`) parsed with regex, never executed; CSS custom properties (`--background`, `--foreground`, `--primary` or `--accent`, `--muted`, `--radius`) from `*.css` under `src/`, `app/`, `styles/`; fonts from `@fontsource/*` and `@fontsource-variable/*` in package.json, `next/font/google` imports, then CSS `font-family`; logo from `logo.svg` or `logo.png` in `public/`, `assets/`, `docs/`, `static/`. HSL and RGB values convert to hex. Each missing field falls back individually and is marked `fallback` in `sources`.

### validate.py rules

1. Both files pass their JSON Schema.
2. Scene ids unique; claim ids unique; every claim id referenced by a scene exists; warn on claims no scene uses.
3. Sum of scene durations equals `duration_s` within 0.5 s.
4. `capture` scenes total at most 10% of runtime; `ai` scenes at most 20%; each `ai` scene at most 5 s.
5. No two consecutive `fade` transitions; `transition_out.to` and `ai.keyframe_from` point to existing scenes.
6. `vo` at most 12 words.
7. `component` is one of the 8 kit components; `StatCard` props carry `claimId`, never a literal value, and that claim is in the scene's `claims`.
8. Number lock: every digit number and spelled cardinal (zero to millions, hyphenated or not) in `vo` and in string or numeric `props` values must equal the display number of a claim listed on that scene, or appear in `exempt_numbers` with a non-empty `reason`. Prop keys in a fixed layout allowlist (`delay_s`, `stagger`, `fontSize`, `index`) are skipped.
9. Each claim's `on_screen` contains its display number and no other number.
10. `ai` scenes with engine `colab` or `flow` have `model_credit`.

`--extract` finds the first fenced block whose JSON has `scenes` and the first whose JSON has `claims`, writes them pretty-printed, then runs the rules. Missing block exits 1 with a message telling the user what to ask the chat for.

### verify\_claims.py

For each claim: resolve the path safely, read it (UTF-8, JSON for json-pointer), apply the locator, parse the extracted text as a number when the claim value is numeric (strip commas, `%`, currency symbols), apply the match, then report `PASS c01` or `FAIL c01 <reason>`. Reasons are fixed codes: `file-missing`, `pointer-missing`, `regex-no-match`, `regex-bad-groups`, `line-out-of-range`, `line-text-mismatch`, `not-a-number`, `value-mismatch` (shows expected and found), `out-of-range`. Exit 1 if any claim fails. It is run immediately before every render.

### estimate.py

Per scene by engine: `remotion`, `title`, `capture` and `none` cost 0 units; `colab` costs `gpu_minutes_per_shot / 60 x rate[gpu]` plus a one-time `model_download_minutes` per session; `flow` costs `flow_credits_per_shot`. Claude sessions are estimated as `ceil(scenes / 12) + 1`. Prints a per-scene table and totals, and exits 3 if a cap is exceeded. `rates.json` ships with the brief's March 2026 Colab rates (T4 1.19, L4 1.71, A100 5.40, G4 8.71 units per hour), `checked_on: 2026-03`, and a note to re-check the Resources panel.

### manifest.py

- `init --storyboard S --manifest M`: one `planned` entry per scene; keeps existing `done` entries whose scene still exists.
- `show --manifest M`: table of status, engine, attempts, cost.
- `set --manifest M --scene s05 --status done --output media/s05.mp4 [--seed n] [--model m] [--cu x] [--flow-credits y] [--error msg]`: increments `attempts` when moving to `rendering`; stamps `updated_at`; recomputes totals.
- `next --manifest M [--force s05,s07]`: prints scene ids still to render; forced ids are included even when done.
- `reset --manifest M --scene s05`: back to `planned`.

Writes are atomic (temp file then rename).

## 7. Skills and plugin spec

Dailies ships as one Claude Code plugin named `dailies` containing three skills; fragile steps are always scripts, and each SKILL.md tells Claude which script to run and what to do with its exit code.

### Plugin manifests

- `.claude-plugin/plugin.json`: `name` "dailies", `version` "0.1.0", `description`, `author` {name "Akshat Tomar", url "https://github.com/AkshatTm"}, `homepage` and `repository` "https://github.com/AkshatTm/dailies", `license` "MIT", `keywords` \["video", "remotion", "demo", "pitch", "evidence"\].
- `.claude-plugin/marketplace.json`: `name` "dailies", `owner` {name "Akshat Tomar"}, one plugin entry {`name` "dailies", `source` "./", `description`, `version` "0.1.0"}.
- Skills sit in `skills/` at the plugin root and are auto-discovered. Install: `/plugin marketplace add AkshatTm/dailies` then `/plugin install dailies@dailies`.
- Script paths: each SKILL.md refers to scripts relative to the plugin root (`../../scripts/<name>.py` from the skill folder). The builder checks the current plugin docs for a root variable such as `${CLAUDE_PLUGIN_ROOT}` and uses it if skills support it.
- Python setup: README tells users to run `pip install -r requirements.txt` once (only `jsonschema`). Scripts print a one-line install hint and exit 2 if `jsonschema` is missing.

### Authoring rules (all three skills)

- Body under 500 lines; references one level deep (`references/*.md`, no nested links).
- Frontmatter `name` matches the folder, lowercase and hyphens, at most 64 characters, never containing "claude" or "anthropic".
- `description` in the third person, saying what the skill does and when to use it, with trigger phrases.
- External skills are named with their exact repo (section 9) and never vendored.

### dailies-plan

**Description:** "Plans a 60 to 180 second pitch or demo video for a code repository. Extracts a fact dossier and brand, produces a storyboard and claims file, and verifies every number against the repo. Use when the user asks to make a video of this project, plan a demo video, or storyboard a repo."

1. Create `.dailies/<slug>/`; add `media/`, `out/`, `shots/inbox/` to `.gitignore` if absent.
2. Run `dossier.py` and `brand.py`; show the user a 5-line summary.
3. Default: print the planner prompt (`references/planner-prompt.md`) with dossier and both schemas attached, for the user to paste into Gemini or any chat. If the user says "plan here", run the same prompt in-session.
4. Collect the reply: either two JSON files, or a pasted reply saved to `chat.md` and run through `validate.py --extract`.
5. Run `validate.py` then `verify_claims.py`. On failure, show each error with its fix hint, fix with the user (or send the error list back to the chat), and loop until both exit 0.
6. Run `manifest.py init`. Hand off to `dailies-build`.

References: `planner-prompt.md` (brief section 11.1, plus the `exempt_numbers` and `display` rules), `storyboard-guide.md` (field-by-field guide, transition craft, scene length tips), `claims-guide.md` (how to pick locators from the dossier's Citable facts table; worked examples of each match kind).

### dailies-build

**Description:** "Produces a Dailies video from a verified storyboard: renders a low-res animatic for approval, previews and caps GPU cost, produces Remotion, capture, AI and audio scenes, then assembles and exports every format. Use after dailies-plan has passed, or when the user asks to render, build or re-render a scene of their Dailies video."

1. Gate: re-run `validate.py` and `verify_claims.py`; stop on any failure.
2. Render the animatic (`Animatic` composition, 960x540, placeholders plus timed captions) and ask for approval.
3. Run `estimate.py` with the user's caps; stop on exit 3 and offer to switch shots to `none` or `flow`.
4. For each scene from `manifest.py next`, by source: Remotion local render; capture via Ultrademo (WSL2 on Windows) or the `playwright-recording` fallback; AI by engine (below); title cards in Remotion. Update the manifest after each.
5. AI `colab`: ask the user to open `colab/dailies_comfy.ipynb`, pick a GPU and press Connect; run cells via colab-mcp; read the tunnel URL into `COMFY_URL`; run `comfyui-preflight`; per shot `flux3-klein-stills` then `ltx25-image-to-video` via `comfyui-connect`; download; update manifest; release the runtime. Batch every AI and audio job into one session.
6. AI `flow`: print a prompt checklist; the user drops files named `<scene-id>*.mp4` in `shots/inbox/`; match by scene id.
7. AI `none`: a `KineticTitle` card with the scene beat.
8. Audio: the user's own recording, or `voiceover` and `music-sfx` in the same Colab session.
9. Re-run `verify_claims.py`, assemble in Remotion, export each format, `.srt`, thumbnail and post draft.

References: `remotion-kit.md`, `capture.md`, `ai-shots-colab.md`, `ai-shots-flow.md`, `audio.md`, `export.md`. In Phase 1 these are written as instructions only and marked "untested until v0.2".

### dailies-review

**Description:** "Reviews a rendered Dailies video before posting: runs automated checks for black frames, frozen frames and missing audio, then prepares a review prompt for a vision-capable chat and turns the reply into per-scene fix tasks. Use when the user asks to review, check or QA their Dailies video."

1. Run `shot-qc` on the final cut.
2. Print the review prompt (`references/review-prompt.md`, brief section 11.2) for the user to use with the MP4 in Gemini or Claude.
3. Parse the numbered fix list into tasks keyed by scene id (timestamps mapped to scenes via the storyboard).
4. For each accepted fix, edit the storyboard, re-run the gate, `manifest.py reset` the changed scenes, and re-render only those.

## 8. Remotion kit and Colab notebook

The Remotion kit is a standalone TypeScript package in `remotion-kit/` whose `Root.tsx` turns a storyboard and claims file into compositions; in Phase 1 it only has to typecheck. The Colab notebook is written in full but marked untested.

### Kit architecture

- `remotion-kit/package.json`: `remotion`, `@remotion/cli`, `@remotion/captions` (or a small SRT parser if that package does not fit), `react`, `react-dom`, `typescript`, `zod`; all Remotion packages pinned to the same exact 4.x version. Scripts: `typecheck` (`tsc --noEmit`), `studio`, `render`.
- `src/types.ts`: TypeScript types mirroring the four schemas, plus a `zod` schema for composition input props.
- `src/ClaimsContext.tsx`: provides claims to components; `useClaim(id)` throws `Missing claim <id>` so a render can never show an unverified number.
- `src/format.ts`: `formatClaim(claim)` applies `display` (scale, decimals, prefix, suffix); the same rule as the Python scripts, covered by a shared test vector file `tests/vectors/display.json` used by both pytest and a tiny TS check.
- `src/Root.tsx`: registers compositions `Main-16x9` (1920x1080), `Main-1x1` (1080x1080), `Main-4x5` (1080x1350), `Main-9x16` (1080x1920) and `Animatic` (960x540). Input props are `{storyboard, claims, brand, mode}`; `calculateMetadata` sets duration from `duration_s x fps`. Default props load `examples/sample/*.json` so Studio opens with something.
- `src/Video.tsx`: maps scenes to `<Sequence>`s; in `animatic` mode every non-title scene renders `Placeholder`.

### Components

| Component | Purpose | Props (typed) |
| --- | --- | --- |
| `Flowchart` | Pipeline or architecture; nodes draw in, then zoom into one | `nodes: string[]`, `edges?: [number, number][]` (default: a chain), `focus?: string` |
| `StatCard` | Number counts up from 0 with label and optional source chip | `claimId: string`, `label: string`, `showSource?: boolean` (default true) |
| `KineticTitle` | Type-on or scramble title in brand fonts | `text: string`, `style?: "type" or "scramble" or "fade-up"` |
| `ClipSlot` | Places a capture or AI clip with transition in and out | `src: string`, `fit?: "cover" or "contain"`, `illustration?: boolean` |
| `IllustrationTag` | Small corner tag on AI shots | `text?: string` (default "Illustration") |
| `Captions` | Burned-in captions from SRT | `srt: string` |
| `EndCard` | Repo link, team, CTA, model credits | `repoUrl: string`, `team: string[]`, `cta?: string`, `credits: string[]` |
| `Placeholder` | Grey box plus scene beat for the animatic | `beat: string`, `sceneId: string` |

Rules: no component accepts a raw number to display; `ClipSlot` renders `IllustrationTag` automatically when `illustration` is true; `EndCard.credits` is built from every `ai.model_credit` in the storyboard; all colours and fonts come from `brand.json` through a `BrandContext`. Transitions are a small `transitions.ts` map from `transition_out.type` to an enter/exit animation. Visual polish is Phase 2.

### colab/dailies\_comfy.ipynb

Five clearly labelled cells, each idempotent so a re-run after a disconnect is safe:

1. **Check GPU:** print `nvidia-smi` name and memory; warn if no GPU.
2. **Install ComfyUI and nodes:** clone ComfyUI and the custom nodes the open-higgsfield workflows need into `/content/ComfyUI`; the node list lives in one Python list at the top of the cell with a "verify against comfyui-preflight" comment.
3. **Download weights:** read `HF_TOKEN` with `google.colab.userdata.get`, pass it to `huggingface_hub` without printing it; model repo ids live in one dict at the top of the cell.
4. **Start ComfyUI and the tunnel:** launch ComfyUI on port 8188 in the background, start a `cloudflared` quick tunnel, wait for health.
5. **Print the URL:** a single line `COMFY_URL=https://...trycloudflare.com` that the build skill reads.

A markdown header cell says "Untested in v0.1; validated in v0.2". Notebook outputs are cleared before commit.

## 9. Dependencies and repo structure

Dailies depends on external skills only at video time (Phase 2) and never copies their code; the repo itself needs Python 3.10+, Node 20 and ffmpeg. Always install each skill from the exact repo below, because several names clash across repos.

### External skills and tools

| Layer | Skill or tool | Install from | Used for |
| --- | --- | --- | --- |
| Motion graphics | `remotion-best-practices`, `remotion-create`, `remotion-render`, `remotion-captions`, `remotion-license` | [remotion-dev/skills](https://github.com/remotion-dev/skills) | Scenes, assembly, captions, render, licence check |
| UI capture | `ultrademo` | [ultrademo-hq/ultrademo](https://github.com/ultrademo-hq/ultrademo) | 5 to 10% live-app walkthrough clip (WSL2 on Windows) |
| Capture fallback | `playwright-recording` | [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) | Raw browser recording |
| AI stills, motion, plumbing | `flux3-klein-stills`, `ltx25-image-to-video`, `comfyui-connect`, `comfyui-preflight` | [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills) | Keyframes, 5 s shots, ComfyUI on Colab |
| Audio (optional) | `voiceover`, `music-sfx` | same repo | Narration, music bed |
| QC | `shot-qc` (default), `still-qa` (optional, off) | same repo | Final-cut checks |
| Authoring | `skill-creator` | [anthropics/skills](https://github.com/anthropics/skills) | Skill evals |
| MCP | colab-mcp | [googlecolab/colab-mcp](https://github.com/googlecolab/colab-mcp) | Running notebook cells |

**Do not use:** new-xp/ultrademo; any `video-director` skill; digitalsamba's `remotion` copies or `ltx2`; the calesthio/OpenMontage `playwright-recording` copy; forks of open-higgsfield-skills; "Open Higgsfield" web apps.

**Licences:** Dailies code is MIT. Remotion is free for individuals but some companies need a licence (README states this after running `remotion-license`). The LTX-2 Community License is not OSI-approved: portfolio and academic use only; check model cards before commercial use.

### Repo tree (Phase 1 target)

Additions to the brief's tree: `tests/`, `scripts/_common.py`, `scripts/rates.json`, `examples/sample/`, `requirements.txt`, `pyproject.toml` (pytest config only) and `.gitignore`.

```text
dailies/
├── .claude-plugin/plugin.json, marketplace.json
├── skills/
│   ├── dailies-plan/SKILL.md + references/{planner-prompt,storyboard-guide,claims-guide}.md
│   ├── dailies-build/SKILL.md + references/{remotion-kit,capture,ai-shots-colab,ai-shots-flow,audio,export}.md
│   └── dailies-review/SKILL.md + references/review-prompt.md
├── schemas/{storyboard,claims,manifest,brand}.schema.json
├── scripts/_common.py, dossier.py, brand.py, validate.py, verify_claims.py, estimate.py, manifest.py, rates.json
├── tests/
│   ├── fixtures/{repo_tailwind,repo_cssvars,repo_bare,repo_metrics}/
│   ├── vectors/display.json
│   └── test_*.py (one per script, plus test_schemas.py, test_plugin_manifest.py, test_evals.py)
├── remotion-kit/package.json, tsconfig.json, src/{Root,Video,Flowchart,StatCard,KineticTitle,ClipSlot,
│                IllustrationTag,Captions,EndCard,Placeholder}.tsx, types.ts, format.ts, transitions.ts,
│                ClaimsContext.tsx, BrandContext.tsx
├── colab/dailies_comfy.ipynb
├── evals/01-claims-fail/, 03-plan-from-dossier/   (02-no-gpu-video/ added in Phase 2)
├── examples/sample/{storyboard,claims,brand,manifest}.json + sample_repo/ (the files the claims point at)
├── .github/workflows/ci.yml
├── requirements.txt, pyproject.toml, .gitignore
└── README.md, LICENSE (MIT), CHANGELOG.md, CONTRIBUTING.md
```

`examples/udgam/` and `examples/dailies/` are created in Phase 2.

## 10. Testing, evals and CI

Phase 1 CI runs pytest, schema checks, both no-render evals and the Remotion typecheck on every push and pull request; no step needs a GPU, a network model or a render.

### Required tests

| Area | Minimum cases |
| --- | --- |
| `verify_claims` locators | json-pointer hit, pointer missing, escaped `~1` pointer; regex hit, no match, zero or two groups; line hit, out of range, text mismatch |
| `verify_claims` matches | exact int, exact float, exact string; rounded pass and fail at the boundary (half-up); range pass and fail; commas, `%` and `$` stripped |
| Path and secret safety | `../` escape fails; absolute path fails; `.env` source refused |
| `validate.py` | one passing fixture plus one failing fixture per rule 1 to 10 (section 6), each asserting the rule code in `--json` output; `--extract` on a reply with prose around the JSON; spelled-number detection ("thirty-eight", "four") |
| `dossier.py` | metrics fixture yields json-pointer rows; README numbers yield regex rows that `verify_claims` accepts; output under `--max-chars`; `.env` in fixture never appears |
| `brand.py` | Tailwind fixture, CSS-variables fixture (HSL converted), bare repo falls back; output validates |
| `estimate.py` | all-`none` costs 0; colab shots on L4 match a hand calculation; exit 3 over cap |
| `manifest.py` | init, set, next with and without force, reset; atomic write; totals recomputed |
| Display vectors | `tests/vectors/display.json` cases pass in Python and in a TS check (`npm run test:format`) |
| Schemas and manifests | every JSON in `examples/` and `evals/` validates; `plugin.json` and `marketplace.json` have required fields and matching versions |

### Evals

Each eval folder holds its inputs, a `README.md` saying what it proves, and `expected.json` (`{"expect": "fail" or "pass", "codes": [...]}`); `tests/test_evals.py` runs them.

- **01-claims-fail:** a valid storyboard whose claim says 39 where the fixture file says 38. Must exit 1 with `value-mismatch` for that claim id.
- **03-plan-from-dossier:** a sample `dossier.md`, a committed `planner_reply.md` (a realistic chat reply with prose and two JSON blocks) and the fixture repo. `validate.py --extract` then `verify_claims.py` must both exit 0.
- **02-no-gpu-video (Phase 2):** all-`engine: none` storyboard renders without a GPU.

Model-in-the-loop skill evals (with `skill-creator`, on Sonnet and Haiku) are Phase 2.

### ci.yml

Triggers on push and pull\_request. One job on `ubuntu-latest`: checkout; setup Python 3.11 with pip cache; `pip install -r requirements.txt pytest`; `pytest -q`; setup Node 20 with npm cache on `remotion-kit/package-lock.json`; `npm ci` and `npm run typecheck` and `npm run test:format` in `remotion-kit/`. No secrets used. Phase 2 adds a 540p animatic render job.

## 11. Phased build plan

Phase 1 ships the repo as v0.1.0 in one Claude Code session on Sonnet (about 1.5 to 3 hours) with no GPU, Colab, WSL2, Ultrademo or render; Phase 2 sets up the environment and makes the first video as v0.2.0. Each Phase 1 step ends with its tests passing and one commit.

### Phase 1: repo on GitHub, v0.1.0

- [ ] **1A Scaffold:** repo `dailies`, plugin and marketplace manifests, MIT `LICENSE`, `.gitignore`, `CHANGELOG.md`, `CONTRIBUTING.md`, `requirements.txt`, `pyproject.toml`. Commit `chore: scaffold plugin`.
- [ ] **1B Contracts:** 4 schemas (section 5), `examples/sample/` (a made-up project with a `sample_repo/` holding the files its claims point at), `test_schemas.py`, `test_plugin_manifest.py`. Commit `feat: data contracts`.
- [ ] **1C Scripts and tests:** `_common.py` first, then `verify_claims.py`, `validate.py`, `dossier.py`, `brand.py`, `estimate.py` + `rates.json`, `manifest.py`, each with its tests (section 10) written before or with it. Commit per script or in two to three commits.
- [ ] **1D Skills:** three SKILL.md files and all references (section 7); planner and review prompts copied from the brief and extended with the `display` and `exempt_numbers` rules. Commit `feat: skills`.
- [ ] **1E Remotion kit:** package, contexts, `format.ts`, 8 components, `Video.tsx`, `Root.tsx`; `npm run typecheck` and `npm run test:format` pass; commit `package-lock.json`. No rendering, no polish.
- [ ] **1F Colab notebook:** five cells (section 8), outputs cleared, marked untested.
- [ ] **1G Evals and CI:** evals 01 and 03, `test_evals.py`, `ci.yml` (section 10).
- [ ] **1H README and publish:** what Dailies is, the evidence lock, the pipeline diagram, 2-line install, `pip install -r requirements.txt`, dependency table with exact links, licence notes, status "v0.1: code complete, video pipeline untested". Run the self-review below, fix findings, push to `main`, wait for CI green, tag `v0.1.0`.

**Phase 1 exit check:**

1. `claude plugin validate .` passes (run locally).
2. CI is green on `main`.
3. Eval 01 (wrong number) fails `verify_claims.py` with `value-mismatch`.
4. `/plugin marketplace add AkshatTm/dailies` and `/plugin install dailies@dailies` work, and the three skills appear.

**Correctness review prompt (run after 1G, by Opus or a fresh Sonnet session):**

```text
Review this repo for correctness, not style. Focus only on:
1. scripts/verify_claims.py and scripts/validate.py: can a wrong or missing number ever pass? Write a failing test if so.
2. schemas/*.json: do they match the files in examples/ and evals/?
3. skills/*/SKILL.md: are descriptions third-person with clear triggers, bodies under 500 lines, references one level deep?
4. Any secret (HF_TOKEN, API key) that could be printed, logged or committed.
Run the test suite first. Report findings as a numbered list with file:line and a fix. Do not refactor.
```

### Phase 2: environment and first video, v0.2.0 (later)

- [ ] **2A Environment:** install the section 9 skills; Ultrademo in WSL2 or the Playwright fallback; confirm colab-mcp; add `HF_TOKEN` as a Colab secret.
- [ ] **2B First no-GPU video:** plan UDGAM in Gemini; approve the 540p animatic; polish components against real renders; render UDGAM with every AI shot `engine: none`.
- [ ] **2C AI shots:** test the notebook on a T4 or L4; preflight, stills, image-to-video; try the Flow drop folder; optional voiceover and music.
- [ ] **2D Finish and launch:** `dailies-review` + `shot-qc`; all formats, `.srt`, thumbnail, post draft; eval 02 and animatic render in CI; Dailies' own launch video; README GIF; tag `v0.2.0`; launch plan (brief section 14).

**Phase 2 exit check:** the UDGAM video and the Dailies launch video both render, and every on-screen number passes `verify_claims.py`. Budget per video: about 1.5 to 2 Claude Pro windows, 2 Gemini chats, and 4 to 6 AI shots at about 2 units on an L4 or 4 to 5 on a G4.

## 12. Risks and open questions

The biggest risk is the untested GPU path, which is why `engine: none` and `flow` always work and Phase 1 never depends on it.

| Risk | Mitigation |
| --- | --- |
| open-higgsfield-skills is early; workflows mostly checked statically | `none` and `flow` engines always work; `comfyui-preflight` before any GPU spend |
| Colab disconnects or GPU class unavailable | Manifest resume; idempotent notebook cells; try L4 before G4 |
| Ultrademo needs Mac or Linux | WSL2, or the `playwright-recording` fallback |
| Number lock too strict (false failures on structural counts) | `exempt_numbers` with a required reason, printed in every report |
| Number lock too loose (a number slips past) | Correctness review targets this; tests for spelled numbers and props |
| Remotion licence terms | Run `remotion-license`; state terms in README; Dailies code stays MIT |
| LTX-2 weights licence not OSI-approved | Portfolio and academic use only; noted in README |
| Claude Pro limits | Phase 1 fits one window; planning and review run in Gemini |
| Google models and Flow lineup change (Veo 3.1 Fast, Veo 3.1 Quality and Omni Flash 1.1 leave Flow on 5 Dec 2026) | Model names only in references and `rates.json`; check Flow before planning shots |
| Plugin path variables differ by Claude Code version | Builder checks current plugin docs; relative-path fallback |

### Open questions (none block Phase 1)

- Confirm UDGAM as the first showcase, or switch to Vidura (Phase 2).
- Keep the StatCard source chip on screen after seeing a real render?
- Own voice or Chatterbox for the launch video?
- Clapperboard mascot: yes or no (Phase 2D)?

### Sources

All from the Dailies Project Brief v1.0 (2 Dec 2026): [remotion-dev/skills](https://github.com/remotion-dev/skills) · [ultrademo-hq/ultrademo](https://github.com/ultrademo-hq/ultrademo) · [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills) · [digitalsamba/claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) · [googlecolab/colab-mcp](https://github.com/googlecolab/colab-mcp) · [anthropics/skills](https://github.com/anthropics/skills) · [Agent Skills best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) · [Publish a Claude Code plugin](https://code.claude.com/docs/en/plugins/publish)
