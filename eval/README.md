# eval

Reproducible Track 01 evaluation harness and machine-readable benchmark artifacts.

## Key Files

- `__init__.py` — Package marker allowing `python -m eval.run_eval` execution.
- `run_eval.py` — Runs all bundled receipt samples through local VisionPsy2-850M and writes `RESULTS.md`.
- `run_benchmark.py` — Downloads/caches 120 unseen real-world receipts (CORD-v2 test, WildReceipt test, ICDAR2019 SROIE test) and measures Pass-1 vs reconciled accuracy and silent-error rate.
- `eval_results.json` — Raw and reconciled JSON traces from the latest official benchmark run.
- `benchmark_120_summary.json` — Aggregate 120-receipt multi-source benchmark metrics.
