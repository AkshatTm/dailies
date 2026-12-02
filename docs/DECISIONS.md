# Decisions not covered by the PRD

1. **Plugin script paths.** The plugin docs say `${CLAUDE_PLUGIN_ROOT}` is substituted inside plugin SKILL.md bodies (but is not set in the Bash tool environment). Skills therefore write `python "${CLAUDE_PLUGIN_ROOT}/scripts/x.py"`; the substitution happens before Claude sees the text. This replaces the PRD's relative `../../scripts` fallback.
2. **plugin.json.** Only `name` is required by the docs; the PRD's extra fields (`author`, `homepage`, `repository`, `license`, `keywords`) are all allowed and kept.
3. **Planner and review prompts.** The PRD cites "brief sections 11.1 and 11.2", which are not in the repo, so both prompts were written fresh from the PRD rules.
