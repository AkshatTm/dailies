# Changelog

## 0.1.0

First release: code complete, video pipeline untested.

- Evidence lock: `claims.json` plus `verify_claims.py` (json-pointer, regex and line locators; exact, rounded and range matches).
- `validate.py` with the ten storyboard rules, number lock and `--extract` for pasted chat replies.
- `dossier.py`, `brand.py`, `estimate.py`, `manifest.py` and four JSON Schemas.
- Three skills: `dailies-plan`, `dailies-build`, `dailies-review`.
- Remotion component kit (typecheck only) and an untested Colab notebook.
- Extra lock rules from the correctness review: unit and multiplier matching, display scale, affix and rounding
  checks, no self-citation, token redaction.
- Evals 01 and 03, live skill evals, pytest suite and CI.
