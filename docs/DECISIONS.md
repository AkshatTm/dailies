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
