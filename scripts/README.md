# scripts

Developer setup, model download, sample generation, and local server launchers.

## Key Files

- `download_model.py` — Downloads `qvac/VisionPsy2-850M-GGUF` weights and `mmproj` projector.
- `generate_samples.py` — Deterministically generates the four synthetic benchmark receipt images.
- `batch_split.py` — Offline terminal CLI to batch-process multiple receipt photos into a settlement report.
- `start_visionpsy.sh` — Launches local `llama-server` with Metal offload and non-thinking flags.
- `run_app.sh` — One-command launcher that starts `llama-server` (if needed) and FastAPI.
- `verify_all.sh` — Runs all offline quality gates (`py_compile`, `pytest`, JS syntax, README & English check).
