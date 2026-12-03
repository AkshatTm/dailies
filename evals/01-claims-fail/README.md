# Eval 01: a wrong number is caught

The storyboard and claims are internally consistent (they pass `validate.py`), but claim `c01` says 39 vessels while `repo/eval_results/summary.json` says 38. `verify_claims.py` must exit 1 with `value-mismatch` for `c01`.

This proves the evidence lock checks the repo, not just the plan against itself.
