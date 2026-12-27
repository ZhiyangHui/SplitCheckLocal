# backend

FastAPI application, local VisionPsy2-850M inference client, deterministic math
auditor, and penny-exact group bill splitter.

## Key Files

- `__init__.py` — Package marker for `backend`.
- `config.py` — Named constants, repository paths, and frozen runtime settings.
- `schemas.py` — Pydantic request/response models and field conventions.
- `math_audit.py` — Deterministic receipt math and visual-confidence verifier.
- `vision_client.py` — Local `llama-server` VisionPsy2-850M client and Pass-2 zoomed reconciler.
- `splitter.py` — Group item assignment calculator with penny-exact reconciliation.
- `main.py` — FastAPI HTTP endpoints and static frontend/sample hosting.
