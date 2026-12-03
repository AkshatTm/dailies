# Skill evals

Model-in-the-loop checks for the three skills. They call a model through the `claude` CLI, so they are **not** part of
pytest or CI. Nothing here renders, uses a GPU or touches Colab.

| What | Command | Inputs | Results |
| --- | --- | --- | --- |
| Triggering | `python evals/skills/run_trigger_eval.py --runs 3 --tag <name>` | `<skill>/trigger_evals.json` | `results/trigger-<name>.json`, summarised in `<skill>/trigger_results.json` |
| Behaviour | `python evals/skills/run_functional_eval.py` | `<skill>/functional_evals.json` | `<skill>/functional_results.json` |

For Phase 2 re-runs on other models add `--model haiku` (or `sonnet`).

skill-creator's `run_eval.py` needs `select()` on pipes and does not run on Windows, hence these two scripts. The
skill-creator HTML review viewer and without-skill baseline runs were not used in v0.1.
