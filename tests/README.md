# tests

Offline `pytest` unit and API integration tests for SplitCheckLocal.
Runs without requiring `llama-server` or downloaded GGUF weights.

## Key Files

- `__init__.py` — Package marker for `tests`.
- `test_math_audit.py` — Deterministic receipt math invariant and confidence checks.
- `test_splitter.py` — Single-receipt proportional/equal splitting and penny reconciliation.
- `test_settlement.py` — Multi-receipt ledger aggregation, currency isolation, and min-transfers.
- `test_image_ops.py` — Foreground desk-border auto-trimming, price strip crop, and shadow removal.
- `test_reconciler.py` — Cross-pass multi-view VisionPsy2 price reconciler edge cases.
- `test_api.py` — FastAPI endpoint schema and error-handling tests via TestClient.
