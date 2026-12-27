# backend

FastAPI application, local VisionPsy2-850M inference client, deterministic math
auditor, and penny-exact group bill splitter.

## Key Files

- `__init__.py` — Package marker for `backend`.
- `config.py` — Named constants, repository paths, and frozen runtime settings.
- `schemas.py` — Pydantic request/response models and field conventions.
- `image_ops.py` — Pure-Pillow EXIF auto-orientation, projection-variance auto-deskew, foreground/ink framing, price-column crop, and shadow removal.
- `privacy.py` — Local PII/card-digit pattern detector and receipt payment-footer redactor.
- `math_audit.py` — Deterministic receipt math, visual-confidence verifier, and OCR fix hints.
- `reconciler.py` — Pure-Python JSON/number sanitization, currency normalization, and multi-view math reconciliation.
- `vision_client.py` — Local pooled `llama-server` VisionPsy2-850M inference orchestrator.
- `splitter.py` — Single-receipt item assignment calculator with penny-exact reconciliation.
- `settlement.py` — Multi-receipt trip ledger and minimum-transfer "Who Pays Whom" engine.
- `main.py` — FastAPI HTTP endpoints and static frontend/sample hosting.
