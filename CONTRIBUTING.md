# Contributing

- Python 3.10+, standard library plus `jsonschema` only. No network calls in scripts or tests.
- Run `pip install -r requirements.txt pytest && pytest -q` before opening a PR.
- Remotion kit: `cd remotion-kit && npm ci && npm run typecheck && npm run test:format`.
- Never vendor code from external skills; link to them instead.
- Never print, log or commit secrets.
- Use conventional commit messages (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
