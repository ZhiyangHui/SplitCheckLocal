# eval

Reproducible Track 01 evaluation harness and machine-readable benchmark artifacts.

## Key Files

- `__init__.py` — Package marker allowing `python -m eval.run_eval` execution.
- `run_eval.py` — Runs all bundled receipt samples through local VisionPsy2-850M and writes `RESULTS.md`.
- `eval_results.json` — Raw and reconciled JSON traces from the latest benchmark run.
