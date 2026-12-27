# backend

FastAPI application, local VisionPsy2-850M inference client, deterministic math
auditor, and penny-exact group bill splitter.

## Key Files

- `__init__.py` — Package marker for `backend`.
- `config.py` — Named constants, repository paths, and frozen runtime settings.
- `schemas.py` — Pydantic request/response models and field conventions.
- `image_ops.py` — Pure-Pillow receipt foreground auto-trimming, price-column crop, and shadow removal.
- `math_audit.py` — Deterministic receipt math and visual-confidence verifier.
- `vision_client.py` — Local `llama-server` VisionPsy2-850M client and multi-view reconciler.
- `splitter.py` — Single-receipt item assignment calculator with penny-exact reconciliation.
- `settlement.py` — Multi-receipt trip ledger and minimum-transfer "Who Pays Whom" engine.
- `main.py` — FastAPI HTTP endpoints and static frontend/sample hosting.
